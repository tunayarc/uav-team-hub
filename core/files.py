"""Uploaded files on disk: what photos (core.images) and documents (core.documents) share.

Files live under MEDIA_ROOT/<kind>/<yyyy>/<mm>/ with random names, never the uploader's.
Nothing serves them directly: a view checks the role and looks the row up by id.
"""

import secrets
from collections.abc import Iterable

from django.core.files.base import File
from django.core.files.storage import default_storage
from django.utils import timezone

PHOTO_KINDS = ("parts", "log")
DOCUMENT_KIND = "documents"


def new_stem(kind: str) -> str:
    """A fresh path without its extension, relative to MEDIA_ROOT."""
    if kind not in (*PHOTO_KINDS, DOCUMENT_KIND):
        raise ValueError(f"Unknown kind of file {kind!r}.")
    return f"{kind}/{timezone.now():%Y/%m}/{secrets.token_hex(16)}"


def save(name: str, content: File) -> str:
    """Write one new file; nothing of it is left if writing fails (e.g. a full disk)."""
    if default_storage.exists(name):  # random names never collide; refuse rather than guess
        raise RuntimeError("A stored file name was taken.")
    try:
        saved = default_storage.save(name, content)
    except BaseException:
        default_storage.delete(name)
        raise
    if saved != name:
        default_storage.delete(saved)
        raise RuntimeError("A stored file name was taken.")
    return saved


def discard_paths(paths: Iterable[str]) -> None:
    for path in paths:
        default_storage.delete(path)
