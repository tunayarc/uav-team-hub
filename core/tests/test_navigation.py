from core.navigation import nav_for


def test_subpage_keeps_its_section_active():
    active = [item["label"] for item in nav_for("log-detail") if item["active"]]

    assert active == ["Project log"]


def test_similar_prefix_does_not_activate_section():
    # "logbook" must not light up "log": only "log" or "log-..." do.
    assert not any(item["active"] for item in nav_for("logbook"))


def test_unknown_page_has_no_active_section():
    assert not any(item["active"] for item in nav_for(None))
