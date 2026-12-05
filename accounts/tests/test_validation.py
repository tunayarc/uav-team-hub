import pytest
from django.core.exceptions import ValidationError

from accounts.validation import clean_person_name, validate_team_email


@pytest.mark.parametrize(
    "email, expected",
    [
        ("e123456@metu.edu.tr", "e123456@metu.edu.tr"),
        ("  Tunay.Arici@METU.EDU.TR ", "tunay.arici@metu.edu.tr"),
    ],
)
def test_university_addresses_are_accepted_and_normalized(email, expected):
    assert validate_team_email(email) == expected


@pytest.mark.parametrize(
    "email",
    [
        "someone@gmail.com",
        "someone@student.metu.edu.tr",  # subdomain
        "someone@evilmetu.edu.tr",  # suffix trick
        "someone@metu.edu.tr.evil.com",
        "a@x.com@metu.edu.tr",  # two @
        "@metu.edu.tr",  # no local part
        "metu.edu.tr",
        "some one@metu.edu.tr",  # space
        "ayşe@metu.edu.tr",  # non-ASCII local part
        "some\none@metu.edu.tr",  # newline inside
        "someone@metu.edu.tṙ",  # look-alike letter
        "",
    ],
)
def test_other_addresses_are_rejected(email):
    with pytest.raises(ValidationError):
        validate_team_email(email)


def test_rejection_message_does_not_say_whether_registered():
    with pytest.raises(ValidationError) as exc:
        validate_team_email("someone@gmail.com")

    assert exc.value.messages == ["Use your university address ending in @metu.edu.tr."]


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Tunay", "Tunay"),
        ("  Arıcı  ", "Arıcı"),
        ("İlkay  Şükrü", "İlkay Şükrü"),
        ("Ay\u0000şe​", "Ayşe"),  # control and zero-width characters
        ("Ayse\nYilmaz", "Ayse Yilmaz"),
    ],
)
def test_person_names_keep_turkish_letters_and_drop_control_characters(raw, expected):
    assert clean_person_name(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", "​", None])
def test_blank_names_are_rejected(raw):
    with pytest.raises(ValidationError):
        clean_person_name(raw)
