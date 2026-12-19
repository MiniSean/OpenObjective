"""The full description of a leaf objective."""

from typing import Any

from reportlab.platypus import Flowable, KeepTogether, Spacer, Table

from ..content import Entry, Report, hours_text, when_text
from .style import (
    BOLD,
    GREY,
    HEADING,
    MARGIN,
    MM,
    PORTRAIT,
    REGULAR,
    SMALL,
    TEXT,
    TEXT_HEIGHT,
    as_markup,
    color_of,
    faded,
    paragraph,
    shortened,
    station,
    width_of,
)

_WIDTH = PORTRAIT[0] - 2 * MARGIN
_HOURS, _NAMES = 58 * MM, 20 * MM


def description(report: Report, entry: Entry) -> Flowable:
    parts = [_Trail(entry), _head(report, entry), _fields(report, entry)]
    return _Together([*parts, Spacer(0, 5 * MM)])


def _head(report: Report, entry: Entry) -> Table:
    number = f'<font color="{entry.color}">{entry.number}</font>'
    title = f"{number}&nbsp;&nbsp;{as_markup(entry.title)}"
    when = when_text(entry, report.planning)
    details = f'{hours_text(entry)}<br/><font color="#{GREY.hexval()[2:]}">{when}</font>'
    return Table(
        [[paragraph(title, HEADING, font=BOLD), paragraph(details, SMALL, right=True)]],
        colWidths=[_WIDTH - _HOURS, _HOURS],
        style=[
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ],
    )


def _fields(report: Report, entry: Entry) -> Table:
    objective = entry.objective
    targets = "<br/>".join(f"•&nbsp;&nbsp;{as_markup(t)}" for t in objective.measurable)
    # What an objective above it needs, holds for this one too.
    needed = report.needs(*entry.above, entry)
    needs = [as_markup(f"{o.number} {o.title}") for o in needed]
    fields = [
        ("Result", as_markup(objective.result)),
        ("Specific", as_markup(objective.specific) or "(not filled in yet)"),
        ("Measurable", targets or "(not filled in yet)"),
        ("Achievable", as_markup(objective.achievable) or "(not filled in yet)"),
        ("Relevant", as_markup(objective.relevant) or "(not filled in yet)"),
        ("Needs", "<br/>".join(needs)),
    ]
    rows = [
        [paragraph(name, SMALL, color=GREY), paragraph(text)]
        for name, text in fields
        if text
    ]
    rows.append([paragraph("Id", SMALL, color=GREY), paragraph(objective.id, SMALL)])
    color = color_of(entry)
    style = [
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBEFORE", (0, 0), (0, -1), 1.6, color),
    ]
    if objective.result:
        style.append(("BACKGROUND", (0, 0), (-1, 0), faded(color, 0.12)))
    # A description that is longer than a page may be divided within a field.
    widths = [_NAMES, _WIDTH - _NAMES]
    return Table(rows, colWidths=widths, style=style, splitInRow=1)


class _Together(KeepTogether):  # type: ignore[misc]
    """Keeps a description on one page, unless it is longer than a page."""

    def split(self, width: float, height: float) -> list[Flowable]:
        parts: list[Flowable] = super().split(width, height)
        # The first part may be a page break, which would not help in that case.
        return self._content[:] if self._H > TEXT_HEIGHT else parts


class _Trail(Flowable):  # type: ignore[misc]
    """The way from the root objective to a leaf, and the target of links to it."""

    def __init__(self, entry: Entry) -> None:
        super().__init__()
        self.entry = entry

    def wrap(self, width: float, height: float) -> tuple[float, float]:
        self.width, self.height = width, (4.4 * MM if self.entry.above else 0)
        return width, self.height

    def draw(self) -> None:
        canvas: Any = self.canv
        entry = self.entry
        canvas.bookmarkHorizontal(entry.objective.id, 0, self.height + 4 * MM)
        if not entry.above:
            return
        stop, link, gap = 2.6 * MM, 5 * MM, 1.8 * MM
        end = stop + width_of(entry.number, BOLD, SMALL) + gap
        room = (self.width - end) / len(entry.above) - stop - link - 2 * gap
        x, y = 1.2 * MM, 2.2 * MM
        base = y - SMALL * 0.35
        for above in entry.above:
            canvas.setFillColor(color_of(entry))
            canvas.setFont(REGULAR, SMALL)
            text = shortened(f"{above.number} {above.title}", REGULAR, SMALL, room)
            canvas.drawString(x + stop, base, text)
            station(canvas, x, y, above, 1 * MM)
            x += stop + width_of(text, REGULAR, SMALL) + gap
            canvas.setLineWidth(1.2)
            canvas.line(x, y, x + link, y)
            x += link + gap / 2
        station(canvas, x, y, entry, 1 * MM)
        canvas.setFont(BOLD, SMALL)
        canvas.setFillColor(color_of(entry))
        canvas.drawString(x + stop, base, entry.number)
