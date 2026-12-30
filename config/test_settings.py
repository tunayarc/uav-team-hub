"""Settings for the test suite: the normal settings plus test-only values.

Environment defaults are set before importing the real settings, so tests run
without a .env file (e.g. in CI) and never with DEBUG on.
"""

import os

os.environ.setdefault("SECRET_KEY", "test-only-not-a-secret")
os.environ.setdefault("DEBUG", "False")
os.environ.setdefault("SITE_ENV", "local")

from config.settings import *  # noqa: E402, F403

# Fast password hashing; tests do not need a slow hash.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
