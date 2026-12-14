"""
pdf_exporter.py

Builds the final downloadable PDF from a completed PaperDraft, using
ReportLab. Supports single-column and double-column layouts via
ReportLab's frame/page-template system - no external LaTeX dependency,
so this works even on a machine with no LaTeX installed at all.

This does not attempt to pixel-match the official IEEEtran/acmart/
elsarticle/llncs templates - those are house styles maintained by the
journals themselves. What it produces is a clean, correctly-structured
academic paper in the general shape of those styles, which the user can
reformat into the official template later if a specific venue requires it.

Column layout note: the title/abstract/keywords block is always single
column; everything from the first body section (Introduction) onward
uses the selected layout. Getting the body to switch column layout
IMMEDIATELY (not just once the current page happens to fill up) requires
an explicit FrameBreak() right after queuing the new page template - a
bare NextPageTemplate() alone only takes effect once the page naturally
ends, which would otherwise leave the first body section rendering at
the old single-column width.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Image,
    NextPageTemplate, FrameBreak,
)

import config
from modules.paper_generator import PaperDraft
from modules.reference_generator import ReferenceList
from modules.diagram_generator import DiagramResult
from modules.viva_generator import VivaPackage

SECTION_NUMBERING_STYLE = {
    "IEEE": "roman", "Springer": "none", "Elsevier": "arabic", "ACM": "arabic",
}

ROMAN_NUMERALS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI"]


def _section_heading_text(journal: str, index: int, section_name: str) -> str:
    style = SECTION_NUMBERING_STYLE.get(journal, "arabic")
    if style == "roman":
        number = ROMAN_NUMERALS[index] if index < len(ROMAN_NUMERALS) else str(index + 1)
        return f"{number}. {section_name.upper()}"
    if style == "arabic":
        return f"{index + 1}. {section_name}"
    return section_name


def _build_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="PaperTitle", fontSize=16, leading=20, alignment=TA_CENTER, spaceAfter=6, fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="AuthorBlock", fontSize=10, leading=13, alignment=TA_CENTER, spaceAfter=14))
    styles.add(ParagraphStyle(name="SectionHeading", fontSize=11, leading=14, spaceBefore=10, spaceAfter=4, fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="BodyJustified", fontSize=9.5, leading=13, alignment=TA_JUSTIFY, spaceAfter=6))
    styles.add(ParagraphStyle(name="ReferenceEntry", fontSize=9, leading=12, spaceAfter=3, leftIndent=12, firstLineIndent=-12))
    styles.add(ParagraphStyle(name="Notice", fontSize=8.5, leading=11, spaceAfter=8, textColor=colors.HexColor("#555555"), fontName="Helvetica-Oblique"))
    styles.add(ParagraphStyle(name="CaptionText", fontSize=8.5, leading=11, alignment=TA_CENTER, fontName="Helvetica-Oblique", spaceAfter=10))
    return styles


def _make_two_column_template(page_width, page_height, margin):
    col_gap = 0.25 * inch
    col_width = (page_width - 2 * margin - col_gap) / 2
    col_height = page_height - 2 * margin
    left_frame = Frame(margin, margin, col_width, col_height, id="left")
    right_frame = Frame(margin + col_width + col_gap, margin, col_width, col_height, id="right")
    return PageTemplate(id="TwoColumn", frames=[left_frame, right_frame])


def _make_single_column_template(page_width, page_height, margin):
    frame = Frame(margin, margin, page_width - 2 * margin, page_height - 2 * margin, id="single")
    return PageTemplate(id="OneColumn", frames=[frame])


def _clean_paragraph_text(text: str) -> str:
    """Escape characters ReportLab would otherwise interpret as markup."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _scaled_image(path: Path, max_width: float) -> Image:
    from PIL import Image as PILImage
    with PILImage.open(path) as img:
        w, h = img.size
    ratio = max_width / w
    return Image(str(path), width=max_width, height=h * ratio)


def build_pdf(
    draft: PaperDraft,
    references: ReferenceList,
    diagrams: DiagramResult | None,
    output_path: Path | None = None,
    viva_package: VivaPackage | None = None,
) -> Path:
    output_path = Path(output_path) if output_path else config.OUTPUT_DIR / f"{draft.config.journal}_paper.pdf"
    styles = _build_styles()

    page_width, page_height = letter
    margin = 0.6 * inch

    doc = BaseDocTemplate(str(output_path), pagesize=letter,
                           leftMargin=margin, rightMargin=margin, topMargin=margin, bottomMargin=margin)

    single_col = _make_single_column_template(page_width, page_height, margin)
    two_col = _make_two_column_template(page_width, page_height, margin)
    doc.addPageTemplates([single_col, two_col])

    story = []

    # --- Title block (always single column) ---
    story.append(Paragraph(_clean_paragraph_text(draft.title), styles["PaperTitle"]))

    author_lines = []
    for a in draft.config.authors:
        line = _clean_paragraph_text(a.name)
        if a.affiliation_line:
            line += ", " + _clean_paragraph_text(a.affiliation_line)
        if a.email:
            line += " (" + _clean_paragraph_text(a.email) + ")"
        author_lines.append(line)
    # <br/> is a real ReportLab paragraph tag, safe to join after each
    # author's own text has already been escaped individually above.
    story.append(Paragraph("<br/>".join(author_lines), styles["AuthorBlock"]))

    if "Abstract" in draft.sections:
        story.append(Paragraph("<b>Abstract</b> - " + _clean_paragraph_text(draft.sections["Abstract"]), styles["BodyJustified"]))
    if "Keywords" in draft.sections:
        story.append(Paragraph("<b>Keywords</b> - " + _clean_paragraph_text(draft.sections["Keywords"]), styles["BodyJustified"]))

    # --- Body sections ---
    body_sections = [s for s in draft.sections if s not in ("Abstract", "Keywords")]

    target_template = "TwoColumn" if draft.config.layout == "double" else "OneColumn"
    story.append(NextPageTemplate(target_template))
    # Force the switch to take effect immediately - see module docstring.
    story.append(FrameBreak())

    section_index = 0
    for section_name in body_sections:
        heading = _section_heading_text(draft.config.journal, section_index, section_name)
        section_index += 1

        story.append(Paragraph(_clean_paragraph_text(heading), styles["SectionHeading"]))
        text = draft.sections[section_name]
        for paragraph_text in text.split("\n\n"):
            paragraph_text = paragraph_text.strip()
            if paragraph_text:
                story.append(Paragraph(_clean_paragraph_text(paragraph_text), styles["BodyJustified"]))

        if section_name == "System Architecture" and diagrams and diagrams.figures:
            for fig_number, figure in enumerate(diagrams.figures, start=1):
                if figure.path and figure.path.exists():
                    story.append(_scaled_image(figure.path, max_width=3.0 * inch))
                    story.append(Paragraph(f"Fig. {fig_number}. {figure.caption}", styles["CaptionText"]))

    # --- References ---
    if references.entries:
        story.append(Paragraph(_section_heading_text(draft.config.journal, section_index, "References"), styles["SectionHeading"]))
        section_index += 1
        story.append(Paragraph(_clean_paragraph_text(references.verification_notice), styles["Notice"]))
        for entry in references.entries:
            story.append(Paragraph(_clean_paragraph_text(entry), styles["ReferenceEntry"]))

    # --- Viva questions (optional) ---
    if viva_package and viva_package.questions:
        story.append(Paragraph(_section_heading_text(draft.config.journal, section_index, "Viva Questions"), styles["SectionHeading"]))
        for q in viva_package.questions:
            story.append(Paragraph(f"<b>[{q.difficulty}] Q:</b> {_clean_paragraph_text(q.question)}", styles["BodyJustified"]))
            story.append(Paragraph(f"<b>A:</b> {_clean_paragraph_text(q.answer)}", styles["BodyJustified"]))

        if viva_package.elevator_pitch:
            story.append(Paragraph("Elevator Pitch", styles["SectionHeading"]))
            story.append(Paragraph(_clean_paragraph_text(viva_package.elevator_pitch), styles["BodyJustified"]))

        if viva_package.presentation_script:
            story.append(Paragraph("Presentation Script", styles["SectionHeading"]))
            story.append(Paragraph(_clean_paragraph_text(viva_package.presentation_script), styles["BodyJustified"]))

    doc.build(story)
    return output_path
