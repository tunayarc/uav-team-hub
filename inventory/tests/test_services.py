"""Writing the inventory: who may change what, what is refused, and what the audit trail
records (SPEC §8, §9; rules 3, 4, 5)."""

from decimal import Decimal

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.utils import timezone

from inventory import services
from inventory.models import PartDocument, PartImage, PartType, Unit


def refused(field=None):
    """The next block must raise a ValidationError, on `field` when it is given."""
    return pytest.raises(ValidationError, check=lambda e: field is None or field in e.error_dict)


# --- who may write -----------------------------------------------------------------------

WRITES = {
    "part_type.create": lambda a, s: services.create_part_type(a, s.data(name="Another")),
    "part_type.edit": lambda a, s: services.update_part_type(a, s.part.pk, s.data(notes="New")),
    "part_type.delete": lambda a, s: services.delete_part_type(a, s.empty.pk, "Duplicate"),
    "unit.create": lambda a, s: services.add_unit(a, s.part.pk),
    "unit.edit": lambda a, s: services.update_unit(a, s.part.pk, s.unit.pk, "Left"),
    "unit.move": lambda a, s: services.move_unit(a, s.part.pk, s.unit.pk, "faulty"),
    "unit.delete": lambda a, s: services.delete_unit(a, s.part.pk, s.unit.pk, "Lost"),
    "image.add": lambda a, s: services.add_photos(a, s.part.pk, [s.photo()]),
    "image.delete": lambda a, s: services.delete_photo(a, s.part.pk, s.image.pk, "Blurred"),
    "document.add": lambda a, s: services.add_document(a, s.part.pk, s.pdf(), "Manual", "official"),
    "document.delete": lambda a, s: services.delete_document(
        a, s.part.pk, s.document.pk, "Wrong part"
    ),
}


class Scene:
    pass


@pytest.fixture
def scene(member, make_part, make_unit, part_data, photo, pdf):
    s = Scene()
    s.data, s.photo, s.pdf = part_data, photo, pdf
    s.part, s.empty = make_part(), make_part(name="Unused part")
    s.unit = make_unit(s.part)
    [s.image] = services.add_photos(member, s.part.pk, [photo()])
    s.document = services.add_document(member, s.part.pk, pdf(), "Datasheet", "official")
    return s


@pytest.mark.parametrize("action", WRITES)
@pytest.mark.parametrize("who", ["nobody", "anonymous", "viewer", "pending", "deactivated"])
def test_others_cannot_write(scene, make_user, viewer, pending, files, new_events, action, who):
    actor = {
        "nobody": None,
        "anonymous": AnonymousUser(),
        "viewer": viewer,
        "pending": pending,
        "deactivated": make_user("member", active=False),
    }[who]
    before = files()

    with pytest.raises(PermissionDenied):
        WRITES[action](actor, scene)

    assert new_events() == [] and files() == before


@pytest.mark.parametrize("action", WRITES)
@pytest.mark.parametrize("role", ["member", "admin"])
def test_members_and_admins_write_and_each_write_is_audited(
    scene, make_user, new_events, action, role
):
    actor = make_user(role)

    WRITES[action](actor, scene)

    (event,) = new_events()
    assert (event.action, event.actor) == (action, actor)
    assert bool(event.reason) == action.endswith(".delete")


@pytest.mark.parametrize("action", [a for a in WRITES if a.endswith(".delete")])
def test_a_delete_needs_a_reason(scene, member, new_events, action):
    target = {
        "part_type.delete": lambda: services.delete_part_type(member, scene.empty.pk, "  "),
        "unit.delete": lambda: services.delete_unit(member, scene.part.pk, scene.unit.pk, ""),
        "image.delete": lambda: services.delete_photo(member, scene.part.pk, scene.image.pk, ""),
        "document.delete": lambda: services.delete_document(
            member, scene.part.pk, scene.document.pk, " "
        ),
    }[action]

    with refused("reason"):
        target()

    assert new_events() == []


@pytest.mark.parametrize("action", [a for a in WRITES if a != "part_type.create"])
def test_nothing_changes_on_a_deleted_part(scene, member, new_events, action):
    for pk in (scene.part.pk, scene.empty.pk):
        PartType.objects.filter(pk=pk).update(
            deleted_at=timezone.now(), deleted_by=member, delete_reason="Gone"
        )

    with pytest.raises(ValidationError, match="no longer exists"):
        WRITES[action](member, scene)

    assert new_events() == []


@pytest.mark.parametrize("action", [a for a in WRITES if a != "part_type.create"])
def test_a_role_taken_away_during_the_request_stops_the_write(
    scene, member, files, new_events, action
):
    type(member).objects.filter(pk=member.pk).update(role="viewer")  # `member` is now stale
    before = files()

    with pytest.raises(PermissionDenied):
        WRITES[action](member, scene)

    assert new_events() == [] and files() == before


def test_a_unit_photo_or_document_is_only_reached_through_its_own_part(scene, member, new_events):
    other = scene.empty.pk
    calls = [
        lambda: services.update_unit(member, other, scene.unit.pk, "Mine"),
        lambda: services.move_unit(member, other, scene.unit.pk, "faulty"),
        lambda: services.delete_unit(member, other, scene.unit.pk, "x"),
        lambda: services.delete_photo(member, other, scene.image.pk, "x"),
        lambda: services.delete_document(member, other, scene.document.pk, "x"),
    ]
    for call in calls:
        with pytest.raises(ValidationError, match="no longer exists"):
            call()

    assert new_events() == []


# --- part types -------------------------------------------------------------------------


def test_a_part_is_created_with_its_specs_and_audited(member, part_data, node, new_events):
    part = services.create_part_type(
        member,
        part_data(name="  Cube Orange+ ", mass_g="73,5", pa_node=node("p_fc")),
        "Processor: STM32H757\n\nPWM: 8 MAIN (3.3/5 V): yes",
    )

    part.refresh_from_db()
    assert (part.name, part.mass_g, part.updated_by) == ("Cube Orange+", Decimal("73.5"), member)
    assert [(s.key, s.value) for s in part.specs.all()] == [
        ("Processor", "STM32H757"),
        ("PWM", "8 MAIN (3.3/5 V): yes"),
    ]
    (event,) = new_events()
    assert event.before is None
    assert (event.after["mass_g"], event.after["pa_node"]) == ("73.5", "p_fc")
    assert event.after["specs"][0] == ["Processor", "STM32H757"]
    assert "search_text" not in event.after


def test_fields_set_by_the_server_are_ignored_in_the_data(member, part_data, admin_user):
    forged = {
        "search_text": "forged",
        "seed_key": "i1",
        "updated_by": admin_user,
        "deleted_at": timezone.now(),
    }

    part = services.create_part_type(member, part_data(**forged))

    part.refresh_from_db()
    assert "forged" not in part.search_text
    assert (part.seed_key, part.updated_by, part.deleted_at) == (None, member, None)


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        ("name", {"name": "  "}),
        ("name", {"name": "x" * 121}),
        ("name", {"name": "\u200b\x00"}),
        ("category", {"category": "engine"}),
        ("category", {"category": ""}),
        ("make", {"make": "found"}),
        ("revision", {"revision": "B"}),
        ("notes", {"notes": "x" * 2001}),
        ("not_in_use_note", {"in_use": False}),
        ("pa_node", {"pa_node": "p_fc"}),
    ],
)
def test_a_wrong_field_is_named(member, part_data, new_events, field, changes):
    with refused(field):
        services.create_part_type(member, part_data(**changes))

    assert new_events() == [] and PartType.objects.count() == 0


@pytest.mark.parametrize(
    ("given", "expected"),
    [("", None), (None, None), ("36", 36), ("36.5", "36.5"), ("36,5", "36.5"), ("99999.9",) * 2],
)
def test_the_mass_is_read(given, expected):
    assert services.clean_mass(given) == (None if expected is None else Decimal(expected))


@pytest.mark.parametrize(
    "value", ["0", "0.0", "-5", "1,500", "1.500", "1 500", "100000", "1e3", "NaN", "36 g", "٣٦"]
)
def test_a_mass_that_could_be_misread_is_refused(value):
    with refused("mass_g"):
        services.clean_mass(value)


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("", ""),
        ("  https://example.com/a?b=1#c ", "https://example.com/a?b=1#c"),
        ("HTTPS://Example.com/A", "https://Example.com/A"),
        ("https://www.cubepilot.org/#/cube/specs", "https://www.cubepilot.org/#/cube/specs"),
    ],
)
def test_a_datasheet_link_is_accepted(given, expected):
    assert services.clean_datasheet_url(given) == expected


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "example.com/a.pdf",
        "javascript:alert(1)",
        "https:example.com",
        "https://",
        "https:///path",
        "https://user:pass@example.com",
        "https://example.com@evil.example",
        "https://example.com\\@evil.example",
        "https://exa mple.com",
        "https://example.com/\nx",
        "https://example.com/\u202efdp",
        "https://example.com:port/",
        "https://[broken",
        "https://example.com/" + "x" * 500,
    ],
)
def test_a_doubtful_datasheet_link_is_refused(url):
    with refused("datasheet_url"):
        services.clean_datasheet_url(url)


def test_invisible_characters_do_not_reach_the_part_or_the_audit(
    member, part_data, pdf, new_events
):
    data = part_data(name="Cube\x00\u202e\nOrange", notes="First\u200b\r\n\r\n\tSecond\x07")
    part = services.create_part_type(member, data, "K\u200bV: 5\x0020")
    services.add_document(member, part.pk, pdf(), "Data\u202esheet\nv2", "official")

    created, added = new_events()
    assert (part.name, part.notes) == ("Cube Orange", "First\n\n\tSecond")
    assert created.after["specs"] == [["KV", "520"]] and added.after["title"] == "Datasheet v2"


def test_the_specs_are_read_line_by_line():
    assert services.parse_specs("KV: 520\r\n\n Link : https://a.b \nEmpty:") == [
        ("KV", "520"),
        ("Link", "https://a.b"),
        ("Empty", ""),
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("KV: 520\n\nno colon", "Line 3"),
        (": 520", "Line 1"),
        ("k" * 61 + ": v", "Line 1"),
        ("k: " + "v" * 201, "Line 1"),
        ("\u200b: v", "Line 1"),
        ("k: v\n" * 31, "At most 30"),
    ],
)
def test_a_wrong_spec_line_is_named(text, message):
    with pytest.raises(ValidationError, match=message):
        services.parse_specs(text)


def test_only_a_live_physical_node_can_be_linked(member, part_data, node):
    retired = node("p_rx")
    retired.retired_at = timezone.now()
    retired.save()

    for wrong in (node("cam"), retired):
        with refused("pa_node"):
            services.create_part_type(member, part_data(pa_node=wrong))


def test_a_part_keeps_a_node_that_was_retired_after_it_was_linked(member, part_data, node):
    part = services.create_part_type(member, part_data(pa_node=node("p_rx")))
    linked = node("p_rx")
    linked.retired_at = timezone.now()
    linked.save()

    services.update_part_type(member, part.pk, part_data(pa_node=node("p_rx"), notes="Checked"))

    part.refresh_from_db()
    assert (part.pa_node.key, part.notes) == ("p_rx", "Checked")


def test_an_edit_records_only_what_changed(member, make_part, part_data, new_events):
    part = make_part("Cells: 6S\nCapacity: 10000 mAh")
    kept = part.specs.get(order=0).pk

    services.update_part_type(member, part.pk, part_data(mass_g="1243.5"), "Cells: 6S")

    event = new_events()[-1]
    assert event.before == {
        "mass_g": "1250",
        "specs": [["Cells", "6S"], ["Capacity", "10000 mAh"]],
    }
    assert event.after == {"mass_g": "1243.5", "specs": [["Cells", "6S"]]}
    assert [s.pk for s in part.specs.all()] == [kept]  # updated in place (D58)


def test_saving_without_changes_writes_nothing(member, make_part, part_data, new_events):
    part = make_part("Cells: 6S")
    count = len(new_events())

    services.update_part_type(member, part.pk, part_data(mass_g="1250.0"), "Cells:  6S ")

    assert len(new_events()) == count


def test_a_live_name_is_unique_whatever_its_case(member, make_part, part_data):
    make_part(name="Cube Orange+")
    other = make_part(name="Here 4")

    with refused("name"):
        make_part(name="CUBE ORANGE+")
    with refused("name"):
        services.update_part_type(member, other.pk, part_data(name="cube orange+"))
    make_part(name="Cube Orange+", make="custom", revision="B")  # another revision


def test_losing_a_race_for_a_name_gives_the_same_message(make_part, make_unit, monkeypatch):
    make_part(name="Cube Orange+")
    monkeypatch.setattr(services, "_check_name_free", lambda *a, **k: None)

    with refused("name"):
        make_part(name="cube orange+")


def test_another_database_error_is_not_hidden(make_part, monkeypatch):
    def broken(*args, **kwargs):
        raise IntegrityError("something else")

    monkeypatch.setattr(services, "record", broken)
    with pytest.raises(IntegrityError, match="something else"):
        make_part()

    assert PartType.objects.count() == 0


def test_a_part_with_live_units_is_not_deleted(member, make_part, make_unit):
    part = make_part()
    unit = make_unit(part)

    with pytest.raises(ValidationError, match="units first"):
        services.delete_part_type(member, part.pk, "Duplicate")
    services.delete_unit(member, part.pk, unit.pk, "Lost")
    services.delete_part_type(member, part.pk, "Duplicate")

    part.refresh_from_db()
    assert (part.deleted_by, part.delete_reason) == (member, "Duplicate")
    assert not PartType.objects.live().filter(pk=part.pk).exists()


# --- in use, and where the units are (plan, Q6) -----------------------------------------------


@pytest.mark.parametrize("status", ["on_aircraft", "ground"])
def test_a_part_with_units_in_use_cannot_be_marked_as_not_in_use(
    member, make_part, make_unit, part_data, status
):
    part = make_part()
    make_unit(part, status, label="Left")
    make_unit(part, "spare", label="Right")
    data = part_data(in_use=False, not_in_use_note="Too heavy")

    with pytest.raises(ValidationError, match="Left") as caught:
        services.update_part_type(member, part.pk, data)

    assert "Right" not in str(caught.value)


def test_a_unit_of_a_part_not_in_use_stays_off_the_aircraft(member, make_part, make_unit):
    part = make_part(in_use=False, not_in_use_note="Too heavy")
    unit = make_unit(part, "spare")

    for status in ("on_aircraft", "ground"):
        with refused("status"):
            services.move_unit(member, part.pk, unit.pk, status)
        with refused("status"):
            services.add_unit(member, part.pk, status=status)
    for status in ("ordered", "faulty", "retired", "spare"):
        services.move_unit(member, part.pk, unit.pk, status)


def test_the_note_goes_when_the_part_is_in_use_again(member, make_part, part_data):
    part = make_part(in_use=False, not_in_use_note="Too heavy")

    services.update_part_type(member, part.pk, part_data(not_in_use_note="Too heavy"))

    part.refresh_from_db()
    assert part.in_use and part.not_in_use_note == ""


# --- units ----------------------------------------------------------------------------------


def test_units_are_numbered_and_a_deleted_number_is_not_reused(member, make_part, make_unit):
    part = make_part()
    first, second = make_unit(part), make_unit(part)
    services.delete_unit(member, part.pk, second.pk, "Burnt")

    assert (first.label, second.label, make_unit(part).label) == ("#1", "#2", "#3")


def test_a_unit_label_and_serial_are_unique_on_the_part(make_part, make_unit):
    part, other = make_part(), make_part(name="Other")
    make_unit(part, label="Left", serial="ab12")

    with refused("label"):
        make_unit(part, label="LEFT")
    with refused("serial"):
        make_unit(part, serial="AB12")
    make_unit(other, label="Left", serial="ab12")


@pytest.mark.parametrize(("check", "field"), [("label", "label"), ("serial", "serial")])
def test_losing_a_race_for_a_unit_gives_the_same_message(
    member, make_part, make_unit, monkeypatch, check, field
):
    part = make_part()
    make_unit(part, label="Left", serial="ab12")
    fields = {"label": "Right", "serial": "cd34", "notes": "", "cycles": None}
    fields[check] = {"label": "LEFT", "serial": "AB12"}[check]
    monkeypatch.setattr(services, "_clean_unit", lambda *a, **k: fields)

    with refused(field):
        make_unit(part)


def test_a_move_carries_what_the_part_change_check_needs(member, make_part, make_unit, new_events):
    part = make_part(name="X3525-7", category="motor")
    unit = make_unit(part)

    services.move_unit(member, part.pk, unit.pk, "on_aircraft", "Fitted for the first flight")

    event = new_events()[-1]
    assert event.before == {"status": "spare"}
    assert event.after == {
        "status": "on_aircraft",
        "label": "#1",
        "category": "motor",
        "part_type_id": part.pk,
        "part_name": "X3525-7",
    }
    assert event.reason == "Fitted for the first flight"


def test_adding_and_deleting_a_unit_record_its_place_too(member, make_part, make_unit, new_events):
    part = make_part(category="motor")
    unit = make_unit(part, "on_aircraft")
    services.delete_unit(member, part.pk, unit.pk, "Broken")

    added, deleted = new_events()[-2:]
    assert (added.action, deleted.action) == ("unit.create", "unit.delete")
    for snapshot in (added.after, deleted.before):
        assert (snapshot["status"], snapshot["category"]) == ("on_aircraft", "motor")


def test_moving_a_unit_to_where_it_is_writes_nothing(member, make_part, make_unit, new_events):
    part = make_part()
    unit = make_unit(part)
    count = len(new_events())

    services.move_unit(member, part.pk, unit.pk, "spare")
    services.update_unit(member, part.pk, unit.pk, unit.label)

    assert len(new_events()) == count


def test_an_unknown_status_is_refused(member, make_part, make_unit):
    part = make_part()
    unit = make_unit(part)

    with refused("status"):
        services.move_unit(member, part.pk, unit.pk, "stock")


def test_only_a_battery_counts_cycles(member, make_part, make_unit, part_data):
    motor = make_part(name="Motor", category="motor")
    battery = make_part()
    unit = make_unit(battery, cycles="12")

    assert unit.cycles == 12
    with refused("cycles"):
        make_unit(motor, cycles=1)
    for wrong in ("-1", "1.5", "many", "100001"):
        with refused("cycles"):
            services.update_unit(member, battery.pk, unit.pk, "#1", cycles=wrong)
    with refused("category"):
        services.update_part_type(member, battery.pk, part_data(category="power"))
    services.update_unit(member, battery.pk, unit.pk, "#1", cycles="")
    services.update_part_type(member, battery.pk, part_data(category="power"))


# --- photos -----------------------------------------------------------------------------------


def test_photos_are_stored_in_order_and_audited(member, make_part, photo, files, new_events):
    part = make_part()

    images = services.add_photos(member, part.pk, [photo("me at home.jpg"), photo()])

    assert [i.order for i in images] == [0, 1]
    assert files() == sorted(p for i in images for p in (i.file, i.thumb))
    events = new_events()[-2:]
    assert {(e.target_type, e.target_id) for e in events} == {("inventory.parttype", str(part.pk))}
    assert events[0].after == {"image_id": images[0].pk, "sha256": images[0].sha256, "alt": ""}


def test_a_part_has_at_most_six_live_photos(member, make_part, photo, files):
    part = make_part()
    images = services.add_photos(member, part.pk, [photo() for _ in range(6)])
    before = files()

    with refused("photos"):
        services.add_photos(member, part.pk, [photo()])
    assert files() == before
    services.delete_photo(member, part.pk, images[5].pk, "Blurred")
    services.add_photos(member, part.pk, [photo()])

    assert part.images.live().count() == 6


def test_one_bad_photo_stores_none(member, make_part, photo, pdf, files, new_events):
    part = make_part()
    count = len(new_events())

    with refused("photos"):
        services.add_photos(member, part.pk, [photo(), pdf(name="photo.jpg")])
    with refused("photos"):
        services.add_photos(member, part.pk, [])

    assert files() == [] and PartImage.objects.count() == 0 and len(new_events()) == count


# --- documents (D63) ----------------------------------------------------------------------------


def test_a_document_is_stored_and_audited(member, make_part, pdf, files, new_events):
    part = make_part()

    document = services.add_document(
        member, part.pk, pdf(name="C:\\Users\\Me\\sheet.PDF"), "  Datasheet ", "compiled"
    )

    document.refresh_from_db()
    assert (document.title, document.source, document.uploaded_by) == (
        "Datasheet",
        "compiled",
        member,
    )
    assert document.original_name == "sheet.pdf" and files() == [document.file]
    event = new_events()[-1]
    assert (event.action, event.target_type, event.target_id) == (
        "document.add",
        "inventory.parttype",
        str(part.pk),
    )
    assert event.after == {
        "document_id": document.pk,
        "title": "Datasheet",
        "source": "compiled",
        "bytes": document.bytes,
        "sha256": document.sha256,
    }


def test_a_renamed_file_that_is_not_a_pdf_is_refused(member, make_part, pdf, files, new_events):
    part = make_part()
    count = len(new_events())

    with refused("file"):
        services.add_document(member, part.pk, pdf(b"<html></html>"), "Datasheet", "official")

    assert files() == [] and PartDocument.objects.count() == 0 and len(new_events()) == count


def test_an_oversize_document_is_refused(member, make_part, pdf, files, settings):
    settings.DOCUMENT_MAX_BYTES = 20
    part = make_part()

    with refused("file"):
        services.add_document(member, part.pk, pdf(), "Datasheet", "official")

    assert files() == []


@pytest.mark.parametrize(
    ("field", "title", "source"),
    [
        ("title", " ", "official"),
        ("title", "x" * 121, "official"),
        ("source", "Datasheet", "wiki"),
        ("source", "Datasheet", ""),
        ("file", "Datasheet", "official"),
    ],
)
def test_a_wrong_document_field_is_named(member, make_part, pdf, files, field, title, source):
    part = make_part()

    with refused(field):
        services.add_document(member, part.pk, None if field == "file" else pdf(), title, source)

    assert files() == []


def test_a_part_has_at_most_five_live_documents(member, make_part, pdf, files):
    part, other = make_part(), make_part(name="Other")
    documents = [
        services.add_document(member, part.pk, pdf(), f"Part {n}", "official") for n in range(5)
    ]
    before = files()

    with refused("file"):
        services.add_document(member, part.pk, pdf(), "Sixth", "official")
    assert files() == before  # the refused file is not left behind
    services.add_document(member, other.pk, pdf(), "First", "official")
    services.delete_document(member, part.pk, documents[0].pk, "Old revision")
    services.add_document(member, part.pk, pdf(), "Sixth", "official")

    assert part.documents.live().count() == 5


def test_a_deleted_document_keeps_its_row_and_file(member, make_part, pdf, files, new_events):
    part = make_part()
    document = services.add_document(member, part.pk, pdf(), "Datasheet", "official")

    services.delete_document(member, part.pk, document.pk, "Wrong part")

    document.refresh_from_db()
    assert (document.deleted_by, document.delete_reason) == (member, "Wrong part")
    assert files() == [document.file] and part.documents.live().count() == 0
    event = new_events()[-1]
    assert (event.action, event.reason, event.after) == ("document.delete", "Wrong part", None)
    assert event.before["title"] == "Datasheet"
    with pytest.raises(ValidationError, match="no longer exists"):
        services.delete_document(member, part.pk, document.pk, "Again")


@pytest.mark.parametrize("what", ["photo", "document"])
def test_no_file_is_left_when_the_audit_event_cannot_be_written(
    member, make_part, photo, pdf, files, monkeypatch, what
):
    part = make_part()

    def broken(**kwargs):
        raise RuntimeError("audit failed")

    monkeypatch.setattr(services, "record", broken)
    with pytest.raises(RuntimeError, match="audit failed"):
        if what == "photo":
            services.add_photos(member, part.pk, [photo(), photo()])
        else:
            services.add_document(member, part.pk, pdf(), "Datasheet", "official")

    assert files() == []
    assert PartImage.objects.count() == PartDocument.objects.count() == 0


# --- search text ---------------------------------------------------------------------------------


def test_the_search_text_follows_every_change(member, make_part, make_unit, part_data):
    def text():
        part.refresh_from_db()
        return part.search_text

    part = make_part("Üretici kodu: Şarj-7", name="IŞIK Batarya")
    assert "isik batarya" in text() and "uretici kodu sarj-7" in text() and "battery" in text()

    unit = make_unit(part, serial="SN-İ9")
    assert "sn-i9" in text()
    services.update_unit(member, part.pk, unit.pk, "#1", serial="SN-77")
    assert "sn-77" in text() and "sn-i9" not in text()
    services.delete_unit(member, part.pk, unit.pk, "Lost")
    assert "sn-77" not in text()
    services.update_part_type(member, part.pk, part_data(name="Işık", notes="Çok ağır"))
    assert "cok agir" in text() and "sarj-7" not in text()


def test_the_unit_rows_are_really_kept(member, make_part, make_unit):
    part = make_part()
    unit = make_unit(part)
    services.delete_unit(member, part.pk, unit.pk, "Lost")

    assert Unit.objects.filter(pk=unit.pk).exists()
