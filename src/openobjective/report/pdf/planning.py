"""One page of the planning: a table with a calendar next to it."""

from collections.abc import Callable

from reportlab.lib.colors import Color, white
from reportlab.platypus import Flowable

from ...dependencies import leaves_of
from ..content import Report, Status, long_date
from ..layout import DAYS_PER_PAGE, Bar, Look, PlanningPage, Row
from .style import (
    BOLD,
    GREY,
    INK,
    LANDSCAPE,
    MARGIN,
    MM,
    PALE,
    RED,
    REGULAR,
    SMALL,
    TITLE,
    add_to_contents,
    color_of,
    faded,
    shortened,
    width_of,
)

_ROW = 4.2 * MM
_WEEK = 8.8 * MM
_DAY = _WEEK / 5
_NUMBER, _HOURS, _END = 1.5 * MM, 75 * MM, 90 * MM
"""Where the number starts, and where the hours and the end date end."""
_CALENDAR = 92 * MM
_WIDTH = _CALENDAR + DAYS_PER_PAGE * _DAY
_HEADINGS = 9 * MM
_ABOVE = 20 * MM
"""Room for the title, the legend and the explanation."""

_NOTE = (
    "Order and hours of completed work are real. The days are not recorded, so "
    "objectives are drawn back to back."
)


class PlanningTable(Flowable):  # type: ignore[misc]
    def __init__(self, report: Report, page: PlanningPage) -> None:
        super().__init__()
        self.report, self.page = report, page
        self.width = LANDSCAPE[0] - 2 * MARGIN
        self.height = _ABOVE + _HEADINGS + len(page.rows) * _ROW

    def draw(self) -> None:
        rows = len(self.page.rows) * _ROW
        self._draw_title(self.height - TITLE)
        self._draw_legend(self.height - 10.5 * MM)
        if any(bar.look is Look.COMPLETED for row in self.page.rows for bar in row.bars):
            self._text(0, self.height - 15.5 * MM, _NOTE, color=GREY)
        self._draw_headings(rows)

        levels = [rows - (index + 1) * _ROW for index in range(len(self.page.rows))]
        for row, y in zip(self.page.rows, levels):
            self._draw_columns(row, y)
        self._draw_calendar(rows)
        for row, y in zip(self.page.rows, levels):
            for bar in row.bars:
                self._draw_bar(bar, y, color_of(row.entry))
        for day, color, dashes in (
            (self.page.target_end, INK, (1, 2)),
            (self.page.today, RED, ()),
        ):
            if day is not None:
                x = _CALENDAR + day * _DAY
                self._line(x, 0, x, rows, color, 1.2, dashes)

    def _text(
        self, x: float, y: float, text: str, font: str = REGULAR, color: Color = INK
    ) -> None:
        self.canv.setFont(font, SMALL)
        self.canv.setFillColor(color)
        self.canv.drawString(x, y, text)

    def _line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: Color,
        width: float,
        dashes: tuple[float, ...] = (),
    ) -> None:
        self.canv.setStrokeColor(color)
        self.canv.setLineWidth(width)
        self.canv.setDash(*([list(dashes)] if dashes else []))
        self.canv.line(x1, y1, x2, y2)
        self.canv.setDash()

    def _draw_title(self, y: float) -> None:
        first, last = self.page.mondays[0], self.page.last_day
        title = f"Planning, {long_date(first)} to {long_date(last)}"
        self.canv.setFont(BOLD, TITLE)
        self.canv.setFillColor(INK)
        self.canv.drawString(0, y, title)
        add_to_contents(self.canv, title, key=f"planning-{self.canv.getPageNumber()}")

    def _draw_legend(self, y: float) -> None:
        """Draw every symbol with the same code as in the calendar."""
        bottom = y + SMALL * 0.35 - _ROW / 2
        middle = bottom + _ROW / 2

        def bar(look: Look) -> Callable[[float], None]:
            shape = Bar(0, 4, look, from_previous_page=False, on_next_page=False)
            return lambda x: self._draw_bar(shape, bottom, GREY, x)

        def in_progress(x: float) -> None:
            for start, look in ((0, Look.COMPLETED), (2, Look.IN_PROGRESS)):
                self._draw_bar(Bar(start, start + 2, look, False, False), bottom, GREY, x)

        def line(color: Color, *dashes: float) -> Callable[[float], None]:
            top, at = bottom + _ROW, 3 * _DAY
            return lambda x: self._line(x + at, bottom, x + at, top, color, 1.2, dashes)

        def shade(x: float) -> None:
            self.canv.setFillColor(PALE)
            self.canv.rect(x, middle - 1.4 * MM, 4 * _DAY, 2.8 * MM, stroke=0, fill=1)

        symbols = [
            (bar(Look.COMPLETED), "Completed"),
            (in_progress, "In progress, spent and left"),
            (bar(Look.TO_DO), "To do"),
            (bar(Look.BRANCH), "Whole branch, first to last objective"),
        ]
        planning = self.report.planning
        schedule = planning.calendar.schedule if planning else None
        if schedule and any(not p.hours_per_week for p in schedule.periods):
            symbols.append((shade, "No hours planned"))
        symbols.append((line(RED), f"Report, {long_date(self.report.today)}"))
        if schedule and schedule.target_end:
            target = f"Target end, {long_date(schedule.target_end)}"
            symbols.append((line(INK, 1, 2), target))
        x = 0.0
        for draw, text in symbols:
            draw(x)
            x += 4 * _DAY + 1.5 * MM
            self._text(x, y, text)
            x += width_of(text, REGULAR, SMALL) + 4.5 * MM

    def _draw_headings(self, y: float) -> None:
        canvas = self.canv
        canvas.setFillColor(INK)
        canvas.rect(0, y, _WIDTH, _HEADINGS, stroke=0, fill=1)
        below, above = y + 1.5 * MM, y + 5.5 * MM
        self._text(_NUMBER, below, "Objective", BOLD, white)
        for text, right in (("Hours", _HOURS), ("Ends", _END)):
            self._text(right - width_of(text, BOLD, SMALL), below, text, BOLD, white)

        months = [f"{monday:%b %Y}" for monday in self.page.mondays]
        for week, monday in enumerate(self.page.mondays):
            x = _CALENDAR + week * _WEEK
            day = str(monday.day)
            self._text(x + 1 * MM, below, day, color=white)
            # A name needs two weeks of room.
            is_new = not week or months[week] != months[week - 1]
            if is_new and months[week : week + 2].count(months[week]) == 2:
                self._text(x + 1 * MM, above, months[week], BOLD, white)

    def _draw_columns(self, row: Row, y: float) -> None:
        entry, totals = row.entry, row.entry.totals
        if not entry.above:
            self.canv.setFillColor(faded(color_of(entry), 0.16))
            self.canv.rect(0, y, _WIDTH, _ROW, stroke=0, fill=1)
        self._line(0, y, _WIDTH, y, PALE, 0.4)

        base = y + _ROW / 2 - SMALL * 0.35
        font = REGULAR if entry.objective.is_leaf and entry.above else BOLD
        self._text(_NUMBER, base, entry.number, BOLD, color_of(entry))
        x = _NUMBER + 9 * MM
        x = max(x, _NUMBER + width_of(entry.number, BOLD, SMALL) + 1.5 * MM)
        room = _HOURS - 9 * MM - x
        self._text(x, base, shortened(entry.title, font, SMALL, room), font)

        planning = self.report.planning
        plan = planning.plans.get(entry.objective.id) if planning else None
        end = f"{plan.end.day} {plan.end:%b %y}" if plan else ""
        if entry.status is Status.COMPLETED:
            end = "done"
        elif entry.objective.is_leaf and not totals.remaining:
            end = "used up" if totals.estimated else "no estimate"
        hours = f"{totals.spent + totals.remaining:g}"
        self._text(_HOURS - width_of(hours, REGULAR, SMALL), base, hours)
        self._text(_END - width_of(end, REGULAR, SMALL), base, end, color=GREY)
        target = leaves_of(entry.objective)[0].id
        self.canv.linkRect("", target, (0, y, _CALENDAR, y + _ROW), relative=1)

    def _draw_calendar(self, height: float) -> None:
        canvas = self.canv
        for item in self.page.breaks:
            x, width = _CALENDAR + item.start * _DAY, (item.end - item.start) * _DAY
            canvas.setFillColor(PALE)
            canvas.rect(x, 0, width, height, stroke=0, fill=1)
            if width > SMALL:
                canvas.saveState()
                canvas.translate(x + width / 2 + SMALL * 0.35, 1.5 * MM)
                canvas.rotate(90)
                room = height - 3 * MM
                self._text(0, 0, shortened(item.title, REGULAR, SMALL, room), color=GREY)
                canvas.restoreState()
        for week in range(len(self.page.mondays) + 1):
            x = _CALENDAR + week * _WEEK
            self._line(x, 0, x, height, PALE, 0.4)

    def _draw_bar(
        self, bar: Bar, y: float, color: Color, left: float = _CALENDAR
    ) -> None:
        canvas = self.canv
        x1, x2 = left + bar.start * _DAY, left + bar.end * _DAY
        if bar.look is Look.BRANCH:
            middle, size = y + _ROW / 2, 2.4
            self._line(x1, middle, x2, middle, color, 1.2)
            if not bar.from_previous_page:
                self._line(x1, middle - size, x1, middle + size, color, 1.2)
            if not bar.on_next_page:
                canvas.setFillColor(color)
                path = canvas.beginPath()
                path.moveTo(x2 - size, middle)
                for x, up in ((x2, size), (x2 + size, 0), (x2, -size)):
                    path.lineTo(x, middle + up)
                path.close()
                canvas.drawPath(path, stroke=0, fill=1)
            return

        x2 = max(x2, x1 + 1.5)  # Also visible without hours.
        bottom, top = y + _ROW * 0.2, y + _ROW * 0.8
        solid = bar.look is Look.COMPLETED
        canvas.setFillColor(color if solid else faded(color, 0.35))
        canvas.rect(x1, bottom, x2 - x1, top - bottom, stroke=0, fill=1)
        dashes = (1.5, 1.2) if bar.look is Look.IN_PROGRESS else ()
        self._line(x1, bottom, x2, bottom, color, 0.7, dashes)
        self._line(x1, top, x2, top, color, 0.7, dashes)
        if not bar.from_previous_page:
            self._line(x1, bottom, x1, top, color, 0.7, dashes)
        if not bar.on_next_page:
            self._line(x2, bottom, x2, top, color, 0.7, dashes)
