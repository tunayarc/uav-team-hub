"""The 2026 rules say what the rulebook says. Every quote is looked up on the page it cites,
in the text of the official PDF (made once with `pdftotext -enc UTF-8 -layout`)."""

import json
import re

import pytest
from django.conf import settings

RULES = json.loads((settings.BASE_DIR / "data/rules/2026-v7.json").read_text(encoding="utf-8"))
TEXT = settings.BASE_DIR / "docs/rules/2026/2026_IHA_Yarismalari_Sartnamesi_TR_V7.txt"
FOOTER = re.compile(r"TÜBİTAK İHA Yarışmaları\s+www\.teknofest\.org\s+\d*")


def plain(text):
    text = FOOTER.sub("", text).replace("●", " ").replace("'", "’")
    return " ".join(text.split())


@pytest.fixture(scope="module")
def pages():
    """The text of printed page N, by N: the file's first page, the cover, is page 0."""
    return TEXT.read_text(encoding="utf-8").split("\f")


@pytest.mark.parametrize("rule", RULES["rules"], ids=lambda rule: rule["code"])
def test_the_quote_is_on_its_page(rule, pages):
    page = rule["page"]
    quote = plain(rule["quote_tr"])
    assert quote in plain(pages[page]) or quote in plain(pages[page] + " " + pages[page + 1])
    assert re.search(rf"\b{page}\s*$", pages[page].rstrip()), "the printed page number"
    others = [int(one) for one in rule.get("other_pages", "").split(", ") if one]
    assert all(0 < one < len(pages) - 1 for one in others)
    assert page not in others


def test_the_agreed_rules():
    rules = {rule["code"]: rule for rule in RULES["rules"]}
    assert len(rules) == len(RULES["rules"]) == 105
    assert sum("checks" in rule for rule in rules.values()) == 14
    # D69: two outcomes go further than their own page, and say so.
    inferred = [code for code, rule in rules.items() if rule.get("outcome_inferred")]
    assert inferred == ["mass-limit", "single-camera"]
    assert all("61" in rules[code]["other_pages"] for code in inferred)
    assert rules["mass-limit"]["checks"] == [
        {
            "type": "mass_max",
            "limit": "4000",
            "unit": "g",
            "category": "payload",
            "units": 2,
            "measurement_type": "takeoff_mass",
        }
    ]
    assert rules["weighed-parts-unchanged"]["outcome"] == "mandatory"
    assert "checks" not in rules["weighed-parts-unchanged"]
    # D70: the checks that can raise the banner.
    banner = {
        code
        for code, rule in rules.items()
        if "checks" in rule and rule["outcome"] in ("eliminated", "cannot_fly")
    }
    assert banner == {
        "mass-limit",
        "single-camera",
        "failsafe-time",
        "power-switch-time",
        "propulsion-unchanged",
    }
