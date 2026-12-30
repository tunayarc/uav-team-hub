import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import Role
from audit.actions import Action
from inventory import services
from inventory.models import PartDocument, PartImage, PartType, Status, Unit


@pytest.fixture
def scene(member, make_part, make_unit, photo, pdf):
    """A battery with a unit, a photo and a document, and a second part with its own."""

    class Scene:
        part = make_part("Pack: 6S", notes="Store at 3.8 V per cell.")
        unit = make_unit(part, "spare")
        [image] = services.add_photos(member, part.pk, [photo()])
        document = services.add_document(member, part.pk, pdf(), "Manual", "official")
        other = make_part(name="Other battery")
        other_unit = make_unit(other)
        [other_image] = services.add_photos(member, other.pk, [photo()])
        other_document = services.add_document(member, other.pk, pdf(), "Sheet", "compiled")

    return Scene()


def url(name, *args):
    return reverse(f"inventory-{name}", args=args)


def part_form(**changes):
    data = {
        "category": "esc",
        "name": "Skywalker 80A",
        "make": "cots",
        "revision": "",
        "manufacturer": "Hobbywing",
        "mass_g": "79,5",
        "pa_node": "",
        "datasheet_url": "https://www.hobbywing.com/x",
        "specs": "Continuous: 80 A",
        "notes": "",
        "in_use": "on",
        "not_in_use_note": "",
    }
    data.update(changes)
    return data


def posts(s, photo, pdf):
    """(name, address, data) of every view that changes something."""
    part, unit = s.part.pk, s.unit.pk
    return [
        ("new", url("new"), part_form()),
        ("edit", url("edit", part), part_form(category="battery", name="Renamed")),
        ("delete", url("delete", s.other.pk), {"reason": "Added twice"}),
        ("mass", url("mass", part), {"mass_g": "1240"}),
        ("unit-add", url("unit-add", part), {"status": "spare"}),
        ("unit-move", url("unit-move", part, unit), {"status": "ground"}),
        ("unit-edit", url("unit-edit", part, unit), {"label": "#9"}),
        ("unit-delete", url("unit-delete", part, unit), {"reason": "Lost"}),
        ("photo-add", url("photo-add", part), {"photos": [photo()]}),
        ("photo-delete", url("photo-delete", part, s.image.pk), {"reason": "Blurred"}),
        ("document-add", url("document-add", part),
         {"file": pdf(), "title": "New", "source": "official"}),
        ("document-delete", url("document-delete", part, s.document.pk), {"reason": "Old"}),
    ]  # fmt: skip


POSTS = [
    "new",
    "edit",
    "delete",
    "unit-add",
    "unit-move",
    "unit-edit",
    "unit-delete",
    "photo-add",
    "photo-delete",
    "document-add",
    "document-delete",
]


def find(name, s, photo, pdf):
    if name == "delete":  # a part with a live unit cannot be deleted
        Unit.objects.filter(part_type=s.other).delete()
    return next((address, data) for n, address, data in posts(s, photo, pdf) if n == name)


@pytest.mark.parametrize("name", POSTS)
@pytest.mark.parametrize("role", [Role.MEMBER, Role.ADMIN])
def test_members_and_admins_change_the_inventory(
    client, make_user, scene, photo, pdf, new_events, role, name
):
    address, data = find(name, scene, photo, pdf)
    user = make_user(role)
    client.force_login(user)
    before = len(new_events())

    response = client.post(address, data)

    assert response.status_code == 302
    events = new_events()[before:]
    assert events and all(e.actor == user for e in events)


@pytest.mark.parametrize("name", POSTS)
def test_nobody_else_changes_anything(client, viewer, pending, scene, photo, pdf, new_events, name):
    address, data = find(name, scene, photo, pdf)
    before = len(new_events())

    signed_out = client.post(address, data)
    client.force_login(pending)
    unapproved = client.post(address, find(name, scene, photo, pdf)[1])
    client.force_login(viewer)
    as_viewer = client.post(address, find(name, scene, photo, pdf)[1])

    for response in (signed_out, unapproved):
        assert response.status_code == 302
        assert response["Location"].startswith(reverse("account_login"))
    assert as_viewer.status_code == 403
    assert len(new_events()) == before


@pytest.mark.parametrize("name", [n for n in POSTS if n not in ("new", "edit")])
def test_changes_need_post(member_client, scene, photo, pdf, name):
    address, _ = find(name, scene, photo, pdf)
    assert member_client.get(address).status_code == 405


@pytest.mark.parametrize("name", POSTS)
def test_changes_need_the_csrf_token(member, scene, photo, pdf, new_events, name):
    address, data = find(name, scene, photo, pdf)
    client = Client(enforce_csrf_checks=True)
    client.force_login(member)
    before = len(new_events())

    assert client.post(address, data).status_code == 403
    assert len(new_events()) == before


@pytest.mark.parametrize(
    "name, child",
    [
        ("unit-move", "other_unit"),
        ("unit-edit", "other_unit"),
        ("unit-delete", "other_unit"),
        ("photo-delete", "other_image"),
        ("document-delete", "other_document"),
    ],
)
def test_a_child_of_another_part_is_not_found(member_client, scene, new_events, name, child):
    before = len(new_events())
    address = url(name, scene.part.pk, getattr(scene, child).pk)

    response = member_client.post(address, {"status": "ground", "label": "x", "reason": "x"})

    assert response.status_code == 404
    assert len(new_events()) == before


def test_a_deleted_part_has_no_pages(member_client, member, make_part):
    part = make_part()
    services.delete_part_type(member, part.pk, "Added twice")

    assert member_client.get(url("part", part.pk)).status_code == 404
    assert member_client.get(url("edit", part.pk)).status_code == 404
    assert member_client.post(url("unit-add", part.pk), {"status": "spare"}).status_code == 404


def test_the_part_page_shows_everything(member_client, scene):
    html = member_client.get(url("part", scene.part.pk)).content.decode()

    for text in (
        "6S LiPo 10000 mAh",
        "1,250\u00a0g",
        "Datasheet · example.com ↗",
        'rel="noopener noreferrer"',
        "Store at 3.8 V per cell.",
        '<th scope="row">Pack</th>',
        "Manual",
        "Official",
        reverse("part-document", args=[scene.document.pk]),
        url("unit-move", scene.part.pk, scene.unit.pk),
        "added the part",
        'value="#2"',
    ):
        assert text in html, text
    assert "Other battery" not in html


def test_a_viewer_reads_the_part_and_sees_no_controls(viewer_client, scene):
    html = viewer_client.get(url("part", scene.part.pk)).content.decode()

    assert "Manual" in html and "Download" in html
    assert '<form method="post" action="/inventory/' not in html
    assert url("edit", scene.part.pk) not in html
    assert viewer_client.get(url("edit", scene.part.pk)).status_code == 403
    assert viewer_client.get(url("new")).status_code == 403


def test_a_new_part_with_a_photo(member_client, photo):
    response = member_client.post(url("new"), {**part_form(), "photos": [photo()]})

    part = PartType.objects.get(name="Skywalker 80A")
    assert response["Location"] == url("part", part.pk)
    assert str(part.mass_g) == "79.5" and part.images.count() == 1
    assert [(r.key, r.value) for r in part.specs.all()] == [("Continuous", "80 A")]


def test_a_refused_photo_keeps_the_new_part_and_says_why(member_client, pdf):
    data = {**part_form(), "photos": [pdf(name="x.jpg", content_type="image/jpeg")]}

    response = member_client.post(url("new"), data, follow=True)

    part = PartType.objects.get(name="Skywalker 80A")
    assert response.redirect_chain[-1][0] == f"{url('part', part.pk)}#photos"
    assert "not a photo we can read" in response.content.decode()
    assert not part.images.exists()


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"category": ""}, "Choose a category."),
        ({"name": " "}, "Give a name."),
        ({"mass_g": "1,500"}, "Enter the mass in grams"),
        ({"datasheet_url": "http://example.com"}, "starts with https://"),
        ({"specs": "no colon"}, "Line 1"),
        ({"in_use": ""}, "Say why this part is not in use."),
        ({"pa_node": "999999"}, "Select a valid choice"),
    ],
)
def test_a_wrong_form_keeps_what_was_typed(member_client, new_events, changes, message):
    data = part_form(notes="Keep me", **changes)

    response = member_client.post(url("new"), data)

    html = response.content.decode()
    assert response.status_code == 400
    assert message in html and "Keep me" in html
    assert not PartType.objects.exists() and new_events() == []


def test_a_bought_part_has_no_revision_and_an_own_design_keeps_it(member_client):
    member_client.post(url("new"), part_form(revision="B"))
    member_client.post(url("new"), part_form(name="Drop box", make="custom", revision="B"))

    assert PartType.objects.get(name="Skywalker 80A").revision == ""
    assert PartType.objects.get(name="Drop box").revision == "B"


def test_saving_the_edit_form_as_it_was_shown_changes_nothing(
    member_client, scene, new_events, imported
):
    before = len(new_events())
    shown = member_client.get(url("edit", scene.part.pk)).context["form"].initial
    data = {k: ("" if v is None else v) for k, v in shown.items()}
    data["in_use"] = "on" if data["in_use"] else ""

    response = member_client.post(url("edit", scene.part.pk), data)

    assert response.status_code == 302
    assert len(new_events()) == before


def test_server_set_fields_are_not_taken_from_the_request(member_client, member, scene, admin_user):
    forged = part_form(
        category="battery",
        search_text="forged",
        seed_key="i999",
        updated_by=str(admin_user.pk),
        deleted_at="2020-01-01",
    )

    member_client.post(url("edit", scene.part.pk), forged)

    part = PartType.objects.get(pk=scene.part.pk)
    assert "forged" not in part.search_text
    assert (part.seed_key, part.updated_by, part.deleted_at) == (None, member, None)


@pytest.mark.parametrize(
    "name, data, key, message",
    [
        ("mass", {"mass_g": "1,500"}, "mass", "Enter the mass in grams"),
        ("unit-add", {"status": "spare", "label": "#1"}, "unit-add", "already has a unit"),
        ("unit-move", {"status": "nowhere"}, "unit-{unit}-move", "Choose where the unit is."),
        ("unit-edit", {"label": ""}, "unit-{unit}-edit", "Give a label."),
        ("unit-delete", {"reason": " "}, "unit-{unit}-del", "Say why this unit"),
        ("document-add", {"title": "x", "source": "official"}, "doc-add", "Choose a PDF."),
        ("photo-add", {}, "photos", "Choose a photo."),
        ("delete", {"reason": "x"}, "part-del", "Delete its units first"),
    ],
)
def test_an_error_comes_back_inside_its_form(member_client, scene, name, data, key, message):
    args = [scene.part.pk]
    if name in ("unit-move", "unit-edit", "unit-delete"):
        args.append(scene.unit.pk)
    key = key.format(unit=scene.unit.pk)

    response = member_client.post(url(name, *args), data, follow=True)

    assert response.redirect_chain[-1][0] == f"{url('part', scene.part.pk)}#{key}"
    html = response.content.decode()
    assert f'id="err-{key}"' in html and message in html


def test_the_small_forms_do_what_they_say(member_client, scene):
    part, unit = scene.part.pk, scene.unit.pk

    member_client.post(url("unit-move", part, unit), {"status": "on_aircraft", "reason": "Fit"})
    response = member_client.post(
        url("unit-edit", part, unit), {"label": "#1", "cycles": "12"}, follow=True
    )
    member_client.post(url("unit-add", part), {"status": "ordered"})
    member_client.post(url("photo-delete", part, scene.image.pk), {"reason": "Blurred"})
    member_client.post(url("document-delete", part, scene.document.pk), {"reason": "Old"})

    moved = Unit.objects.get(pk=unit)
    assert (moved.status, moved.cycles) == (Status.ON_AIRCRAFT, 12)
    assert "Saved the unit #1." in response.content.decode()
    assert Unit.objects.live().get(part_type_id=part, label="#2").status == Status.ORDERED
    assert not PartImage.objects.live().filter(part_type_id=part).exists()
    assert not PartDocument.objects.live().filter(part_type_id=part).exists()


def test_history_keeps_a_deleted_unit(member_client, scene):
    member_client.post(url("unit-delete", scene.part.pk, scene.unit.pk), {"reason": "Crashed"})

    response = member_client.get(url("part", scene.part.pk))

    actions = {r.event.action for day in response.context["days"] for i in day.items
               for r in i.records}  # fmt: skip
    assert {Action.UNIT_CREATE, Action.UNIT_DELETE} <= actions


def test_the_part_page_queries_do_not_grow_with_its_units_and_files(
    member_client, member, scene, photo, pdf
):
    def queries() -> int:
        with CaptureQueriesContext(connection) as captured:
            assert member_client.get(url("part", scene.part.pk)).status_code == 200
        return len(captured)

    queries()  # the first request also writes the session
    one = queries()
    for n in range(2):
        services.add_unit(member, scene.part.pk)
        services.add_photos(member, scene.part.pk, [photo()])
        services.add_document(member, scene.part.pk, pdf(), f"Extra {n}", "official")

    assert queries() == one


def test_the_history_says_a_repeated_action_once(viewer_client, member, make_part, photo, pdf):
    part = make_part()
    services.add_photos(member, part.pk, [photo(), photo()])
    services.add_document(member, part.pk, pdf(), "Manual", "official")
    services.add_document(member, part.pk, pdf(), "Test sheet", "compiled")

    html = viewer_client.get(url("part", part.pk)).content.decode()

    assert ", then added a photo ×2 and added a document ×2</span>" in html
