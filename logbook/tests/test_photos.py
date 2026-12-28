import io

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from accounts.models import Role
from audit.actions import Action
from core.media import sweep
from logbook import services
from logbook.models import LogEntry, LogImage


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def photo(name="p.jpg"):
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buffer, "JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def data(**changes):
    return {
        "date": timezone.localdate(),
        "type": "decision",
        "title": "Spar chosen",
        "text": "",
        "configuration": "",
        "node": None,
        "subteam": "",
        "lang": "",
        "is_flight": False,
        **changes,
    }


def posted(**changes):
    body = {
        "type": "decision",
        "title": "Spar chosen",
        "text": "",
        "date": timezone.localdate().isoformat(),
    }
    for prefix in ("m", "i"):
        body.update({f"{prefix}-TOTAL_FORMS": "0", f"{prefix}-INITIAL_FORMS": "0"})
    body.update(changes)
    return body


def files_on_disk(root):
    return [p for p in root.rglob("*") if p.is_file()]


@pytest.fixture
def entry(member):
    return services.create_entry(member, data(), photos=[photo()])


def test_an_entry_is_saved_with_its_photos(member_client, media, new_events):
    response = member_client.post(reverse("log-new"), posted(photos=[photo(), photo()]))

    entry = LogEntry.objects.get()
    assert response.status_code == 302 and entry.images.live().count() == 2
    assert len(files_on_disk(media)) == 4
    actions = [e.action for e in new_events()]
    assert actions.count(Action.IMAGE_ADD) == 2 and Action.LOG_CREATE in actions


def test_a_refused_photo_saves_nothing(member_client, media, new_events):
    bad = SimpleUploadedFile("x.jpg", b"not a photo", content_type="image/jpeg")

    response = member_client.post(reverse("log-new"), posted(photos=[photo(), bad]))

    html = response.content.decode()
    assert response.status_code == 400
    assert "not a photo we can read" in html and "Spar chosen" in html
    assert "Choose the photos again" in html
    assert not LogEntry.objects.exists() and new_events() == [] and files_on_disk(media) == []


def test_at_most_six_and_the_edit_is_not_half_saved(member, entry, media):
    with pytest.raises(ValidationError, match="at most 6"):
        services.update_entry(
            member, entry.pk, data(title="Renamed"), photos=[photo() for _ in range(6)]
        )

    entry.refresh_from_db()
    assert entry.title == "Spar chosen" and entry.images.count() == 1
    assert len(files_on_disk(media)) == 2


def test_photos_alone_can_be_added_in_an_edit(member, entry, new_events):
    before = len(new_events())

    services.update_entry(member, entry.pk, data(), photos=[photo()])

    assert [e.action for e in new_events()[before:]] == [Action.IMAGE_ADD]
    assert [i.order for i in entry.images.live()] == [0, 1]


def test_the_open_entry_shows_its_photos_and_serves_them(viewer_client, entry):
    [image] = entry.images.all()
    html = viewer_client.get(reverse("log"), {"open": entry.pk}).content.decode()

    address = reverse("photo", args=["log", image.pk, "thumb"])
    assert address in html and "Delete photo" not in html
    served = viewer_client.get(address)
    assert served.status_code == 200 and served["Content-Type"] == "image/webp"


def test_a_deleted_photo_or_entry_is_not_served(member, member_client, entry, new_events):
    [image] = entry.images.all()
    address = reverse("photo", args=["log", image.pk, "full"])

    member_client.post(
        reverse("log-photo-delete", args=[entry.pk, image.pk]), {"reason": "Blurred"}
    )

    assert member_client.get(address).status_code == 404
    assert new_events()[-1].action == Action.IMAGE_DELETE
    other = services.create_entry(member, data(), photos=[photo()])
    [kept] = other.images.all()
    services.delete_entry(member, other.pk, "Twice")
    assert member_client.get(reverse("photo", args=["log", kept.pk, "full"])).status_code == 404


def test_a_missing_reason_comes_back_in_the_form(member_client, entry):
    [image] = entry.images.all()

    response = member_client.post(
        reverse("log-photo-delete", args=[entry.pk, image.pk]), {"reason": " "}, follow=True
    )

    assert f'id="err-log-photo-{image.pk}-del"' in response.content.decode()
    assert entry.images.live().count() == 1


@pytest.mark.parametrize(
    "role, status", [(Role.VIEWER, 403), (Role.MEMBER, 403), (Role.ADMIN, 302)]
)
def test_only_the_author_or_an_admin_deletes_a_photo(client, make_user, entry, role, status):
    [image] = entry.images.all()
    client.force_login(make_user(role))

    response = client.post(
        reverse("log-photo-delete", args=[entry.pk, image.pk]), {"reason": "Blurred"}
    )

    assert response.status_code == status
    assert entry.images.live().count() == (0 if status == 302 else 1)


def test_deleting_needs_sign_in_post_csrf_and_the_right_entry(client, member, entry):
    [image] = entry.images.all()
    address = reverse("log-photo-delete", args=[entry.pk, image.pk])
    other = services.create_entry(member, data())

    assert client.post(address, {"reason": "x"}).status_code == 302
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(member)
    assert strict.post(address, {"reason": "x"}).status_code == 403
    client.force_login(member)
    assert client.get(address).status_code == 405
    wrong = reverse("log-photo-delete", args=[other.pk, image.pk])
    assert client.post(wrong, {"reason": "x"}).status_code == 404
    assert entry.images.live().count() == 1


def test_activity_names_a_photo_taken_down_by_someone_else(client, make_user, entry):
    """The author's own additions fold into "logged …"; another person's act stands alone."""
    [image] = entry.images.all()
    admin = make_user(Role.ADMIN)
    services.delete_image(admin, entry.pk, image.pk, "Shows a person")
    client.force_login(admin)

    html = client.get(reverse("activity")).content.decode()

    assert "deleted a photo from" in html and "Spar chosen" in html


@pytest.mark.parametrize(
    "changes",
    [
        {"order": 0},
        {"file": "log/2026/12/" + "a" * 32 + ".jpg"},
        {"width": 0},
        {"sha256": "x"},
    ],
)
def test_the_database_refuses_a_bad_row(member, entry, changes):
    row = {
        "entry": entry,
        "file": "log/2026/12/" + "a" * 32 + ".webp",
        "thumb": "log/2026/12/" + "a" * 32 + "_t.webp",
        "width": 4,
        "height": 3,
        "bytes": 10,
        "sha256": "0" * 64,
        "order": 5,
        "uploaded_by": member,
        **changes,
    }
    with pytest.raises(IntegrityError), transaction.atomic():
        LogImage.objects.create(**row)


def test_sweep_keeps_the_log_photos(entry):
    found = sweep(0)
    assert found.orphans == [] and found.missing == []
