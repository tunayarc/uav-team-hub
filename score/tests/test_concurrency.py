"""Two people at the same moment. SQLite has no row locks, so these run on PostgreSQL only."""

import threading
from importlib import import_module

import pytest
from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import connection, connections, transaction

from score.models import BaseValue, Estimate
from score.services import set_base_value, set_estimate

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(connection.vendor != "postgresql", reason="needs row locks"),
]
PATIENCE = 10


def beside(first, second):
    """`second` starts while the transaction of `first` is open. What it returns or raises."""
    result = {}

    def run():
        try:
            result["value"] = second()
        except Exception as error:  # noqa: BLE001 - handed to the test
            result["error"] = error
        finally:
            connections.close_all()

    thread = threading.Thread(target=run)
    with transaction.atomic():
        first()
        thread.start()
        thread.join(0.5)
        assert thread.is_alive(), "it did not wait"
    thread.join(PATIENCE)
    assert not thread.is_alive()
    return result


def test_two_admins_cannot_put_the_numbers_out_of_order(admin_user):
    """Each change alone is fine: strong down to 1200, lowest up to 1300."""
    import_module("score.migrations.0002_starting_base_values").add(apps, None)
    BaseValue.objects.filter(quantity="mass", slot="strong").update(value=1400)

    def change(slot, value):
        return set_base_value(
            admin_user, "mass", slot, value=value, status="assumption", source="Judgement"
        )

    result = beside(lambda: change("strong", 1250), lambda: change("low", 1300))
    assert isinstance(result["error"], ValidationError)
    rows = dict(BaseValue.objects.filter(quantity="mass").values_list("slot", "value"))
    assert (rows["strong"], rows["low"]) == (1250, 1200)


def test_two_first_estimates_of_one_value_make_one_row(member, admin_user):
    result = beside(
        lambda: set_estimate(member, "box", "50"), lambda: set_estimate(admin_user, "box", "60")
    )
    assert "error" not in result
    row = Estimate.objects.get()
    assert (row.value, row.updated_by) == (60, admin_user)
