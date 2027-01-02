"""The whole brand on one or two pages, to print or to send to somebody (009, FR-815).

It is made when the owner asks, and never kept. What owners wrote is only printed: nothing in it can
become a link, a command, or a form.
"""

import io

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from store_builder.agents.brand import FONTS, contrast
from store_builder.core.database import Record

# Signs that writers like and that the letters of every PDF program do not have.
PLAIN = str.maketrans(
    {
        **dict.fromkeys("\u2018\u2019", "'"),
        **dict.fromkeys("\u201c\u201d\u201e", '"'),
        **dict.fromkeys("\u2013\u2014\u2022", "-"),
        **dict.fromkeys("\u00a0\u202f\u2009", " "),
        "\u200b": "",
        "\u2026": "...",
        "\u20ac": "EUR",
        "\u2122": "(TM)",
    }
)
ELSEWHERE = "[These letters cannot be printed here. Read this part on the page “Brand”.]"
COLORS = {
    "background": "Page",
    "surface": "Cards",
    "text": "Text",
    "primary": "Buttons and links",
    "accent": "Highlights",
}
INK, GRAY = (30, 30, 30), (105, 105, 105)
MARGIN = 20


def printable(text: str) -> str:
    """English and Somali can be printed. For other letters it says where to read them."""
    plain = text.translate(PLAIN)
    try:
        plain.encode("latin-1")
    except UnicodeEncodeError:
        return ELSEWHERE.translate(PLAIN)
    return plain


def _rgb(code: str) -> tuple[int, int, int]:
    return int(code[1:3], 16), int(code[3:5], 16), int(code[5:7], 16)


class _Page(FPDF):
    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", size=9)
        self.set_text_color(*GRAY)
        self.cell(0, 6, f"Page {self.page_no()} of {{nb}}", align="R")

    def text_block(self, text: str, size: float = 10.5, style: str = "") -> None:
        self.set_font("Helvetica", style, size)
        self.multi_cell(0, size * 0.46, printable(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def part(self, title: str, *texts: str) -> None:
        if self.get_y() > self.h - 45:  # a title is never alone at the end of a page
            self.add_page()
        self.ln(4)
        self.set_text_color(*GRAY)
        self.text_block(title, 9.5, "B")
        self.ln(1)
        self.set_text_color(*INK)
        for text in texts:
            self.text_block(text)

    def swatches(self, colors: dict[str, str]) -> None:
        for name, use in COLORS.items():
            top = self.get_y()
            self.set_fill_color(*_rgb(colors[name]))
            self.set_draw_color(*GRAY)
            self.rect(MARGIN + 1, top, 12, 7, style="DF")
            self.set_xy(MARGIN + 16, top)
            self.set_font("Helvetica", size=10.5)
            self.cell(0, 7, f"{colors[name].upper()}   {use}")
            self.set_xy(MARGIN, top + 9)


def brand_pdf(brand: Record, logo: bytes | None = None) -> bytes:
    tone, colors = brand["tone"], brand["colors"]
    pdf = _Page(format="A4")
    pdf.set_margins(MARGIN, MARGIN)
    pdf.set_auto_page_break(True, margin=20)
    pdf.set_title(brand["name"])
    pdf.set_lang("en")
    pdf.add_page()

    primary = colors["primary"]
    back = primary if contrast(primary, "#ffffff") >= 4.5 else "#1e1e1e"
    pdf.set_fill_color(*_rgb(back))
    pdf.rect(0, 0, pdf.w, 9, style="F")
    if logo:
        pdf.image(io.BytesIO(logo), w=60, h=25, keep_aspect_ratio=True)
        pdf.ln(3)
    pdf.set_text_color(*INK)
    pdf.text_block(brand["name"], 26, "B")
    pdf.ln(1)
    pdf.text_block(brand["tagline"], 14)

    pdf.part("Description", brand["description"])
    pdf.part("Colors")
    pdf.swatches(colors)
    font = brand["font"]
    pdf.part("Font", f"{font} ({FONTS[font]})" if font in FONTS else font)
    pdf.part("Tone", tone["tone"])
    for title, words in (
        ("Words to use", tone["use"]),
        ("Words to avoid", tone["avoid"]),
        ("Style", brand["details"]["style_words"]),
    ):
        pdf.part(title, ", ".join(words) or "None")
    pdf.part("Why it fits", brand["details"]["reason"])
    return bytes(pdf.output())
