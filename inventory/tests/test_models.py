"""The inventory's tables hold their own rules. Every constraint of the app is broken here
once, straight through the ORM, so the same file proves them on SQLite and on PostgreSQL
(run the suite with DATABASE_URL set to a PostgreSQL server)."""

import itertools
from decimal import Decimal

import pytest
from django.apps import apps
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from inventory.models import PartDocument, PartImage, PartType, SpecRow, Unit

SHA = "ab" * 32
_numbers = itertools.count(1)


def _stem(folder):
    return f"{folder}/2026/12/{next(_numbers):032x}"


class Rows:
    """Valid rows, made without the services; change what the test is about."""

    def __init__(self, user):
        self.user = user

    def part(self, **fields):
        base = {"category": "motor", "name": f"Part {next(_numbers)}"}
        return PartType.objects.create(**{**base, **fields})

    def spec(self, part=None, **fields):
        return SpecRow.objects.create(
            **{"part_type": part or self.part(), "order": 0, "key": "KV", **fields}
        )

    def unit(self, part=None, **fields):
        base = {"part_type": part or self.part(), "label": f"#{next(_numbers)}"}
        return Unit.objects.create(**{**base, **fields})

    def image(self, part=None, **fields):
        stem = _stem("parts")
        base = {
            "part_type": part or self.part(),
            "file": f"{stem}.webp",
            "thumb": f"{stem}_t.webp",
            "width": 1600,
            "height": 1,
            "bytes": 1,
            "sha256": SHA,
            "uploaded_by": self.user,
        }
        return PartImage.objects.create(**{**base, **fields})

    def document(self, part=None, **fields):
        base = {
            "part_type": part or self.part(),
            "title": "Datasheet",
            "source": "official",
            "file": f"{_stem('documents')}.pdf",
            "original_name": "datasheet.pdf",
            "bytes": 1,
            "sha256": SHA,
            "uploaded_by": self.user,
        }
        return PartDocument.objects.create(**{**base, **fields})

    def deleted(self, **changes):
        return {
            "deleted_at": timezone.now(),
            "deleted_by": self.user,
            "delete_reason": "Duplicate",
            **changes,
        }


@pytest.fixture
def rows(member):
    return Rows(member)


def twice(make, *variants):
    """Make one row after the other on the same part: the last one must be refused."""

    def run(rows):
        part = rows.part()
        for fields in variants:
            getattr(rows, make)(part, **fields)

    return run


BROKEN = {
    # part types
    "inventory_part_name_not_blank": [lambda r: r.part(name="   "), lambda r: r.part(name="")],
    "inventory_part_category_valid": [lambda r: r.part(category="engine")],
    "inventory_part_make_valid": [lambda r: r.part(make="found")],
    "inventory_part_revision_is_custom": [lambda r: r.part(make="cots", revision="B")],
    "inventory_part_mass_range": [
        lambda r: r.part(mass_g=Decimal("0")),
        lambda r: r.part(mass_g=Decimal("-0.1")),
        lambda r: r.part(mass_g=Decimal("100000")),
    ],
    "inventory_part_datasheet_https": [
        lambda r: r.part(datasheet_url="http://example.com"),
        lambda r: r.part(datasheet_url="HTTPS://example.com"),
        lambda r: r.part(datasheet_url="javascript:alert(1)//https://"),
        lambda r: r.part(datasheet_url=" https://example.com"),
    ],
    "inventory_part_not_in_use_says_why": [
        lambda r: r.part(in_use=False),
        lambda r: r.part(in_use=False, not_in_use_note="  "),
    ],
    "inventory_part_in_use_has_no_note": [
        lambda r: r.part(in_use=True, not_in_use_note="Too heavy")
    ],
    "inventory_part_name_live": [
        lambda r: (r.part(name="Cube Orange+"), r.part(name="CUBE orange+")),
        lambda r: (
            r.part(name="Wing", make="custom", revision="B"),
            r.part(name="wing", make="custom", revision="B"),
        ),
    ],
    "inventory_parttype_delete_is_complete": [
        lambda r: r.part(deleted_at=timezone.now()),
        lambda r: r.part(**r.deleted(delete_reason="  ")),
        lambda r: r.part(**r.deleted(deleted_by=None)),
    ],
    # specs
    "inventory_spec_order": [twice("spec", {"key": "KV"}, {"key": "Poles"})],
    "inventory_spec_key_not_blank": [lambda r: r.spec(key=" ")],
    # units
    "inventory_unit_label_not_blank": [lambda r: r.unit(label=" ")],
    "inventory_unit_status_valid": [lambda r: r.unit(status="stock")],
    "inventory_unit_label_live": [twice("unit", {"label": "Left"}, {"label": "LEFT"})],
    "inventory_unit_serial_live": [
        twice("unit", {"serial": "ab12"}, {"serial": "AB12"}),
    ],
    "inventory_unit_delete_is_complete": [lambda r: r.unit(**r.deleted(delete_reason=""))],
    # photos
    "inventory_partimage_file_path": [
        lambda r: r.image(file="../../etc/passwd"),
        lambda r: r.image(file=f"documents/2026/12/{'a' * 32}.webp"),
        lambda r: r.image(file=f"parts/2026/12/{'a' * 32}.webp\n"),
    ],
    "inventory_partimage_thumb_path": [
        lambda r: r.image(thumb=f"parts/2026/12/{'a' * 32}.webp"),
    ],
    "inventory_partimage_dimensions": [
        lambda r: r.image(width=0),
        lambda r: r.image(height=0),
        lambda r: r.image(width=1601),
        lambda r: r.image(height=1601),
    ],
    "inventory_partimage_has_bytes": [lambda r: r.image(bytes=0)],
    "inventory_partimage_sha256": [lambda r: r.image(sha256="abc"), lambda r: r.image(sha256="")],
    "inventory_partimage_order_live": [twice("image", {"order": 1}, {"order": 1})],
    "inventory_partimage_delete_is_complete": [lambda r: r.image(**r.deleted(deleted_by=None))],
    # documents
    "inventory_document_title_not_blank": [lambda r: r.document(title=" ")],
    "inventory_document_name_not_blank": [lambda r: r.document(original_name=" ")],
    "inventory_document_source_valid": [lambda r: r.document(source="wiki")],
    "inventory_document_file_path": [
        lambda r: r.document(file="documents/2026/12/datasheet.pdf"),
        lambda r: r.document(file=f"documents/2026/12/{'a' * 32}.html"),
        lambda r: r.document(file=f"documents/2026/12/{'A' * 32}.pdf"),
        lambda r: r.document(file=f"documents/2026/12/{'a' * 32}.pdf\n"),
        lambda r: r.document(file=f"x/documents/2026/12/{'a' * 32}.pdf"),
        lambda r: r.document(file=f"documents/٢٠٢٦/12/{'a' * 32}.pdf"),
    ],
    "inventory_document_has_bytes": [lambda r: r.document(bytes=0)],
    "inventory_document_sha256": [lambda r: r.document(sha256="AB" * 32)],
    "inventory_partdocument_delete_is_complete": [
        lambda r: r.document(**r.deleted(delete_reason=" "))
    ],
}


@pytest.mark.parametrize(
    ("name", "write"),
    [
        pytest.param(name, write, id=f"{name}-{n}")
        for name in BROKEN
        for n, write in enumerate(BROKEN[name])
    ],
)
def test_the_database_refuses_a_wrong_row(rows, name, write):
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        write(rows)

    message = str(caught.value)
    # SQLite names the columns, not the constraint, for a plain unique constraint.
    plain_unique = connection.vendor == "sqlite" and "UNIQUE constraint failed" in message
    assert name in message or plain_unique


def test_every_constraint_of_the_app_is_tested():
    names = {
        constraint.name
        for model in apps.get_app_config("inventory").get_models()
        for constraint in model._meta.constraints
    }

    assert names == set(BROKEN)


def test_valid_rows_are_accepted(rows):
    part = rows.part(
        mass_g=Decimal("99999.9"),
        make="custom",
        revision="B",
        datasheet_url="https://example.com",
        in_use=False,
        not_in_use_note="Too heavy",
    )
    rows.spec(part)
    rows.unit(part)
    rows.image(part, width=1, height=1600)
    rows.document(part)
    rows.document(part)  # several documents per part

    assert part.documents.count() == 2


def test_a_deleted_row_frees_its_name_label_serial_and_place(rows):
    rows.part(name="Cube Orange+", **rows.deleted())
    part = rows.part(name="Cube Orange+")
    rows.unit(part, label="#1", serial="AB12", **rows.deleted())
    rows.unit(part, label="#1", serial="AB12")
    rows.image(part, order=0, **rows.deleted())
    rows.image(part, order=0)


def test_units_without_a_serial_do_not_clash(rows):
    part = rows.part()
    rows.unit(part)
    rows.unit(part)

    assert part.units.count() == 2


def test_the_same_name_in_another_revision_is_another_part(rows):
    rows.part(name="Wing", make="custom", revision="A")
    rows.part(name="Wing", make="custom", revision="B")


def test_two_rows_never_share_a_file(rows):
    path = f"documents/2026/12/{'c' * 32}.pdf"
    rows.document(file=path)

    with pytest.raises(IntegrityError), transaction.atomic():
        rows.document(file=path)
