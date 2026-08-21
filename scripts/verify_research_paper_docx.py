"""Verify that all source-paper numeric tokens are present in the generated DOCX."""

from __future__ import annotations

import collections
import re
import sys
from pathlib import Path

from docx import Document


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs" / "research_paper_draft.md"
DOCX = ROOT / "outputs" / "APL_Logistics_Research_Paper.docx"
NUMBER_PATTERN = re.compile(r"(?<!\w)[+-]?\d[\d,]*(?:\.\d+)?%?")


def main() -> None:
    source_text = SOURCE.read_text(encoding="utf-8")
    # Chart filenames are replaced by embedded figures, so they are deliberately
    # excluded from the numeric-token comparison.
    source_text = re.sub(r";?\s*chart:\s*`[^`]+`", "", source_text, flags=re.IGNORECASE)
    document = Document(DOCX)
    document_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    document_text += "\n" + "\n".join(
        cell.text for table in document.tables for row in table.rows for cell in row.cells
    )
    source_numbers = collections.Counter(NUMBER_PATTERN.findall(source_text))
    document_numbers = collections.Counter(NUMBER_PATTERN.findall(document_text))

    def normalize(value: str) -> str:
        return re.sub(r"\s+", " ", value).strip()

    def remove_markdown_emphasis(value: str, is_heading: bool = False) -> str:
        value = re.sub(r"^#{1,3}\s+", "", value)
        value = re.sub(r"^-\s+", "", value)
        if not is_heading:
            value = re.sub(r"^\d+\.\s+", "", value)
        return value.replace("**", "").replace("`", "")

    def remove_chart_reference(value: str) -> str:
        if not (value.startswith("[") and value.endswith("]")):
            return value
        kept = [
            part.strip()
            for part in value[1:-1].split(";")
            if not part.strip().lower().startswith("chart:")
        ]
        return f"[{'; '.join(kept)}]" if kept else ""

    expected_components: list[str] = []
    for raw_line in SOURCE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line == "---":
            continue
        is_heading = line.startswith("#")
        citation_match = re.match(
            r"^(.*?)(\s+(\[(?:(?:Table|Tables|Report|Findings|Source|Chart):.*)\]))$",
            line,
            flags=re.IGNORECASE,
        )
        parts = [citation_match.group(1), citation_match.group(3)] if citation_match else [line]
        for part in parts:
            part = remove_chart_reference(part.strip())
            part = normalize(remove_markdown_emphasis(part, is_heading=is_heading))
            if part:
                expected_components.append(part)

    document_components = {
        normalize(
            remove_markdown_emphasis(
                paragraph.text, is_heading=paragraph.style.name.startswith("Heading")
            )
        )
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    }
    missing_components = [component for component in expected_components if component not in document_components]
    print(f"Paragraphs: {len(document.paragraphs)}")
    print(f"Word tables: {len(document.tables)}")
    print(f"Embedded charts: {len(document.inline_shapes)}")
    print(f"Source numeric tokens: {sum(source_numbers.values())}")
    print(f"DOCX numeric tokens: {sum(document_numbers.values())}")
    if missing_components:
        print("Missing source components:")
        for component in missing_components:
            print(component)
        sys.exit(1)
    print(f"Source components checked: {len(expected_components)}")
    print("PASS: every Markdown component, including its numeric claims, is present in the DOCX.")


if __name__ == "__main__":
    main()
