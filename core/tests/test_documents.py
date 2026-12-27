"""Uploaded PDFs (SPEC 8, D63): what is refused, the download name, and what is stored."""

import hashlib
import io

import pytest
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile, TemporaryUploadedFile

from core.documents import DEFAULT_NAME, NAME_MAX, check_pdf, clean_file_name, stored_document

PDF = b"%PDF-1.4\nsome content\n%%EOF\n"


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


def upload(data=PDF, name="datasheet.pdf", content_type="application/pdf"):
    return SimpleUploadedFile(name, data, content_type=content_type)


def stored(media):
    return [p for p in media.rglob("*") if p.is_file()]


@pytest.mark.parametrize(
    "data",
    [
        b"<html><script>alert(1)</script></html>",
        b"\xff\xd8\xff\xe0 a JPEG",
        b"PK\x03\x04 a zip or a Word file",
        b"%PDF",  # cut short
        b" %PDF-1.4",  # the header is not at the start
        b"<html>%PDF-1.4",
        b"%pdf-1.4",
        b"",
    ],
)
def test_a_file_that_is_not_a_pdf_is_refused_whatever_it_is_called(data):
    with pytest.raises(ValidationError) as caught:
        check_pdf(upload(data, name="datasheet.pdf", content_type="application/pdf"))

    assert caught.value.code == "not_a_pdf"
    assert "datasheet.pdf" not in str(caught.value)


def test_a_pdf_is_known_by_its_content_not_its_name():
    pdf = check_pdf(upload(name="manual.bin", content_type="application/octet-stream"))

    assert (pdf.size, pdf.sha256) == (len(PDF), hashlib.sha256(PDF).hexdigest())
    assert pdf.name == "manual.bin.pdf"


def test_a_file_over_the_limit_is_refused_before_it_is_read(settings):
    class Unreadable(io.BytesIO):
        def read(self, *args):
            raise AssertionError("read")

    file = upload()
    file.file, file.size = Unreadable(PDF), settings.DOCUMENT_MAX_BYTES + 1

    with pytest.raises(ValidationError) as caught:
        check_pdf(file)

    assert caught.value.code == "too_large" and "20 MB" in caught.value.message


def test_a_file_at_the_limit_is_accepted(settings):
    settings.DOCUMENT_MAX_BYTES = len(PDF)

    assert check_pdf(upload()).size == len(PDF)


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("Cube Orange+ (rev 2).pdf", "Cube Orange+ (rev 2).pdf"),
        ("Çizim İğne ş.pdf", "Çizim İğne ş.pdf"),
        ("../../etc/passwd", "passwd.pdf"),
        ("C:\\Users\\Someone\\Desktop\\esc.PDF", "esc.pdf"),
        ("a.pdf.pdf", "a.pdf"),
        ("invoice.pdf.exe", "invoice.pdf.exe.pdf"),
        ('a"b;c\r\nSet-Cookie: x=1.pdf', "ab;c Set-Cookie x=1.pdf"),
        ("evil\u202efdp.exe", "evilfdp.exe.pdf"),  # right-to-left override
        ("a\x00b\u200b.pdf", "ab.pdf"),
        ("line\u2028break.pdf", "line break.pdf"),
        ("lone\ud800surrogate.pdf", "lonesurrogate.pdf"),
        ("...hidden.pdf", "hidden.pdf"),
        (".pdf", DEFAULT_NAME),
        ("///", DEFAULT_NAME),
        ("", DEFAULT_NAME),
        (None, DEFAULT_NAME),
    ],
)
def test_the_download_name_is_made_safe(given, expected):
    assert clean_file_name(given) == expected


def test_a_long_name_keeps_its_ending():
    name = clean_file_name("x" * 300 + ".pdf")

    assert len(name) == NAME_MAX and name.endswith("x.pdf")


def test_the_file_is_stored_unchanged_under_a_random_name(media):
    with stored_document(check_pdf(upload(name="secret-name.pdf"))) as path:
        pass

    assert path.startswith("documents/") and "secret-name" not in path
    with default_storage.open(path) as file:
        assert file.read() == PDF


def test_a_large_upload_from_its_temporary_file_is_stored_unchanged(settings, tmp_path, media):
    settings.FILE_UPLOAD_TEMP_DIR = tmp_path
    data = PDF + b"x" * 200_000  # more than one chunk
    with TemporaryUploadedFile("big.pdf", "application/pdf", len(data), None) as file:
        file.write(data)
        file.seek(0)
        pdf = check_pdf(file)
        with stored_document(pdf) as path:
            pass

    with default_storage.open(path) as kept:
        content = kept.read()
    assert content == data and pdf.sha256 == hashlib.sha256(data).hexdigest()


def test_a_failure_after_storing_removes_the_file(media):
    with pytest.raises(RuntimeError, match="the row failed"), stored_document(check_pdf(upload())):
        assert len(stored(media)) == 1
        raise RuntimeError("the row failed")

    assert stored(media) == []


def test_a_failure_while_writing_leaves_no_partial_file(media, monkeypatch):
    pdf = check_pdf(upload())

    def broken(self, *args):
        yield b"%PDF-"
        raise OSError("No space left on device")

    monkeypatch.setattr("django.core.files.base.File.chunks", broken)
    with pytest.raises(OSError, match="No space"), stored_document(pdf):
        pass

    assert stored(media) == []
