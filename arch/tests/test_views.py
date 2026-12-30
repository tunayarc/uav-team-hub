"""The Architecture and Glossary pages and the owner writes (SPEC §4, §4.1)."""

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import Role
from arch.models import Edge, Node
from arch.page import VM_ARROWS, vm_rects, vmodel
from audit.actions import Action

PAGE = reverse("architecture")


def node(key):
    return Node.objects.select_related("layer").get(key=key)


def first_node(layer):
    return Node.objects.live().filter(layer__key=layer, kind__in=["fn", "act", "lc", "pn"]).first()


def node_owner_url(n):
    return reverse("architecture-node-owner", args=[n.key])


# --- reading ------------------------------------------------------------------------


def test_anonymous_is_sent_to_sign_in(client, imported):
    response = client.get(PAGE)

    assert response.status_code == 302
    assert reverse("account_login") in response["Location"]


@pytest.mark.parametrize("layer", ["oa", "sa", "la", "pa"])
def test_every_layer_renders_for_a_viewer(viewer_client, imported, layer):
    response = viewer_client.get(PAGE, {"layer": layer})

    assert response.status_code == 200
    html = response.content.decode()
    assert 'id="dia-data"' in html
    assert 'id="progress"' in html
    assert response.context["layer"].key == layer


def test_viewer_sees_no_forms(viewer_client, imported):
    n = first_node("la")
    html = viewer_client.get(PAGE, {"layer": "la", "node": n.key}).content.decode()

    assert "/tick/" not in html and "/owner/" not in html
    assert "Change the owner" not in html
    assert "Add a step" not in html


def test_member_sees_tick_add_and_owner_forms(member_client, imported):
    n = first_node("la")
    html = member_client.get(PAGE, {"layer": "la", "node": n.key}).content.decode()

    assert "/tick/" in html
    assert "Add a step" in html
    assert node_owner_url(n) in html


def test_owner_form_is_not_offered_on_oa_and_sa(member_client, imported):
    for layer in ("oa", "sa"):
        n = first_node(layer)
        html = member_client.get(PAGE, {"layer": layer, "node": n.key}).content.decode()
        assert "/owner/" not in html


@pytest.mark.parametrize("query", [{"layer": "xx"}, {"layer": "sa", "node": "no-such-node"}])
def test_unknown_layer_or_node_is_404(viewer_client, imported, query):
    assert viewer_client.get(PAGE, query).status_code == 404


def test_node_of_another_layer_redirects_to_its_layer(viewer_client, imported):
    n = first_node("sa")

    response = viewer_client.get(PAGE, {"layer": "oa", "node": n.key})

    assert response.status_code == 302
    assert response["Location"] == f"{PAGE}?layer=sa&node={n.key}#details"


def test_unknown_owner_filter_is_ignored(viewer_client, imported):
    response = viewer_client.get(PAGE, {"layer": "la", "owner": "<b>"})

    assert response.status_code == 200
    assert response.context["owner"] == ""


def test_without_a_model_the_page_says_how_to_import(viewer_client):
    html = viewer_client.get(PAGE).content.decode()

    assert "The model is not imported yet" in html
    assert "import_model" in html


def test_a_label_with_markup_renders_inert(viewer_client, imported):
    n = first_node("la")
    Node.objects.filter(pk=n.pk).update(label="</script><img src=x onerror=alert(1)>")

    html = viewer_client.get(PAGE, {"layer": "la", "node": n.key}).content.decode()

    assert "<img src=x onerror" not in html
    assert "\\u003C/script\\u003E" in html  # the diagram data, escaped by json_script


def test_architecture_links_to_the_glossary(viewer_client, imported):
    html = viewer_client.get(reverse("architecture")).content.decode()
    layer = html.split('class="layerhead"')[1].split("</section>")[0]
    assert '<a href="/glossary/">Glossary</a>' in layer


def test_glossary_lists_the_terms(viewer_client, imported):
    response = viewer_client.get(reverse("glossary"))

    assert response.status_code == 200
    assert len(response.context["terms"]) == len(imported["gloss"])


def test_page_is_never_cached(viewer_client, imported):
    response = viewer_client.get(PAGE)

    assert "no-store" in response["Cache-Control"]
    assert "X-Requested-With" in response["Vary"]


# --- the owner writes ---------------------------------------------------------------


def test_owner_post_needs_sign_in(client, imported, new_events):
    response = client.post(node_owner_url(first_node("la")), {"subteam": "avionics"})

    assert response.status_code == 302
    assert reverse("account_login") in response["Location"]
    assert new_events() == []


def test_viewer_cannot_set_an_owner(viewer_client, imported, new_events):
    response = viewer_client.post(node_owner_url(first_node("la")), {"subteam": "avionics"})

    assert response.status_code == 403
    assert new_events() == []


def test_owner_url_is_post_only(member_client, imported):
    assert member_client.get(node_owner_url(first_node("la"))).status_code == 405


def test_member_sets_a_node_owner_and_returns_to_the_element(member_client, imported, new_events):
    n = first_node("la")

    response = member_client.post(
        node_owner_url(n), {"subteam": "avionics", "layer": "la", "node": n.key, "owner": "me"}
    )

    assert response.status_code == 302
    assert response["Location"] == f"{PAGE}?layer=la&node={n.key}&owner=me#details"
    assert node(n.key).owner_subteam == "avionics"
    assert [e.action for e in new_events()] == [Action.NODE_OWNER_CHANGE]


def test_owner_post_for_an_oa_node_is_404(member_client, imported, new_events):
    response = member_client.post(node_owner_url(first_node("oa")), {"subteam": "avionics"})

    assert response.status_code == 404
    assert new_events() == []


def test_forged_return_fields_are_ignored(member_client, imported):
    n = first_node("pa")

    response = member_client.post(
        node_owner_url(n),
        {"subteam": "", "layer": "javascript:alert(1)", "node": "//evil.example", "owner": "x"},
    )

    assert response.status_code == 302
    assert response["Location"] == f"{PAGE}?layer=pa&node={n.key}#details"


def test_a_deactivated_person_is_refused(member_client, imported, make_user, new_events):
    gone = make_user(Role.MEMBER, active=False, subteam="avionics")
    n = first_node("la")

    response = member_client.post(node_owner_url(n), {"subteam": "", "person": gone.pk})

    assert response.status_code == 302
    assert node(n.key).owner_person is None
    assert new_events() == []


def test_member_sets_an_interface_owner(member_client, imported, new_events):
    edge = Edge.objects.live().filter(layer__key="pa").first()

    response = member_client.post(
        reverse("architecture-edge-owner", args=[edge.pk]),
        {"subteam": "structures", "layer": "pa"},
    )

    assert response.status_code == 302
    assert response["Location"].endswith(f"#if-{edge.pk}")
    edge.refresh_from_db()
    assert edge.owner_subteam == "structures"
    assert [e.action for e in new_events()] == [Action.EDGE_OWNER_CHANGE]


def test_interface_owner_only_on_pa(member_client, imported, new_events):
    edge = Edge.objects.live().exclude(layer__key="pa").first()

    response = member_client.post(
        reverse("architecture-edge-owner", args=[edge.pk]), {"subteam": "structures"}
    )

    assert response.status_code == 404
    assert new_events() == []


def test_owner_post_without_csrf_token_is_refused(member, imported, new_events):
    client = Client(enforce_csrf_checks=True)
    client.force_login(member)

    response = client.post(node_owner_url(first_node("la")), {"subteam": "avionics"})

    assert response.status_code == 403
    assert new_events() == []


def test_a_script_request_gets_the_page_not_a_redirect(member_client, imported):
    n = first_node("la")

    response = member_client.post(
        node_owner_url(n),
        {"subteam": "avionics", "layer": "la", "node": n.key},
        headers={"X-Requested-With": "fetch"},
    )

    assert response.status_code == 200
    assert "no-store" in response["Cache-Control"]
    assert "X-Requested-With" in response["Vary"]
    assert response.context["selected"].key == n.key


def test_only_the_architecture_page_loads_its_script(viewer_client, imported):
    assert "js/arch.js" in viewer_client.get(PAGE).content.decode()
    assert "js/arch.js" not in viewer_client.get(reverse("glossary")).content.decode()


def test_vmodel_arrows_cross_no_box():
    """The design and verification arrows run around the boxes, never through a box or its text."""

    class NoRail:
        def phase(self, key):
            return None

    rects = vm_rects(vmodel(NoRail()))
    for arrow in VM_ARROWS:
        for (x1, y1), (x2, y2) in zip(arrow, arrow[1:], strict=False):
            steps = max(abs(x2 - x1), abs(y2 - y1))
            for i in range(steps + 1):
                px = x1 + (x2 - x1) * i / steps
                py = y1 + (y2 - y1) * i / steps
                for x, y, w, h in rects:
                    assert not (x < px < x + w and y < py < y + h), (arrow, (px, py), (x, y))
