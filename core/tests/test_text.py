import pytest

from core.text import fold


@pytest.mark.parametrize(
    ("text", "folded"),
    [
        ("Tunay Arıcı", "tunay arici"),
        ("TUNAY ARICI", "tunay arici"),
        ("İSTANBUL", "istanbul"),
        ("Iğdır", "igdir"),
        ("Çağrı Şükrü Öztürk", "cagri sukru ozturk"),
        ("  çok   boşluk  ", "cok bosluk"),
        ("Crème brûlée", "creme brulee"),
        ("i̇stanbul", "istanbul"),  # i + combining dot, as str.lower() makes from İ
        ("", ""),
        (None, ""),
    ],
)
def test_fold(text, folded):
    assert fold(text) == folded


def test_fold_matches_either_way_of_typing_a_name():
    assert fold("Arıcı") == fold("ARICI") == fold("arici")
    assert fold("ayşe") in fold("Ayşe Yılmaz")
