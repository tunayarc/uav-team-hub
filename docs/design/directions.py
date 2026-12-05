"""The three directions' neutrals and brand colours (palette rules in palette.py)."""

from palette import Direction, Mode, Swatch, solve

DIRECTIONS = [
    solve(Direction(
        key="drawing-set",
        brand=Swatch("brand", "Brand · drafting cyan", "brand", 214, 0.13, 0.78),
        light=Mode(bg="#ffffff", raised="#f3f5f7", ink="#16191d", muted="#59616b", line="#d9dee4"),
        dark=Mode(bg="#14171b", raised="#1c2026", ink="#e8ecf0", muted="#9ea7b2", line="#2c323a"),
    )),
    solve(Direction(
        key="flight-deck",
        brand=Swatch("brand", "Brand · flight director magenta", "brand", 342, 0.21, 0.74),
        light=Mode(bg="#e6e9ed", raised="#f7f8fa", ink="#101418", muted="#4c5560", line="#c9d0d8"),
        dark=Mode(bg="#090b0e", raised="#13171c", ink="#e4ebf2", muted="#8f9cab", line="#232a33"),
    )),
    solve(Direction(
        key="mission-report",
        brand=Swatch("brand", "Brand · report ink", "brand", 262, 0.055, 0.82, targets=(10.5, 12)),
        light=Mode(bg="#fcfcfd", raised="#f2f3f5", ink="#0e1014", muted="#575d68", line="#e2e4e8"),
        dark=Mode(bg="#101216", raised="#181b20", ink="#f0f1f3", muted="#9ca2ad", line="#272b32"),
    )),
]
