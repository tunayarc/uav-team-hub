"""`export_log`: which folder it accepts, what it writes, and what git gets."""

import io
import json
import os
import subprocess
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from audit.targets import describe, describe_changes, describe_phrases
from export import mirror
from logbook import services as log
from logbook.models import LogEntry


def git(folder, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    who = ("-c", "user.name=Deniz Koç", "-c", "user.email=deniz@metu.edu.tr")
    done = subprocess.run(
        ["git", "-C", str(folder), *who, *args], env=env, capture_output=True, encoding="utf-8"
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def run(folder, *flags, **options) -> str:
    out = io.StringIO()
    call_command("export_log", str(folder), *flags, stdout=out, stderr=out, **options)
    return out.getvalue()


def tree(folder: Path) -> dict[str, bytes]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in folder.rglob("*")
        if p.is_file() and ".git" not in p.relative_to(folder).parts
    }


@pytest.fixture
def remote(tmp_path) -> Path:
    path = tmp_path / "remote.git"
    path.mkdir()
    git(path, "init", "--quiet", "--bare", "--initial-branch=main")
    return path


@pytest.fixture
def clone(tmp_path, remote) -> Path:
    git(tmp_path, "clone", "--quiet", str(remote), "uav-team-log")
    return tmp_path / "uav-team-log"


@pytest.fixture
def ready(clone, make_entry) -> Path:
    """A marked clone whose first export is committed."""
    make_entry(title="İlk uçuş")
    run(clone, "--init", "--commit")
    return clone


# --- the everyday run -------------------------------------------------------------------------


def test_the_first_export(clone, make_entry, photo, new_events, admin_user):
    entry = make_entry(title="İlk uçuş", photos=[photo()])
    make_entry(title="Private", in_export=False)
    start = len(new_events())

    said = run(clone, "--init", actor=admin_user.email)

    files = tree(clone)
    path = f"log/2026/2026-12-05-ilk-ucus-{entry.pk}.md"
    image = f"images/{entry.pk}/{entry.images.get().pk}.webp"
    assert set(files) == {
        path,
        image,
        "README.md",
        ".gitattributes",
        ".uav-export.json",
        *(f"data/{n}.csv" for n in ("test-results", "inventory", "components", "progress")),
    }
    assert "İlk uçuş" in files[path].decode() and files[image][:4] == b"RIFF"
    assert set(json.loads(files[".uav-export.json"])["files"]) == set(files) - {".uav-export.json"}
    assert "Left out: 1 entries" in said and "Nothing was committed" in said
    assert git(clone, "status", "--porcelain").startswith("??")  # neither staged nor committed
    (event,) = new_events()[start:]
    assert (event.action, event.actor) == ("export.run", admin_user)
    assert event.after == {
        "entries": 1,
        "left_out": 1,
        "added": 8,
        "changed": 0,
        "removed": 0,
        "commit": "",
        "pushed": False,
    }


def test_a_second_run_changes_and_commits_nothing(ready, new_events):
    before, head = tree(ready), git(ready, "rev-parse", "HEAD")
    start = len(new_events())
    said = run(ready, "--commit")
    assert "No file changed." in said and "Nothing new to commit." in said
    assert tree(ready) == before and git(ready, "rev-parse", "HEAD") == head
    assert git(ready, "status", "--porcelain") == "" and len(new_events()) == start


def test_an_edit_a_new_title_and_a_deletion_are_each_one_commit(ready, member):
    entry = LogEntry.objects.get()
    data = {"date": entry.date, "type": "decision", "in_export": True}
    old = f"log/2026/2026-12-05-ilk-ucus-{entry.pk}.md"

    def last_commit() -> list[str]:
        shown = git(ready, "show", "--no-renames", "--name-status", "--format=%s", "HEAD")
        return shown.split("\n")

    log.update_entry(member, entry.pk, data | {"title": "İlk uçuş", "text": "Yeni metin"})
    run(ready, "--commit")
    assert last_commit()[0] == "Export: 0 files added, 2 changed, 0 removed"
    assert f"M\t{old}" in last_commit()

    log.update_entry(member, entry.pk, data | {"title": "Second", "text": "Yeni metin"})
    run(ready, "--commit")
    new = f"log/2026/2026-12-05-second-{entry.pk}.md"
    assert f"D\t{old}" in last_commit() and f"A\t{new}" in last_commit()

    log.delete_entry(member, entry.pk, "Twice")
    said = run(ready, "--commit")
    assert f"D\t{new}" in last_commit() and not (ready / "log").exists()
    assert "Log entries in the export: 0" in said
    assert git(ready, "status", "--porcelain") == ""


def test_what_an_uncommitted_run_removed_is_committed_later(ready, member):
    entry = LogEntry.objects.get()
    log.delete_entry(member, entry.pk, "Twice")
    run(ready)
    run(ready, "--commit")
    assert git(ready, "status", "--porcelain") == ""
    assert "log/" not in git(ready, "ls-files")


def test_the_bytes_survive_git_on_windows(ready, tmp_path):
    """A clone with autocrlf on, as Git for Windows sets it, gets the same files."""
    git(tmp_path, "-c", "core.autocrlf=true", "clone", "--quiet", str(ready), "copy")
    git(tmp_path / "copy", "config", "core.autocrlf", "true")
    assert tree(tmp_path / "copy") == tree(ready)


# --- commit and push --------------------------------------------------------------------------


def test_a_commit_carries_no_person(ready, member):
    raw = git(ready, "cat-file", "commit", "HEAD")
    assert raw.count("UAV Team Hub export <export@uav-team-hub.invalid>") == 2
    for value in (member.full_name, member.email, "Deniz", "metu.edu.tr", "İlk uçuş"):
        assert value not in raw


def test_only_the_exported_files_are_committed(ready, make_entry):
    (ready / "notes.txt").write_text("mine", encoding="utf-8")
    make_entry(title="Next")
    run(ready, "--commit")
    assert "notes.txt" not in git(ready, "ls-files")
    assert git(ready, "status", "--porcelain").split() == ["??", "notes.txt"]


def test_something_else_staged_stops_the_commit(ready, make_entry):
    (ready / "notes.txt").write_text("mine", encoding="utf-8")
    git(ready, "add", "notes.txt")
    make_entry(title="Next")
    head = git(ready, "rev-parse", "HEAD")
    with pytest.raises(CommandError, match="notes.txt is staged"):
        run(ready, "--commit")
    assert git(ready, "rev-parse", "HEAD") == head


def test_an_ignore_rule_does_not_hide_a_file(ready, make_entry):
    (ready / ".git" / "info" / "exclude").write_text("*.md\ndata/\n", encoding="utf-8")
    entry = make_entry(title="Next")
    run(ready, "--commit")
    assert f"next-{entry.pk}.md" in git(ready, "ls-files")


def test_a_push_needs_its_own_flag_and_a_commit(ready, remote, make_entry):
    assert git(remote, "branch", "--list") == ""  # the first commit was not pushed
    with pytest.raises(CommandError, match="--push needs --commit"):
        run(ready, "--push")

    said = run(ready, "--commit", "--push")  # nothing new, but a commit is waiting

    assert "Nothing new to commit." in said and "Pushed." in said
    assert git(remote, "rev-parse", "main") == git(ready, "rev-parse", "HEAD")


def test_a_failed_push_keeps_the_commit_and_forces_nothing(ready, remote, tmp_path, make_entry):
    run(ready, "--commit", "--push")
    git(tmp_path, "clone", "--quiet", str(remote), "other")
    (tmp_path / "other" / "x.txt").write_text("x", encoding="utf-8")
    git(tmp_path / "other", "add", "x.txt")
    git(tmp_path / "other", "commit", "--quiet", "-m", "By hand")
    git(tmp_path / "other", "push", "--quiet")
    theirs = git(remote, "rev-parse", "main")
    make_entry(title="Next")

    with pytest.raises(CommandError, match="push failed; the commit stays"):
        run(ready, "--commit", "--push")

    assert git(remote, "rev-parse", "main") == theirs
    assert git(ready, "log", "-1", "--format=%s").startswith("Export: 1 files added")


def test_a_commit_by_a_person_is_warned_about(clone, make_entry):
    (clone / "LICENSE").write_text("MIT", encoding="utf-8")
    git(clone, "add", "LICENSE")
    git(clone, "commit", "--quiet", "-m", "Add a licence")
    make_entry()
    said = run(clone, "--init", "--commit")
    assert "Warning: 1 commits in this clone carry a person's name and e-mail" in said
    assert "LICENSE" in git(clone, "ls-files")


# --- a file changed by hand -------------------------------------------------------------------


def test_a_file_changed_by_hand_stops_the_export(ready, make_entry):
    (ready / "README.md").write_text("Mine", encoding="utf-8")
    make_entry(title="Next")
    before = tree(ready)
    with pytest.raises(CommandError, match="changed by hand.*README.md"):
        run(ready, "--commit")
    assert tree(ready) == before

    git(ready, "restore", "README.md")
    assert "1 files added" in run(ready)


def test_a_file_that_is_not_ours_is_never_overwritten_or_removed(ready, make_entry):
    entry = make_entry(title="Next")
    path = ready / f"log/2026/2026-12-05-next-{entry.pk}.md"
    path.write_text("Somebody's", encoding="utf-8")
    with pytest.raises(CommandError, match="changed by hand"):
        run(ready)
    assert path.read_text(encoding="utf-8") == "Somebody's"
    path.unlink()
    (ready / "log/2026/mine.md").write_text("mine", encoding="utf-8")
    run(ready)
    assert (ready / "log/2026/mine.md").exists()


def test_a_run_that_stopped_half_way_is_finished_by_the_next(ready, make_entry, monkeypatch):
    make_entry(title="Next")
    real, calls = mirror._replace, []

    def replace(target, content):
        calls.append(target)
        if len(calls) == 2:
            raise OSError(28, "No space left on device")
        real(target, content)

    monkeypatch.setattr(mirror, "_replace", replace)
    with pytest.raises(CommandError, match="stopped half way"):
        run(ready)
    monkeypatch.setattr(mirror, "_replace", real)
    run(ready, "--commit")
    assert git(ready, "status", "--porcelain") == "" and not list(ready.rglob("*.part"))


def test_a_damaged_photo_is_not_exported(clone, make_entry, photo, media):
    entry = make_entry(photos=[photo()])
    (media / entry.images.get().file).write_bytes(b"RIFF damaged")
    with pytest.raises(CommandError, match="damaged"):
        run(clone, "--init")
    assert not list(clone.rglob("*.webp"))


# --- which folder -----------------------------------------------------------------------------


@pytest.fixture
def code(tmp_path, settings) -> Path:
    """A stand-in for this repository, with a remote."""
    path = tmp_path / "work" / "uav-team-hub"
    path.mkdir(parents=True)
    git(path, "init", "--quiet", "--initial-branch=main")
    git(path, "remote", "add", "origin", "https://github.com/someone/uav-team-hub.git")
    git(path, "commit", "--quiet", "--allow-empty", "-m", "Start")
    settings.BASE_DIR = path
    return path


def refused(folder, match, *flags) -> None:
    before = tree(folder) if folder.is_dir() else None
    with pytest.raises(CommandError, match=match):
        run(folder, *flags)
    assert (tree(folder) if folder.is_dir() else None) == before


@pytest.mark.parametrize("flags", [(), ("--init",)])
def test_this_repository_and_what_is_in_or_above_it(code, db, flags):
    (code / "docs").mkdir()
    for folder in (code, code / "docs", code.parent, code / "docs" / ".."):
        refused(folder, "code repository, or in or above it", *flags)


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/someone/uav-team-hub",
        "git@github.com:Someone/uav-team-hub.git",
        "ssh://git@github.com/someone/uav-team-hub.git",
    ],
)
def test_another_clone_of_this_repository(code, tmp_path, db, url):
    other = tmp_path / "other"
    other.mkdir()
    git(other, "init", "--quiet")
    git(other, "remote", "add", "origin", url)
    refused(other, "clone of this code repository", "--init")


def test_a_worktree_of_this_repository(code, tmp_path, db):
    git(code, "worktree", "add", "--quiet", str(tmp_path / "tree"))
    refused(tmp_path / "tree", "clone of this code repository", "--init")


def test_folders_that_are_no_clone_of_their_own(clone, tmp_path, db):
    refused(tmp_path / "none", "There is no folder", "--init")
    (tmp_path / "plain").mkdir()
    refused(tmp_path / "plain", "not the top folder of a git clone", "--init")
    (clone / "sub").mkdir()
    refused(clone / "sub", "not the top folder of a git clone", "--init")


def test_init_is_for_a_new_empty_clone_once(clone, db):
    refused(clone, "run the command once with --init")
    (clone / "thesis.md").write_text("x", encoding="utf-8")
    refused(clone, "needs an empty clone.*thesis.md", "--init")
    (clone / "thesis.md").unlink()
    run(clone, "--init")
    refused(clone, "marked already", "--init")


def test_a_marker_that_leads_out_of_the_clone(ready, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("mine", encoding="utf-8")
    marker = json.loads((ready / ".uav-export.json").read_text(encoding="utf-8"))
    marker["files"]["../outside.txt"] = mirror._digest(outside)
    (ready / ".uav-export.json").write_text(json.dumps(marker), encoding="utf-8")
    with pytest.raises(CommandError, match="leads out of"):
        run(ready)
    assert outside.exists()


# --- who, and the Activity page ---------------------------------------------------------------


def test_the_actor_must_be_an_admin(clone, member, db):
    with pytest.raises(CommandError, match="not an active admin"):
        run(clone, "--init", actor=member.email)
    assert tree(clone) == {}


def test_it_reads_well_on_the_activity_page(ready, viewer, viewer_client, new_events):
    from audit.models import AuditEvent

    event = AuditEvent.objects.filter(action="export.run").latest("pk")
    assert describe([event], viewer)[("export", "mirror")].label == "the export"
    assert describe_phrases([event])[event.pk].verb == "ran"
    changes = dict((label, new) for label, _, new in describe_changes([event])[event.pk])
    assert changes["Log entries"] == "1" and changes["Pushed"] == "No"
    assert changes["Commit"] == git(ready, "rev-parse", "HEAD").strip()
    assert viewer_client.get(f"/activity/{event.pk}/").status_code == 200
