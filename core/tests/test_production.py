"""SITE_ENV=production: unsafe settings stop the site, and the message says which (D99)."""

import re
import secrets
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from config import web
from config.site_env import check, production_problem

from .production import SECRET, good_env, run

SMTP = "django.core.mail.backends.smtp.EmailBackend"


@pytest.fixture
def values(tmp_path):
    """The settings as config/settings.py reads them, all safe."""
    return {
        "BASE_DIR": tmp_path / "code",
        "DEBUG": False,
        "COMMANDS_ONLY": False,
        "SECRET_KEY": SECRET,
        "ALLOWED_HOSTS": ["uav.example.org"],
        "DATABASES": {"default": {"ENGINE": "django.db.backends.postgresql"}},
        "VAR_DIR": tmp_path / "var",
        "MEDIA_ROOT": tmp_path / "var/media",
        "STATIC_ROOT": tmp_path / "var/staticfiles",
        "BACKUP_DIR": tmp_path / "backups",
        "CLIENT_IP_HEADER": "X-Real-IP",
        "EMAIL_BACKEND": SMTP,
        "EMAIL_HOST": "smtp.example.org",
        "EMAIL_USE_TLS": True,
        "EMAIL_USE_SSL": False,
        "DEFAULT_FROM_EMAIL": "Hub <noreply@example.org>",
    }


GIVEN = {"VAR_DIR", "BACKUP_DIR"}


def test_safe_values_have_no_problem(values):
    assert production_problem(values, GIVEN) is None


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("DEBUG", True),
        ("SECRET_KEY", "short"),
        ("SECRET_KEY", "a" * 80),
        ("SECRET_KEY", "change-me-to-a-long-random-string-0123456789-abcdefghij"),
        ("SECRET_KEY", "django-insecure-0123456789abcdefghijklmnopqrstuvwxyz0123456789"),
        ("ALLOWED_HOSTS", []),
        ("ALLOWED_HOSTS", ["*"]),
        ("ALLOWED_HOSTS", ["uav.example.org", "*.example.org"]),
        ("ALLOWED_HOSTS", [".example.org"]),
        ("ALLOWED_HOSTS", ["203.0.113.7"]),
        ("ALLOWED_HOSTS", ["[2a00::1]"]),
        ("ALLOWED_HOSTS", ["localhost"]),
        ("VAR_DIR", Path("var")),
        ("CLIENT_IP_HEADER", ""),
        ("CLIENT_IP_HEADER", "X-Real-IP: 1.2.3.4"),
        ("EMAIL_HOST", ""),
        ("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"),
        ("EMAIL_BACKEND", "django.core.mail.backends.dummy.EmailBackend"),
        ("EMAIL_USE_TLS", False),
        ("EMAIL_USE_SSL", True),  # together with TLS
        ("DEFAULT_FROM_EMAIL", "UAV Team Hub <noreply@localhost>"),
    ],
)
def test_an_unsafe_value_is_named(values, name, value):
    assert name in production_problem(values | {name: value}, GIVEN)


def test_only_postgresql(values):
    other = {"DATABASES": {"default": {"ENGINE": "django.db.backends.sqlite3"}}}
    assert "DATABASE_URL" in production_problem(values | other, GIVEN)


@pytest.mark.parametrize("name", ["VAR_DIR", "MEDIA_ROOT", "STATIC_ROOT", "BACKUP_DIR"])
def test_no_data_inside_the_code(values, name):
    inside = values | {name: values["BASE_DIR"] / "x"}
    assert f"{name} is inside the code folder" in production_problem(inside, GIVEN)


@pytest.mark.parametrize("name", ["VAR_DIR", "MEDIA_ROOT", "STATIC_ROOT"])
def test_no_backups_where_the_site_writes(values, name):
    values |= {"MEDIA_ROOT": values["BASE_DIR"].parent / "media"}
    values |= {"STATIC_ROOT": values["BASE_DIR"].parent / "static"}
    inside = values | {"BACKUP_DIR": Path(values[name]) / "backups"}
    assert f"BACKUP_DIR is inside {name}" in production_problem(inside, GIVEN)


@pytest.mark.parametrize("name", sorted(GIVEN))
def test_the_folders_have_no_default(values, name):
    assert f"{name} is not set" in production_problem(values, GIVEN - {name})


def test_mail_may_stay_on_the_machine_without_tls(values):
    for host in ("localhost", "127.0.0.1", "::1"):
        assert production_problem(values | {"EMAIL_HOST": host, "EMAIL_USE_TLS": False}, GIVEN) is (
            None
        )


def test_production_from_the_env_file_does_not_count():
    with pytest.raises(ImproperlyConfigured, match="does not count in the file .env"):
        check("production", [], from_process=False)


# --- the real settings file, in a process of its own ------------------------------------------


def test_check_deploy_is_clean(tmp_path):
    done = run(good_env(tmp_path), "manage.py", "check", "--deploy", "--fail-level", "WARNING")
    assert done.returncode == 0, done.stderr
    assert "no issues" in done.stdout
    assert not (tmp_path / "var").exists()  # a command run by the wrong user makes no folder


def test_the_web_server_may_read_the_static_files_but_not_the_uploads():
    from django.contrib.staticfiles.storage import staticfiles_storage
    from django.core.files.storage import default_storage

    modes = [
        (storage.file_permissions_mode, storage.directory_permissions_mode)
        for storage in (staticfiles_storage, default_storage)
    ]
    assert modes == [(0o644, 0o755), (0o640, 0o750)]


def test_a_secret_may_begin_with_a_dollar(tmp_path):
    """django-environ would look for a setting of that name and say the secret is not set."""
    key, password = "$" + secrets.token_urlsafe(50), "$ecret"
    env = good_env(tmp_path) | {"SECRET_KEY": key, "EMAIL_HOST_PASSWORD": password}
    ask = "import django; django.setup(); from django.conf import settings as s;"
    ask += f"print(s.SECRET_KEY == {key!r}, s.EMAIL_HOST_PASSWORD == {password!r})"
    done = run(env, "-c", ask)
    assert done.stdout.split() == ["True", "True"], done.stderr


# What the user who makes the backups gets (docs/plans/milestone-7.md).
JOB = ("SITE_ENV", "DATABASE_URL", "VAR_DIR", "BACKUP_DIR")


def _job_env(root) -> dict[str, str]:
    full = good_env(root)
    return {name: full[name] for name in JOB} | {"COMMANDS_ONLY": "True"}


def test_a_job_needs_no_secret_of_the_site(tmp_path):
    ask = "import django; django.setup()\nfrom django.conf import settings as s\n"
    ask += "print(len(s.SECRET_KEY), s.ALLOWED_HOSTS, s.EMAIL_HOST_PASSWORD == '')"
    done = run(_job_env(tmp_path), "-c", ask)
    assert done.stdout.split() == ["50", "[]", "True"], done.stderr
    assert run(_job_env(tmp_path), "manage.py", "check").returncode == 0


@pytest.mark.parametrize(
    ("closed", "command"),
    [
        # uavhub-owner enters neither the site's folder nor the archives.
        (("var", "backups"), ("check",)),
        (("var", "backups"), ("collectstatic", "--noinput", "-v0")),
        # uavhub-backup reads the site's folder, but not what the owner unpacks.
        (("restore",), ("check",)),
    ],
)
def test_a_job_runs_without_the_folders_it_may_not_enter(tmp_path, closed, command):
    for name in closed:
        (tmp_path / name).mkdir()
    env = _job_env(tmp_path) | {"STATIC_ROOT": str(tmp_path / "static")}
    shut = ";".join(str(tmp_path / name) for name in closed)
    done = run(env, "core/tests/closed.py", shut, "manage.py", *command)
    assert done.returncode == 0, done.stderr


def test_the_closed_folders_of_these_tests_are_closed(tmp_path):
    """The test above proves nothing if the site's folder is open after all."""
    (tmp_path / "var").mkdir()
    ask = tmp_path / "ask.py"
    ask.write_text(
        "import os, sys\nfrom pathlib import Path\n"
        "for look in (Path.is_dir, Path.is_file, Path.exists, Path.mkdir, os.listdir, open):\n"
        "    try: look(Path(sys.argv[1]) / 'tmp')\n"
        "    except PermissionError: print('refused')\n",
        "utf-8",
    )
    folder = str(tmp_path / "var")
    done = run({}, "core/tests/closed.py", folder, str(ask), folder)
    assert done.stdout.split() == ["refused"] * 6, done.stderr


@pytest.mark.parametrize("name", ["DATABASE_URL", "VAR_DIR", "BACKUP_DIR"])
def test_a_job_is_checked_for_what_it_uses(tmp_path, name):
    env = _job_env(tmp_path)
    del env[name]
    done = run(env, "manage.py", "check")
    assert done.returncode != 0 and name in done.stderr


@pytest.mark.parametrize("entry", ["wsgi", "asgi"])
def test_the_site_never_starts_with_the_settings_of_a_job(tmp_path, entry):
    """Not even when all its own settings are there and right."""
    for env in (_job_env(tmp_path), good_env(tmp_path) | {"COMMANDS_ONLY": "True"}):
        done = run(env, "-c", f"import config.{entry}")
        assert done.returncode != 0 and "COMMANDS_ONLY is set" in done.stderr


@pytest.mark.parametrize("value", [None, "False", ""])
def test_without_it_the_site_needs_all_its_settings(tmp_path, value):
    env = _job_env(tmp_path)
    del env["COMMANDS_ONLY"]
    done = run(env | ({} if value is None else {"COMMANDS_ONLY": value}), "manage.py", "check")
    assert done.returncode != 0


def test_one_unsafe_setting_stops_every_command(tmp_path):
    env = good_env(tmp_path) | {"DEBUG": "True"}
    done = run(env, "manage.py", "check")
    assert done.returncode != 0 and "Set DEBUG=False" in done.stderr


def test_no_message_shows_a_secret(tmp_path):
    env = good_env(tmp_path)
    for broken in (
        {"DATABASE_URL": "postgres://uavhub:top#s3cret/x@db:5432/hub"},
        {"SECRET_KEY": "top-s3cret"},
    ):
        done = run(env | broken, "manage.py", "check")
        assert done.returncode != 0 and next(iter(broken)) in done.stderr
        assert "s3cret" not in done.stderr + done.stdout


def test_every_setting_is_in_the_example():
    """.env.example is the list an admin works from: nothing may be missing in it."""
    code = (settings.BASE_DIR / "config/settings.py").read_text("utf-8")
    read = set(re.findall(r'(?:env\.\w+|os\.environ\.get)\(\s*"([A-Z_]+)"', code))
    assert {"SECRET_KEY", "EMAIL_HOST_PASSWORD"} <= read
    listed = re.findall(
        r"^(?:# )?([A-Z_]+)=", (settings.BASE_DIR / ".env.example").read_text("utf-8"), re.M
    )
    assert read == set(listed)
    assert len(listed) == len(set(listed))


# --- what only the web process checks -----------------------------------------------------------


@pytest.fixture
def server(settings, tmp_path, monkeypatch):
    """A server's folders, and who may do what in them: (path, mode) pairs for os.access."""
    settings.SITE_ENV = "production"
    settings.COMMANDS_ONLY = False
    settings.BASE_DIR = tmp_path / "code"
    settings.BACKUP_DIR = tmp_path / "backups"
    settings.MEDIA_ROOT = tmp_path / "var/media"
    settings.FILE_UPLOAD_TEMP_DIR = tmp_path / "var/tmp"
    (tmp_path / "var").mkdir()
    allowed = {
        (tmp_path / "code", web.os.R_OK),
        (tmp_path / "var/media", web.os.W_OK),
        (tmp_path / "var/tmp", web.os.W_OK),
    }
    monkeypatch.setattr(web.os, "access", lambda path, mode: (Path(path), mode) in allowed)
    monkeypatch.setattr(web, "_open_to_us", lambda path: False)  # tested by itself below
    monkeypatch.setattr(web, "_static_files", lambda: None)
    monkeypatch.setattr(web, "_database", lambda: None)
    return allowed


def test_a_well_set_up_server_starts(server, tmp_path):
    web.check_web_process()
    assert (tmp_path / "var/media").is_dir() and (tmp_path / "var/tmp").is_dir()


@pytest.mark.parametrize(
    ("folder", "mode", "message"),
    [
        ("code", "W_OK", "change its code"),
        ("backups", "W_OK", "delete the backups"),
        ("backups", "R_OK", "read the backups"),
        (".", "W_OK", "change its code"),  # the folder above: it could rename the one below
    ],
)
def test_the_site_reaches_neither_code_nor_backups(server, tmp_path, folder, mode, message):
    server.add((tmp_path / folder, getattr(web.os, mode)))
    with pytest.raises(ImproperlyConfigured, match=message):
        web.check_web_process()


@pytest.mark.parametrize("folder", ["code", "venv"])
def test_rights_count_even_where_the_service_sees_a_read_only_disk(
    server, tmp_path, monkeypatch, folder
):
    """ProtectSystem=strict: os.access says no, and the site started with its code open."""
    monkeypatch.setattr(web.sys, "prefix", str(tmp_path / "venv"))
    monkeypatch.setattr(web, "_open_to_us", lambda path: path == tmp_path / folder)
    with pytest.raises(ImproperlyConfigured, match="change its code"):
        web.check_web_process()


@pytest.mark.parametrize(
    ("owner", "group", "mode", "acl", "can_change"),
    [
        (0, 0, 0o755, False, False),
        (0, 0, 0o757, False, True),  # everybody
        (0, 0, 0o777, True, True),  # GitHub's machines: a default ACL on /opt
        (0, 33, 0o775, False, True),  # a group of ours
        (0, 7, 0o775, False, False),  # a group of others
        (0, 7, 0o775, True, True),  # an entry of the ACL may be for us
        (0, 7, 0o755, True, False),  # the mask takes writing from every entry
        (50, 0, 0o555, False, True),  # ours: we can open it again
    ],
)
def test_what_the_rights_of_a_folder_allow(monkeypatch, owner, group, mode, acl, can_change):
    found = SimpleNamespace(st_uid=owner, st_gid=group, st_mode=0o040000 | mode)
    names = ["system.posix_acl_access"] if acl else []
    for name, answer in {
        "stat": lambda path: found,
        "geteuid": lambda: 50,
        "getegid": lambda: 50,
        "getgroups": lambda: [33],
        "listxattr": lambda path: names,
    }.items():
        monkeypatch.setattr(web.os, name, answer, raising=False)
    answer = web._open_to_us("/opt/uav-hub/code")
    monkeypatch.undo()
    assert answer is can_change


def test_the_site_must_be_able_to_store_uploads(server, tmp_path):
    server.remove((tmp_path / "var/media", web.os.W_OK))
    with pytest.raises(ImproperlyConfigured, match="cannot write to"):
        web.check_web_process()


@pytest.mark.parametrize("entry", ["wsgi", "asgi"])
def test_a_web_server_cannot_load_an_unsafe_site(tmp_path, entry):
    """Here the site may write to its own code, as nobody may on a server."""
    done = run(good_env(tmp_path), "-c", f"import config.{entry}")
    assert done.returncode != 0
    assert "The site does not start. The site's user can write to" in done.stderr


def test_a_laptop_is_not_checked(settings, monkeypatch):
    monkeypatch.setattr(web, "_folders", lambda: pytest.fail("checked"))
    web.check_web_process()


def test_static_files_get_a_hash_and_must_be_there(tmp_path):
    env = good_env(tmp_path) | {"STATIC_ROOT": str(tmp_path / "static")}
    ask = (
        "import django; django.setup()\n"
        "from config import web\n"
        "from django.templatetags.static import static\n"
        "print(web._static_files() or static('css/site.css'))"
    )
    assert "collectstatic" in run(env, "-c", ask).stdout
    done = run(env, "manage.py", "collectstatic", "--noinput")
    assert done.returncode == 0, done.stderr
    assert re.fullmatch(r"/static/css/site\.[0-9a-f]{12}\.css", run(env, "-c", ask).stdout.strip())
