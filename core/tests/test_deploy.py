"""docs/DEPLOY.md and the examples in deploy/ say what the code really does."""

import re
import subprocess

import pytest
from django.conf import settings

from .production import run

ROOT = settings.BASE_DIR
GUIDE = (ROOT / "docs/DEPLOY.md").read_text("utf-8")
SECRETS = {
    "@HOST@": "uav.example.org",
    "@SECRET_KEY@": "0123456789abcdef" * 4,
    "@SITE_PASSWORD@": "ab" * 24,
    "@OWNER_PASSWORD@": "cd" * 24,
}


def _env(name: str) -> dict[str, str]:
    text = (ROOT / f"deploy/settings/{name}.env.example").read_text("utf-8")
    for placeholder, value in SECRETS.items():
        text = text.replace(placeholder, value)
    assert not re.search(r"@[A-Z_]+@", text)
    lines = [line for line in text.splitlines() if line and not line.startswith("#")]
    return dict(line.split("=", 1) for line in lines)


def test_the_guide_explains_every_setting():
    example = (ROOT / ".env.example").read_text("utf-8")
    known = re.findall(r"^(?:# )?([A-Z_]+)=", example, re.M)  # complete: test_production.py
    explained = re.findall(r"^\| `([A-Z_]+)` \|", GUIDE, re.M)
    assert sorted(explained) == sorted(known)


@pytest.mark.parametrize("name", ["site", "owner", "backup"])
def test_the_example_settings_are_accepted(name, tmp_path):
    env = _env(name)
    # The folders are Linux paths; on Windows they have no drive. What counts is their order.
    for folder in ("VAR_DIR", "STATIC_ROOT", "BACKUP_DIR"):
        if folder in env:
            env[folder] = str(tmp_path) + env[folder]
    if name == "site":
        refused = run(env, "manage.py", "check")
        assert "EMAIL_HOST is not set" in refused.stderr  # until somebody fills it in
        env["EMAIL_HOST"] = "smtp.example.org"
    done = run(env, "manage.py", "check")
    assert done.returncode == 0, done.stderr


def test_the_jobs_have_no_secret_of_the_site():
    for name in ("owner", "backup"):
        env = _env(name)
        assert env["COMMANDS_ONLY"] == "True"
        assert not {"SECRET_KEY", "EMAIL_HOST_PASSWORD", "GOOGLE_CLIENT_SECRET"} & set(env)
    assert SECRETS["@OWNER_PASSWORD@"] not in "".join([*_env("site").values()])
    assert SECRETS["@OWNER_PASSWORD@"] not in "".join([*_env("backup").values()])


def test_every_command_block_is_rehearsed_or_says_why_not():
    before = re.findall(r"^(.*)\n```bash$", GUIDE, re.M)
    assert len(before) > 20
    for line in before:
        assert re.fullmatch(r"<!-- (run|by hand): \S.* -->", line), line
    names = re.findall(r"^<!-- run: (\S+) -->$", GUIDE, re.M)
    assert len(names) == len(set(names))


def test_the_rehearsal_runs_every_block():
    script = (ROOT / "tools/rehearse.sh").read_text("utf-8")
    workflow = (ROOT / ".github/workflows/rehearsal.yml").read_text("utf-8")
    blocks = set(re.findall(r"^<!-- run: (\S+) -->$", GUIDE, re.M))
    assert set(re.findall(r"\bguide ([a-z-]+)", script)) == blocks
    steps = set(re.findall(r"^step_([a-z]+)\(\)", script, re.M))
    assert set(re.findall(r"rehearse\.sh ([a-z]+)", workflow)) == steps


def _block(name: str) -> str:
    return re.search(rf"^<!-- run: {name} -->\n```bash\n(.*?)^```$", GUIDE, re.M | re.S)[1]


@pytest.mark.parametrize("name", ["code", "update"])
def test_the_code_gets_its_owner_and_rights_whatever_the_server_does(name):
    """After the last new file, before anything runs from it; a default ACL ignores umask."""
    block = _block(name)
    places = [
        block.index(line)
        for line in (
            "umask 022\n",
            "bin/pip install",
            "sudo chown -R root:root /opt/uav-hub\n",
            "sudo setfacl -R -b /opt/uav-hub\n",  # before chmod: it can widen the group's bits
            "sudo chmod -R u=rwX,go=rX /opt/uav-hub\n",
            "uav-hub-manage",
        )
    ]
    assert places == sorted(places)


def test_the_folders_of_the_whole_server_are_changed_only_after_a_look():
    """/opt and /srv may belong to other projects as well: that is the admin's decision."""
    changes = re.compile(r"^.*\b(?:chown|chmod|setfacl|install)\b.* /(?:opt|srv)/?(?: .*)?$", re.M)
    blocks = re.findall(r"^<!-- run: (\S+) -->\n```bash\n(.*?)^```$", GUIDE, re.M | re.S)
    assert [name for name, block in blocks if changes.search(block)] == ["close-top"]
    names = [name for name, _ in blocks]
    assert names.index("look") < names.index("close-top") < names.index("users")
    assert "getfacl" in _block("close-top").splitlines()[0]  # the way back comes first


def test_the_guide_knows_how_many_walls_there_are():
    script = (ROOT / "deploy/walls.sh").read_text("utf-8")
    assert len(re.findall(r"^(?:denied|nothing) ", script, re.M)) == 11
    for name in ("walls", "update", "checks"):
        assert "deploy/walls.sh" in _block(name)
    assert GUIDE.count("eleven lines that start with `ok`") == 3


def test_the_links_in_the_guide_lead_somewhere():
    for target in re.findall(r"\]\(([^)#:]+)\)", GUIDE):
        assert (ROOT / "docs" / target).exists(), target
    headings = re.findall(r"^#+ (.+)$", GUIDE, re.M)
    there = {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in headings}
    for anchor in re.findall(r"\]\(#([^)]+)\)", GUIDE):
        assert anchor in there, anchor


def test_the_web_server_sets_what_the_app_relies_on():
    nginx = (ROOT / "deploy/nginx.conf").read_text("utf-8")
    for header in ("Host $host", "X-Real-IP $remote_addr", "X-Forwarded-Proto https"):
        assert f"proxy_set_header {header};" in nginx
    assert _env("site")["CLIENT_IP_HEADER"] == "X-Real-IP"
    # nginx lets through a little more, so that the site's own page answers.
    megabytes = int(re.search(r"client_max_body_size (\d+)m;", nginx)[1])
    assert megabytes * 2**20 > settings.MAX_REQUEST_BYTES
    # The addresses that are secrets, as allauth builds them.
    from django.urls import reverse

    pattern = re.search(r'"~(\^/accounts/.+?/)" "/accounts/\(secret link\)"', nginx)[1]
    for address in (
        reverse("account_reset_password_from_key", kwargs={"uidb36": "1", "key": "a-b"}),
        reverse("account_confirm_email", args=["key"]),
        reverse("google_callback"),
    ):
        assert re.match(pattern, address), address


def test_git_knows_every_example():
    """`.gitignore` hides files named *.env: the server would never get them."""
    found = [p.relative_to(ROOT).as_posix() for p in (ROOT / "deploy").rglob("*") if p.is_file()]
    hidden = subprocess.run(["git", "check-ignore", *found], cwd=ROOT, capture_output=True)
    assert len(found) > 10 and hidden.stdout == b""


def test_the_scripts_have_linux_line_endings():
    for path in (ROOT / "deploy").rglob("*"):
        if path.is_file():
            assert b"\r" not in path.read_bytes(), path.name
