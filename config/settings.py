"""Django settings for the UAV Team Hub.

Every value that differs between machines (secrets, debug, hosts, database)
comes from environment variables. On your own computer they may stand in a `.env`
file in the project root; a server never reads that file. See `.env.example` for
the full list.
"""

import os
from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key

from . import site_env

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
_from_process = os.environ.get("SITE_ENV") == site_env.PRODUCTION
if not _from_process:
    # Values already in the process environment win over the .env file.
    environ.Env.read_env(BASE_DIR / ".env")

DEBUG = env.bool("DEBUG", default=False)

# A server's jobs (backup, migrate) get only the settings they use, never the site's secrets.
# The web process refuses to start with this (config/web.py).
COMMANDS_ONLY = _from_process and env.bool("COMMANDS_ONLY", default=False)

# Read as it is: django-environ takes a value that begins with "$" for another setting's name.
SECRET_KEY = os.environ.get("SECRET_KEY", "")
if COMMANDS_ONLY:
    SECRET_KEY = get_random_secret_key()  # nothing a job signs is ever valid on the site
if not SECRET_KEY:
    raise ImproperlyConfigured("SECRET_KEY is not set. Copy .env.example to .env and set it.")

# Required: "local" on your own computer, "production" on a server (D95).
SITE_ENV = env.str("SITE_ENV", default="")
PRODUCTION = SITE_ENV == site_env.PRODUCTION
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[] if PRODUCTION else ["localhost", "127.0.0.1"])
site_env.check(SITE_ENV, ALLOWED_HOSTS, from_process=_from_process)
if COMMANDS_ONLY:
    ALLOWED_HOSTS = []  # and no request is answered

# Local runtime data (SQLite database, uploaded media, collected static files).
# Kept together under var/ so a backup is one directory; ignored by git.
VAR_DIR = Path(env.str("VAR_DIR", default=str(BASE_DIR / "var")))
if not PRODUCTION:  # there config/web.py makes them, as the site's own user
    VAR_DIR.mkdir(exist_ok=True)

# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "core",
    "accounts",
    "audit",
    "deadlines",
    "arch",
    "progress",
    "logbook",
    "inventory",
    "rules",
    "score",
    "export",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.csp.ContentSecurityPolicy",
    "core.limits.RequestGuard",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.limits.WriteLimits",
    # Every page needs a signed-in, approved user unless its view is marked
    # login_not_required (allauth's sign-in pages, "awaiting approval").
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "rules.middleware.RuleChangeMessages",  # after sign-in and messages
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.navigation",
                "core.context_processors.form_messages",
                "deadlines.context_processors.timeline",
                "rules.context_processors.rule_status",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Database: SQLite locally; any DATABASE_URL Django supports (e.g. PostgreSQL) on a server.
try:
    _database = env.db("DATABASE_URL", default=f"sqlite:///{(VAR_DIR / 'db.sqlite3').as_posix()}")
except (ImproperlyConfigured, ValueError):  # its text can hold a part of the password
    raise ImproperlyConfigured(
        "DATABASE_URL cannot be read. In a password, write special characters such as "
        "@ : / # % as %40 %3A %2F %23 %25."
    ) from None
DATABASES = {"default": _database}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization: UI is English; times are stored in UTC and shown in the
# team's local time.
LANGUAGE_CODE = "en-us"
# Error text of a failed form is kept in the session, never in a cookie (D55).
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"

TIME_ZONE = "Asia/Famagusta"  # Northern Cyprus: UTC+2 in winter, UTC+3 in summer (D35)
# Official TEKNOFEST times of day are Turkish time (deadlines.models.COMPETITION_TIME_ZONE).
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, fonts)
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = env.path("STATIC_ROOT", default=VAR_DIR / "staticfiles")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # On a server every file's name holds a hash of its content, so no browser keeps the old
    # style sheet after an update.
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage."
        + ("ManifestStaticFilesStorage" if PRODUCTION else "StaticFilesStorage"),
        # Without these the files get the private modes of the uploads (below), and the web
        # server cannot read them.
        "OPTIONS": {"file_permissions_mode": 0o644, "directory_permissions_mode": 0o755},
    },
}

# Uploaded photos (SPEC 9, rule 7, D62) and datasheet PDFs (D63). Never under
# static/ and never served by a URL of their own: a view checks the role and
# looks the row up by id. On a server MEDIA_ROOT lives outside the code checkout.
MEDIA_ROOT = env.path("MEDIA_ROOT", default=VAR_DIR / "media")
# Uploads over 2.5 MB spool here, not to the shared /tmp. A job gets no uploads, and its user may
# not enter the site's folder: Django's own check of this setting would stop it (D107).
FILE_UPLOAD_TEMP_DIR = None if COMMANDS_ONLY else VAR_DIR / "tmp"
if not PRODUCTION:
    FILE_UPLOAD_TEMP_DIR.mkdir(exist_ok=True)
FILE_UPLOAD_PERMISSIONS = 0o640
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o750
DATA_UPLOAD_MAX_NUMBER_FILES = 6  # files in one request
IMAGE_MAX_BYTES = 15 * 1024 * 1024  # one photo, checked before it is decoded
IMAGE_MAX_REQUEST_BYTES = 40 * 1024 * 1024  # all photos of one request
MAX_REQUEST_BYTES = IMAGE_MAX_REQUEST_BYTES + 1024 * 1024  # refused before it is read
IMAGE_MAX_PIXELS = 25_000_000  # width x height, checked before the pixels are decoded
DOCUMENT_MAX_BYTES = 20 * 1024 * 1024  # one datasheet PDF, checked before it is read

# Where `python manage.py backup` puts its archives (D90). They hold personal data and
# password hashes: never in git, never under MEDIA_ROOT. Copy them to another disk. On a
# server the folder belongs to the backup's own user and the site cannot open it (D99).
BACKUP_DIR = env.path("BACKUP_DIR", default=VAR_DIR / "backups")
POSTGRESQL_BIN = env.str("POSTGRESQL_BIN", default="")  # pg_dump's folder; default: the PATH

# Cache: shared by all server processes (allauth keeps its rate-limit counters
# here). The table is created by `python manage.py createcachetable`.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "django_cache",
        # Django keeps only 300 rows by default and then drops some, whatever their age: a
        # flood of failed sign-ins would push out the counters that should stop it.
        "OPTIONS": {"MAX_ENTRIES": 100_000},
    }
}

# Behind a web server: the header in which it passes on the visitor's address (core/address.py).
CLIENT_IP_HEADER = env.str("CLIENT_IP_HEADER", default="")

# --- Accounts and sign-in (SPEC 2; DECISIONS D2-D7, D16-D24) ---

AUTH_USER_MODEL = "accounts.User"

# Profile choice lists: (stored code, English label). Add entries freely; never
# change or remove a code that is in use. Keep "OTHER" last. No migration is
# needed when these change (the model reads them through a function).
# Department codes are the short names used in credits ("Tunay Arıcı · EEE · ...").
TEAM_DEPARTMENTS = [
    ("EEE", "Electrical and Electronics Engineering"),
    ("CNG", "Computer Engineering"),
    ("SNG", "Software Engineering"),
    ("MECH", "Mechanical Engineering"),
    ("ASE", "Aerospace Engineering"),
    ("OTHER", "Other"),
]
TEAM_SUBTEAMS = [
    ("avionics", "Avionics and electrical"),
    ("software", "Software and autonomy"),
    ("structures", "Structures and manufacturing"),
    ("aerodynamics", "Aerodynamics"),
    ("management", "Management"),
]
# Short subteam names for credits ("Tunay Arıcı · EEE · Avionics"); the full label
# is shown on the person page and Team cards. A code missing here uses its label.
TEAM_SUBTEAM_SHORT_NAMES = {
    "avionics": "Avionics",
    "software": "Software",
    "structures": "Structures",
    "aerodynamics": "Aero",
    "management": "Management",
}
# Shown in every page's title block (DESIGN.md).
TEAM_PROJECT_NAME = "Fixed-wing UAV, TEKNOFEST 2027"

# One backend: allauth's email login plus the approval check. Django re-checks
# it on every request, so a deactivated user's open sessions stop working.
AUTHENTICATION_BACKENDS = ["accounts.backends.ApprovedUserBackend"]

LOGIN_URL = "account_login"
LOGIN_REDIRECT_URL = "architecture"

# Django admin lives at a configurable path; superusers only.
ADMIN_URL = env.str("ADMIN_URL", default="admin/")

ACCOUNT_ADAPTER = "accounts.adapter.AccountAdapter"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_SIGNUP_FORM_CLASS = "accounts.signup_fields.NamesSignupForm"
ACCOUNT_FORMS = {"signup": "accounts.forms.TeamSignupForm"}
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_EMAIL_CONFIRMATION_EXPIRE_DAYS = 3
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_PREVENT_ENUMERATION = True
ACCOUNT_CHANGE_EMAIL = False
ACCOUNT_MAX_EMAIL_ADDRESSES = 1
ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = False
ACCOUNT_LOGIN_ON_PASSWORD_RESET = False
ACCOUNT_LOGOUT_ON_GET = False
ACCOUNT_LOGOUT_REDIRECT_URL = "account_login"
ACCOUNT_SESSION_REMEMBER = None  # the user ticks "Remember me"
ACCOUNT_EMAIL_SUBJECT_PREFIX = "[UAV Team Hub] "
# "No account with this address" is not sent: nobody can make the site write to strangers.
ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False
ACCOUNT_DEFAULT_HTTP_PROTOCOL = env.str(
    "ACCOUNT_DEFAULT_HTTP_PROTOCOL", default="http" if DEBUG else "https"
)
ACCOUNT_RATE_LIMITS = {
    "login": "30/m/ip",
    "login_failed": "10/m/ip,5/5m/key",
    "signup": "30/h/ip",  # ten people in one room, and forms with a mistake count (D110)
    "reset_password": "10/h/ip,3/h/key",
    "reset_password_from_key": "20/h/ip",
    "confirm_email": "1/3m/key",
    "change_password": "5/m/user",
    # Ours (core/limits.py): every request that changes something, and the large ones.
    "write": "60/m/user",
    "upload": "10/m/user",
}

# Google sign-in: shown only when both credentials are set in the environment.
GOOGLE_CLIENT_ID = env.str("GOOGLE_CLIENT_ID", default="")
GOOGLE_CLIENT_SECRET = env.str("GOOGLE_CLIENT_SECRET", default="")
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "APPS": (
            [{"client_id": GOOGLE_CLIENT_ID, "secret": GOOGLE_CLIENT_SECRET, "key": ""}]
            if GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET
            else []
        ),
        "SCOPE": ["profile", "email"],
        "AUTH_PARAMS": {"access_type": "online"},
    }
}
SOCIALACCOUNT_FORMS = {"signup": "accounts.forms.SocialSignupForm"}
SOCIALACCOUNT_AUTO_SIGNUP = False  # always show the form, so people confirm their names
SOCIALACCOUNT_EMAIL_REQUIRED = True
# Never sign someone in, or connect an account, just because the emails match.
SOCIALACCOUNT_EMAIL_AUTHENTICATION = False
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = False
SOCIALACCOUNT_STORE_TOKENS = False

# Sessions and browser security headers
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # 14 days
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"  # Lax, not Strict: the Google redirect needs it
X_FRAME_OPTIONS = "DENY"
CSRF_FAILURE_VIEW = "core.errors.form_expired"  # the other error pages: config/urls.py
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CONTENT_TYPE_NOSNIFF = True

# Email. Locally the console backend prints every email (with its links) in
# the terminal running the server. A server sends through SMTP.
EMAIL_BACKEND = env.str(
    "EMAIL_BACKEND",
    default=f"django.core.mail.backends.{'smtp' if PRODUCTION else 'console'}.EmailBackend",
)
EMAIL_HOST = env.str("EMAIL_HOST", default="")
EMAIL_USE_SSL = env.bool("EMAIL_USE_SSL", default=False)  # encrypted from the start, port 465
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=not EMAIL_USE_SSL)  # STARTTLS, port 587
EMAIL_PORT = env.int("EMAIL_PORT", default=465 if EMAIL_USE_SSL else 587)
EMAIL_HOST_USER = env.str("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")  # as SECRET_KEY: as it is
EMAIL_TIMEOUT = 10  # seconds: a silent mail server must not hold a page for minutes
DEFAULT_FROM_EMAIL = env.str("DEFAULT_FROM_EMAIL", default="UAV Team Hub <noreply@localhost>")

# --- On a server (D99) ---

if PRODUCTION:
    site_env.check_production(globals(), given={n for n in os.environ if os.environ[n]})

    # The web server ends https and says so in this header; it must overwrite what the
    # visitor sent. Without the header every page redirects to itself.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    ACCOUNT_DEFAULT_HTTP_PROTOCOL = "https"
    # Browsers remember "https only" for this long. Start low, then a week, then a year.
    SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=3600)
    SILENCED_SYSTEM_CHECKS = [
        # HSTS for subdomains and preload: the domain is not only ours.
        "security.W005",
        "security.W021",
        # The upload folder: config/web.py makes and checks it, as the only user who needs it.
        "files.E001",
    ]
    # "__Host-": another site under the same domain cannot plant these cookies here.
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_NAME = "__Host-sessionid"
    CSRF_COOKIE_NAME = "__Host-csrftoken"

    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "private": {
                "()": "core.logs.PrivateFormatter",
                "format": "{levelname} {name}: {message}",
                "style": "{",
            }
        },
        "handlers": {"stderr": {"class": "logging.StreamHandler", "formatter": "private"}},
        "root": {"handlers": ["stderr"], "level": "INFO"},
        # Django's own handlers would print the full text a second time, or mail it.
        "loggers": {"django": {"handlers": [], "level": "INFO", "propagate": True}},
    }
