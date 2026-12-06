"""The new actions read as sentences on the Activity page, without the IP for members."""

from django.urls import reverse

from arch import services as arch_services
from arch.models import Node
from progress import services as progress_services
from progress.models import Item


def test_activity_reads_owner_ticks_and_import(imported, admin_user, make_user, client):
    from django.test import RequestFactory

    request = RequestFactory().post("/", REMOTE_ADDR="203.0.113.77")
    arch_services.set_node_owner(
        admin_user, Node.objects.get(key="cam"), "avionics", request=request
    )
    progress_services.tick(admin_user, Item.objects.get(key="p1a").pk, request=request)
    member = make_user()
    client.force_login(member)

    html = client.get(reverse("activity")).content.decode()

    assert "imported" in html and "the model" in html
    assert "gave" in html and "Camera" in html and "Avionics and electrical" in html
    assert "ticked" in html
    assert Item.objects.get(key="p1a").text in html
    assert "203.0.113.77" not in html  # the IP is for admins only


def test_search_finds_elements_and_requirements(imported, viewer_client):
    html = viewer_client.get(reverse("search"), {"q": "kanat camera"}).content.decode()
    assert "Nothing matches" in html  # every word must match

    html = viewer_client.get(reverse("search"), {"q": "CAMERA"}).content.decode()
    assert "Model elements" in html and "Camera" in html
    html = viewer_client.get(reverse("search"), {"q": "4 kg"}).content.decode()
    assert "Requirements" in html and "R01" in html
