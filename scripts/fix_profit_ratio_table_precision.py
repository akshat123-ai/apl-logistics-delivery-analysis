"""Apply the requested four-decimal display override to one existing table row."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

from docx import Document


ROOT = Path(__file__).resolve().parents[1]
DOCX_PATH = ROOT / "outputs" / "APL_Logistics_Research_Paper.docx"
TARGET_VALUES = ("0.1223", "0.1208", "-0.0016")


def media_hashes(path: Path) -> dict[str, str]:
    with zipfile.ZipFile(path) as archive:
        return {
            name: hashlib.sha256(archive.read(name)).hexdigest()
            for name in archive.namelist()
            if name.startswith("word/media/")
        }


def main() -> None:
    before_media = media_hashes(DOCX_PATH)
    document = Document(DOCX_PATH)
    before_paragraphs = [paragraph.text for paragraph in document.paragraphs]
    before_tables = [
        [[cell.text for cell in row.cells] for row in table.rows] for table in document.tables
    ]

    business_table = document.tables[2]
    headers = [cell.text for cell in business_table.rows[0].cells]
    expected_headers = [
        "Business Metric",
        "Not Late Mean",
        "Late Risk Mean",
        "Late Minus Not Late",
        "Percent Difference Vs Not Late",
        "Direction",
    ]
    if headers != expected_headers or business_table.rows[1].cells[0].text != "Order Item Profit Ratio":
        raise ValueError("The expected Order Item Profit Ratio row was not found.")

    # Change only the displayed text in the three requested cells; retain their
    # existing paragraph and run formatting rather than rebuilding the table.
    for column, value in zip((1, 2, 3), TARGET_VALUES):
        cell = business_table.rows[1].cells[column]
        if len(cell.paragraphs) != 1 or len(cell.paragraphs[0].runs) != 1:
            raise ValueError("Unexpected table-cell structure; refusing a broad rewrite.")
        cell.paragraphs[0].runs[0].text = value

    document.save(DOCX_PATH)

    revised = Document(DOCX_PATH)
    revised_tables = [
        [[cell.text for cell in row.cells] for row in table.rows] for table in revised.tables
    ]
    expected_tables = [[row[:] for row in table] for table in before_tables]
    expected_tables[2][1][1:4] = list(TARGET_VALUES)
    assert revised_tables == expected_tables, "A non-target table cell changed."
    assert [paragraph.text for paragraph in revised.paragraphs] == before_paragraphs, (
        "A document paragraph changed unexpectedly."
    )
    assert media_hashes(DOCX_PATH) == before_media, "An embedded chart changed unexpectedly."
    print("PASS: only the three Order Item Profit Ratio display cells were changed.")


if __name__ == "__main__":
    main()
