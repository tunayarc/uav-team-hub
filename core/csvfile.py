"""CSV files that a spreadsheet opens as they are meant (SPEC §8, §10)."""

import csv
import io
from collections.abc import Iterable

BOM = "\ufeff"  # Excel then reads UTF-8, so the Turkish letters survive


def csv_text(value: str) -> str:
    """A text cell that a spreadsheet will not run as a formula."""
    if value.lstrip()[:1] in ("=", "+", "-", "@") or value[:1] in ("\t", "\r", "\n"):
        return f"'{value}"
    return value


def to_csv(header: list[str], rows: Iterable[list]) -> str:
    """The file's text, with a BOM. Every text cell goes through `csv_text`."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    for row in rows:
        writer.writerow([csv_text(cell) if isinstance(cell, str) else cell for cell in row])
    return BOM + out.getvalue()
