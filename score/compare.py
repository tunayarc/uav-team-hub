"""Flights and scenarios side by side, all against one field (SPEC §10c). Pure: the view reads."""

from dataclasses import dataclass

from . import flights
from .formats import number, points
from .page import TERM_NAMES, amount
from .scenarios import Values, judge

COLUMNS = 4


@dataclass(frozen=True)
class Column:
    name: str
    kind: str  # "Flight" or "Scenario"
    url: str
    rulebook: str
    formula: object  # rules.ScoreFormula
    limits: Values
    ours: Values
    flight: flights.Flight | None = None


def _cell(text: str = "–", *, origin: str = "", sub: str = "", bad: bool = False) -> dict:
    return {"text": text, "origin": origin, "sub": sub, "bad": bad}


def _of(column: Column, field: Values) -> dict:
    """The column's cells by row: "total", "video", 1, 2 and (task, term code)."""
    if column.flight is None:
        judged = judge(column.formula, column.ours, field, column.limits)
        total, flown = judged.total, (1, 2)
    else:
        scored = flights.score(column.formula, column.flight, field, column.limits)
        judged, total, flown = None, scored["total"], column.flight.tasks
    over = judged.over if judged else scored["over"]
    cells = {}
    for index, task in ((1, total.task1), (2, total.task2)):
        if index not in flown:
            cells[index] = _cell("Not flown")
            continue
        if over:
            cells[index] = _cell("No score", bad=True)
        elif task.why is not None:
            cells[index] = _cell(points(task.points), sub=flights.WHY[task.why], bad=True)
        else:
            floor = "at least " if task.missing else ""
            cells[index] = _cell(f"{floor}{points(task.points)} of {number(task.maximum)}")
        for term in task.terms:
            given = column.ours.get(term.code)
            cells[index, term.code] = _cell(
                amount(term.code, given.value) if given else "Missing",
                origin=given.origin if given else "",
                sub="" if over else f"{points(term.points)} of {number(term.weight)}",
            )
    if judged:
        video = column.ours.get("video")
        if video:
            cells["video"] = _cell(points(video.value), origin=video.origin)
        else:
            cells["video"] = _cell("Missing")
        if over:
            cells["total"] = _cell("No score", sub=over, bad=True)
        else:
            floor = "at least " if judged.at_least else ""
            cells["total"] = _cell(f"{floor}{judged.headline} of {judged.maximum}")
    else:
        points_only = _cell("Task points only")
        cells["total"] = _cell("No score", sub=over, bad=True) if over else points_only
    return cells


def table(columns: list[Column], field: Values) -> dict:
    """{"totals": rows, "terms": rows}; a row is {"label", "others", "basis", "cells"}."""
    found = [_of(column, field) for column in columns]

    def row(key, label, others="", basis=""):
        cells = [
            cells.get(key, _cell()) | {"column": column.name}
            for column, cells in zip(columns, found, strict=True)
        ]
        return {"label": label, "others": others, "basis": basis, "cells": cells}

    totals = [row("total", "Total"), row("video", "Video"), row(1, "Task 1"), row(2, "Task 2")]
    terms = []
    keys = dict.fromkeys(key for cells in found for key in cells if isinstance(key, tuple))
    for index, code in sorted(keys, key=lambda key: key[0]):
        quantity = "setup" if code.startswith("setup") else code
        given = field.get(quantity)
        terms.append(
            row(
                (index, code),
                f"Task {index} · {TERM_NAMES[code]}",
                amount(quantity, given.value) if given else "",
                given.origin if given else "",
            )
        )
    return {"totals": totals, "terms": terms}
