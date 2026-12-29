"""Two people at the same moment. SQLite has no row locks, so these run on PostgreSQL only:

DATABASE_URL=postgres://... pytest rules/tests/test_concurrency.py
"""

import threading
import time
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import connection, connections, transaction

from inventory import services as inventory
from logbook import services as log
from logbook.models import MeasurementType
from rules import diff, services, versions
from rules.models import Alert, CheckState, RulebookVersion, RuleCheck, RuleGuard

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(connection.vendor != "postgresql", reason="needs row locks"),
]
PATIENCE = 10


@pytest.fixture
def weight(rows, admin_user):
    """The 4 kg check of a version, and a way to make parts. The other transactional tests
    empty the database, so what the migrations add is added again."""
    kind, _ = MeasurementType.objects.get_or_create(
        code="takeoff_mass", defaults={"label": "Take-off mass", "unit": "g"}
    )
    RuleGuard.objects.get_or_create(pk=1)
    rows.admin = admin_user

    def check(version):
        return rows.check(
            rows.rule(version),
            type="mass_max",
            limit=4000,
            unit="g",
            category="payload",
            units=2,
            measurement_type=kind,
        )

    def part(name, grams):
        data = {"category": "airframe", "name": name, "make": "cots", "mass_g": grams}
        return inventory.create_part_type(rows.user, data)

    rows.weight_check, rows.part = check, part
    return rows


def put_on(user, part):
    """A member's save, as the page does it."""
    inventory.add_unit(user, part.pk, status="on_aircraft")


def _run(work, errors):
    def body():
        try:
            work()
        except BaseException as error:
            errors.append(error)
        finally:
            connections.close_all()

    thread = threading.Thread(target=body, daemon=True)
    thread.start()
    return thread


def _until_someone_waits():
    """Until another connection waits for a lock of ours."""
    end = time.monotonic() + PATIENCE
    while time.monotonic() < end:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT count(*) FROM pg_locks WHERE NOT granted"
                " AND pg_backend_pid() = ANY(pg_blocking_pids(pid))"
            )
            if cursor.fetchone()[0]:
                return
        time.sleep(0.02)
    raise AssertionError("The second transaction never waited for the first.")


def one_after_the_other(first, second):
    """`second` starts while the transaction of `first` is open, and waits for it."""
    errors = []
    with transaction.atomic():
        first()
        thread = _run(second, errors)
        _until_someone_waits()
    thread.join(PATIENCE)
    assert not thread.is_alive() and errors == []


def alerts():
    return list(Alert.objects.filter(cleared_at__isnull=True))


def test_two_saves_that_break_the_limit_only_together(weight):
    weight.weight_check(weight.active())
    left, right = weight.part("Left wing", "2100"), weight.part("Right wing", "2100")

    one_after_the_other(lambda: put_on(weight.user, left), lambda: put_on(weight.user, right))

    [alert] = alerts()
    assert alert.raised_value == Decimal(4200)
    assert CheckState.objects.get().status == "at_risk"


def test_many_saves_at_once_raise_one_alert(weight):
    weight.weight_check(weight.active())
    parts = [weight.part(f"Part {n}", "1500") for n in range(6)]
    errors, start = [], threading.Barrier(len(parts))

    def save(part):
        start.wait(PATIENCE)
        put_on(weight.user, part)

    threads = [_run(lambda part=part: save(part), errors) for part in parts]
    for thread in threads:
        thread.join(PATIENCE)
    assert errors == [] and not any(thread.is_alive() for thread in threads)
    assert len(alerts()) == Alert.objects.count() == 1
    assert CheckState.objects.get().value == Decimal(9000)


def test_an_activation_sees_the_save_it_waited_for(weight):
    version = weight.version()
    weight.weight_check(version)
    heavy = weight.part("Fuselage", "4100")

    one_after_the_other(
        lambda: put_on(weight.user, heavy),  # no version is active: nothing to check yet
        lambda: services.activate_version(weight.admin, version.pk, "The season starts"),
    )
    assert len(alerts()) == 1


def test_a_save_sees_the_activation_it_waited_for(weight):
    version = weight.version()
    weight.weight_check(version)
    heavy = weight.part("Fuselage", "4100")

    one_after_the_other(
        lambda: services.activate_version(weight.admin, version.pk, "The season starts"),
        lambda: put_on(weight.user, heavy),
    )
    assert len(alerts()) == 1


@pytest.mark.parametrize("rule_first", [True, False])
def test_a_corrected_limit_and_a_save(weight, rule_first):
    check = weight.weight_check(weight.active())
    part = weight.part("Fuselage", "3800")

    def correct():
        with transaction.atomic():
            services.locked_admin(weight.admin)
            RuleCheck.objects.filter(pk=check.pk).update(limit=3500)
            services.recheck("rules")

    def save():
        put_on(weight.user, part)

    one_after_the_other(*((correct, save) if rule_first else (save, correct)))
    [alert] = alerts()
    assert (alert.raised_value, alert.raised_limit) == (3800, 3500)


def test_an_import_and_a_save_do_not_deadlock(weight):
    """The import holds the guard only at its end, so a save of a part that it still needs
    can finish in the meantime."""
    weight.weight_check(weight.active())
    first, second = weight.part("Left wing", "2100"), weight.part("Right wing", "2100")
    errors = []
    with transaction.atomic(), services.batched():
        put_on(weight.user, first)
        thread = _run(lambda: put_on(weight.user, second), errors)
        thread.join(PATIENCE)
        assert not thread.is_alive()
        inventory.update_part_type(
            weight.user,
            second.pk,
            {"category": "airframe", "name": "Right wing", "make": "cots", "mass_g": "2000"},
        )
    assert errors == []
    [alert] = alerts()
    assert alert.raised_value == Decimal(4100)


def test_retiring_a_type_and_activating_a_version_that_reads_it(weight):
    """Whoever is first wins, and neither blocks the other for good."""
    version = weight.version()
    check = weight.weight_check(version)
    seen = []

    def retire():
        try:
            log.retire_measurement_type(weight.admin, check.measurement_type_id)
        except ValidationError as error:
            seen.append(error.messages)

    one_after_the_other(
        lambda: services.activate_version(weight.admin, version.pk, "The season starts"), retire
    )
    assert len(seen) == 1 and "cannot be retired" in seen[0][0]


def test_activating_a_version_whose_type_is_being_retired(weight):
    version = weight.version()
    check = weight.weight_check(version)
    seen = []

    def activate():
        try:
            services.activate_version(weight.admin, version.pk, "The season starts")
        except ValidationError as error:
            seen.append(error.messages)

    one_after_the_other(
        lambda: log.retire_measurement_type(weight.admin, check.measurement_type_id), activate
    )
    assert len(seen) == 1 and "is retired" in seen[0][0]
    assert services.active_version() is None


def test_closing_an_alert_waits_for_a_save_that_breaks_the_rule_again(weight):
    """The admin saw a corrected record; a second camera is fitted in the same moment."""
    weight.check(weight.rule(weight.active()))  # one camera
    camera = {"category": "camera", "make": "cots", "mass_g": "50"}
    parts = [
        inventory.create_part_type(weight.user, {**camera, "name": f"Camera {n}"}) for n in "123"
    ]
    put_on(weight.user, parts[0])
    put_on(weight.user, parts[1])
    changed = {**camera, "name": "Camera 2", "category": "sensor"}
    inventory.update_part_type(weight.user, parts[1].pk, changed)
    [alert] = alerts()
    seen = []

    def close():
        try:
            services.close_as_corrected(weight.admin, alert.pk, "It is a flow sensor")
        except ValidationError as error:
            seen.append(error.messages)

    one_after_the_other(lambda: put_on(weight.user, parts[2]), close)
    assert len(seen) == 1 and "Over the limit" in seen[0][0]
    assert alerts() == [alert]


# --- the version pages (step 9) -------------------------------------------------------------


def quietly(work, seen):
    """Run `work`; keep what it refused, as a page would show it."""

    def body():
        try:
            work()
        except ValidationError as error:
            seen.append(error.messages)

    return body


def go_live(weight, version, seen_token):
    return lambda: versions.activate(
        weight.admin, version.pk, "The season starts", seen=seen_token, read=True
    )


def test_a_page_read_before_a_breaking_save_does_not_activate(weight):
    """The save raises an alert that the open activation page does not list."""
    weight.weight_check(weight.active())
    draft = weight.version(year=2027)
    weight.weight_check(draft)
    heavy = weight.part("Fuselage", "4100")
    token, seen = diff.activation(draft).seen, []

    one_after_the_other(
        lambda: put_on(weight.user, heavy), quietly(go_live(weight, draft, token), seen)
    )

    assert len(seen) == 1 and "changed since you opened" in seen[0][0]
    draft.refresh_from_db()
    assert draft.status == "draft" and len(alerts()) == 1


def test_a_save_that_waits_for_an_activation_is_checked_against_the_new_version(weight):
    weight.weight_check(weight.active())
    draft = weight.version(year=2027)
    check = weight.weight_check(draft)
    RuleCheck.objects.filter(pk=check.pk).update(limit=3500)
    part = weight.part("Fuselage", "3800")
    token = diff.activation(draft).seen

    one_after_the_other(go_live(weight, draft, token), lambda: put_on(weight.user, part))

    [alert] = alerts()
    assert (alert.check_row_id, alert.raised_limit) == (check.pk, 3500)


def test_two_admins_activate_at_the_same_moment(weight):
    weight.weight_check(weight.active())
    first, second = weight.version(year=2027), weight.version(year=2028)
    weight.weight_check(first)
    weight.weight_check(second)
    tokens, seen = [diff.activation(one).seen for one in (first, second)], []

    one_after_the_other(
        go_live(weight, first, tokens[0]), quietly(go_live(weight, second, tokens[1]), seen)
    )

    assert len(seen) == 1 and "changed since you opened" in seen[0][0]
    assert services.active_version() == first


def test_a_double_click_makes_one_draft(weight):
    source = weight.active()
    weight.weight_check(source)
    fields = {"year": 2027, "revision": "V1", "source_name": "a.pdf", "source_sha256": "ab" * 32}
    seen = []

    def copy():
        versions.copy_version(weight.admin, source.pk, fields)

    one_after_the_other(copy, quietly(copy, seen))

    assert len(seen) == 1 and "already exists" in seen[0][0]
    assert RulebookVersion.objects.filter(status="draft").count() == 1


@pytest.mark.parametrize("rule_first", [True, False])
def test_correcting_a_limit_against_a_save(weight, rule_first):
    """The real correction, not only its lock: either order gives one alert."""
    version = weight.active()
    check = weight.weight_check(version)
    part = weight.part("Fuselage", "3800")
    code = check.rule.code
    row = diff.snapshots(version)[code]
    token = diff.rule_seen(version, row)
    row = {**row, "checks": [{**row["checks"][0], "limit": "3500"}]}

    def correct():
        versions.save_rule(weight.admin, version.pk, code, row, seen=token, reason="Misread")

    def save():
        put_on(weight.user, part)

    one_after_the_other(*((correct, save) if rule_first else (save, correct)))

    [alert] = alerts()
    assert (alert.raised_value, alert.raised_limit) == (3800, 3500)
