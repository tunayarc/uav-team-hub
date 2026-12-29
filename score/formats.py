"""How the score's numbers are written."""

from decimal import ROUND_HALF_UP, Decimal


def number(value: Decimal, places: int = 3) -> str:
    """Up to `places` decimals, without trailing zeros."""
    text = f"{value.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP):f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def points(value: Decimal) -> str:
    """Scores have one decimal."""
    return f"{value.quantize(Decimal('0.1'), ROUND_HALF_UP):f}"
