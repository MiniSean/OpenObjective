"""Draws a report as PDF. Only this package knows ReportLab."""

from dataclasses import dataclass
from io import BytesIO

from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Flowable,
    Frame,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
)

from ..content import Entry, Report, long_date
from ..layout import planning_pages
from .objectives import description
from .overview import OverviewHeadings, overview
from .planning import PlanningTable
from .style import (
    FOOTER,
    GREY,
    INK,
    LANDSCAPE,
    MARGIN,
    MM,
    PORTRAIT,
    REGULAR,
    SMALL,
    Heading,
    missing_characters,
)


@dataclass(frozen=True)
class Pdf:
    data: bytes
    missing_characters: str
    """Characters that the font does not have, so that they cannot be read."""


def create_pdf(report: Report) -> Pdf:
    """Draw a report. The same report always gives the same file."""
    stream = BytesIO()
    document = BaseDocTemplate(stream, title=report.title, invariant=1)
    headings = OverviewHeadings()

    def footer(canvas, document):  # type: ignore[no-untyped-def]
        width, _ = canvas._pagesize
        canvas.setFont(REGULAR, SMALL)
        canvas.setFillColor(GREY)
        text = f"{report.title}   |   {long_date(report.today)}"
        canvas.drawString(MARGIN, 9 * MM, text)
        canvas.drawRightString(width - MARGIN, 9 * MM, str(document.page))

    def footer_and_headings(canvas, document):  # type: ignore[no-untyped-def]
        footer(canvas, document)  # type: ignore[no-untyped-call]
        width, height = canvas._pagesize
        headings.wrap(width - 2 * MARGIN, height)
        headings.drawOn(canvas, MARGIN, height - MARGIN - headings.height)

    document.addPageTemplates(
        [
            PageTemplate("portrait", [_frame(PORTRAIT)], footer, pagesize=PORTRAIT),
            PageTemplate(
                "overview",
                [_frame(PORTRAIT, above=headings.height)],
                footer_and_headings,
                pagesize=PORTRAIT,
            ),
            PageTemplate("landscape", [_frame(LANDSCAPE)], footer, pagesize=LANDSCAPE),
        ]
    )
    document.build(_contents(report, headings))
    return Pdf(stream.getvalue(), missing_characters(report))


def _frame(size: tuple[float, float], above: float = 0) -> Frame:
    width, height = size
    height -= MARGIN + FOOTER + above
    return Frame(MARGIN, FOOTER, width - 2 * MARGIN, height, 0, 0, 0, 0)


def _contents(report: Report, headings: OverviewHeadings) -> list[Flowable]:
    story: list[Flowable] = [NextPageTemplate("overview")]
    story += overview(report, headings)
    for page in planning_pages(report):
        story += [NextPageTemplate("landscape"), PageBreak(), PlanningTable(report, page)]
    story.append(NextPageTemplate("portrait"))
    story.append(PageBreak())
    lists: list[tuple[str, list[Entry]]] = [
        ("Completed objectives", report.completed),
        ("Open objectives", report.open),
        ("Side objectives", report.side),
    ]
    for title, entries in lists:
        if entries:
            story += [CondPageBreak(60 * MM), Heading(title, INK)]
            story += [description(report, entry) for entry in entries]
    return story
