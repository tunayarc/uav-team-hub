"""Turkish-aware text folding for search (CLAUDE.md rule 6).

`fold()` maps text to a plain lowercase ASCII-ish form so that "Arıcı", "ARICI"
and "arici" all match. Steps: İ/I/ı become i (before lowercasing, so the
Turkish dotted/dotless pairs do not survive as "i̇"), then ç ğ ö ş ü become
c g o s u, then any other accent is stripped, then case-folded and whitespace
collapsed. Store the result in a `search_text` column and compare folded with
folded.
"""

import re
import unicodedata

_TURKISH = str.maketrans(
    {
        "İ": "i",
        "I": "i",
        "ı": "i",
        "Ç": "c",
        "ç": "c",
        "Ğ": "g",
        "ğ": "g",
        "Ö": "o",
        "ö": "o",
        "Ş": "s",
        "ş": "s",
        "Ü": "u",
        "ü": "u",
    }
)


def fold(text: str | None) -> str:
    """Folded form of `text` for search; empty string for None."""
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text).translate(_TURKISH)
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(stripped.casefold().split())


def clean_line(text: str | None) -> str:
    """One line of plain text: whitespace (line breaks too) collapsed, and control and
    invisible characters removed. A right-to-left override can make a name read as another."""
    line = " ".join((text or "").split())
    return "".join(c for c in line if not unicodedata.category(c).startswith("C")).strip()


def clean_lines(text: str | None) -> str:
    """The same for text of several lines, which keeps its lines and inner spaces."""
    lines = (text or "").strip().splitlines()
    return "\n".join(
        "".join(c for c in line if c == "\t" or not unicodedata.category(c).startswith("C"))
        for line in lines
    )


_TURKISH_LETTERS = re.compile("[çğıöşüÇĞİÖŞÜ]")
_TURKISH_WORDS = re.compile(
    r"\b(ve|bir|bu|için|ile|ama|çok|değil|oldu|yok|var|sonra|neden|gibi|kadar|daha"
    r"|uçuş|uçak|kalkış|iniş)\b",
    re.IGNORECASE,
)


def detect_language(text: str | None) -> str:
    """'tr' when the text has a Turkish letter or a common Turkish word, else 'en'.

    The prototype's rule (docs/prototype/index.html), used to tag log entries; the author
    can override it. "Turkish letters" include the capital dotted İ.
    """
    text = text or ""
    return "tr" if _TURKISH_LETTERS.search(text) or _TURKISH_WORDS.search(text) else "en"
