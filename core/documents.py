"""Uploaded PDF documents: checked and stored exactly as they came (SPEC 8, D63).

A PDF is not re-encoded, so it may hold anything a PDF can, scripts included. It is
therefore only ever downloaded as an attachment, never shown inline. The type comes from
the content; the file name and the browser's content type are never trusted.

    pdf = check_pdf(upload)                       # no lock held
    with stored_document(pdf) as path:            # outside the transaction, so a
        with transaction.atomic():                # failed commit is covered too
            ...lock the owner, check the cap, create the row, audit...
"""

import hashlib
import re
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import File

from .files import DOCUMENT_KIND, discard_paths, new_stem, save
from .text import clean_line

PDF_HEADER = b"%PDF-"
NAME_MAX = 120
DEFAULT_NAME = "datasheet.pdf"
NOT_A_PDF = "This file is not a PDF. Upload the datasheet as a PDF."
_RESERVED = frozenset('<>:"|?*')  # not allowed in a Windows file name


@dataclass(frozen=True)
class CheckedPdf:
    file: Any  # the uploaded file, unchanged
    name: str  # the sanitised download name
    size: int
    sha256: str


def clean_file_name(name: str | None) -> str:
    """A safe download name made from the uploader's: no path, no control or invisible
    characters (a right-to-left override can hide the real extension), one `.pdf`."""
    name = re.split(r"[/\\]", unicodedata.normalize("NFC", name or ""))[-1]
    name = "".join(c for c in clean_line(name) if c not in _RESERVED)
    stem = re.sub(r"(\.pdf)+$", "", name.rstrip(" ."), flags=re.IGNORECASE)
    stem = stem[: NAME_MAX - len(".pdf")].strip(" .")
    return f"{stem}.pdf" if stem else DEFAULT_NAME


def check_pdf(file) -> CheckedPdf:
    """Check one uploaded PDF; ValidationError if it is refused.

    The size is checked before anything is read, and the file is never held in memory whole.
    """
    limit = settings.DOCUMENT_MAX_BYTES
    if file.size > limit:
        raise ValidationError(
            f"This PDF is larger than {limit // (1024 * 1024)} MB. Upload a smaller one.",
            code="too_large",
        )
    file.seek(0)
    if file.read(len(PDF_HEADER)) != PDF_HEADER:
        raise ValidationError(NOT_A_PDF, code="not_a_pdf")
    digest = hashlib.sha256()
    for chunk in file.chunks():
        digest.update(chunk)
    return CheckedPdf(
        file=file, name=clean_file_name(file.name), size=file.size, sha256=digest.hexdigest()
    )


@contextmanager
def stored_document(pdf: CheckedPdf) -> Iterator[str]:
    """Store the PDF and give its path; delete it again if the block raises."""
    # The inner file, so the storage copies the bytes and leaves the upload's temp file alone.
    path = save(f"{new_stem(DOCUMENT_KIND)}.pdf", File(pdf.file.file))
    try:
        yield path
    except BaseException:
        discard_paths([path])
        raise
