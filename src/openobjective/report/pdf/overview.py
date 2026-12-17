"""The overview: one line per objective, with the branches next to it."""

from typing import Any

from reportlab.lib.colors import Color
from reportlab.platypus import Flowable, Spacer

from ...dependencies import leaves_of
from ..content import Entry, Report, Status
from ..layout import Arrival, branches_of
from .style import (
    BOLD,
    GREY,
    HEADING,
    INK,
    MM,
    REGULAR,
    SMALL,
    TEXT,
    Heading,
    as_markup,
    color_of,
    paragraph,
    station,
    width_of,
)

_LANE = 5.2 * MM
_LEFT, _SPENT, _NEEDS = 17 * MM, 24 * MM, 22 * MM
"""Widths of the columns at the right side."""


def overview(report: Report, headings: "OverviewHeadings") -> list[Flowable]:
    entries = list(report.entries.values())
    if not entries:
        return [Heading(report.title, INK), paragraph("There are no objectives yet.")]
    lanes = max(branches_of(entry).station for entry in entries)
    numbers = max(width_of(entry.number, BOLD, TEXT) for entry in entries)
    headings.number_at = (lanes + 1) * _LANE
    headings.title_at = headings.number_at + numbers + 3 * MM
    lines = [_Line(report, entry, headings) for entry in entries]
    summary = paragraph(as_markup(report.summary))
    return [Heading(report.title, INK), summary, Spacer(0, 3 * MM), headings, *lines]


class OverviewHeadings(Flowable):  # type: ignore[misc]
    """The headings of the columns, which also decide where these are."""

    def __init__(self) -> None:
        super().__init__()
        self.height = 5 * MM
        self.number_at = self.title_at = 0.0

    def wrap(self, width: float, height: float) -> tuple[float, float]:
        self.width = width
        return width, self.height

    def draw(self) -> None:
        self.canv.setFont(REGULAR, SMALL)
        self.canv.setFillColor(GREY)
        at = 1.5 * MM
        self.canv.drawString(self.number_at, at, "Objective")
        self.canv.drawRightString(self.width - _LEFT - _SPENT, at, "Needs")
        self.canv.drawRightString(self.width - _LEFT, at, "Spent / estimated")


class _Line(Flowable):  # type: ignore[misc]
    def __init__(self, report: Report, entry: Entry, columns: OverviewHeadings) -> None:
        super().__init__()
        self.entry, self.columns = entry, columns
        self.is_root = not entry.above
        # A parent may not be the last line of a page.
        self.keepWithNext = not entry.objective.is_leaf
        self.target = leaves_of(entry.objective)[0].id

        title = as_markup(entry.title)
        if entry.objective.side:
            title += f' <font name="{REGULAR}" size="{SMALL}">(side objective)</font>'
        font = REGULAR if entry.objective.is_leaf and not self.is_root else BOLD
        self.title = paragraph(title, HEADING if self.is_root else TEXT, font=font)
        needs = ", ".join(needed.number for needed in report.needs(entry))
        self.needs = paragraph(needs, SMALL, color=GREY, right=True)

    def wrap(self, width: float, height: float) -> tuple[float, float]:
        room = width - self.columns.title_at - _LEFT - _SPENT - _NEEDS
        _, title = self.title.wrap(room, height)
        _, needs = self.needs.wrap(_NEEDS - 2 * MM, height)
        self.width = width
        self.height = max(title, needs) + (3.4 if self.is_root else 1.8) * MM
        return width, self.height

    def draw(self) -> None:
        canvas, entry = self.canv, self.entry
        middle = self.height / 2 - (0.6 * MM if self.is_root else 0)
        _draw_branches(canvas, entry, self.height, middle)

        canvas.setFont(BOLD, TEXT)
        canvas.setFillColor(color_of(entry))
        base = middle - TEXT * 0.35
        canvas.drawString(self.columns.number_at, base, entry.number)
        title_at = self.columns.title_at
        self.title.drawOn(canvas, title_at, middle - self.title.height / 2)
        right = self.width - _LEFT - _SPENT
        at = right - self.needs.width
        self.needs.drawOn(canvas, at, middle - self.needs.height / 2)

        totals = entry.totals
        canvas.setFont(REGULAR if entry.objective.is_leaf else BOLD, SMALL)
        canvas.setFillColor(INK)
        base = middle - SMALL * 0.35
        spent = f"{totals.spent:g} / {totals.estimated:g} h"
        canvas.drawRightString(self.width - _LEFT, base, spent)
        left = f"{totals.remaining:g} h left"
        if entry.status is Status.COMPLETED:
            left = "done"
        elif entry.objective.is_leaf and not totals.estimated:
            left = "no estimate"
        canvas.setFillColor(GREY)
        canvas.drawRightString(self.width, base, left)

        box = (self.columns.number_at, 0, self.width, self.height)
        canvas.linkRect("", self.target, box, relative=1)


def _draw_branches(canvas: Any, entry: Entry, top: float, middle: float) -> None:
    branches = branches_of(entry)
    color = color_of(entry)
    at = branches.station

    def x(lane: int) -> float:
        return (lane + 0.45) * _LANE

    def line(color: Color, *points: float) -> None:
        canvas.setStrokeColor(color)
        canvas.line(*points)

    canvas.saveState()
    canvas.setLineWidth(1.6)
    if entry.side:
        canvas.setDash(2, 2)
    else:
        canvas.setLineCap(2)  # A bit longer, so that the pieces of a lane join.
    if branches.continues:
        line(color, x(at), middle, x(at), 0)
    if branches.arrival is Arrival.ALONG:
        line(color, x(at), top, x(at), middle)
    elif branches.arrival is Arrival.START:
        line(color, x(at - 1), middle, x(at), middle)
    elif branches.arrival is Arrival.BRANCH:
        corner = (x(at - 1), middle)
        canvas.setStrokeColor(color)
        canvas.bezier(x(at - 1), top, *corner, *corner, x(at), middle)
    for lane in branches.passing:
        start = middle if branches.arrival is Arrival.START else top
        line(color if lane else INK, x(lane), start, x(lane), 0)
    canvas.restoreState()
    radius = 1.4 if entry.objective.is_leaf else 1.8
    station(canvas, x(at), middle, entry, radius * MM)
