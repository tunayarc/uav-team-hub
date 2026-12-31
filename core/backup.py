"""Backups: the database and the uploaded files in one verified archive (SPEC §11, D90).

The database is copied first, with SQLite's backup API or PostgreSQL's `pg_dump`
(core/pgtools.py), and the files after it. An upload
writes its files before its rows are committed and nothing removes them later (except
`sweep_media --delete`), so every file the copy names is on disk when the files are read.

From PostgreSQL the archive holds the database twice, from the same moment: the dump, for a
server, and an SQLite copy, so that it also opens on a laptop without PostgreSQL (D105).

An archive gets its name only after it was read back and compared with its manifest: a
`uav-hub-….zip` is always a complete one. It holds personal data and password hashes.
"""

import errno
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import zipfile
import zlib
from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from django.conf import settings
from django.db import Error as DatabaseError
from django.db import connection
from django.db.backends.sqlite3._functions import register as register_functions
from django.utils import timezone

from . import move, pgtools
from .logs import describe
from .media import path_columns
from .pgtools import DUMP, BackupError

MANIFEST = "manifest.json"
DATABASE = "db.sqlite3"
# What the database is in an archive: SQLite, or PostgreSQL's dump with an SQLite copy beside it.
FORMATS = {1: DATABASE, 2: DUMP}
MEDIA = "media/"
ARCHIVE_NAME = re.compile(r"^uav-hub-(\d{8}T\d{6}Z)\.zip$")
WORK_PREFIX = ".partial-"  # the folder a backup is built in; left behind only by a power cut
WORK_MAX_AGE = 24 * 3600
KEEP = 10  # the newest archives
KEEP_MONTHS = 6  # and the newest of each of the last months
CHUNK = 1024 * 1024
LOCK_WAIT = 60  # seconds
SPARE_BYTES = 10 * 1024 * 1024  # room for the zip's own lists and the manifest


@dataclass(frozen=True)
class Backup:
    path: Path
    sha256: str  # of the archive, to compare after it was copied somewhere
    files: int  # uploaded files in it
    missing: list[str]  # files that rows name and the disk does not have
    removed: list[str]  # old archives
    no_copy: str = ""  # why an archive from PostgreSQL has no SQLite copy


# --- where from, where to ------------------------------------------------------------------


def database_path() -> Path:
    path = Path(connection.settings_dict["NAME"])
    if not path.is_file():
        raise BackupError(f"There is no database at {path}.")
    return path


def _database_size() -> int:
    if connection.vendor == "sqlite":
        return database_path().stat().st_size
    if connection.vendor == "postgresql":
        return pgtools.size()
    raise BackupError(
        f"This command copies SQLite and PostgreSQL databases; the site uses {connection.vendor}."
    )


def _inside(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


def check_target(folder: Path) -> Path:
    """An archive must never land in git, among the uploads or among the static files."""
    folder = Path(folder).resolve()
    if _inside(folder, settings.BASE_DIR) and not _inside(folder, settings.VAR_DIR):
        raise BackupError(
            f"{folder} is inside the code repository. Archives hold personal data and must "
            f"not get into git. Use {settings.VAR_DIR} or a folder outside the repository."
        )
    for taken in (settings.MEDIA_ROOT, settings.STATIC_ROOT):
        if _inside(folder, Path(taken).resolve()):
            raise BackupError(f"{folder} holds files the site serves. Choose another folder.")
    if folder.exists() and not folder.is_dir():
        raise BackupError(f"{folder} is not a folder.")
    return folder


# --- the pieces ----------------------------------------------------------------------------


def copy_database(source: Path, target: Path) -> None:
    """One consistent copy while the site runs: a writer waits for the moment it takes."""
    give_up = time.monotonic() + LOCK_WAIT

    def waiting(status, remaining, total):  # `backup` itself would wait for a lock for ever
        if time.monotonic() > give_up:
            raise BackupError("The database stayed locked. Is another program writing to it?")

    uri = f"{source.resolve().as_uri()}?mode=ro"
    with (
        closing(sqlite3.connect(uri, uri=True, timeout=1)) as live,
        closing(sqlite3.connect(target)) as copy,
    ):
        live.backup(copy, progress=waiting)
        copy.execute("PRAGMA journal_mode=DELETE")  # one file, whatever the live one uses


def check_database(path: Path) -> None:
    try:
        with closing(sqlite3.connect(path)) as db:
            # integrity_check evaluates the check constraints, which use Django's REGEXP.
            register_functions(db)
            problems = [row[0] for row in db.execute("PRAGMA integrity_check") if row[0] != "ok"]
            broken = db.execute("PRAGMA foreign_key_check").fetchall()
    except sqlite3.DatabaseError as error:
        raise BackupError(f"The copy of the database cannot be read: {error}.") from None
    if problems:
        raise BackupError(f"The copy of the database is damaged: {problems[0]}")
    if broken:
        raise BackupError(f"{len(broken)} rows of the database point at rows that do not exist.")


def named_files(path: Path) -> set[str]:
    """Every stored file the rows of this database name, deleted rows included."""
    names = set()
    with closing(sqlite3.connect(path)) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master")}
        for table, column in path_columns():
            if table in tables:  # an older archive may not have it yet
                names.update(row[0] for row in db.execute(f'SELECT "{column}" FROM "{table}"'))
    return names


def migrations(path: Path) -> dict[str, str]:
    """{app: its last migration}: which code this database belongs to."""
    with closing(sqlite3.connect(path)) as db:
        return dict(db.execute("SELECT app, name FROM django_migrations ORDER BY app, id"))


def _code_commit() -> str:
    """From the file COMMIT, for a server that got the code without git, or from git."""
    file = Path(settings.BASE_DIR) / "COMMIT"
    if file.is_file():
        return file.read_text("utf-8").strip()[:40]
    try:
        found = subprocess.run(
            # On a server the code belongs to another user than the one who runs this.
            ["git", "-c", f"safe.directory={Path(settings.BASE_DIR).as_posix()}"]
            + ["-C", str(settings.BASE_DIR), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return found.stdout.strip() if found.returncode == 0 else ""


def _media_files() -> dict[str, Path]:
    """{path relative to MEDIA_ROOT: file}, in a fixed order."""
    root = Path(settings.MEDIA_ROOT)
    found = (p for p in root.rglob("*") if p.is_file() and not p.is_symlink())
    return {p.relative_to(root).as_posix(): p for p in sorted(found)}


def _add(archive: zipfile.ZipFile, name: str, source: Path, compress: int) -> dict:
    """Copy one file into the archive in pieces; what the manifest says about it."""
    digest, size = hashlib.sha256(), 0
    info = zipfile.ZipInfo.from_file(source, name, strict_timestamps=False)
    info.compress_type = compress
    with source.open("rb") as read, archive.open(info, "w", force_zip64=True) as write:
        while chunk := read.read(CHUNK):
            digest.update(chunk)
            size += len(chunk)
            write.write(chunk)
    return {"size": size, "sha256": digest.hexdigest()}


def safe_name(name: str) -> bool:
    """A path inside the archive that stays inside the folder it is unpacked into."""
    parts = name.split("/")
    return (
        name in (DATABASE, DUMP, MANIFEST) or (name.startswith(MEDIA) and len(parts) > 1)
    ) and not any(p in ("", ".", "..") or re.search(r'[\\:\x00-\x1f<>"|?*]', p) for p in parts)


def read_manifest(archive: zipfile.ZipFile) -> dict:
    """The manifest, when it describes exactly the files that are in the archive."""
    try:
        manifest = json.loads(archive.read(MANIFEST))
        files = manifest["files"]
        named = {**files, MANIFEST: None}
        database = FORMATS.get(manifest["format"])
        if not database:
            raise BackupError("The archive has a format this version of the site does not know.")
    except (KeyError, TypeError, ValueError):
        raise BackupError("The archive has no readable manifest: it is not a backup.") from None
    names = archive.namelist()
    if len(names) != len(named) or set(names) != set(named) or database not in files:
        raise BackupError("The files in the archive are not the ones its manifest lists.")
    if bad := [name for name in names if not safe_name(name)]:
        raise BackupError(f"The archive holds a file with a refused path: {bad[0]!r}.")
    return manifest


def verify(path: Path) -> dict:
    """Read the whole archive again and compare it with its manifest, which is returned."""
    try:
        with zipfile.ZipFile(path) as archive:
            manifest = read_manifest(archive)
            for name, expected in manifest["files"].items():
                with archive.open(name) as member:
                    digest = hashlib.file_digest(member, "sha256").hexdigest()
                if (archive.getinfo(name).file_size, digest) != (
                    expected["size"],
                    expected["sha256"],
                ):
                    raise BackupError(f"{name} in the archive is damaged.")
    except (zipfile.BadZipFile, EOFError, NotImplementedError, zlib.error) as error:
        raise BackupError(f"The archive is damaged: {error}.") from None
    return manifest


# --- which archives stay --------------------------------------------------------------------


def _archives(folder: Path) -> list[tuple[datetime, Path]]:
    """Our archives, newest first. Any other file in the folder is not ours to touch."""
    found = []
    for path in folder.iterdir():
        if (match := ARCHIVE_NAME.match(path.name)) and path.is_file():
            at = datetime.strptime(match[1], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
            found.append((at, path))
    return sorted(found, reverse=True)


def surplus(
    archives: Iterable[tuple[datetime, Path]], now: datetime, keep: int, months: int
) -> list[Path]:
    """The archives to remove: not among the newest `keep`, nor the newest of their month
    within the last `months` months (this one included)."""
    oldest = now.year * 12 + now.month - months
    seen, out = set(), []
    for position, (at, path) in enumerate(archives):
        month = at.year * 12 + at.month
        monthly = month > oldest and month not in seen
        seen.add(month)
        if position >= keep and not monthly:
            out.append(path)
    return out


def _clear_leftovers(folder: Path) -> None:
    for path in folder.glob(f"{WORK_PREFIX}*"):
        if path.is_dir() and time.time() - path.stat().st_mtime > WORK_MAX_AGE:
            shutil.rmtree(path, ignore_errors=True)


# --- the backup -----------------------------------------------------------------------------


def create(folder: Path, *, keep: int = KEEP, months: int = KEEP_MONTHS) -> Backup:
    folder = check_target(folder)
    now = timezone.now().astimezone(UTC)
    final = folder / f"uav-hub-{now:%Y%m%dT%H%M%SZ}.zip"
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        _clear_leftovers(folder)
        if final.exists():
            raise BackupError(f"{final.name} exists already. Try again in a second.")
        # On PostgreSQL the dump, the SQLite copy, and both again in the zip.
        needed = (2 if connection.vendor == "sqlite" else 4) * _database_size() + SPARE_BYTES
        needed += sum(p.stat().st_size for p in _media_files().values())
        if (free := shutil.disk_usage(folder).free) < needed:
            raise BackupError(
                f"Not enough room in {folder}: {free // 2**20} MB free, "
                f"{needed // 2**20 + 1} MB needed. No archive was made or removed."
            )
        with tempfile.TemporaryDirectory(prefix=WORK_PREFIX, dir=folder) as work:
            built = Path(work) / "archive.zip"
            files, missing, no_copy = _build(Path(work), built, now)
            verify(built)
            with built.open("rb") as whole:
                sha256 = hashlib.file_digest(whole, "sha256").hexdigest()
            os.chmod(built, 0o600)
            os.replace(built, final)
    except OSError as error:
        why = "the disk is full" if error.errno == errno.ENOSPC else error
        raise BackupError(f"No archive was made: {why}. Older archives are unchanged.") from error
    except sqlite3.Error as error:  # a full disk, too, while the database is copied
        raise BackupError(f"No archive was made: {error}. Older archives are unchanged.") from error
    except DatabaseError as error:
        raise BackupError(
            f"No archive was made: {describe(error)}. Older archives are unchanged."
        ) from error
    # An incomplete archive is worth keeping, but never in place of an older one.
    old = [] if missing or no_copy else surplus(_archives(folder), now, keep, months)
    for path in old:
        path.unlink()
    return Backup(final, sha256, files, missing, [path.name for path in old], no_copy)


def _copy_sqlite(work: Path) -> tuple[list[Path], set[str], dict, str]:
    copy = work / DATABASE
    copy_database(database_path(), copy)
    check_database(copy)
    return [copy], named_files(copy), {"format": 1, "migrations": migrations(copy)}, ""


def _copy_postgresql(work: Path) -> tuple[list[Path], set[str], dict, str]:
    """The dump and the SQLite copy. Without the second the archive is still worth keeping:
    the server can be restored from it."""
    copy, second, problem = work / DUMP, work / DATABASE, []

    def fill() -> None:
        try:
            move.fill_sqlite(second)
            check_database(second)
        except (move.MoveError, BackupError) as error:
            problem.append(str(error))
        except DatabaseError as error:
            problem.append(describe(error))

    try:
        move.new_sqlite(second)
    except move.MoveError as error:
        problem.append(str(error))
    made = pgtools.dump(copy, path_columns(), None if problem else fill)
    about = {"format": 2, "migrations": made.migrations}
    about |= {"postgresql": made.version, "rows": made.rows}
    return [copy] if problem else [copy, second], made.named, about, "".join(problem)


def _build(work: Path, target: Path, now: datetime) -> tuple[int, list[str], str]:
    """Write the archive; (number of uploaded files, the ones that were missing, why it has
    no SQLite copy)."""
    copies, named, about, no_copy = (
        _copy_sqlite(work) if connection.vendor == "sqlite" else _copy_postgresql(work)
    )
    manifest = about | {
        "created_at": now.isoformat(timespec="seconds"),
        "code_commit": _code_commit(),
        "files": {},
    }
    files = manifest["files"]
    with target.open("xb") as out:
        with zipfile.ZipFile(out, "w") as archive:
            for copy in copies:
                files[copy.name] = _add(archive, copy.name, copy, zipfile.ZIP_DEFLATED)
            for name, path in _media_files().items():
                try:
                    # Photos and PDFs are compressed already.
                    files[MEDIA + name] = _add(archive, MEDIA + name, path, zipfile.ZIP_STORED)
                except FileNotFoundError:  # a refused upload, removed since the list was made
                    continue
            manifest["missing"] = sorted(n for n in named if MEDIA + n not in files)
            archive.writestr(MANIFEST, json.dumps(manifest, indent=1, ensure_ascii=False))
        out.flush()
        os.fsync(out.fileno())
    return len(files) - len(copies), manifest["missing"], no_copy


# --- the way back ----------------------------------------------------------------------------


@dataclass(frozen=True)
class Restored:
    database: Path | None  # the SQLite file, or None when a PostgreSQL database was filled
    media: Path
    created_at: str
    code_commit: str  # the version of the site that made the archive
    files: int
    missing: list[str]


def _unpack(archive: zipfile.ZipFile, name: str, target: Path, expected: dict) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with archive.open(name) as read, target.open("xb") as write:
        while chunk := read.read(CHUNK):
            digest.update(chunk)
            write.write(chunk)
    if digest.hexdigest() != expected["sha256"]:
        raise BackupError(f"{name} in the archive is damaged.")


def _needs(manifest: dict, database: str | None) -> str:
    """Which copy of the database to use, DUMP or DATABASE. The dump goes into a PostgreSQL
    database, the SQLite copy is one by itself."""
    if manifest["format"] == 1 or connection.vendor != "postgresql":
        if DATABASE not in manifest["files"]:
            raise BackupError(
                "This archive has only a PostgreSQL dump, and DATABASE_URL names another kind of "
                "database."
            )
        if database:
            raise BackupError(
                "Here the SQLite database in this archive is used: leave out --database. To bring "
                "it into PostgreSQL, run move_database afterwards."
            )
        return DATABASE
    if not database:
        raise BackupError(
            "This archive is from PostgreSQL. Create an empty database for it and give its name "
            "with --database (deploy/postgresql.sql shows how)."
        )
    pgtools.check_empty(database)
    return DUMP


def _open_to_the_group(media: Path) -> set[str]:
    """The modes the site itself gives to uploads, so that on a server only the owner and the
    group are left to set (docs/DEPLOY.md). The paths in the folder are returned."""
    names = set()
    media.chmod(settings.FILE_UPLOAD_DIRECTORY_PERMISSIONS)
    for path in media.rglob("*"):
        folder = path.is_dir()
        path.chmod(
            settings.FILE_UPLOAD_DIRECTORY_PERMISSIONS
            if folder
            else settings.FILE_UPLOAD_PERMISSIONS
        )
        names.add(path.relative_to(media).as_posix())
    return names


def restore(path: Path, folder: Path, database: str | None = None) -> Restored:
    """Unpack an archive into a new or empty folder, never over anything, and check it. A
    PostgreSQL archive also fills the new, empty `database` on the server of DATABASE_URL;
    where the site runs on SQLite, its SQLite copy is used.

    The site goes on using its own database until its settings name the new one."""
    path, folder = Path(path), check_target(folder)
    if not path.is_file():
        raise BackupError(f"There is no archive at {path}.")
    if folder.exists() and any(folder.iterdir()):
        raise BackupError(f"{folder} is not empty. Choose a new folder: nothing is overwritten.")
    manifest = verify(path)
    use = _needs(manifest, database)
    wanted = {n: about for n, about in manifest["files"].items() if n == use or n.startswith(MEDIA)}
    needed = sum(file["size"] for file in wanted.values()) + SPARE_BYTES
    try:
        folder.parent.mkdir(parents=True, exist_ok=True)
        if (free := shutil.disk_usage(folder.parent).free) < needed:
            raise BackupError(
                f"Not enough room: {free // 2**20} MB free, {needed // 2**20 + 1} MB needed."
            )
        # Built beside its place, so that a run that fails leaves no half-restored folder.
        with tempfile.TemporaryDirectory(prefix=WORK_PREFIX, dir=folder.parent) as work:
            built = Path(work) / "site"
            built.mkdir()
            (built / MEDIA).mkdir()
            with zipfile.ZipFile(path) as archive:
                for name, expected in wanted.items():
                    _unpack(archive, name, built / name, expected)
            if use == DUMP:
                named = pgtools.load(built / DUMP, database, manifest["rows"], path_columns())
                (built / DUMP).unlink()
            else:
                check_database(built / DATABASE)
                named = named_files(built / DATABASE)
            on_disk = _open_to_the_group(built / MEDIA)
            missing = sorted(named - on_disk)
            if folder.exists():
                folder.rmdir()  # empty, or this fails
            os.rename(built, folder)
    except OSError as error:
        why = "the disk is full" if error.errno == errno.ENOSPC else error
        raise BackupError(f"Nothing was restored: {why}.") from error
    return Restored(
        None if database else folder / DATABASE,
        folder / MEDIA.rstrip("/"),
        manifest["created_at"],
        manifest.get("code_commit", ""),
        len(wanted) - 1,
        missing,
    )
