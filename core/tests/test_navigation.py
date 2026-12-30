import re

from django.urls import reverse

from core.navigation import nav_for


def test_subpage_keeps_its_section_active():
    active = [item["label"] for item in nav_for("log-detail") if item["active"]]

    assert active == ["Project log"]


def test_similar_prefix_does_not_activate_section():
    # "logbook" must not light up "log": only "log" or "log-..." do.
    assert not any(item["active"] for item in nav_for("logbook"))


def test_unknown_page_has_no_active_section():
    assert not any(item["active"] for item in nav_for(None))


def test_the_glossary_comes_after_everything_else(member_client):
    html = member_client.get(reverse("glossary")).content.decode()
    rail = html.split('<nav class="rail"')[1].split("</nav>")[0]
    listed, foot = rail.split("</ul>")
    assert "Glossary" not in listed
    assert foot.index('href="/glossary/" aria-current="page"') < foot.index("railtoggle")
    sheet = html.split('class="sheet-nav"')[1].split("</div>")[0]
    assert re.findall(r'<a [^>]*href="([^"]+)"', sheet)[-1] == "/glossary/"
