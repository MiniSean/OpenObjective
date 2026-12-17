"""Sizes, fonts and symbols that all parts of the PDF share."""

from functools import cache
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib.colors import Color, HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Paragraph

from ..content import Entry, Report, Status

MM = 72 / 25.4
PORTRAIT = (210 * MM, 297 * MM)
LANDSCAPE = (297 * MM, 210 * MM)
MARGIN = 14 * MM
FOOTER = 15 * MM
TEXT_HEIGHT = PORTRAIT[1] - MARGIN - FOOTER
"""Height of the text on a portrait page."""

# The only font sizes in a report, in points. They never depend on the contents.
TITLE = 15
HEADING = 9
TEXT = 7.8
SMALL = 6.4

REGULAR, BOLD = "OpenObjective", "OpenObjective-Bold"
_FONTS = {REGULAR: "DejaVuSans.ttf", BOLD: "DejaVuSans-Bold.ttf"}
for _name, _file in _FONTS.items():
    pdfmetrics.registerFont(TTFont(_name, Path(__file__).parent / "fonts" / _file))
pdfmetrics.registerFontFamily(REGULAR, REGULAR, BOLD, REGULAR, BOLD)

INK, GREY, PALE = HexColor("#1E2326"), HexColor("#6B7378"), HexColor("#E1E5E7")
RED = HexColor("#C1121F")


def color_of(entry: Entry) -> Color:
    return HexColor(entry.color)


def faded(color: Color, strength: float) -> Color:
    """A color mixed with white; not transparent, which some printers dislike."""
    parts = (color.red, color.green, color.blue)
    return Color(*(1 - strength + part * strength for part in parts))


@cache
def _style(font: str, size: float, color: str, alignment: int) -> ParagraphStyle:
    return ParagraphStyle(
        "text",
        fontName=font,
        fontSize=size,
        leading=size * 1.35,
        textColor=HexColor(color),
        alignment=alignment,
    )


def paragraph(
    markup: str,
    size: float = TEXT,
    *,
    font: str = REGULAR,
    color: Color = INK,
    right: bool = False,
) -> Paragraph:
    """Text that is spread over lines. Texts of the user have to be escaped."""
    return Paragraph(markup, _style(font, size, "#" + color.hexval()[2:], 2 * right))


def as_markup(text: str) -> str:
    return escape(text).replace("\n", "<br/>")


def width_of(text: str, font: str, size: float) -> float:
    width: float = pdfmetrics.stringWidth(text, font, size)
    return width


def shortened(text: str, font: str, size: float, width: float) -> str:
    """The text, or as much of it as fits with … behind it."""
    if width_of(text, font, size) <= width:
        return text
    while text and width_of(text + "…", font, size) > width:
        text = text[:-1].rstrip()
    return text + "…"


def station(canvas: Any, x: float, y: float, entry: Entry, radius: float) -> None:
    """Draw a circle that is filled as far as the objective is completed."""
    color = color_of(entry)
    canvas.setStrokeColor(color)
    canvas.setLineWidth(radius * 0.36)
    canvas.setFillColor(color if entry.status is Status.COMPLETED else white)
    canvas.circle(x, y, radius, stroke=1, fill=1)
    if entry.status is Status.IN_PROGRESS:
        totals = entry.totals
        part = totals.completed_leaves / totals.leaves
        if entry.objective.is_leaf:
            part = totals.spent / totals.estimated if totals.estimated else 0.5
        box = (x - radius, y - radius, x + radius, y + radius)
        canvas.setFillColor(color)
        canvas.wedge(*box, 90, -360 * min(max(part, 0.12), 0.88), stroke=0, fill=1)


def missing_characters(report: Report) -> str:
    """Characters in the report that the font does not have."""
    known = pdfmetrics.getFont(REGULAR).face.charToGlyph
    texts = [report.title]
    for entry in report.entries.values():
        objective = entry.objective
        texts += [objective.title, objective.specific, *objective.measurable]
        texts += [objective.achievable, objective.relevant, objective.result]
    used = set("".join(texts)) - {"\n"}
    return "".join(sorted(character for character in used if ord(character) not in known))


class Heading(Flowable):  # type: ignore[misc]
    """The title of a part, which is also in the table of contents of the viewer."""

    keepWithNext = True

    def __init__(self, text: str, color: Color) -> None:
        super().__init__()
        self.text, self.color = text, color

    def wrap(self, width: float, height: float) -> tuple[float, float]:
        self.paragraph = paragraph(as_markup(self.text), TITLE, font=BOLD)
        _, self.height = self.paragraph.wrap(width, height)
        return width, self.height + 4 * MM

    def draw(self) -> None:
        self.paragraph.drawOn(self.canv, 0, 4 * MM)
        add_to_contents(self.canv, self.text)


def add_to_contents(canvas: Any, title: str, key: str = "") -> None:
    canvas.bookmarkPage(key or title)
    canvas.addOutlineEntry(title, key or title)
