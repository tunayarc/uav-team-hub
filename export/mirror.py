"""The clone the export is written into: is it ours, write the difference, commit, push.

`.uav-export.json` marks the clone and lists every file the last run wrote, with its
SHA-256. Only these files are ever changed or removed. Commits carry a neutral name and
address, because a commit publishes its author's e-mail (D89, D93).
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings

from .files import Export, ExportError, Photo

MARKER = ".uav-export.json"
FORMAT = 1
MAY_BE_THERE = {".git", "LICENSE", "LICENSE.md", "LICENSE.txt"}  # in a clone that is "empty"
IDENTITY = {"name": "UAV Team Hub export", "email": "export@uav-team-hub.invalid"}


@dataclass
class Changes:
    added: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(self.added or self.changed or self.removed)

    def __str__(self) -> str:
        n = [len(self.added), len(self.changed), len(self.removed)]
        return f"{n[0]} files added, {n[1]} changed, {n[2]} removed"


# --- git --------------------------------------------------------------------------------------


def git(folder: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    """git in `folder`, whatever git environment this process runs in."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for role in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{role}_NAME"], env[f"GIT_{role}_EMAIL"] = IDENTITY["name"], IDENTITY["email"]
    env["GIT_TERMINAL_PROMPT"] = "0"  # never wait for a password nobody will type
    settings_ = ("core.autocrlf=false", "commit.gpgsign=false")
    command = ["git", "-C", str(folder), *(x for s in settings_ for x in ("-c", s)), *args]
    try:
        done = subprocess.run(command, env=env, capture_output=True, encoding="utf-8")
    except FileNotFoundError:
        raise ExportError("git is not installed, or not on the PATH.") from None
    if check and done.returncode:
        raise ExportError(f"git {args[0]} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done


def _names(output: str) -> list[str]:
    return [name for name in output.split("\0") if name]


def _remotes(folder: Path) -> set[str]:
    """The addresses of a clone's remotes, written the same way for https and ssh."""
    found = set()
    for line in git(folder, "remote", "-v", check=False).stdout.splitlines():
        url = line.split("\t", 1)[-1].rsplit(" (", 1)[0].strip()
        url = re.sub(r"^\w+://", "", url)
        url = re.sub(r"^[^/@]+@", "", url).replace("\\", "/")
        url = re.sub(r"^([\w.-]{2,}):(?:\d+/)?/?", r"\1/", url)
        found.add(re.sub(r"(\.git)?/*$", "", url).lower())
    return found


def _common_dir(folder: Path) -> str:
    args = ("rev-parse", "--path-format=absolute", "--git-common-dir")
    done = git(folder, *args, check=False)
    return str(Path(done.stdout.strip()).resolve()) if done.returncode == 0 else ""


# --- is this folder ours? ---------------------------------------------------------------------


def check(folder: Path, *, init: bool = False) -> Path:
    """The clone's folder, or an ExportError that says why it is refused."""
    folder, code = Path(folder).resolve(), Path(settings.BASE_DIR).resolve()
    if not folder.is_dir():
        raise ExportError(f"There is no folder {folder}.")
    if folder == code or code in folder.parents or folder in code.parents:
        raise ExportError(f"{folder} is this code repository, or in or above it.")
    top = git(folder, "rev-parse", "--show-toplevel", check=False)
    if top.returncode or Path(top.stdout.strip()).resolve() != folder:
        raise ExportError(f"{folder} is not the top folder of a git clone.")
    if _common_dir(folder) == _common_dir(code) or _remotes(folder) & _remotes(code):
        raise ExportError(f"{folder} is a clone of this code repository, not of the export.")
    marked = (folder / MARKER).is_file()
    if init:
        if marked:
            raise ExportError(f"{folder} is marked already. Run the command without --init.")
        if extra := sorted(p.name for p in folder.iterdir() if p.name not in MAY_BE_THERE):
            raise ExportError(
                f"--init needs an empty clone (a LICENSE may be there); found {extra[0]}."
            )
        _write_marker(folder, {})
    elif not marked:
        raise ExportError(
            f"{folder} is not marked as an export. If it is the new, empty clone made for it, "
            "run the command once with --init."
        )
    return folder


def _read_marker(text: str) -> dict[str, str]:
    try:
        marker = json.loads(text)
        if marker["format"] != FORMAT:
            raise ExportError(f"{MARKER} was written by a newer version of the site.")
        return dict(marker["files"])
    except (KeyError, TypeError, ValueError):
        raise ExportError(f"{MARKER} cannot be read. Undo the change to it with git.") from None


def _write_marker(folder: Path, files: dict[str, str]) -> None:
    note = "Written by export_log of the UAV Team Hub. Do not edit."
    marker = {"format": FORMAT, "note": note, "files": dict(sorted(files.items()))}
    _replace(folder / MARKER, (json.dumps(marker, indent=1) + "\n").encode())


# --- writing ----------------------------------------------------------------------------------


def _digest(path: Path) -> str | None:
    if not path.is_file():
        return None
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _replace(target: Path, content: bytes | Photo) -> None:
    """The whole file or none of it."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    try:
        if isinstance(content, Photo):
            shutil.copyfile(content.source, part)
            if _digest(part) != content.sha256:
                raise ExportError(f"The stored photo {content.source.name} is damaged.")
        else:
            part.write_bytes(content)
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)


def write(folder: Path, export: Export) -> Changes:
    """Bring the clone's files to the export's. Stops, before anything is written, at a file
    that somebody changed by hand or that is not ours."""
    old = _read_marker((folder / MARKER).read_text(encoding="utf-8"))
    new = {
        path: content.sha256 if isinstance(content, Photo) else hashlib.sha256(content).hexdigest()
        for path, content in export.files.items()
    }
    changes, by_hand = Changes(), []
    for path in sorted({*old, *new}):
        target = folder / path
        if target.resolve() != target or folder not in target.parents:
            raise ExportError(f"{path} leads out of {folder}.")
        now = _digest(target)
        if (
            now is None
            and target.exists()
            or now is not None
            and now not in (old.get(path), new.get(path))
        ):
            by_hand.append(path)
        elif path not in new:
            if now is not None:
                changes.removed.append(path)
        elif now != new[path]:
            (changes.changed if now else changes.added).append(path)
    if by_hand:
        raise ExportError(
            "These files were changed by hand, and nothing was exported: "
            + ", ".join(by_hand)
            + ". Make the change on the site, and undo it here (git restore, or delete the file)."
        )
    try:
        for path in (*changes.added, *changes.changed):
            _replace(folder / path, export.files[path])
        for path in changes.removed:
            (folder / path).unlink()
            _prune(folder, (folder / path).parent)
        if new != old:
            _write_marker(folder, new)
    except OSError as error:
        raise ExportError(f"The export stopped half way: {error}. Run it again.") from error
    return changes


def _prune(folder: Path, empty: Path) -> None:
    while empty != folder and not any(empty.iterdir()):
        empty.rmdir()
        empty = empty.parent


# --- commit and push --------------------------------------------------------------------------


def commit(folder: Path, entries: int) -> str:
    """Commit the exported files and nothing else; the commit's id, or "" without a change."""
    files = [*_read_marker((folder / MARKER).read_text(encoding="utf-8")), MARKER]
    last = git(folder, "show", f"HEAD:{MARKER}", check=False)
    before = [*_read_marker(last.stdout)] if last.returncode == 0 else []
    staged = _names(git(folder, "diff", "--cached", "--name-only", "--no-renames", "-z").stdout)
    if other := sorted(set(staged) - {*files, *before}):
        raise ExportError(f"{other[0]} is staged in the clone and not part of the export.")
    gone = sorted(set(before) - set(files))
    for chunk in _chunks(gone):
        git(folder, "rm", "--cached", "--quiet", "--ignore-unmatch", "--", *chunk)
    for chunk in _chunks(files):
        git(folder, "add", "--force", "--", *chunk)
    status = _names(git(folder, "diff", "--cached", "--name-status", "--no-renames", "-z").stdout)[
        ::2
    ]
    if not status:
        return ""
    counts = [status.count("A"), status.count("M"), status.count("D")]
    title = f"Export: {counts[0]} files added, {counts[1]} changed, {counts[2]} removed"
    git(folder, "commit", "--quiet", "-m", title, "-m", f"{entries} log entries in the export.")
    return git(folder, "rev-parse", "HEAD").stdout.strip()


def _chunks(names: list[str], size: int = 200):
    """Windows limits the length of a command line."""
    return (names[i : i + size] for i in range(0, len(names), size))


def other_authors(folder: Path) -> int:
    """How many commits carry somebody's own name and address."""
    done = git(folder, "log", "--format=%ae%n%ce", check=False)
    lines = done.stdout.split()
    pairs = zip(lines[::2], lines[1::2], strict=False)
    return sum(1 for pair in pairs if set(pair) != {IDENTITY["email"]})


def push(folder: Path) -> None:
    branch = git(folder, "symbolic-ref", "--short", "HEAD").stdout.strip()
    done = git(folder, "push", "origin", f"HEAD:refs/heads/{branch}", check=False)
    if done.returncode:
        raise ExportError(
            f"The push failed; the commit stays for the next one. {done.stderr.strip()}"
        )
