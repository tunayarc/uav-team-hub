import os
import time

import pytest
from django.core.management import call_command
from django.urls import reverse

from accounts.models import Role
from audit.actions import Action
from inventory import services

# A download must not be shown, run or kept by anything on the way.
DOCUMENT_HEADERS = {
    "Content-Type": "application/pdf",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "private, no-cache",
    "Content-Security-Policy": "sandbox; default-src 'none'",
}


@pytest.fixture
def part(make_part):
    return make_part()


@pytest.fixture
def document(member, part, pdf):
    return services.add_document(member, part.pk, pdf(name="Güç şeması.pdf"), "Manual", "official")


@pytest.fixture
def image(member, part, photo):
    [image] = services.add_photos(member, part.pk, [photo()])
    return image


@pytest.fixture
def stored(media):
    return lambda name: (media / name).read_bytes()


def document_url(document):
    return reverse("part-document", args=[document.pk])


def photo_url(image, size="full"):
    return reverse("photo", kwargs={"kind": "part", "pk": image.pk, "size": size})


def body(response):
    return b"".join(response.streaming_content)


@pytest.mark.parametrize("role", [Role.VIEWER, Role.MEMBER, Role.ADMIN])
def test_every_role_downloads_the_pdf_as_it_was_uploaded(client, make_user, document, stored, role):
    client.force_login(make_user(role))

    response = client.get(document_url(document))

    assert response.status_code == 200
    assert body(response) == stored(document.file)
    assert {name: response[name] for name in DOCUMENT_HEADERS} == DOCUMENT_HEADERS
    assert response["Content-Disposition"].startswith("attachment;")
    assert "G%C3%BC%C3%A7" in response["Content-Disposition"]
    assert "Cookie" in response["Vary"]
    assert not response.has_header("ETag")


@pytest.mark.parametrize("size, field", [("full", "file"), ("thumb", "thumb")])
def test_a_viewer_sees_a_photo(viewer_client, image, stored, size, field):
    response = viewer_client.get(photo_url(image, size))

    assert response.status_code == 200
    assert body(response) == stored(getattr(image, field))
    assert response["Content-Type"] == "image/webp"
    assert response["Content-Disposition"] == "inline"
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Cache-Control"] == "private, no-cache"
    assert "Cookie" in response["Vary"]
    assert response["ETag"] == f'"{image.sha256}-{size}"'


def test_an_unchanged_photo_is_not_sent_again(viewer_client, image):
    etag = viewer_client.get(photo_url(image))["ETag"]

    response = viewer_client.get(photo_url(image), headers={"If-None-Match": etag})

    assert response.status_code == 304
    assert response["Cache-Control"] == "private, no-cache"
    other = viewer_client.get(photo_url(image, "thumb"), headers={"If-None-Match": etag})
    assert other.status_code == 200


def test_signed_out_and_unapproved_people_get_no_bytes(client, pending, document, image):
    for url in (document_url(document), photo_url(image)):
        response = client.get(url)
        assert response.status_code == 302
        assert response["Location"].startswith(reverse("account_login"))
    client.force_login(pending)
    for url in (document_url(document), photo_url(image)):
        response = client.get(url)
        assert response.status_code != 200
        assert not response.streaming


@pytest.mark.parametrize("role", [Role.VIEWER, Role.MEMBER, Role.ADMIN])
def test_a_deleted_file_is_gone_for_everyone(
    client, make_user, member, part, document, image, role
):
    etag = f'"{image.sha256}-full"'
    services.delete_document(member, part.pk, document.pk, "Old revision")
    services.delete_photo(member, part.pk, image.pk, "Blurred")
    client.force_login(make_user(role))

    assert client.get(document_url(document)).status_code == 404
    assert client.get(photo_url(image)).status_code == 404
    assert client.get(photo_url(image), headers={"If-None-Match": etag}).status_code == 404


def test_the_files_of_a_deleted_part_are_gone(viewer_client, member, part, document, image):
    services.delete_part_type(member, part.pk, "Added twice")

    assert viewer_client.get(document_url(document)).status_code == 404
    assert viewer_client.get(photo_url(image)).status_code == 404


def test_unknown_rows_and_other_addresses_are_not_found(viewer_client, image):
    for url in (
        "/inventory/documents/999999/",
        "/inventory/documents/99999999999999999999/",
        "/media/part/999999/full/",
        "/media/log/1/full/",
        f"/media/part/{image.pk}/huge/",
        f"/media/part/../{image.file}",
        f"/media/{image.file}",
        f"/{image.file}",
    ):
        assert viewer_client.get(url).status_code == 404, url


def test_a_missing_file_is_logged_and_not_found(viewer_client, document, image, media, caplog):
    (media / document.file).unlink()
    (media / image.file).unlink()

    assert viewer_client.get(document_url(document)).status_code == 404
    assert viewer_client.get(photo_url(image)).status_code == 404
    assert "A stored file is missing" in caplog.text


def test_downloads_change_nothing(viewer_client, document, image):
    assert viewer_client.post(document_url(document)).status_code == 405
    assert viewer_client.post(photo_url(image)).status_code == 405


# --- sweep_media -----------------------------------------------------------------------


def age(path, hours=2):
    then = time.time() - hours * 3600
    os.utime(path, (then, then))


@pytest.fixture
def orphans(media, document, image):
    """An old orphan photo and PDF, a young one, a file that is not the app's, and every
    named file made old."""
    old = ["parts/2026/12/" + "a" * 32 + ".webp", "documents/2026/12/" + "b" * 32 + ".pdf"]
    young = "parts/2026/12/" + "c" * 32 + "_t.webp"
    for name in [*old, young, "parts/2026/12/notes.txt"]:
        (media / name).parent.mkdir(parents=True, exist_ok=True)
        (media / name).write_bytes(b"x")
    for path in media.rglob("*"):
        if path.is_file() and path.relative_to(media).as_posix() != young:
            age(path)
    return sorted(old)


def test_sweep_only_reports(orphans, files, new_events, capsys):
    before = files()

    call_command("sweep_media")

    out = capsys.readouterr().out
    assert all(name in out for name in orphans)
    assert "2 orphan files, 0 missing" in out
    assert files() == before
    assert new_events() == []


def test_sweep_removes_old_orphans_and_says_so(
    orphans, files, member, part, document, image, admin_user, new_events, viewer_client
):
    services.delete_document(member, part.pk, document.pk, "Old revision")
    before = files()
    events_before = len(new_events())

    call_command("sweep_media", delete=True, actor=admin_user.email)

    # A deleted row still names its file (rule 4).
    assert files() == [name for name in before if name not in orphans]
    [event] = new_events()[events_before:]
    assert (event.action, event.actor) == (Action.MEDIA_SWEEP, admin_user)
    assert event.after == {"count": 2, "files": orphans}
    page = viewer_client.get(reverse("activity")).content.decode()
    assert "removed orphan" in page and "stored files" in page


def test_sweep_reports_a_row_without_its_file(document, media, capsys):
    (media / document.file).unlink()

    call_command("sweep_media", delete=True)

    assert f"File missing: {document.file}" in capsys.readouterr().err
