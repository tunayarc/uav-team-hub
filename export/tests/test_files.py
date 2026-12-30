"""What leaves the app: only what somebody chose, no person, and the same bytes every time."""

import csv
import io
import json
from datetime import date
from decimal import Decimal

import pytest
from django.apps import apps
from django.db.models import CharField, TextField
from django.utils import timezone

from export import files
from export.files import ExportError, Photo, build
from inventory import services as inventory
from logbook import services as log
from logbook.models import LogEntry
from progress import services as progress
from progress.models import Phase

from .conftest import MODEL_FILE


def text(export, path) -> str:
    return export.files[path].decode("utf-8")


def table(export, name) -> list[dict]:
    raw = export.files[f"data/{name}.csv"]
    assert raw.startswith(b"\xef\xbb\xbf")
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def front_matter(markdown: str) -> dict:
    """The data lines: `key: value` with JSON or bare values, and lists of JSON rows."""
    head = markdown.split("---\n")[1]
    out, key = {}, ""
    for line in head.splitlines():
        if line.startswith("  - "):
            out[key].append(json.loads(line[4:]))
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        try:
            out[key] = json.loads(value) if value else []
        except ValueError:
            out[key] = value
    return out


def everything(export) -> str:
    """All that leaves the app as text: names and contents."""
    contents = [v.decode("utf-8") for v in export.files.values() if isinstance(v, bytes)]
    return "\n".join([*export.files, *contents])


# --- an entry's file --------------------------------------------------------------------------


def test_an_entry_becomes_a_markdown_file_with_its_data(make_entry, cap, mtype, photo):
    entry = make_entry(
        [(cap("fs"), "success"), (cap("to"), "partial")],
        [(mtype("failsafe_reaction"), Decimal("3.250")), (mtype("setup_time"), Decimal(400))],
        [("Rüzgâr", "4", "m/s")],
        [photo()],
        title='Uçuş "ölçümü" #1: ığ İŞ',
        is_flight=True,
        node=apps.get_model("arch", "Node").objects.get(key="p_bat"),
    )
    image = entry.images.get()

    export = build()

    path = f"log/2026/2026-12-05-ucus-olcumu-1-ig-is-{entry.pk}.md"
    markdown = text(export, path)
    assert front_matter(markdown) == {
        "id": entry.pk,
        "title": 'Uçuş "ölçümü" #1: ığ İŞ',
        "date": "2026-12-05",
        "type": "test",
        "subteam": "avionics",
        "flight": True,
        "lang": "tr",
        "configuration": "airframe Rev B",
        "element": "p_bat",
        "element_name": entry.node.label,
        "capabilities": [
            {"key": r.capability.key, "name": r.capability.label, "result": r.result}
            for r in entry.results.all()
        ],
        "measurements": [
            {"type": "failsafe_reaction", "value": 3.25, "unit": "s"},
            {"type": "setup_time", "value": 400, "unit": "s"},
        ],
        "other_values": [{"name": "Rüzgâr", "value": "4", "unit": "m/s"}],
        "photos": [f"images/{entry.pk}/{image.pk}.webp"],
    }
    body = markdown.split("---\n")[2]
    assert '# Uçuş "ölçümü" \\#1: ığ İŞ' in body and "Rüzgâr 4 m/s.\nİniş yumuşak." in body
    assert f"![Photo 1](../../images/{entry.pk}/{image.pk}.webp)" in body
    assert "\r" not in markdown
    copied = export.files[f"images/{entry.pk}/{image.pk}.webp"]
    assert isinstance(copied, Photo) and copied.source.is_file()
    assert (export.entries, export.left_out, export.cleaned) == (1, 0, [])


@pytest.mark.parametrize(
    "title, expected",
    [
        ("Çığ Öşü İIı", "cig-osu-iii"),
        ("../../etc/passwd", "etc-passwd"),
        ("Тест ☃", ""),
        ("  a   b  ", "a-b"),
        ("word " * 30, "-".join(["word"] * 12)),
        ("x" * 200, "x" * 60),
    ],
)
def test_a_file_name_is_plain_ascii(title, expected):
    assert files.slug(title) == expected
    assert files.slug(title).isascii() and len(files.slug(title)) <= 60


def test_two_entries_of_one_day_and_title_have_their_own_files(make_entry):
    first, second = make_entry(title="☃"), make_entry(title="☃")
    paths = [p for p in build().files if p.startswith("log/")]
    assert paths == [f"log/2026/2026-12-05-{e.pk}.md" for e in (first, second)]


def test_a_title_cannot_break_out_of_the_data(make_entry):
    entry = make_entry(title="a: [b] \u2028 --- | \\ 'c' {d}", configuration="- x: &y *z")
    data = front_matter(next(text(build(), p) for p in build().files if p.startswith("log/")))
    assert data["title"] == entry.title and data["configuration"] == "- x: &y *z"


# --- only what somebody chose -----------------------------------------------------------------


def test_nothing_of_an_entry_that_is_not_included_leaves(make_entry, cap, photo, member):
    make_entry([(cap("fs"), "success")], title="Public")
    make_entry(
        [(cap("to"), "failed")],
        info=[("SECRET-key", "SECRET-value", "")],
        photos=[photo()],
        title="SECRET-title",
        text="SECRET-text",
        configuration="SECRET-config",
        in_export=False,
    )
    gone = make_entry([(cap("to"), "failed")], title="SECRET-deleted", photos=[photo()])
    log.delete_entry(member, gone.pk, "SECRET-reason")

    export = build()

    assert "SECRET" not in everything(export)
    assert [r["Capability"] for r in table(export, "test-results")] == ["fs"]
    assert not [p for p in export.files if p.startswith("images/")]
    assert (export.entries, export.left_out) == (1, 1)  # the deleted one is not counted


def test_a_deleted_photo_is_not_exported(make_entry, photo, member):
    entry = make_entry(photos=[photo(), photo("black")])
    first, second = entry.images.order_by("order")
    log.delete_image(member, entry.pk, first.pk, "Shows a face")
    export = build()
    assert [p for p in export.files if p.startswith("images/")] == [
        f"images/{entry.pk}/{second.pk}.webp"
    ]


def test_a_photo_missing_on_disk_stops_the_export(make_entry, photo, media):
    entry = make_entry(photos=[photo()])
    (media / entry.images.get().file).unlink()
    with pytest.raises(ExportError, match="is missing"):
        build()


# --- no person --------------------------------------------------------------------------------


# Every free text that may leave, and nothing else (docs/plans/milestone-6.md).
MAY_LEAVE = {
    ("logbook.logentry", "title"),
    ("logbook.logentry", "text"),
    ("logbook.logentry", "configuration"),
    ("logbook.inforow", "key"),
    ("logbook.inforow", "value"),
    ("logbook.inforow", "unit"),
    ("logbook.logimage", "alt"),
    ("logbook.measurementtype", "code"),
    ("logbook.measurementtype", "unit"),
    ("inventory.parttype", "name"),
    ("inventory.parttype", "manufacturer"),
    ("inventory.parttype", "revision"),
    ("progress.item", "text"),
}
TEAM_APPS = ("accounts", "account", "audit", "deadlines", "inventory", "logbook", "progress")


@pytest.fixture
def busy_site(make_entry, make_user, cap, mtype, photo, member, admin_user):
    """At least one row in every table that people fill in."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    from arch.models import Node

    entry = make_entry(
        [(cap("fs"), "success")],
        [(mtype("setup_time"), 400)],
        [("Wind", "4", "m/s")],
        [photo()],
    )
    log.update_entry(
        admin_user,
        entry.pk,
        {"date": entry.date, "type": "test", "title": "B", "in_export": True},
        [(cap("fs"), "success")],
        [(mtype("setup_time"), 400)],
        [("Wind", "4", "m/s")],
        "Why",
    )
    seeded = make_entry(title="Seeded")
    LogEntry.objects.filter(pk=seeded.pk).update(author=None, author_label="x")
    data = {"category": "battery", "name": "Pil", "manufacturer": "ACME", "make": "custom"}
    data |= {"revision": "B", "mass_g": "1250", "pa_node": Node.objects.get(key="p_bat")}
    data |= {"datasheet_url": "https://example.com/x", "notes": "n", "in_use": True}
    part = inventory.create_part_type(member, data | {"not_in_use_note": ""}, "Cells: 6S")
    inventory.add_unit(member, part.pk, status="on_aircraft", serial="s", notes="n")
    pdf = SimpleUploadedFile("a.pdf", b"%PDF-1.7\n%%EOF\n", content_type="application/pdf")
    inventory.add_document(member, part.pk, pdf, "Sheet", "official")
    inventory.add_photos(member, part.pk, [photo("red")])
    unused = inventory.create_part_type(
        member, data | {"name": "Old", "in_use": False, "not_in_use_note": "Burnt"}
    )
    step = progress.add_item(member, Phase.objects.live().first(), "Our step")
    progress.tick(member, step.pk)
    return {"part": part, "unused": unused, "step": step}


def test_no_other_text_of_the_database_leaves(busy_site):
    """Every text column of every row gets a marker of its own; only the columns above may
    show up. A new column that reaches the export by mistake fails here."""
    markers = {}
    for model in apps.get_models():
        if model._meta.app_label not in TEAM_APPS or model._meta.label_lower == "audit.auditevent":
            continue
        for column in model._meta.concrete_fields:
            if not isinstance(column, (CharField, TextField)) or column.choices:
                continue
            if column.name in ("file", "thumb", "sha256", "seed_key"):
                continue  # paths and hashes, checked below
            marker = f"mark{len(markers):03d}x"
            markers[marker] = (model._meta.label_lower, column.name)
            rows = model._base_manager.exclude(**{column.name: ""}).filter(
                **{f"{column.name}__isnull": False}
            )
            for number, pk in enumerate(rows.values_list("pk", flat=True)):
                value = f"{marker}{number}"[: column.max_length or 99]
                if column.name in ("email", "key"):
                    value = f"{value}@example.com" if column.name == "email" else value
                if column.name == "datasheet_url":
                    value = f"https://{value}"
                model._base_manager.filter(pk=pk).update(**{column.name: value})
    # A phase's and a measurement type's names come from us, not from people.
    allowed = MAY_LEAVE | {("progress.phase", "name"), ("progress.phase", "key")}
    allowed |= {("progress.item", "key")}

    export = build()

    said = everything(export)
    leaked = {column for marker, column in markers.items() if marker in said}
    assert leaked - allowed == set() and export.cleaned == []
    # The test sees something: the texts that should leave did.
    assert {("logbook.logentry", "text"), ("inventory.parttype", "name")} <= leaked
    assert ("accounts.user", "email") in markers.values()
    assert ("inventory.unit", "serial") in markers.values()
    for model in ("logbook.LogImage", "inventory.PartImage", "inventory.PartDocument"):
        for row in apps.get_model(model).objects.all():
            assert row.file not in said and row.sha256 not in said


def test_no_name_of_any_person_leaves(busy_site, member, admin_user):
    said = everything(build())
    for user in (member, admin_user):
        for value in (user.first_name, user.last_name, user.email, user.full_name):
            assert value and value not in said


def test_an_address_in_a_text_is_replaced_and_reported(make_entry, member):
    entry = make_entry(
        title="Mail ayşe.yılmaz@metu.edu.tr now",
        text="Ask x+y@gmail.com\nor <mailto:z@sub.example.org>. 6S@22.2V stays.",
        configuration="a@b.co",
        info=[("c@d.io", "e@f.gov", "g@h.net")],
    )
    data = {"category": "other", "name": "Shop s@shop.com", "make": "cots", "in_use": True}
    inventory.create_part_type(member, data)
    phase = Phase.objects.live().first()
    progress.add_item(member, phase, "Write to t@team.org")

    export = build()

    said = everything(export)
    assert files.EMAIL.findall(said) == [] and "6S@22.2V stays" in said
    path = f"log/2026/2026-12-05-mail-e-mail-removed-now-{entry.pk}.md"
    assert export.cleaned == [path, "data/inventory.csv", "data/progress.csv"]
    assert front_matter(text(export, path))["title"] == "Mail [e-mail removed] now"


# --- the tables -------------------------------------------------------------------------------


def test_the_tables(busy_site, make_entry, cap):
    make_entry([(cap("to"), "failed")], title="=1+1", configuration="-2", date=date(2026, 12, 1))
    export = build()

    results = table(export, "test-results")
    assert [(r["Date"], r["Title"], r["Configuration"], r["Result"]) for r in results] == [
        ("2026-12-01", "'=1+1", "'-2", "failed"),
        ("2026-12-05", "B", "", "success"),
    ]
    part, unused = table(export, "inventory")
    assert (part["Name"], part["Element"], part["Units: On aircraft"]) == ("Pil", "p_bat", "1")
    assert (part["Mass per unit (g)"], part["In use"], unused["In use"]) == ("1250", "yes", "no")
    assert "Burnt" not in str(unused)
    assert [r["Part"] for r in table(export, "components")] == ["Pil"]
    step = next(r for r in table(export, "progress") if r["Text"] == "Our step")
    today = timezone.localdate().isoformat()
    assert (step["Done"], step["Done on"], step["Added by the team"]) == ("yes", today, "yes")


# --- the same data, the same files ------------------------------------------------------------


def test_the_same_data_gives_the_same_bytes(busy_site):
    first, second = build(), build()
    assert first.files == second.files and list(first.files) == list(second.files)


def test_seeing_or_saving_without_a_change_changes_nothing(make_entry, member):
    entry = make_entry()
    before = build().files
    LogEntry.objects.filter(pk=entry.pk).update(updated_at=timezone.now())
    assert build().files == before


def test_an_edit_keeps_the_file_and_a_new_title_or_date_moves_it(make_entry, member):
    entry = make_entry()
    data = {"date": entry.date, "type": "decision", "title": entry.title, "in_export": True}
    old = files.entry_path(entry, entry.title)

    log.update_entry(member, entry.pk, data | {"text": "New text"})
    assert "New text" in text(build(), old)

    log.update_entry(member, entry.pk, data | {"title": "Yeni", "date": date(2025, 1, 2)})
    paths = [p for p in build().files if p.startswith("log/")]
    assert paths == [f"log/2025/2025-01-02-yeni-{entry.pk}.md"]

    log.update_entry(member, entry.pk, data | {"in_export": False})
    assert [p for p in build().files if p.startswith("log/")] == []


def test_the_real_seed_and_model_export_without_an_entry(model):
    from logbook import seed

    state = MODEL_FILE.with_name("seed_state.json").read_text(encoding="utf-8")
    seed.apply(json.loads(state)["log"])
    export = build()
    assert export.entries == 0 and export.left_out == LogEntry.objects.count() > 0
    assert not [p for p in export.files if p.startswith(("log/", "images/"))]
