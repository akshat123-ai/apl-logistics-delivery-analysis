"""Build the submission-ready Word version of the approved research-paper Markdown.

This script deliberately treats ``outputs/research_paper_draft.md`` as the
authoritative source.  It does not alter the source file or calculate any new
metrics; its job is limited to document structure, typography, and embedding
the already-approved supporting visuals.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
SOURCE_MARKDOWN = ROOT / "outputs" / "research_paper_draft.md"
CHART_DIR = ROOT / "outputs" / "eda_charts"
TABLE_DIR = ROOT / "outputs" / "eda_tables"
OUTPUT_DOCX = ROOT / "outputs" / "APL_Logistics_Research_Paper.docx"

PRIMARY_BLUE = "2E74B5"
DARK_BLUE = "1F4D78"
LIGHT_BLUE = "D9EAF7"
TABLE_HEADER = "F4F6F9"
TEXT_COLOR = "222222"


CHART_CAPTIONS = {
    "overall_delivery_class_distribution.png": "Overall delivery-class distribution for valid orders",
    "delivery_performance_by_shipping_mode.png": "Delivery performance by shipping mode",
    "top_region_shipping_mode_late_risk.png": "Highest volume-weighted region and shipping-mode late-risk exposures",
    "business_outcomes_by_late_delivery_risk.png": "Business outcomes by late-delivery-risk status",
    "delay_gap_distribution_valid_orders.png": "Delay-gap distribution for valid orders",
    "delivery_performance_by_order_region.png": "Delivery performance by order region",
    "delivery_performance_by_market.png": "Delivery performance by market",
    "delivery_performance_by_order_country_top15.png": "Delivery performance for the 15 highest-volume order countries",
    "delivery_performance_by_customer_segment.png": "Delivery performance by customer segment",
}

DISPLAY_TABLES = {
    "overall_delivery_performance_baseline.csv": "Table 1. Overall delivery-performance baseline",
    "shipping_mode_efficiency_index.csv": "Table 2. Shipping mode efficiency index",
    "business_outcomes_late_risk_comparison.csv": "Table 3. Business outcomes by late-delivery-risk status",
}


def set_cell_shading(cell, fill: str) -> None:
    """Apply a solid background colour to a table cell."""
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    tc_pr.append(shading)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    tr_pr.append(repeat)


def set_paragraph_borders(paragraph, bottom_color: str = PRIMARY_BLUE) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "10")
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), bottom_color)
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def add_field(paragraph, instruction: str) -> None:
    """Insert a Word field (used for the dynamic TOC and page number)."""
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = ""
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instr, separate, text, end))


def request_field_updates(document: Document) -> None:
    settings = document.settings.element
    update_fields = settings.find(qn("w:updateFields"))
    if update_fields is None:
        update_fields = OxmlElement("w:updateFields")
        settings.append(update_fields)
    update_fields.set(qn("w:val"), "true")


def set_page_number_restart(section, start: int = 1) -> None:
    pg_num_type = section._sectPr.find(qn("w:pgNumType"))
    if pg_num_type is None:
        pg_num_type = OxmlElement("w:pgNumType")
        section._sectPr.append(pg_num_type)
    pg_num_type.set(qn("w:start"), str(start))


def set_normal_paragraph_format(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.space_after = Pt(8)
    paragraph.paragraph_format.line_spacing = 1.333


def add_inline_markdown(paragraph, text: str) -> None:
    """Preserve the source's bold and code emphasis while adding a paragraph."""
    token_pattern = re.compile(r"(\*\*.*?\*\*|`.*?`)")
    for part in token_pattern.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(9.5)
            run.font.highlight_color = WD_COLOR_INDEX.GRAY_25
        else:
            paragraph.add_run(part)


def add_source_paragraph(document: Document, text: str, style: str | None = None):
    paragraph = document.add_paragraph(style=style)
    if style is None or style == "Normal":
        set_normal_paragraph_format(paragraph)
    add_inline_markdown(paragraph, text)
    return paragraph


def configure_styles(document: Document) -> None:
    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor.from_string(TEXT_COLOR)
    normal.paragraph_format.space_after = Pt(8)
    normal.paragraph_format.line_spacing = 1.333

    h1 = styles["Heading 1"]
    h1.font.name = "Calibri"
    h1.font.size = Pt(16)
    h1.font.bold = True
    h1.font.color.rgb = RGBColor.from_string(PRIMARY_BLUE)
    h1.paragraph_format.space_before = Pt(18)
    h1.paragraph_format.space_after = Pt(10)
    h1.paragraph_format.keep_with_next = True

    h2 = styles["Heading 2"]
    h2.font.name = "Calibri"
    h2.font.size = Pt(13)
    h2.font.bold = True
    h2.font.color.rgb = RGBColor.from_string(PRIMARY_BLUE)
    h2.paragraph_format.space_before = Pt(12)
    h2.paragraph_format.space_after = Pt(6)
    h2.paragraph_format.keep_with_next = True

    caption = styles["Caption"]
    caption.font.name = "Calibri"
    caption.font.size = Pt(9)
    caption.font.italic = True
    caption.font.color.rgb = RGBColor.from_string(DARK_BLUE)
    caption.paragraph_format.space_before = Pt(4)
    caption.paragraph_format.space_after = Pt(10)
    caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

    citation = styles.add_style("Source Citation", WD_STYLE_TYPE.PARAGRAPH)
    citation.font.name = "Calibri"
    citation.font.size = Pt(9)
    citation.font.color.rgb = RGBColor.from_string("666666")
    citation.paragraph_format.space_after = Pt(8)
    citation.paragraph_format.line_spacing = 1.0


def configure_section(section) -> None:
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)


def add_main_header_footer(section) -> None:
    section.header.is_linked_to_previous = False
    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = header.add_run("APL Logistics | Delivery Performance and Delay-Risk Analysis")
    run.font.name = "Calibri"
    run.font.size = Pt(8.5)
    run.font.color.rgb = RGBColor.from_string("666666")
    set_paragraph_borders(header, "B8CCE4")

    section.footer.is_linked_to_previous = False
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer_run = footer.add_run("Page ")
    footer_run.font.name = "Calibri"
    footer_run.font.size = Pt(9)
    footer_run.font.color.rgb = RGBColor.from_string("666666")
    add_field(footer, "PAGE")


def add_title_page(document: Document) -> None:
    for _ in range(5):
        document.add_paragraph()

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(18)
    title_run = title.add_run("Delivery Performance and Delay-Risk Analysis\nfor APL Logistics")
    title_run.font.name = "Calibri"
    title_run.font.size = Pt(24)
    title_run.font.bold = True
    title_run.font.color.rgb = RGBColor.from_string(DARK_BLUE)

    rule = document.add_paragraph()
    rule.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rule_run = rule.add_run("Unified Mentor Internship")
    rule_run.font.name = "Calibri"
    rule_run.font.size = Pt(13)
    rule_run.font.color.rgb = RGBColor.from_string(PRIMARY_BLUE)
    set_paragraph_borders(rule)

    for _ in range(6):
        document.add_paragraph()

    details = [
        ("Prepared for:", "APL Logistics / KWE Group"),
        ("Prepared by:", "[Intern Name]"),
        ("Programme:", "Unified Mentor Internship"),
        ("Date:", "7 August 2026"),
    ]
    for label, value in details:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(8)
        label_run = paragraph.add_run(f"{label} ")
        label_run.font.name = "Calibri"
        label_run.font.size = Pt(11)
        label_run.bold = True
        value_run = paragraph.add_run(value)
        value_run.font.name = "Calibri"
        value_run.font.size = Pt(11)


def split_citation_and_charts(line: str) -> tuple[str, list[str]]:
    """Remove chart references from a source citation, returning their filenames."""
    if not (line.startswith("[") and line.endswith("]")):
        return line, []
    parts = [part.strip() for part in line[1:-1].split(";")]
    charts = []
    retained = []
    for part in parts:
        match = re.match(r"chart:\s*`([^`]+)`", part, flags=re.IGNORECASE)
        if match:
            charts.append(match.group(1))
        else:
            retained.append(part)
    return (f"[{'; '.join(retained)}]" if retained else ""), charts


def add_chart(document: Document, filename: str, figure_number: int) -> None:
    image_path = CHART_DIR / filename
    if not image_path.exists():
        raise FileNotFoundError(f"Referenced chart is missing: {image_path}")
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.keep_with_next = True
    paragraph.add_run().add_picture(str(image_path), width=Inches(6.15))
    caption = document.add_paragraph(style="Caption")
    caption.add_run(f"Figure {figure_number}. {CHART_CAPTIONS.get(filename, filename.removesuffix('.png').replace('_', ' ').title())}.")


def display_value(column: str, value: str) -> str:
    """Apply readable display precision to values copied from supporting CSVs."""
    if not value:
        return value
    try:
        number = float(value)
    except ValueError:
        return value
    if column in {"order_count", "valid_order_volume", "on_time_deliveries"}:
        return f"{int(number):,}"
    if column.endswith("_pct"):
        return f"{number:.2f}%"
    if "delay" in column and "days" in column or column == "average_delay_gap_days":
        return f"{number:.2f}"
    if column in {"not_late_mean", "late_risk_mean", "late_minus_not_late"}:
        return f"{number:.6f}"
    if column == "percent_difference_vs_not_late":
        return f"{number:.2f}%"
    return value


def humanize_header(header: str) -> str:
    return header.replace("_", " ").replace("pct", "%").title().replace("%", "%")


def add_csv_table(document: Document, filename: str, title: str) -> None:
    table_path = TABLE_DIR / filename
    if not table_path.exists():
        raise FileNotFoundError(f"Referenced table is missing: {table_path}")
    with table_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        headers = reader.fieldnames or []

    caption = document.add_paragraph(style="Caption")
    caption.alignment = WD_ALIGN_PARAGRAPH.LEFT
    caption.add_run(title)

    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.autofit = False
    table.alignment = WD_ALIGN_PARAGRAPH.CENTER
    header_cells = table.rows[0].cells
    for cell, header in zip(header_cells, headers):
        cell.text = humanize_header(header)
        set_cell_shading(cell, TABLE_HEADER)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for paragraph in cell.paragraphs:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in paragraph.runs:
                run.bold = True
                run.font.name = "Calibri"
                run.font.size = Pt(8)
    set_repeat_table_header(table.rows[0])

    for row in rows:
        cells = table.add_row().cells
        for cell, header in zip(cells, headers):
            cell.text = display_value(header, row[header])
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for paragraph in cell.paragraphs:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT if header in {"delay_class", "Shipping Mode", "business_metric", "direction"} else WD_ALIGN_PARAGRAPH.RIGHT
                for run in paragraph.runs:
                    run.font.name = "Calibri"
                    run.font.size = Pt(8.5)
    for row in table.rows:
        for cell in row.cells:
            cell.width = Inches(6.35 / len(headers))
    document.add_paragraph().paragraph_format.space_after = Pt(2)


def current_display_table(current_heading: str, citation: str, already_added: set[str]) -> str | None:
    """Choose only tables that directly support detailed prose discussion."""
    for filename in DISPLAY_TABLES:
        if filename not in already_added and filename in citation:
            if filename == "overall_delivery_performance_baseline.csv" and current_heading == "4.1 Overall delivery-performance baseline":
                return filename
            if filename == "shipping_mode_efficiency_index.csv" and current_heading == "4.2 Shipping-mode efficiency analysis":
                return filename
            if filename == "business_outcomes_late_risk_comparison.csv" and current_heading == "5. Business Impact Discussion":
                return filename
    return None


def add_citation_assets(
    document: Document,
    raw_citation: str,
    current_heading: str,
    already_added_tables: set[str],
    figure_number: int,
) -> int:
    """Render an inline Markdown citation and any figures/tables it references."""
    citation, chart_files = split_citation_and_charts(raw_citation)
    if citation:
        document.add_paragraph(citation, style="Source Citation")
    selected_table = current_display_table(current_heading, citation, already_added_tables)
    if selected_table:
        add_csv_table(document, selected_table, DISPLAY_TABLES[selected_table])
        already_added_tables.add(selected_table)
    for filename in chart_files:
        figure_number += 1
        add_chart(document, filename, figure_number)
    return figure_number


def add_toc(document: Document) -> None:
    heading = document.add_paragraph("Table of Contents", style="Heading 1")
    heading.paragraph_format.space_before = Pt(0)
    toc = document.add_paragraph()
    toc.paragraph_format.space_after = Pt(6)
    add_field(toc, 'TOC \\o "1-2" \\h \\z \\u')
    note = document.add_paragraph("Open in Word and update the field if page numbers are not already displayed.")
    note.style = "Source Citation"
    document.add_page_break()


def build_document() -> None:
    source_text = SOURCE_MARKDOWN.read_text(encoding="utf-8")
    lines = source_text.splitlines()
    try:
        body_start = lines.index("---") + 1
    except ValueError as error:
        raise ValueError("Could not find title-page separator in source Markdown.") from error

    document = Document()
    configure_styles(document)
    first_section = document.sections[0]
    configure_section(first_section)
    first_section.different_first_page_header_footer = True
    add_title_page(document)

    main_section = document.add_section(WD_SECTION.NEW_PAGE)
    configure_section(main_section)
    main_section.different_first_page_header_footer = False
    set_page_number_restart(main_section, 1)
    add_main_header_footer(main_section)
    request_field_updates(document)
    add_toc(document)

    current_heading = ""
    figure_number = 0
    already_added_tables: set[str] = set()
    for raw_line in lines[body_start:]:
        line = raw_line.strip()
        if not line or line == "---":
            continue
        if line.startswith("## "):
            current_heading = line[3:]
            paragraph = document.add_paragraph(current_heading, style="Heading 1")
            paragraph.paragraph_format.keep_with_next = True
            continue
        if line.startswith("### "):
            current_heading = line[4:]
            paragraph = document.add_paragraph(current_heading, style="Heading 2")
            paragraph.paragraph_format.keep_with_next = True
            continue
        inline_citation = re.match(
            r"^(.*?)(\s+(\[(?:(?:Table|Tables|Report|Findings|Source|Chart):.*)\]))$",
            line,
            flags=re.IGNORECASE,
        )
        if inline_citation:
            body = inline_citation.group(1)
            if body.startswith("- "):
                paragraph = document.add_paragraph(style="List Bullet")
                paragraph.paragraph_format.space_after = Pt(4)
                paragraph.paragraph_format.line_spacing = 1.208
                add_inline_markdown(paragraph, body[2:])
            else:
                numbered_body = re.match(r"(\d+\.\s+)(.*)", body)
                if numbered_body:
                    paragraph = document.add_paragraph(style="List Number")
                    paragraph.paragraph_format.space_after = Pt(6)
                    paragraph.paragraph_format.line_spacing = 1.208
                    add_inline_markdown(paragraph, numbered_body.group(2))
                else:
                    add_source_paragraph(document, body)
            figure_number = add_citation_assets(
                document,
                inline_citation.group(3),
                current_heading,
                already_added_tables,
                figure_number,
            )
            continue
        if line.startswith("- "):
            paragraph = document.add_paragraph(style="List Bullet")
            paragraph.paragraph_format.space_after = Pt(4)
            paragraph.paragraph_format.line_spacing = 1.208
            add_inline_markdown(paragraph, line[2:])
            continue
        numbered = re.match(r"(\d+\.\s+)(.*)", line)
        if numbered:
            paragraph = document.add_paragraph(style="List Number")
            paragraph.paragraph_format.space_after = Pt(6)
            paragraph.paragraph_format.line_spacing = 1.208
            add_inline_markdown(paragraph, numbered.group(2))
            continue
        if line.startswith("[") and line.endswith("]"):
            figure_number = add_citation_assets(
                document, line, current_heading, already_added_tables, figure_number
            )
            continue
        add_source_paragraph(document, line)

    document.core_properties.title = "Delivery Performance and Delay-Risk Analysis for APL Logistics"
    document.core_properties.subject = "APL Logistics delivery performance analysis"
    document.core_properties.author = "[Intern Name]"
    document.core_properties.comments = "Formatted from the approved research_paper_draft.md without changes to source findings."
    OUTPUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    document.save(OUTPUT_DOCX)
    print(f"Created {OUTPUT_DOCX}")


if __name__ == "__main__":
    build_document()
