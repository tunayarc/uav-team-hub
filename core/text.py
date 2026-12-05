"""Turkish-aware text folding for search (CLAUDE.md rule 6).

`fold()` maps text to a plain lowercase ASCII-ish form so that "Arıcı", "ARICI"
and "arici" all match. Steps: İ/I/ı become i (before lowercasing, so the
Turkish dotted/dotless pairs do not survive as "i̇"), then ç ğ ö ş ü become
c g o s u, then any other accent is stripped, then case-folded and whitespace
collapsed. Store the result in a `search_text` column and compare folded with
folded.
"""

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
