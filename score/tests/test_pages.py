from decimal import Decimal

import pytest
from django.urls import reverse

from accounts.models import Role
from score.models import Estimate
from score.services import set_estimate

pytestmark = pytest.mark.django_db

WORKED = {"box": "50", "setup1": "160", "setup2": "200", "mass": "2000", "payload": "1600"}
WORKED |= {"time1": "80", "time2": "200", "drop_4x4": "1", "drop_2x2": "2", "video": "8"}


@pytest.fixture
def member(client, make_user):
    user = make_user(Role.MEMBER)
    client.force_login(user)
    return user


def enter(actor, **changes):
    for quantity, value in (WORKED | {"autonomous": "1"} | changes).items():
        set_estimate(actor, quantity, value)


def post(client, **values):
    data = {"field": "typical"}
    for quantity, value in values.items():
        data |= {quantity: value, f"was_{quantity}": ""}
    return client.post(reverse("score-estimates"), data)


def test_without_a_rulebook_there_is_no_number(client, member):
    page = client.get(reverse("score"))

    assert "No rulebook is active" in page.content.decode()
    assert "score" not in page.context


def test_with_no_data_the_page_names_what_is_missing(client, member, rulebook):
    page = client.get(reverse("score"))

    score = page.context["score"]
    assert score.headline == "0.0" and score.at_least
    assert len(score.missing) == 11
    text = page.content.decode()
    assert "Total if both tasks succeed" in text and "11 values missing</b>" in text
    assert "11 values missing:" not in text  # the values are listed once, under Our values
    assert "0 from data, 0 estimates, 8 assumptions" in text
    assert page.context["open_values"]


def test_the_total_and_breakdown_against_the_typical_field(client, member, rulebook, admin):
    # The plan's worked example, with its own field entered as the base values would be.
    from score.models import BaseValue

    field = {"box": 40, "setup": 120, "mass": 1500, "payload": 2000, "time1": 60, "time2": 150}
    field |= {"drop_4x4": "0.5", "drop_2x2": "0.5"}
    for quantity, value in field.items():
        BaseValue.objects.filter(quantity=quantity, slot="typical").update(value=value)
    enter(member)

    score = client.get(reverse("score")).context["score"]

    assert (score.headline, score.maximum, score.at_least) == ("71.4", "110", False)
    assert [task["points"] for task in score.tasks] == ["22.8", "40.6"]
    assert score.counts == "0 from data, 11 estimates, 8 assumptions"


def test_every_figure_of_the_breakdown_says_where_it_is_from(client, member, rulebook):
    enter(member)

    score = client.get(reverse("score")).context["score"]

    for task in score.tasks:
        for row in task["rows"]:
            assert row.origin == "estimate" and row.basis == "assumption"


def test_another_field_is_chosen_in_the_address(client, member, rulebook):
    enter(member)

    weak = client.get(reverse("score") + "?field=weak").context["score"]
    strong = client.get(reverse("score") + "?field=strong").context["score"]
    other = client.get(reverse("score") + "?field=nonsense").context

    assert Decimal(weak.headline) > Decimal(strong.headline)
    assert other["preset"] == "typical"


def test_over_the_mass_limit_there_is_no_score(client, member, rulebook):
    enter(member, mass="2500")

    page = client.get(reverse("score"))

    assert "4100 g is over the 4000 g limit: eliminated" in page.content.decode()
    assert "No score" in page.content.decode()


def test_a_member_saves_estimates(client, member, rulebook, new_events):
    response = post(client, box="36,5", time1="80", setup1="")

    assert response.status_code == 302 and response.url.endswith("#values")
    assert dict(Estimate.objects.values_list("quantity", "value")) == {
        "box": Decimal("36.5"),
        "time1": Decimal("80"),
    }
    assert [event.action for event in new_events()] == ["score.estimate"] * 2


def test_one_wrong_value_saves_nothing_and_keeps_what_was_typed(client, member, rulebook):
    response = post(client, box="36", time1="0")

    assert response.status_code == 400 and not Estimate.objects.exists()
    text = response.content.decode()
    assert "the formula divides by it" in text and 'value="36"' in text
    assert 'aria-invalid="true"' in text and 'aria-describedby="e-time1-e"' in text


def test_a_stale_form_does_not_put_an_old_value_back(client, member, rulebook):
    set_estimate(member, "box", "40")
    data = {"field": "typical", "box": "", "was_box": "", "time1": "80", "was_time1": ""}

    client.post(reverse("score-estimates"), data)

    assert Estimate.objects.get(quantity="box").value == 40


def test_clearing_a_field_takes_the_estimate_back(client, member, rulebook):
    set_estimate(member, "box", "40")

    client.post(reverse("score-estimates"), {"field": "typical", "box": "", "was_box": "40"})

    assert Estimate.objects.get(quantity="box").value is None


def test_the_video_note_can_be_changed_alone(client, member, rulebook):
    set_estimate(member, "video", "8", "August")
    data = {"field": "typical", "video": "8", "was_video": "8"}
    data |= {"video_note": "Official", "was_video_note": "August"}

    client.post(reverse("score-estimates"), data)

    row = Estimate.objects.get(quantity="video")
    assert (row.value, row.note) == (8, "Official")


@pytest.mark.parametrize(
    ("role", "read", "write"),
    [(None, 302, 302), (Role.VIEWER, 200, 403), (Role.MEMBER, 200, 302), (Role.ADMIN, 200, 302)],
)
def test_roles(client, make_user, rulebook, role, read, write):
    if role:
        client.force_login(make_user(role))

    page = client.get(reverse("score"))

    assert page.status_code == read
    assert post(client, box="36").status_code == write
    assert Estimate.objects.exists() == (role in (Role.MEMBER, Role.ADMIN))
    if role == Role.VIEWER:
        assert page.context["form"] is None and "Save estimates" not in page.content.decode()


def test_the_page_takes_a_fixed_number_of_queries(
    client, member, rulebook, django_assert_max_num_queries
):
    with django_assert_max_num_queries(30) as empty:
        client.get(reverse("score"))
    enter(member)

    with django_assert_max_num_queries(len(empty.captured_queries)):
        client.get(reverse("score"))


def test_advice_is_on_the_page_with_its_formula_and_origins(client, member, rulebook):
    enter(member)

    page = client.get(reverse("score"))

    advice = page.context["score"].advice
    assert len(advice["top"]) == 3 and advice["rest"]
    first = advice["top"][0]
    assert first["gain"] and "·" in first["before"]
    assert (first["ours"], first["others"]) == ("estimate", "assumption")
    assert "What gains the most points" in page.content.decode()


def test_over_the_limit_the_only_advice_is_to_get_under_it(client, member, rulebook):
    enter(member, mass="2500")

    page = client.get(reverse("score"))

    score = page.context["score"]
    assert score.excess == "100" and score.advice == {"top": [], "rest": []}
    assert "Take 100 g off first" in page.content.decode()


def test_advice_never_goes_over_the_limit(client, member, rulebook):
    enter(member, mass="2400", payload="1600")  # exactly 4000 g

    advice = client.get(reverse("score")).context["score"].advice

    labels = [row["label"] for row in [*advice["top"], *advice["rest"]]]
    assert "Payload +100 g" not in labels
    assert "100 g from the airframe to the payload" in labels


def test_with_no_data_there_is_no_advice_but_a_sentence(client, member, rulebook):
    page = client.get(reverse("score"))

    assert "No advice yet" in page.content.decode()


def test_a_rulebook_with_a_formula_can_be_chosen_once_there_are_two(
    client, member, rulebook, admin, new_events
):
    from rules import services as rules
    from rules import versions
    from rules.models import RulebookVersion, ScoreFormula

    enter(member)
    assert 'aria-label="Rulebook"' not in client.get(reverse("score")).content.decode()

    fields = {"year": 2027, "revision": "V1", "source_name": "2027.pdf", "source_sha256": "b" * 64}
    draft = versions.copy_version(admin, rulebook.pk, fields | {"published_on": None})
    client.get(reverse("score"), {"version": draft.pk})
    assert client.get(reverse("score"), {"version": draft.pk}).context["version"] == rulebook

    ScoreFormula.objects.filter(version=draft).update(manual_factor="0.5")
    RulebookVersion.objects.filter(pk=rulebook.pk).update(status="archived")
    RulebookVersion.objects.filter(pk=draft.pk).update(
        status="active", activated_at=rulebook.activated_at or admin.date_joined, activated_by=admin
    )
    assert rules.active_version().pk == draft.pk

    now, old = client.get(reverse("score")), client.get(reverse("score"), {"version": rulebook.pk})
    assert now.context["version"].pk == draft.pk and old.context["version"] == rulebook
    assert "2026 V7 is not the active rulebook" in old.content.decode()
    data = {"field": "typical", "version": rulebook.pk, "box": "45", "was_box": "50"}
    saved = client.post(reverse("score-estimates"), data)
    assert f"version={rulebook.pk}" in saved.url


def test_activity_links_to_what_was_changed(client, member, admin, rulebook):
    from score.services import set_base_value

    set_estimate(member, "box", "50")
    set_base_value(admin, "box", "typical", value="30", status="assumption", source="A guess")

    text = client.get(reverse("activity")).content.decode()

    assert "/score/field/?open=box#q-box" in text and "/score/?values=1#values" in text
