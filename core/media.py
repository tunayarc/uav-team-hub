"""Serving stored files, and finding the ones no row names (`sweep_media`).

Nothing under MEDIA_ROOT has a public address. A photo or document is asked for by its
row's id; the path comes from the row, never from the URL. Each app registers what it
stores, so this module imports none of them.

A server can let nginx send the bytes (X-Accel-Redirect): Milestone 7.
"""

import logging
import re
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Model
from django.http import FileResponse, Http404
from django.utils.cache import get_conditional_response, patch_vary_headers

from audit.actions import Action
from audit.services import record

from .files import DOCUMENT_KIND, PHOTO_KINDS, discard_paths
from .models import DOCUMENT_PATH, PHOTO_PATH, THUMB_PATH

logger = logging.getLogger(__name__)

# What the audit trail names as the target of a sweep: it has no row of its own.
SWEEP_TARGET = ("core.media", "files")
STORED_NAMES = tuple(re.compile(p) for p in (PHOTO_PATH, THUMB_PATH, DOCUMENT_PATH))

_photo_finders: dict[str, Callable] = {}
_path_columns: list[tuple[type[Model], str]] = []


def register_photos(kind: str, finder: Callable) -> None:
    """`finder(pk)` gives the live photo of a live owner, or None."""
    _photo_finders[kind] = finder


def register_paths(model: type[Model], *fields: str) -> None:
    """These fields of `model` hold paths under MEDIA_ROOT."""
    _path_columns.extend((model, field) for field in fields)


def path_columns() -> list[tuple[str, str]]:
    """[(table, column)] of every stored path, for a database that is not the live one."""
    return [(m._meta.db_table, m._meta.get_field(f).column) for m, f in _path_columns]


def _named_paths() -> set[str]:
    """Every stored path a row names, deleted rows included."""
    return {
        path
        for model, field in _path_columns
        for path in model._base_manager.values_list(field, flat=True)
    }


def _private(response):
    """Never in a shared cache, and checked again before it is shown from the browser's."""
    response["Cache-Control"] = "private, no-cache"
    response["X-Content-Type-Options"] = "nosniff"
    patch_vary_headers(response, ["Cookie"])
    return response


def _open(path: str):
    try:
        return default_storage.open(path, "rb")  # refuses a path outside MEDIA_ROOT
    except FileNotFoundError:
        logger.error("A stored file is missing: %s", path)
        raise Http404 from None


def photo_response(request, kind: str, pk: int, size: str):
    finder = _photo_finders.get(kind)
    image = finder(pk) if finder else None
    if image is None:
        raise Http404
    etag = f'"{image.sha256}-{size}"'
    cached = get_conditional_response(request, etag=etag)
    if cached is not None:
        return _private(cached)
    path = image.file if size == "full" else image.thumb
    response = FileResponse(_open(path), content_type="image/webp")
    response["Content-Disposition"] = "inline"
    response["ETag"] = etag
    return _private(response)


def document_response(path: str, name: str):
    """A PDF, only ever as a download (D63). No ETag: a deleted document can then never be
    confirmed from a cache."""
    response = FileResponse(
        _open(path), as_attachment=True, filename=name, content_type="application/pdf"
    )
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return _private(response)


# --- files and rows that no longer match ------------------------------------------------


@dataclass(frozen=True)
class Sweep:
    orphans: list[str]  # a file no row names
    missing: list[str]  # a path a row names, with no file


def _files_on_disk() -> Iterable[tuple[str, float]]:
    """(path relative to MEDIA_ROOT, modification time) of the files the app itself wrote;
    anything else in there is not ours to touch."""
    root = Path(settings.MEDIA_ROOT)
    for kind in (*PHOTO_KINDS, DOCUMENT_KIND):
        for found in (root / kind).rglob("*"):
            name = found.relative_to(root).as_posix()
            if found.is_file() and any(p.search(name) for p in STORED_NAMES):
                yield name, found.stat().st_mtime


def sweep(min_age_seconds: int) -> Sweep:
    """Compare the disk with the rows. A young file is not an orphan: an upload writes its
    files before its rows are committed."""
    on_disk = dict(_files_on_disk())
    named = _named_paths()
    newest = time.time() - min_age_seconds
    return Sweep(
        orphans=sorted(p for p, mtime in on_disk.items() if p not in named and mtime <= newest),
        missing=sorted(named - set(on_disk)),
    )


def delete_orphans(paths: list[str], *, actor=None) -> None:
    """Hard-delete files no row names (CLAUDE.md rule 4: only from the command line, audited)."""
    if not paths:
        return
    with transaction.atomic():
        record(
            actor=actor,
            action=Action.MEDIA_SWEEP,
            target=SWEEP_TARGET,
            after={"count": len(paths), "files": paths},
        )
        discard_paths(paths)
