import pytest
from django.urls import reverse

from accounts.models import Role
from score.models import BaseValue

pytestmark = pytest.mark.django_db


def url(quantity="box", slot="typical"):
    return reverse("score-field-edit", args=[quantity, slot])


DATA = {"value": "30", "status": "calibrated", "source": "Result list of 2026."}


@pytest.fixture
def signed_in(client, make_user):
    def sign(role):
        user = make_user(role)
        client.force_login(user)
        return user

    return sign


def test_every_number_is_listed_with_its_source_and_status(client, signed_in):
    signed_in(Role.VIEWER)

    page = client.get(reverse("score-field"))

    numbers = [one for group in page.context["groups"] for one in group["numbers"]]
    assert len(numbers) == BaseValue.objects.count() == 40
    assert all(one["row"].source and one["row"].status == "assumption" for one in numbers)
    assert "<summary>Edit" not in page.content.decode()


@pytest.mark.parametrize(
    ("role", "read", "write"),
    [(None, 302, 302), (Role.VIEWER, 200, 403), (Role.MEMBER, 200, 403), (Role.ADMIN, 200, 302)],
)
def test_roles(client, signed_in, role, read, write):
    if role:
        signed_in(role)

    assert client.get(reverse("score-field")).status_code == read
    assert client.post(url(), DATA).status_code == write
    changed = BaseValue.objects.get(quantity="box", slot="typical").value == 30
    assert changed == (role == Role.ADMIN)


def test_an_admin_changes_a_number_and_it_is_audited(client, signed_in, new_events):
    admin = signed_in(Role.ADMIN)

    response = client.post(url(), DATA, follow=True)

    row = BaseValue.objects.get(quantity="box", slot="typical")
    assert (row.value, row.status, row.updated_by) == (30, "calibrated", admin)
    assert [event.action for event in new_events()] == ["score.base_value"]
    text = response.content.decode()
    assert "Saved Box volume, typical field." in text and "Result list of 2026." in text


@pytest.mark.parametrize("quantity", ["box", "drop_4x4"])
def test_a_number_out_of_order_says_why_at_its_form(client, signed_in, quantity):
    signed_in(Role.ADMIN)
    before = BaseValue.objects.get(quantity=quantity, slot="typical").value

    response = client.post(url(quantity), DATA | {"value": "100"}, follow=True)

    text = response.content.decode()
    assert "must go down" in text and 'aria-invalid="true"' in text
    # The item's row is open, and in it the form of the number.
    assert response.context["open"] == quantity
    assert text.count('<details class="manage" open>') == 2
    assert BaseValue.objects.get(quantity=quantity, slot="typical").value == before


def test_the_table_has_a_row_per_item_and_mixed_statuses_are_counted(client, signed_in):
    signed_in(Role.VIEWER)
    BaseValue.objects.filter(quantity="box", slot="weak").update(status="calibrated")

    page = client.get(reverse("score-field"))

    groups = {group["quantity"]: group for group in page.context["groups"]}
    assert len(groups) == 9 and all(len(group["cells"]) == 5 for group in groups.values())
    assert groups["box"]["statuses"] == [("assumption", 4), ("calibrated", 1)]
    assert [shown for *_, shown in groups["payload"]["cells"]].count("") == 1
    assert [shown for *_, shown in groups["video"]["cells"]].count("") == 4


def test_there_is_no_address_for_a_number_that_does_not_exist(client, signed_in):
    signed_in(Role.ADMIN)

    assert client.post(url("video", "typical"), DATA).status_code == 404
    assert client.post(url("payload", "low"), DATA).status_code == 404


def test_the_page_takes_a_fixed_number_of_queries(client, signed_in, django_assert_max_num_queries):
    admin = signed_in(Role.ADMIN)
    with django_assert_max_num_queries(20) as first:
        client.get(reverse("score-field"))
    BaseValue.objects.update(updated_by=admin)

    with django_assert_max_num_queries(len(first.captured_queries)):
        client.get(reverse("score-field"))
