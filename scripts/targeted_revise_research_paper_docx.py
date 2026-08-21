"""Apply only the user-requested corrections to the existing research-paper DOCX."""

from __future__ import annotations

import hashlib
import zipfile
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
DOCX_PATH = ROOT / "outputs" / "APL_Logistics_Research_Paper.docx"
PRIMARY_BLUE = "1F4D78"


def media_hashes(path: Path) -> dict[str, str]:
    """Return deterministic image hashes so no embedded chart can change unnoticed."""
    with zipfile.ZipFile(path) as archive:
        return {
            name: hashlib.sha256(archive.read(name)).hexdigest()
            for name in archive.namelist()
            if name.startswith("word/media/")
        }


def set_grid_widths(table, width_inches: float) -> None:
    """Keep the edited table full-width after removing two columns."""
    width_twips = round(width_inches * 1440 / len(table.columns))
    table.autofit = False
    grid = table._tbl.tblGrid
    for grid_column in grid.gridCol_lst:
        grid_column.set(qn("w:w"), str(width_twips))
    for row in table.rows:
        for cell in row.cells:
            cell.width = Inches(width_inches / len(table.columns))


def add_cover_styles(document: Document) -> tuple[str, str]:
    styles = document.styles
    if "Cover Title" not in styles:
        title = styles.add_style("Cover Title", WD_STYLE_TYPE.PARAGRAPH)
        title.font.name = "Calibri"
        title.font.size = Pt(24)
        title.font.bold = True
        title.font.color.rgb = RGBColor.from_string(PRIMARY_BLUE)
        title.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title.paragraph_format.space_after = Pt(18)
    if "Cover Detail" not in styles:
        detail = styles.add_style("Cover Detail", WD_STYLE_TYPE.PARAGRAPH)
        detail.font.name = "Calibri"
        detail.font.size = Pt(11)
        detail.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        detail.paragraph_format.space_after = Pt(8)
    return "Cover Title", "Cover Detail"


def main() -> None:
    if not DOCX_PATH.exists():
        raise FileNotFoundError(DOCX_PATH)

    before_media = media_hashes(DOCX_PATH)
    document = Document(DOCX_PATH)
    before_paragraphs = [paragraph.text for paragraph in document.paragraphs]
    before_shipping_table = [[cell.text for cell in row.cells] for row in document.tables[1].rows]
    before_first_table = [[cell.text for cell in row.cells] for row in document.tables[0].rows]
    before_business_table = [[cell.text for cell in row.cells] for row in document.tables[2].rows]

    # 1. Remove only the two dataset-wide KPI columns from the per-class table.
    baseline_table = document.tables[0]
    expected_baseline_headers = [
        "Delay Class",
        "Order Count",
        "Share Of Valid Orders %",
        "On Time Delivery Rate %",
        "Late Delivery Risk Ratio %",
        "Average Delay Delayed Orders Only Days",
        "Average Delay All Valid Orders Days",
    ]
    if [cell.text for cell in baseline_table.rows[0].cells] != expected_baseline_headers:
        raise ValueError("The expected overall delivery-performance table was not found.")
    for row in baseline_table.rows:
        for index in (4, 3):
            row._tr.remove(row.cells[index]._tc)
    grid = baseline_table._tbl.tblGrid
    for index in (4, 3):
        grid.remove(grid.gridCol_lst[index])
    set_grid_widths(baseline_table, 6.35)

    # 2-3. Keep the existing cover page but give it dedicated title-page styles,
    # ensure the existing next-page section starts the TOC, and replace the name.
    cover_title_style, cover_detail_style = add_cover_styles(document)
    title_paragraph = next(
        paragraph
        for paragraph in document.paragraphs
        if paragraph.text == "Delivery Performance and Delay-Risk Analysis\nfor APL Logistics"
    )
    title_paragraph.style = cover_title_style
    cover_detail_paragraphs = [
        paragraph
        for paragraph in document.paragraphs
        if paragraph.text.startswith(("Prepared for:", "Prepared by:", "Programme:", "Date:"))
    ]
    for paragraph in cover_detail_paragraphs:
        paragraph.style = cover_detail_style
    prepared_by = next(paragraph for paragraph in cover_detail_paragraphs if paragraph.text.startswith("Prepared by:"))
    prepared_by.runs[-1].text = "Akshat"
    if len(document.sections) < 2:
        raise ValueError("The existing document has no separate title-page/TOC section.")
    document.sections[1].start_type = WD_SECTION.NEW_PAGE

    # 4. Round only the three raw-mean columns in the Business Outcomes table.
    business_table = document.tables[2]
    business_headers = [cell.text for cell in business_table.rows[0].cells]
    target_columns = [
        business_headers.index("Not Late Mean"),
        business_headers.index("Late Risk Mean"),
        business_headers.index("Late Minus Not Late"),
    ]
    for row in business_table.rows[1:]:
        for index in target_columns:
            row.cells[index].text = f"{float(row.cells[index].text):.2f}"

    document.save(DOCX_PATH)

    # Targeted regression checks after reopening the persisted file.
    revised = Document(DOCX_PATH)
    assert media_hashes(DOCX_PATH) == before_media, "An embedded chart changed unexpectedly."
    assert [[cell.text for cell in row.cells] for row in revised.tables[1].rows] == before_shipping_table
    assert [cell.text for cell in revised.tables[0].rows[0].cells] == [
        "Delay Class",
        "Order Count",
        "Share Of Valid Orders %",
        "Average Delay Delayed Orders Only Days",
        "Average Delay All Valid Orders Days",
    ]
    assert [[cell.text for cell in row.cells] for row in revised.tables[0].rows[1:]] == [
        [row[0], row[1], row[2], row[5], row[6]] for row in before_first_table[1:]
    ]
    assert revised.paragraphs[prepared_by._p.getparent().index(prepared_by._p)].text == "Prepared by: Akshat"
    revised_paragraphs = [paragraph.text for paragraph in revised.paragraphs]
    expected_paragraphs = before_paragraphs.copy()
    expected_paragraphs[before_paragraphs.index("Prepared by: [Intern Name]")] = "Prepared by: Akshat"
    assert revised_paragraphs == expected_paragraphs, "A paragraph outside the requested name change changed."
    assert revised.sections[1].start_type == WD_SECTION.NEW_PAGE
    for old_row, new_row in zip(before_business_table[1:], revised.tables[2].rows[1:]):
        for index, (old_value, new_cell) in enumerate(zip(old_row, new_row.cells)):
            if index in target_columns:
                assert new_cell.text == f"{float(old_value):.2f}"
            else:
                assert new_cell.text == old_value

    print("PASS: targeted table, title-page, and precision edits completed.")
    print("PASS: all non-target paragraphs, the shipping table, and every embedded chart are unchanged.")


if __name__ == "__main__":
    main()
