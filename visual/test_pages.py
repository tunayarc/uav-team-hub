"""Every page at 390 and 1440 px, in light and dark, against committed baselines;
the Architecture page also at 1280, 1536, 1691, 1920 and 2560 px (DESIGN.md §4).

Run: `pytest visual` (after `playwright install chromium`). A changed page
fails with the actual, expected and diff images in visual/snapshot_failures/.
When the change is intended, update the baselines with
`pytest visual --update-snapshots`, look at every updated image, and commit them.
"""

import re
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import pytest

pytest.importorskip("pytest_playwright_visual_snapshot")

from allauth.account.models import EmailAddress  # noqa: E402
from django.conf import settings  # noqa: E402
from django.contrib.staticfiles import finders  # noqa: E402
from django.test import Client  # noqa: E402

from accounts import services as people  # noqa: E402
from accounts.models import Role, User  # noqa: E402
from audit.models import AuditEvent  # noqa: E402
from core import csp  # noqa: E402
from deadlines import services as calendar  # noqa: E402
from deadlines.models import Deadline, Kind  # noqa: E402

from . import photos  # noqa: E402
from .conftest import NOW  # noqa: E402

VIEWPORTS = {"phone": (390, 844), "desktop": (1440, 900)}
# DESIGN.md §4: a small laptop, a 1920 screen at 125 %, a laptop at 1691 px (scaled),
# a 1920 screen at 100 %, and a 2560 screen. 1440 is the "desktop" viewport above.
WIDE = {
    "w1280": (1280, 800),
    "w1536": (1536, 864),
    "w1691": (1691, 1000),
    "w1920": (1920, 1080),
    "w2560": (2560, 1440),
}
WIDE_PAGES = ("architecture",)
# Desktop widths every page is checked at: the page fills the window at each of them.
DESKTOP_WIDTHS = (1280, 1440, 1536, 1691, 1920, 2560)
# The Architecture rail stands beside the diagram once the content area fits a 1000 px diagram
# (13 px labels): 232 px sidebar + 96 px padding + 1416 px content = 1744 px.
TWO_COLUMNS_FROM = 1744
THEMES = ("light", "dark")


def _at(day: int, hour: int, minute: int) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


MODEL_FILE = Path(settings.BASE_DIR) / "data" / "model.json"
SEED_FILE = Path(settings.BASE_DIR) / "data" / "seed_state.json"
RULES_FILE = Path(settings.BASE_DIR) / "data" / "rules" / "2026-v7.json"


@dataclass
class Scene:
    admin: User
    pending: User
    deniz: User
    merged_event: AuditEvent


def _person(first, last, *, role=Role.MEMBER, approved=True, subteam="", dept="EEE"):
    email = f"{first}.{last}@metu.edu.tr".lower().translate(str.maketrans("ıöüşçğ", "iouscg"))
    user = User.objects.create_user(
        email,
        "correct-horse-battery-9",
        first_name=first,
        last_name=last,
        department=dept,
        subteam=subteam,
        role=role,
        date_joined=datetime(2026, 11, 28, 9, 15, tzinfo=UTC),
        approved_at=datetime(2026, 11, 28, 10, 0, tzinfo=UTC) if approved else None,
    )
    EmailAddress.objects.create(user=user, email=email, verified=True, primary=True)
    return user


@pytest.fixture
def scene(clock, db) -> Scene:
    """A small team with a week of history, written through the services."""
    clock.at = datetime(2026, 11, 28, 9, 0, tzinfo=UTC)
    admin = _person("Tunay", "Arıcı", role=Role.ADMIN, subteam="avionics")
    emre = _person("Emre", "Aydın", subteam="avionics", dept="CNG")
    ayse = _person("Ayşe", "Yılmaz", subteam="aerodynamics", dept="ASE")
    waiting = {
        name: _person(*name.split(), role=Role.VIEWER, approved=False, dept=dept)
        for name, dept in [
            ("Elif Demir", "SNG"),
            ("Can Yıldız", "CNG"),
            ("Selin Öztürk", "MECH"),
            ("Deniz Koç", "EEE"),
            ("Burak Şahin", "MECH"),
        ]
    }

    clock.at = _at(1, 8, 5)
    for name, subteam in [("Elif Demir", "software"), ("Can Yıldız", "software")]:
        people.approve_user(admin, waiting[name].pk, Role.MEMBER)
        people.set_subteam(admin, waiting[name].pk, subteam)
    clock.at = _at(1, 8, 9)
    people.approve_user(admin, waiting["Selin Öztürk"].pk, Role.MEMBER)
    people.set_subteam(admin, waiting["Selin Öztürk"].pk, "structures")

    clock.at = _at(4, 14, 30)
    deniz = waiting["Deniz Koç"]
    people.approve_user(admin, deniz.pk, Role.MEMBER)
    clock.at = _at(4, 14, 31)
    people.set_subteam(admin, deniz.pk, "software")
    merged_event = AuditEvent.objects.latest("pk")
    clock.at = _at(4, 14, 40)
    people.change_role(
        admin, emre.pk, Role.ADMIN, "Leads avionics from January; needs to edit the calendar"
    )

    clock.at = _at(5, 9, 12)
    people.deactivate_user(admin, ayse.pk, "Left the team for an exchange semester")
    clock.at = _at(5, 16, 2)
    calendar.create_deadline(
        admin,
        {
            "name": "Wing spar load test",
            "kind": Kind.TEAM,
            "start_date": date(2027, 1, 9),
            "time": time(10, 0),
            "note": "Static test to 3 g in the workshop.",
        },
    )
    clock.at = _at(5, 16, 20)
    first_official = Deadline.objects.live().filter(kind=Kind.OFFICIAL).order_by("start_date")[0]
    calendar.update_deadline(admin, first_official.pk, {"time": time(23, 59)})

    clock.at = NOW
    return Scene(admin, waiting["Burak Şahin"], deniz, merged_event)


@pytest.fixture
def model(scene, clock):
    """The real model and the prototype's ticks, a few owners, and a tick by a person."""
    from arch import importer
    from arch import services as arch
    from arch.models import Edge, Node
    from progress import seed
    from progress import services as rail
    from progress.models import Item
    from rules import importer as rule_importer
    from rules import services as rules

    clock.at = _at(2, 10, 0)
    data, sha = importer.load(MODEL_FILE)
    importer.apply(data, actor=scene.admin, file_sha256=sha)
    state = seed.load(SEED_FILE)
    seed.apply({**state, "log": []})
    rulebook, sha = rule_importer.load(RULES_FILE)
    draft = rule_importer.import_rules(scene.admin, rulebook, file_sha256=sha).version
    rules.activate_version(scene.admin, draft.pk, "The season starts")
    clock.at = _at(5, 11, 0)  # the seed's log has entries of this day, and none may be later
    seed.apply({"log": state["log"]})
    emre = User.objects.get(first_name="Emre")
    deniz = User.objects.get(pk=scene.deniz.pk)  # the scene's copy predates approval
    owners = [
        ("det", "software", deniz),
        ("cam", "software", None),
        ("p_fc", "avionics", emre),
    ]
    for key, subteam, person in owners:
        arch.set_node_owner(scene.admin, Node.objects.get(key=key), subteam, person)
    edge = Edge.objects.get(layer__key="pa", source__key="p_cam", target__key="p_jet")
    arch.set_edge_owner(scene.admin, edge, "software", deniz)
    clock.at = _at(5, 15, 40)
    step = Item.objects.live().filter(node__key="det", checked_at__isnull=True).first()
    rail.tick(deniz, step.pk)
    clock.at = NOW


@pytest.fixture
def logged(model, scene, clock, media):
    """Four test entries on top of the seed log: results, a measurement, photos, a Turkish text,
    one edited by an admin with a reason, one deleted."""
    from arch.models import Capability
    from logbook import services as log
    from logbook.models import MeasurementType

    deniz = User.objects.get(pk=scene.deniz.pk)
    cap = {c.key: c for c in Capability.objects.all()}
    kind = {k.code: k for k in MeasurementType.objects.all()}

    def data(day, title, text="", **extra):
        base = {"date": date(2026, 12, day), "type": "test", "title": title, "text": text}
        return {**base, **extra}

    clock.at = _at(3, 14, 0)
    log.create_entry(
        deniz,
        data(1, "Failsafe bench test", "Cut the RC link; the aircraft entered return mode."),
        [(cap["fs"], "success")],
        [(kind["failsafe_reaction"], "3.2")],
        [("Battery", "4S 5200", "mAh")],
        photos=[photos.upload(photos.field), photos.upload(photos.flight_controller)],
    )
    clock.at = _at(4, 9, 30)
    log.create_entry(
        deniz,
        data(3, "Failsafe, second run", configuration="airframe Rev B"),
        [(cap["fs"], "success"), (cap["land"], "partial")],
        [(kind["failsafe_reaction"], "4.1")],
        [],
    )
    clock.at = _at(5, 8, 15)
    wind = data(4, "Kalkış denemesi", "Rüzgar nedeniyle yarım kaldı; ikinci denemede sorun yoktu.")
    turkish = log.create_entry(deniz, wind, [(cap["to"], "failed")], [], [])
    clock.at = _at(5, 10, 0)
    log.update_entry(
        scene.admin,
        turkish.pk,
        {**wind, "title": "Kalkış denemesi (rüzgarlı)"},
        [(cap["to"], "failed")],
        [],
        [],
        "Added the wind to the title",
    )
    clock.at = _at(5, 11, 30)
    twice = {**data(5, "Logged twice"), "type": "decision"}  # a test would need a result (D61)
    gone = log.create_entry(deniz, twice, [], [], [])
    log.delete_entry(deniz, gone.pk, "Duplicate of the failsafe test")
    clock.at = NOW


@pytest.fixture
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def equipped(model, scene, clock, media):
    """The seed's parts put to work: a weighed battery with three units in different places,
    photos and documents; a part on the aircraft nobody weighed yet; an own design; a part
    that is not in use."""
    from arch.models import Node
    from inventory import services as inventory
    from inventory.models import PartType

    deniz = User.objects.get(pk=scene.deniz.pk)

    def part(key):
        return PartType.objects.get(seed_key=key)

    def weigh(key, mass, **extra):
        row = part(key)
        names = ["category", "name", "manufacturer", "make", "revision", "pa_node"]
        names += ["datasheet_url", "notes", "in_use"]
        data = {name: getattr(row, name) for name in names}
        specs = "\n".join(f"{s.key}: {s.value}" for s in row.specs.all())
        inventory.update_part_type(deniz, row.pk, {**data, "mass_g": mass, **extra}, specs)

    def move(key, label, status, reason=""):
        row = part(key)
        inventory.move_unit(deniz, row.pk, row.units.get(label=label).pk, status, reason)

    clock.at = _at(3, 9, 20)
    for key, mass in [("i1", "73"), ("i3", "176.5"), ("i4", "243"), ("i5", "79"), ("i6", "1248")]:
        weigh(key, mass)
    move("i1", "#1", "on_aircraft")
    move("i2", "#1", "on_aircraft")
    move("i4", "#1", "on_aircraft")
    move("i5", "#1", "on_aircraft")
    move("i8", "#1", "ground", "Bench receiver for the failsafe tests")

    clock.at = _at(3, 15, 5)
    battery = part("i6")
    first = battery.units.get(label="#1")
    inventory.update_unit(
        deniz, battery.pk, first.pk, "#1", "LP-2611-0043", "Burnt-looking mark on the label", "31"
    )
    move("i6", "#1", "faulty", "One cell 0.3 V below the others after charging")
    inventory.add_unit(deniz, battery.pk, "", "on_aircraft", "LP-2611-0044", "", "12")
    inventory.add_unit(deniz, battery.pk, "", "spare", "", "Kapasite testi yapılacak", "0")

    clock.at = _at(4, 11, 45)
    shots = [photos.battery, photos.battery_label]
    inventory.add_photos(deniz, battery.pk, [photos.upload(shot) for shot in shots])
    inventory.add_photos(deniz, part("i4").pk, [photos.upload(photos.motor)])
    inventory.add_photos(deniz, part("i1").pk, [photos.upload(photos.flight_controller)])
    for name, title, source, size in [
        ("leopard-6s-10000.pdf", "Leopard Power 6S 10000 mAh, retailer sheet", "official", 412),
        ("6s-capacity-test.pdf", "Kapasite ve iç direnç ölçümleri", "compiled", 1290),
    ]:
        document = photos.pdf(name, title, size)
        inventory.add_document(deniz, battery.pk, document, title, source)

    clock.at = _at(5, 13, 10)
    airframe = {"category": "airframe", "name": "Centre wing segment", "make": "custom"}
    wing = inventory.create_part_type(
        deniz,
        {**airframe, "revision": "B", "mass_g": "612.5", "manufacturer": "Our team"},
        "Span: 800 mm\nSpar: carbon tube, 16 mm",
    )
    inventory.add_unit(deniz, wing.pk, "", "on_aircraft")
    old = {"category": "fc", "name": "Pixhawk 2.4.8", "mass_g": "38", "in_use": False}
    inventory.create_part_type(
        deniz,
        {
            **old,
            "not_in_use_note": "Replaced by the Cube Orange+",
            "pa_node": Node.objects.get(key="p_fc"),
        },
    )
    clock.at = NOW


LOGGED_PAGES = {"log", "log-filtered", "log-entry", "log-photos", "analysis"}

# Pages that show parts at work: photos, documents, units in every kind of place.
EQUIPPED_PAGES = {
    "architecture-sa",
    "architecture-pa",
    "inventory",
    "inventory-filtered",
    "inventory-over",
    "inventory-part",
    "inventory-unweighed",
    "inventory-edit",
    "components",
}

# Pages that show the system model: their scene imports it.
MODEL_PAGES = {
    "architecture",
    "architecture-sa",
    "architecture-la-node",
    "architecture-pa",
    "architecture-me",
    "glossary",
    "log",
    "log-filtered",
    "log-new",
    "log-new-test",
    "log-entry",
    "log-photos",
    "analysis",
    "inventory",
    "inventory-filtered",
    "inventory-over",
    "inventory-part",
    "inventory-new",
    "inventory-edit",
    "components",
    "rules",
    "rules-one",
    "rules-five",
    "rules-rule",
    "rules-rule-confirm",
    "rules-rule-correct",
    "rules-rule-corrected",
    "rules-versions",
    "rules-version",
    "rules-version-new",
    "rules-diff",
    "rules-activate",
    "rules-edit",
    "rules-edit-active",
    "score",
    "score-estimates",
    "score-over",
    "score-compare",
    "score-scenario",
    "score-new",
    "score-field-open",
}

# Page name -> (who is signed in, address). Every GET page of the app.
PAGES = {
    "architecture": ("admin", "/"),
    "architecture-sa": ("admin", "/?layer=sa"),
    "architecture-la-node": ("admin", "/?layer=la&node=det"),
    "architecture-pa": ("admin", "/?layer=pa"),
    "architecture-me": ("member", "/?layer=la&owner=me"),
    "log": ("admin", "/log/"),
    "log-filtered": ("admin", "/log/?lang=tr"),
    "log-entry": ("admin", lambda s: f"/log/?open={_seed_entry_pk()}"),
    "log-photos": ("admin", lambda s: f"/log/?open={_photo_entry_pk()}"),
    "log-new": ("admin", "/log/new/"),
    "log-new-test": ("admin", "/log/new/?type=test&capability=fs"),
    "analysis": ("admin", "/analysis/"),
    "inventory": ("admin", "/inventory/"),
    "inventory-filtered": ("admin", "/inventory/?category=battery"),
    "inventory-over": ("admin", lambda s: _overweight(s, "/inventory/?status=on_aircraft")),
    "inventory-part": ("admin", lambda s: f"/inventory/{_seed_part_pk()}/"),
    "inventory-unweighed": ("admin", lambda s: f"/inventory/{_seed_part_pk('i2')}/"),
    "inventory-new": ("admin", "/inventory/new/"),
    "inventory-edit": ("admin", lambda s: f"/inventory/{_seed_part_pk()}/edit/"),
    "components": ("admin", "/inventory/components/"),
    "rules": ("admin", "/rules/"),
    "rules-one": ("admin", lambda s: _alerts(s, 1, "/rules/")),
    "rules-five": ("admin", lambda s: _alerts(s, 5, "/rules/")),
    "rules-rule": ("admin", lambda s: _alerts(s, 1, _rule_path("mass-limit"))),
    "rules-rule-confirm": ("member", lambda s: _confirmed(s, "team-size", "helmets")),
    "rules-rule-correct": ("admin", lambda s: _refiled(s)),
    "rules-rule-corrected": ("admin", lambda s: _corrected(s)),
    "rules-versions": ("admin", lambda s: _draft(s, "/rules/versions/")),
    "rules-version": ("admin", lambda s: _draft(s, "/rules/versions/{new}/")),
    "rules-version-new": ("admin", lambda s: _draft(s, "/rules/versions/{old}/copy/")),
    "rules-diff": ("admin", lambda s: _draft(s, "/rules/versions/{old}/{new}/")),
    "rules-activate": ("admin", lambda s: _draft(s, "/rules/versions/{new}/activate/", alerts=5)),
    "rules-edit": ("admin", lambda s: _draft(s, "/rules/{new}/mass-limit/edit/")),
    "rules-edit-active": ("admin", lambda s: _draft(s, "/rules/{old}/single-camera/edit/")),
    "score": ("admin", "/score/"),
    "score-estimates": ("member", lambda s: _estimates(s, "/score/?values=1")),
    "score-over": ("admin", lambda s: _estimates(s, "/score/", mass="2320")),
    "score-compare": ("member", lambda s: _compared(s)),
    "score-scenario": ("member", lambda s: f"/score/scenarios/{_scenario(s).pk}/"),
    "score-new": ("member", lambda s: _estimates(s, "/score/scenarios/new/")),
    "score-field": ("admin", "/score/field/"),
    "score-field-open": ("admin", "/score/field/?open=drop_4x4"),
    "glossary": ("admin", "/glossary/"),
    "search": ("admin", "/search/?q=deniz"),
    "calendar": ("admin", "/calendar/"),
    "team": ("admin", "/team/"),
    "person": ("admin", lambda s: f"/people/{s.deniz.pk}/"),
    "activity": ("admin", "/activity/"),
    "activity-event": ("admin", lambda s: f"/activity/{s.merged_event.pk}/"),
    "team-member-view": ("member", "/team/"),
    "awaiting-approval": ("pending", "/accounts/awaiting-approval/"),
    "password-change": ("admin", "/accounts/password/change/"),
    "login": (None, "/accounts/login/"),
    "signup": (None, "/accounts/signup/"),
    "verification-sent": (None, "/accounts/confirm-email/"),
    "account-inactive": (None, "/accounts/inactive/"),
    "error-form": (None, "/accounts/login/"),
    "error-not-found": ("admin", "/no-such-page/"),
    "error-server": (None, "/accounts/login/"),
}

# Pages that are the answer to something that went wrong: how to get it, and its status.
ERROR_PAGES = {"error-form": 403, "error-not-found": 404, "error-server": 500}


def _seed_entry_pk() -> int:
    from logbook.models import LogEntry

    return LogEntry.objects.get(seed_key="l1").pk


def _photo_entry_pk() -> int:
    from logbook.models import LogEntry

    return LogEntry.objects.get(title="Failsafe bench test").pk


def _seed_part_pk(key: str = "i6") -> int:
    from inventory.models import PartType

    return PartType.objects.get(seed_key=key).pk


def _overweight(scene: Scene, path: str) -> str:
    """One heavy part more, so the mass on the aircraft passes the limit."""
    from inventory import services as inventory

    data = {"category": "airframe", "name": "Fuselage segment", "make": "custom"}
    data |= {"revision": "A", "mass_g": "2140"}
    part = inventory.create_part_type(scene.admin, data)
    inventory.add_unit(scene.admin, part.pk, "", "on_aircraft")
    return path


def _alerts(scene: Scene, count: int, path: str) -> str:
    """The first `count` of the five checks that raise the banner, broken by test data."""
    from inventory import services as inventory
    from logbook import services as log
    from logbook.models import MeasurementType

    def fit(category, name, mass):
        data = {"category": category, "name": name, "make": "cots", "mass_g": mass}
        part = inventory.create_part_type(scene.admin, data)
        inventory.add_unit(scene.admin, part.pk, "", "on_aircraft")

    def measure(code, value, title):
        from arch.models import Capability

        entry = {"date": date(2026, 12, 5), "type": "test", "title": title}
        zero = Capability.objects.get(key="zero")
        rows = [(MeasurementType.objects.get(code=code), value)]
        log.create_entry(scene.admin, entry, [(zero, "success")], rows)

    if count >= 5:
        calendar.create_deadline(
            scene.admin,
            {
                "name": "Technical inspection",
                "kind": Kind.TEAM,
                "start_date": date(2026, 12, 1),
                "is_inspection": True,
            },
        )
    fit("airframe", "Fuselage segment", "4120")
    if count >= 5:
        fit("camera", "Survey camera", "62")
        fit("camera", "Nose camera", "18")
        measure("failsafe_reaction", "6.2", "Failsafe timing")
        measure("power_cut_time", "2.8", "Power switch timing")
        fit("motor", "Spare-box motor", "190")
    return path


def _estimates(scene: Scene, path: str, **changes) -> str:
    """Invented values, for the test database only."""
    from score import services as score

    values = {"box": "50", "setup1": "160", "setup2": "200", "mass": "1600", "payload": "1800"}
    values |= {"time1": "80", "time2": "200", "drop_4x4": "1", "drop_2x2": "2", "video": "8"}
    values |= {"autonomous": "1", **changes}
    for quantity, value in values.items():
        score.set_estimate(scene.deniz, quantity, value)
    return path


def _scenario(scene: Scene, name: str = "Rev B, March", **changes):
    """A saved scenario of invented values."""
    from score import page, scenarios, services
    from score.values import own_values

    _estimates(scene, "", **changes)
    ours = scenarios.from_current(own_values(date(2026, 12, 5)))
    field = scenarios.from_preset(page.base_values(), "typical")
    version = _active_version()
    return services.save_scenario(scene.deniz, name, "Bigger payload bay.", version.pk, ours, field)


def _active_version():
    from rules import services

    return services.active_version()


def _flight(scene: Scene, title: str, results: dict, **measured):
    from arch.models import Capability
    from logbook import services as log
    from logbook.models import MeasurementType

    data = {"date": date(2026, 12, 4), "type": "test", "title": title, "is_flight": True}
    pairs = [(Capability.objects.get(key=key), result) for key, result in results.items()]
    rows = [(MeasurementType.objects.get(code=code), value) for code, value in measured.items()]
    author = User.objects.get(pk=scene.deniz.pk)  # the scene's copy predates the approval
    return log.create_entry(author, data, pairs, rows)


def _compared(scene: Scene) -> str:
    """Two flights and two scenarios side by side."""
    first = _scenario(scene)
    second = _scenario(scene, "Smaller box", box="30", payload="1600")
    done = {"f8": "success", "to": "success", "land": "success", "det": "success"}
    measured = {"task2_time": "210", "setup_time": "190"}
    measured |= {"drop_error_4x4": "1.5", "drop_error_2x2": "2.5"}
    good = _flight(scene, "Task 2 rehearsal", done, **measured)
    bare = _flight(scene, "Short Task 1 run", {"fs": "success"}, task1_time="90")
    shown = [f"s{first.pk}", f"s{second.pk}", f"f{good.pk}", f"f{bare.pk}"]
    return "/score/compare/?" + "&".join(f"show={key}" for key in shown)


def _rule_path(code: str) -> str:
    from rules.models import Rule

    rule = Rule.objects.get(code=code, version__status="active")
    return f"/rules/{rule.version_id}/{code}/"


def _confirmed(scene: Scene, shown: str, other: str) -> str:
    """A rule confirmed, withdrawn and confirmed again."""
    from rules import confirmations
    from rules.models import Rule

    rule = Rule.objects.get(code=shown, version__status="active")
    first = confirmations.confirm(scene.deniz, rule.pk, "Eight names in the application.")
    confirmations.withdraw(scene.deniz, rule.pk, first.pk, "A member joined")
    confirmations.confirm(scene.deniz, rule.pk, "Nine people, counted on the roster.")
    return _rule_path(shown)


def _refiled(scene: Scene) -> str:
    """Two cameras, then one filed as a sensor: the alert an admin can close."""
    from inventory import services as inventory

    parts = []
    for name in ("Survey camera", "Optical flow sensor"):
        data = {"category": "camera", "name": name, "make": "cots", "mass_g": "20"}
        part = inventory.create_part_type(scene.admin, data)
        inventory.add_unit(scene.admin, part.pk, "", "on_aircraft")
        parts.append((part, data))
    part, data = parts[1]
    inventory.update_part_type(scene.admin, part.pk, {**data, "category": "other", "in_use": True})
    return _rule_path("single-camera")


def _save_rule(scene: Scene, version, code: str, reason: str = "", **changes) -> None:
    from rules import diff, versions

    row = diff.snapshots(version)[code]
    if "limit" in changes:
        changes["checks"] = [{**row["checks"][0], "limit": changes.pop("limit")}]
    seen = diff.rule_seen(version, row)
    row = {**row, **changes}
    versions.save_rule(scene.admin, version.pk, code, row, seen=seen, reason=reason)


def _corrected(scene: Scene) -> str:
    """A rule of the active version that an admin put right."""
    from rules import services

    version = services.active_version()
    _save_rule(scene, version, "team-size", "The page was misread", page=12)
    return _rule_path("team-size")


def _draft(scene: Scene, path: str, alerts: int = 0) -> str:
    """A 2027 draft from the active version: some rules changed, one removed, one added."""
    from rules import diff, services, versions

    if alerts:
        _alerts(scene, alerts, "")
    old = services.active_version()
    fields = {"year": 2027, "revision": "V1", "published_on": date(2026, 12, 1)}
    fields |= {"source_name": "2027_IHA_Yarismalari_Sartnamesi_TR_V1.pdf"}
    new = versions.copy_version(scene.admin, old.pk, {**fields, "source_sha256": "ab" * 32})
    _save_rule(scene, new, "mass-limit", limit="4500")
    text = "Takım üyeleri çalışma alanında baret takmak zorundadır."
    _save_rule(scene, new, "helmets", quote_tr=text, outcome="penalty")
    _save_rule(scene, new, "team-size", page=14)
    rows = diff.snapshots(new)
    seen = diff.rule_seen(new, rows["single-camera"])
    versions.remove_rule(scene.admin, new.pk, "single-camera", "Not in 2027", seen=seen)
    row = {**rows["helmets"], "code": "safety-gloves", "summary_en": "Gloves at the battery."}
    versions.add_rule(scene.admin, new.pk, row)
    return path.format(old=old.pk, new=new.pk)


def _client(who: str | None, scene: Scene) -> Client:
    """A test client signed in as the page's viewer (None: signed out)."""
    client = Client()
    if who:
        viewers = {"admin": scene.admin, "member": scene.deniz, "pending": scene.pending}
        client.force_login(viewers[who])
    return client


def _response(name: str, scene: Scene, request):
    """The scene the page needs, then the page: (its path, the client, the response)."""
    who, path = PAGES[name]
    if name in MODEL_PAGES:
        request.getfixturevalue("model")
    if name in LOGGED_PAGES:
        request.getfixturevalue("logged")
    if name in EQUIPPED_PAGES:
        request.getfixturevalue("equipped")
    if callable(path):
        path = path(scene)
    client = _client(who, scene)
    if name == "error-form":
        client.handler.enforce_csrf_checks = True
        response = client.post(path)
    elif name == "error-server":
        client.raise_request_exception = False
        with patch("allauth.account.views.LoginView.dispatch", side_effect=RuntimeError):
            response = client.get(path)
    else:
        response = client.get(path)
    expected = ERROR_PAGES.get(name, 200)
    assert response.status_code == expected, f"{path} answered {response.status_code}"
    return path, client, response


PHOTO_SRC = re.compile(r'src="(/media/[^"]+)"')


def _photos(client: Client, html: bytes) -> dict[str, bytes]:
    """The photos the page shows, through the app's own view with the viewer's session."""
    found = {}
    for path in PHOTO_SRC.findall(html.decode()):
        answer = client.get(path)
        assert answer.status_code == 200, f"{path} answered {answer.status_code}"
        found[path] = b"".join(answer.streaming_content)
    return found


# Every photo in an open part of the page has arrived (a lazy one in a closed entry never does).
PHOTOS_SHOWN = """[...document.images].every(
  i => !i.checkVisibility() || (i.complete && i.naturalWidth > 0))"""


def _serve(html: bytes, media: dict[str, bytes] | None = None):
    """Answer the browser: the page Django rendered, its photos, and static files from disk.

    The page is rendered before the browser opens: Playwright calls this handler
    in another greenlet, which would get its own database connection and not see
    the test's data."""

    def handle(route):
        path = urlsplit(route.request.url).path
        if path.startswith("/media/"):
            body = (media or {}).get(path)
            if body is None:
                route.fulfill(status=404, body="")
            else:
                route.fulfill(status=200, content_type="image/webp", body=body)
            return
        if not path.startswith(settings.STATIC_URL):
            route.fulfill(
                status=200,
                content_type="text/html; charset=utf-8",
                headers={csp.HEADER: csp.POLICY},
                body=html,
            )
            return
        found = finders.find(path.removeprefix(settings.STATIC_URL))
        route.fulfill(path=found) if found else route.fulfill(status=404, body="")

    return handle


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("viewport", VIEWPORTS)
@pytest.mark.parametrize("name", PAGES)
def test_page(name, viewport, theme, scene, browser, assert_snapshot, request):
    _snapshot(name, viewport, VIEWPORTS[viewport], theme, scene, browser, assert_snapshot, request)


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("size", WIDE)
@pytest.mark.parametrize("name", WIDE_PAGES)
def test_wide_page(name, size, theme, scene, browser, assert_snapshot, request):
    _snapshot(name, size, WIDE[size], theme, scene, browser, assert_snapshot, request)


def _snapshot(name, viewport, size, theme, scene, browser, assert_snapshot, request):
    path, client, response = _response(name, scene, request)
    media = _photos(client, response.content)

    width, height = size
    context = browser.new_context(
        viewport={"width": width, "height": height},
        color_scheme=theme,
        reduced_motion="reduce",
    )
    try:
        page = context.new_page()
        blocked = []
        page.on(
            "console",
            lambda m: blocked.append(m.text) if "Content Security Policy" in m.text else None,
        )
        page.route("http://testserver/**", _serve(response.content, media))
        page.goto(f"http://testserver{path}")
        page.evaluate("document.fonts.ready")
        # A screen as tall as the page: fixed and sticky parts (top bar, tab bar,
        # New entry button) then sit where they belong instead of mid-image.
        for _ in range(3):
            tall = page.evaluate("document.documentElement.scrollHeight")
            if tall <= page.viewport_size["height"]:
                break
            page.set_viewport_size({"width": width, "height": tall})
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_function(PHOTOS_SHOWN)
        assert_snapshot(
            page.screenshot(animations="disabled", caret="hide"),
            name=f"{name}-{viewport}-{theme}-{sys.platform}.png",
        )
        assert not blocked, blocked
    finally:
        context.close()


# DESIGN.md §7: on a phone nothing scrolls sideways, every tap target is at
# least 44 × 44 px, no control is covered by another element, and every control
# has a name. Exceptions to the size: links inside a sentence (WCAG 2.5.8), a
# checkbox whose label row is the target, a card whose name link covers the
# card, and the phase dots, which the phase-line button covers on phones.
SMALL_TARGETS = r"""() => {
  const out = [];
  for (const el of document.querySelectorAll(
      'a[href],button,input:not([type=hidden]),select,textarea,summary,label.chk')) {
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    if (!r.width || !r.height || s.visibility === 'hidden') continue;
    // Every control keeps a name (hidden text must stay in the accessibility tree).
    const named = el.getAttribute('aria-label') || el.innerText?.trim() || el.title
      || [...(el.labels || [])].some(l => l.innerText.trim()) || el.querySelector('img[alt]');
    if (!named) out.push(`no name: ${el.tagName.toLowerCase()}.${[...el.classList].join('.')}`);
    if (el.tagName === 'A' && s.display === 'inline'
        && el.parentElement.textContent.trim() !== el.textContent.trim()) continue;
    if (el.matches('label.chk input')) continue;
    if (el.closest('.track')) continue;
    const box = el.matches('.person-row h3 a, .part h3 a')
      ? el.closest('.person-row, .part').getBoundingClientRect() : r;
    // Nothing may sit on top of a control (a stretched link, a sticky bar).
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    // A tab scrolled out of the layer strip (the one strip allowed to scroll
    // sideways) is reached by scrolling it, not covered.
    const strip = el.closest('.ltabs')?.getBoundingClientRect();
    const inStrip = !strip || (x >= strip.left && x <= strip.right);
    if (y >= 0 && y < innerHeight && inStrip) {
      const hit = document.elementFromPoint(x, y);
      const own = el.matches('label.chk') ? el : (el.labels?.[0] ?? el);
      if (hit && !el.contains(hit) && !own.contains(hit) && !hit.closest('.tabbar,.fab,.topbar')) {
        const what = (el.textContent || el.name || '').trim().slice(0, 30);
        out.push(`covered: ${el.tagName.toLowerCase()} "${what}"`
          + ` by ${hit.tagName.toLowerCase()}.${[...hit.classList].join('.')}`);
      }
    }
    if (box.width < 44 || box.height < 44) {
      const name = (el.getAttribute('aria-label') || el.textContent || '').trim();
      out.push(`${el.tagName.toLowerCase()}.${[...el.classList].join('.')} "${name.slice(0, 30)}"`
        + ` ${Math.round(box.width)}x${Math.round(box.height)}`);
    }
  }
  // The parts of an item's summary line, and the buttons beside a heading, keep apart.
  for (const row of document.querySelectorAll('.tl-i > details > summary, .secthead, .list-acts')) {
    const boxes = [...row.children].map(c => c.getBoundingClientRect()).filter(r => r.width);
    boxes.forEach((p, i) => boxes.slice(i + 1).forEach((q) => {
      const apart = p.left >= q.right - 1 || q.left >= p.right - 1
        || p.top >= q.bottom - 1 || q.top >= p.bottom - 1;
      if (!apart)
        out.push(`overlap in: ${row.textContent.trim().replace(/\s+/g, ' ').slice(0, 60)}`);
    }));
  }
  return out;
}"""


# Section headings whose content does not fit them. A heading is a flex row, so its count
# can be squeezed narrower than its digits and stick out into the page margin.
HEADINGS_SQUEEZED = """() => [...document.querySelectorAll('.sect')]
  .filter((el) => el.scrollWidth > el.clientWidth)
  .map((el) => `${el.textContent.trim()}: ${el.scrollWidth - el.clientWidth}`)"""


@pytest.mark.parametrize("width", [320, 390])
@pytest.mark.parametrize("name", PAGES)
def test_phone_rules(name, width, scene, browser, request):
    path, client, response = _response(name, scene, request)
    media = _photos(client, response.content)
    context = browser.new_context(
        viewport={"width": width, "height": 800}, is_mobile=True, has_touch=True
    )
    try:
        page = context.new_page()
        page.route("http://testserver/**", _serve(response.content, media))
        page.goto(f"http://testserver{path}")
        page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
        # Not innerWidth: a phone zooms out to fit a page that is too wide, and that grows with it.
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        assert page.evaluate(SMALL_TARGETS) == []
        page.evaluate("document.fonts.ready")  # the fallback font is narrower
        assert page.evaluate(HEADINGS_SQUEEZED) == []
    finally:
        context.close()


FILL = """() => {
  const edge = document.documentElement.clientWidth;
  const right = (sel) => {
    const el = document.querySelector(sel);
    return el ? el.getBoundingClientRect().right : null;
  };
  const svg = document.querySelector('#dia-canvas svg');
  const rail = document.querySelector('.arch > .prail');
  const head = document.querySelector('.arch-head');
  return {
    edge,
    overflow: document.documentElement.scrollWidth - edge,
    main: right('main'),
    tblock: right('.pagehead .tblock'),
    diagram: svg ? svg.getBoundingClientRect().width : null,
    railBeside: rail && head
      ? rail.getBoundingClientRect().top < head.getBoundingClientRect().bottom
      : null,
  };
}"""


@pytest.mark.parametrize("width", DESKTOP_WIDTHS)
@pytest.mark.parametrize("name", PAGES)
def test_desktop_fills_the_window(name, width, scene, browser, request):
    """DESIGN.md §4: no empty band at any desktop width; the title block meets the right padding."""
    path, client, response = _response(name, scene, request)
    media = _photos(client, response.content)
    context = browser.new_context(viewport={"width": width, "height": 900})
    try:
        page = context.new_page()
        page.route("http://testserver/**", _serve(response.content, media))
        page.goto(f"http://testserver{path}")
        page.evaluate("document.fonts.ready")
        got = page.evaluate(FILL)
        assert got["overflow"] <= 0
        assert abs(got["main"] - got["edge"]) <= 1, got
        if got["tblock"] is not None:
            assert abs(got["tblock"] - (got["edge"] - 48)) <= 1, got
        if got["railBeside"] is not None:
            assert got["railBeside"] == (width >= TWO_COLUMNS_FROM), got
            if got["railBeside"]:
                assert got["diagram"] >= 1000, got  # labels at 13 px or more
    finally:
        context.close()


OPEN_PHASES = "localStorage.setItem('phases', 'open')"

# Every label of the expanded phase bar as it is painted: the boxes of its lines, not the
# element's own box, which stays inside its column when the text runs out of it.
PHASE_LABELS = """() => {
  const labels = [...document.querySelectorAll('.ph > span')].map((el) => {
    const range = document.createRange();
    range.selectNodeContents(el);
    const r = range.getBoundingClientRect(), column = el.closest('.ph').getBoundingClientRect();
    return {text: el.textContent.trim().replace(/\\s+/g, ' '), r, out: r.right - column.right};
  });
  const bad = labels.filter((a) => a.out > 1).map((a) => `out of its column: ${a.text}`);
  labels.forEach((a, i) => labels.slice(i + 1).forEach((b) => {
    if (a.r.left < b.r.right && b.r.left < a.r.right && a.r.top < b.r.bottom - 1
        && b.r.top < a.r.bottom - 1) bad.push(`${a.text} / ${b.text}`);
  }));
  return {count: labels.length, bad};
}"""


def _open_phases(browser, scene, request, width, **options):
    """The Architecture page, whose progress rail once restyled the bar, with every date open."""
    path, client, response = _response("architecture", scene, request)
    context = browser.new_context(viewport={"width": width, "height": 900}, **options)
    context.add_init_script(OPEN_PHASES)
    page = context.new_page()
    page.route("http://testserver/**", _serve(response.content))
    page.goto(f"http://testserver{path}")
    page.evaluate("document.fonts.ready")
    return page


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_expanded_phase_bar(viewport, theme, scene, browser, assert_snapshot, request):
    width = VIEWPORTS[viewport][0]
    page = _open_phases(browser, scene, request, width, color_scheme=theme, reduced_motion="reduce")
    try:
        assert_snapshot(
            page.locator(".phases").screenshot(animations="disabled"),
            name=f"phases-open-{viewport}-{theme}-{sys.platform}.png",
        )
    finally:
        page.context.close()


def test_expanded_phase_labels_never_intersect(scene, browser, request):
    """DESIGN.md §6: long names and dates wrap inside their own column, from 800 to 1920 px."""
    page = _open_phases(browser, scene, request, 800)
    try:
        for width in range(800, 1921, 20):
            page.set_viewport_size({"width": width, "height": 900})
            got = page.evaluate(PHASE_LABELS)
            assert got["count"] == 3 * page.locator(".ph").count() > 0
            assert got["bad"] == [], width
    finally:
        page.context.close()


PHASE_STOPS = "[...document.querySelectorAll('.dot button')].filter(b => b.tabIndex === 0).length"
FOCUSED = "document.activeElement.closest('.dot')?.querySelector('.tip b')?.textContent ?? ''"


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_phase_dots_are_one_tab_stop(viewport, scene, browser):
    """DESIGN.md §6: Tab reaches the dots once; the arrow keys move along them."""
    response = _client("admin", scene).get("/calendar/")
    width, height = VIEWPORTS[viewport]
    context = browser.new_context(viewport={"width": width, "height": height})
    try:
        page = context.new_page()
        page.route("http://testserver/**", _serve(response.content))
        page.goto("http://testserver/calendar/")
        if viewport == "phone":
            assert page.evaluate(PHASE_STOPS) == 0  # the phase-line button is the stop
            return
        assert page.evaluate(PHASE_STOPS) == 1
        page.focus(".dot button[tabindex='0']")
        first = page.evaluate(FOCUSED)
        nxt = page.evaluate("document.querySelector('.ph-next b').textContent")
        assert first.endswith(nxt)  # the next date takes the stop (none is current)
        page.keyboard.press("ArrowRight")
        second = page.evaluate(FOCUSED)
        assert second not in ("", first)
        assert page.evaluate(PHASE_STOPS) == 1  # the stop moved with the focus
        page.keyboard.press("Home")
        page.keyboard.press("ArrowLeft")  # stays on the first dot
        assert page.evaluate("document.activeElement === document.querySelector('.dot button')")
        page.keyboard.press("Tab")  # leaves the line in one step
        assert page.evaluate("!document.activeElement.closest('.track')")
    finally:
        context.close()


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_a_failed_form_puts_focus_on_its_field_in_view(viewport, scene, browser, request):
    """D55, WCAG 3.3.1: a failed untick lands on its own form, with the error shown there,
    the reason field focused and inside the window."""
    from django.urls import reverse

    from progress.models import Item

    request.getfixturevalue("model")
    client = _client("member", scene)
    step = Item.objects.live().filter(checked_at__isnull=False, checked_by__isnull=False).first()
    response = client.post(reverse("progress-untick", args=[step.pk]), {"reason": ""})
    landed = client.get(response["Location"])
    width, height = VIEWPORTS[viewport]
    context = browser.new_context(viewport={"width": width, "height": height})
    try:
        page = context.new_page()
        page.route("http://testserver/**", _serve(landed.content))
        page.goto(f"http://testserver{response['Location']}")
        page.wait_for_function("document.activeElement?.getAttribute('aria-invalid') === 'true'")
        error = page.locator(f"#err-untick-{step.pk}")
        assert error.is_visible()
        box = page.evaluate(
            "(() => { const r = document.activeElement.getBoundingClientRect();"
            " return [r.top, r.bottom, innerHeight]; })()"
        )
        assert box[0] >= 0 and box[1] <= box[2], box
    finally:
        context.close()


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_capability_chips_cycle_through_the_results(viewport, scene, browser, request):
    """A tap cycles none -> success -> partial -> failed -> none on the real <select>, which is
    what the form submits; the chip is 44 px tall and keyboard operable."""
    request.getfixturevalue("model")
    client = _client("member", scene)
    landed = client.get("/log/new/?type=test&capability=fs")
    width, height = VIEWPORTS[viewport]
    context = browser.new_context(viewport={"width": width, "height": height})
    try:
        page = context.new_page()
        page.route("http://testserver/**", _serve(landed.content))
        page.goto("http://testserver/log/new/?type=test&capability=fs")
        chip = page.locator(".res-f.ctx .capchip")
        select = page.locator(".res-f.ctx select")
        assert select.input_value() == "" and chip.get_attribute("data-state") == "todo"
        assert chip.bounding_box()["height"] >= 44
        chip.click()
        assert select.input_value() == "success" and chip.get_attribute("data-state") == "pass"
        chip.click()
        assert select.input_value() == "partial" and chip.get_attribute("data-state") == "partial"
        chip.focus()
        page.keyboard.press("Enter")
        assert select.input_value() == "failed"
        chip.click()
        assert select.input_value() == ""
        assert "Failsafe" in chip.get_attribute("aria-label")
        assert page.locator("#results-live").inner_text().endswith("Not tested")
        grid = page.locator("#results-grid").bounding_box()
        if viewport == "phone":
            assert grid["height"] < height * 0.55, grid
    finally:
        context.close()


def test_filtering_tells_a_screen_reader_how_many_are_left(scene, browser, request):
    """WCAG 4.1.3: the count is announced, not the whole list."""
    request.getfixturevalue("equipped")
    client = _client("admin", scene)
    everything = client.get("/inventory/").content
    batteries = client.get("/inventory/?category=battery").content
    context = browser.new_context()
    try:
        page = context.new_page()
        page.route("http://testserver/**", _serve(everything))
        page.route("http://testserver/inventory/?*", _serve(batteries))
        page.goto("http://testserver/inventory/")
        status = page.locator("form.filters [role=status]")
        assert status.inner_text() == ""
        page.locator("select[name=category]").select_option("battery")
        page.wait_for_function("document.querySelector('form.filters [role=status]').textContent")
        assert status.inner_text() == "2 parts"
        assert page.locator(".parts > .part").count() == 2
    finally:
        context.close()


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_what_a_screen_reader_hears_about_the_rules(viewport, scene, browser, request):
    """The banner is a landmark named with its count, each line one sentence; the status light
    is one link named with both counts. A phone shows one line, a desktop three."""
    request.getfixturevalue("model")
    path = _alerts(scene, 5, "/glossary/")
    response = _client("admin", scene).get(path)
    width, height = VIEWPORTS[viewport]
    context = browser.new_context(viewport={"width": width, "height": height})
    try:
        page = context.new_page()
        page.route("http://testserver/**", _serve(response.content))
        page.goto(f"http://testserver{path}")
        banner = page.get_by_role("region", name="Broken rules, 5")
        links = banner.get_by_role("link")
        assert links.count() == (4 if viewport == "desktop" else 2)  # the lines and "more"
        first = (
            "Eliminated, ELEME. Take-off mass 4390 grams, limit 4000 grams. "
            "2026 V7, pages 26, 34 and 61, inferred from page 61"
        )
        assert banner.get_by_role("link", name=first, exact=True).count() == 1
        more = "2 more broken rules" if viewport == "desktop" else "4 more broken rules"
        assert banner.get_by_role("link", name=more, exact=True).is_visible()
        light = page.get_by_role("link", name=re.compile(r"^Rules, 2026 V7: 5 broken, \d+ to"))
        assert light.count() == 1 and light.is_visible()
    finally:
        context.close()


# Every visible line of text and icon in the top bar, by the part of the bar it belongs to.
# Boxes of different parts must not touch, the "est." pill must not sit on other text, and
# nothing may leave the window.
TOPBAR_OVERLAPS = r"""() => {
  const boxes = [];
  const add = (el, r, what) => {
    if (r.width < 2) return;
    const part = el.closest('.cd') || [...document.querySelector('.topbar').children]
      .find((c) => c.contains(el));
    boxes.push({ el, r, what, part });
  };
  const shown = (el) => !el.closest('.sr,[popover],.app .logo span, .tip')
    && el.checkVisibility();
  const bar = document.querySelector('.topbar');
  const walk = document.createTreeWalker(bar, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    const el = n.parentElement;
    if (!n.textContent.trim() || !shown(el)) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    for (const r of range.getClientRects()) add(el, r, n.textContent.trim());
  }
  for (const el of bar.querySelectorAll('.i, .est, .searchbtn, .mono, .search input')) {
    if (shown(el)) add(el, el.getBoundingClientRect(), el.classList[0] || el.tagName);
  }
  const out = [];
  const touch = (a, b) => Math.min(a.right, b.right) - Math.max(a.left, b.left) > 0.5
    && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0.5;
  boxes.forEach((p, i) => {
    if (p.r.left < -0.5 || p.r.right > innerWidth + 0.5) out.push(`outside: ${p.what}`);
    boxes.slice(i + 1).forEach((q) => {
      if (p.el.contains(q.el) || q.el.contains(p.el)) return;
      const pill = p.el.matches('.est') || q.el.matches('.est');
      if ((p.part !== q.part || pill) && touch(p.r, q.r)) out.push(`${p.what} / ${q.what}`);
    });
  });
  return out;
}"""

# The longest the bar can get: three-digit days, two-digit counts, every count shown.
LONGEST = r"""() => {
  const [next, comp] = document.querySelectorAll('.cd');
  next.querySelector('.cd-n b').textContent = '365';
  comp.querySelector('.cd-n b').textContent = 'T−365';
  document.querySelectorAll('.lights b').forEach((b) => { b.textContent = '99'; });
}"""


def _broken(scene: Scene, request, *, underway: bool) -> str:
    """Five broken rules, one of them no longer proven, so that the light shows its longest
    set of counts. `underway`: a range has begun, and the countdown reads "days left"."""
    from logbook import services as log
    from logbook.models import LogEntry

    request.getfixturevalue("model")
    path = _alerts(scene, 5, "/glossary/")
    if underway:
        window = {"name": "Submission window", "kind": Kind.TEAM}
        window |= {"start_date": date(2026, 12, 1), "end_date": date(2027, 12, 5)}
        calendar.create_deadline(scene.admin, window)
    entry = LogEntry.objects.get(title="Power switch timing")
    log.delete_entry(scene.admin, entry.pk, "Typo")
    assert b"not confirmed" in _client("admin", scene).get(path).content
    return path


@pytest.mark.parametrize("width", [320, 360, 375, 390, 761, 981, 1181, 1280, 1401, 1440])
@pytest.mark.parametrize("state", ["to-go", "left", "no-rulebook"])
def test_nothing_overlaps_in_the_top_bar(width, state, scene, browser, request):
    """Countdowns, "est." and the rule status light keep apart at every width."""
    path = "/calendar/"  # no rulebook is active
    if state != "no-rulebook":
        path = _broken(scene, request, underway=state == "left")
    response = _client("admin", scene).get(path)
    assert (b"no rulebook" in response.content) is (state == "no-rulebook")
    context = browser.new_context(viewport={"width": width, "height": 800})
    try:
        page = context.new_page()
        page.route("http://testserver/**", _serve(response.content))
        page.goto(f"http://testserver{path}")
        page.evaluate("document.fonts.ready")
        page.evaluate(LONGEST)
        found = page.evaluate(TOPBAR_OVERLAPS)
        assert not found, f"{found}"
    finally:
        context.close()


@pytest.mark.parametrize("width", [390, 761, 1440])
def test_the_status_light_says_its_words_in_a_tooltip(width, scene, browser, request):
    """On hover and on keyboard focus; Escape hides it. A phone has no hover: the accessible
    name says it."""
    request.getfixturevalue("model")
    path = _alerts(scene, 1, "/glossary/")
    response = _client("admin", scene).get(path)
    context = browser.new_context(viewport={"width": width, "height": 800})
    try:
        page = context.new_page()
        page.route("http://testserver/**", _serve(response.content))
        page.goto(f"http://testserver{path}")
        light, tip = page.locator(".lights"), page.locator(".lights .tip")
        shown = "(el) => { const r = el.getBoundingClientRect(); return r.width > 2 &&"
        shown += " +getComputedStyle(el).opacity > 0.9 && r.left >= 0 && r.right <= innerWidth }"
        if width == 390:
            light.focus()
            page.wait_for_timeout(250)
            assert not tip.evaluate(shown)
            assert "1 broken" in light.locator(".sr").text_content()
            return
        assert not tip.evaluate(shown)
        light.hover()
        page.wait_for_timeout(250)
        assert tip.evaluate(shown)
        assert "1 broken" in tip.inner_text() and "to check" in tip.inner_text()
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)
        assert not tip.evaluate(shown)
        page.mouse.move(5, 700)
        page.focus(".newentry")
        page.keyboard.press("Shift+Tab")
        assert page.evaluate("document.activeElement.className") == "lights"
        page.wait_for_timeout(250)
        assert tip.evaluate(shown)
    finally:
        context.close()


def test_the_pdf_is_read_in_the_browser(scene, browser, request, tmp_path):
    """The name and the hash fill themselves in; the file has no field to be sent with."""
    import hashlib

    request.getfixturevalue("model")
    path = _draft(scene, "/rules/versions/{old}/copy/")
    response = _client("admin", scene).get(path)
    pdf = tmp_path / "2027.pdf"
    pdf.write_bytes(b"%PDF-1.7 test")
    context = browser.new_context()
    try:
        page = context.new_page()
        # Hashing needs a secure context, as the site has on https and on localhost.
        page.route("https://testserver/**", _serve(response.content))
        page.goto(f"https://testserver{path}")
        page.set_input_files("[data-pdf] input", pdf)
        page.wait_for_function("document.querySelector('[name=source_sha256]').value.length == 64")
        assert page.input_value("[name=source_name]") == "2027.pdf"
        assert (
            page.input_value("[name=source_sha256]") == hashlib.sha256(pdf.read_bytes()).hexdigest()
        )
        assert page.get_attribute("[data-pdf] input", "name") is None
    finally:
        context.close()
