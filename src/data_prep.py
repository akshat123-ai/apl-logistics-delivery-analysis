"""Load, clean, validate, and audit the APL Logistics delivery-order dataset.

This module deliberately stops at data preparation. It does not create charts,
models, dashboards, or dates (the source dataset has no date/timestamp field).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW_PATH = PROJECT_ROOT / "data" / "raw" / "APL_Logistics.csv"
ROOT_SOURCE_FALLBACK = PROJECT_ROOT / "APL_Logistics.csv"
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "outputs" / "data_quality_report.md"

RAW_REQUIRED_COLUMNS = {
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
    "Delivery Status",
    "Late_delivery_risk",
    "Shipping Mode",
    "Order Region",
    "Order Country",
    "Market",
    "Customer Segment",
    "Order Status",
    "Sales",
    "Order Item Profit Ratio",
    "Benefit per order",
}

# Explicitly categorical because these contain labels/codes, not continuous measures.
CATEGORICAL_COLUMNS = [
    "Type", "Delivery Status", "Category Name", "Customer City",
    "Customer Country", "Customer Segment", "Customer State", "Department Name",
    "Market", "Order City", "Order Country", "Order Region", "Order State",
    "Order Status", "Product Name", "Shipping Mode",
]

NUMERIC_COLUMNS = [
    "Days for shipping (real)", "Days for shipment (scheduled)",
    "Benefit per order", "Sales per customer", "Late_delivery_risk", "Category Id",
    "Customer Id", "Department Id", "Latitude", "Longitude", "Order Customer Id",
    "Order Item Discount", "Order Item Discount Rate", "Order Item Product Price",
    "Order Item Profit Ratio", "Order Item Quantity", "Sales", "Order Item Total",
    "Order Profit Per Order", "Product Price",
]

TEXT_STANDARDIZATION_COLUMNS = [
    "Market", "Order Region", "Order Country", "Shipping Mode", "Customer Segment",
]

# Statuses retained in the table but excluded by default from realized-delivery KPIs.
NON_VALID_ORDER_STATUSES = {"SUSPECTED_FRAUD", "CANCELED", "PENDING_PAYMENT"}

DELIVERY_STATUS_TO_DELAY_CLASS = {
    "Late Delivery": "Delayed",
    "Advance Shipping": "Early",
    "Shipping On Time": "On-time",
}


@dataclass(frozen=True)
class PrepResult:
    """Products of one preparation run, useful for later-stage imports."""

    dataframe: pd.DataFrame
    quality: dict[str, Any]
    input_path: Path


def resolve_input_path(input_path: str | Path | None = None) -> Path:
    """Resolve an explicit input, then the conventional raw path, then root source."""
    candidates = [Path(input_path)] if input_path else [DEFAULT_RAW_PATH, ROOT_SOURCE_FALLBACK]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    checked = ", ".join(str(path) for path in candidates)
    raise FileNotFoundError(f"APL_Logistics.csv was not found. Checked: {checked}")


def load_raw_data(input_path: str | Path | None = None) -> tuple[pd.DataFrame, Path]:
    """Load the source extract with its required Latin-1 encoding."""
    path = resolve_input_path(input_path)
    dataframe = pd.read_csv(path, encoding="latin1", low_memory=False)
    missing_columns = RAW_REQUIRED_COLUMNS.difference(dataframe.columns)
    if missing_columns:
        raise ValueError(f"Source is missing required columns: {sorted(missing_columns)}")
    return dataframe, path


def validate_and_cast_types(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Validate core numerical fields and explicitly cast label fields to category."""
    prepared = dataframe.copy()

    for column in NUMERIC_COLUMNS:
        if column not in prepared.columns:
            continue
        converted = pd.to_numeric(prepared[column], errors="coerce")
        newly_invalid = prepared[column].notna() & converted.isna()
        if newly_invalid.any():
            raise ValueError(
                f"{column!r} has {int(newly_invalid.sum())} non-numeric non-null values."
            )
        prepared[column] = converted

    # Delivery days and late-risk are integrity-critical integer fields.
    for column in ["Days for shipping (real)", "Days for shipment (scheduled)", "Late_delivery_risk"]:
        if prepared[column].isna().any():
            raise ValueError(f"{column!r} must not contain missing values.")
        if not np.isclose(prepared[column] % 1, 0).all():
            raise ValueError(f"{column!r} must contain whole numbers.")
        prepared[column] = prepared[column].astype("int64")

    if not prepared["Late_delivery_risk"].isin([0, 1]).all():
        raise ValueError("Late_delivery_risk must be binary (0 or 1).")

    for column in CATEGORICAL_COLUMNS:
        if column in prepared.columns:
            prepared[column] = prepared[column].astype("string").astype("category")
    return prepared


def _clean_label(series: pd.Series, case: str) -> pd.Series:
    """Whitespace-normalize a categorical text series, preserving missing values."""
    values = series.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    if case == "title":
        values = values.str.title()
    elif case == "upper":
        values = values.str.upper()
    else:
        raise ValueError(f"Unsupported case strategy: {case}")
    return values.astype("category")


def clean_data(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Apply limited, documented cleaning without changing row cardinality."""
    prepared = dataframe.copy()

    # Customer Lname is an identifier/display field, so an explicit placeholder is
    # safer than deleting the order. Customer Zipcode remains missing rather than
    # being imputed: inventing a postal code could corrupt geographic analysis.
    prepared["Customer Lname"] = prepared["Customer Lname"].astype("string").fillna("Unknown")
    prepared["Customer Zipcode"] = prepared["Customer Zipcode"].astype("Float64")

    # Requested label standardization: whitespace is collapsed and title casing is
    # applied consistently. It affects labels only, never locations or metrics.
    for column in TEXT_STANDARDIZATION_COLUMNS:
        prepared[column] = _clean_label(prepared[column], case="title")

    # Normalize operational status fields before applying the explicit validity rule.
    prepared["Order Status"] = _clean_label(prepared["Order Status"], case="upper")
    prepared["Delivery Status"] = _clean_label(prepared["Delivery Status"], case="title")

    # Fraud, cancelled, and pending-payment records are retained for reconciliation
    # and data lineage. is_valid_order lets future realized-delivery KPIs exclude
    # orders that are not completed/settled without silently losing source records.
    prepared["is_valid_order"] = ~prepared["Order Status"].isin(NON_VALID_ORDER_STATUSES)

    prepared["delay_gap"] = (
        prepared["Days for shipping (real)"] - prepared["Days for shipment (scheduled)"]
    ).astype("int64")

    # Exact threshold: > 0 = Delayed, == 0 = On-time, < 0 = Early.
    prepared["delay_class"] = pd.Categorical(
        np.select(
            [prepared["delay_gap"] > 0, prepared["delay_gap"] == 0],
            ["Delayed", "On-time"],
            default="Early",
        ),
        categories=["Early", "On-time", "Delayed"],
        ordered=True,
    )
    return prepared


def build_quality_summary(before: pd.DataFrame, after: pd.DataFrame) -> dict[str, Any]:
    """Calculate auditable, non-silent consistency results for the quality report."""
    expected_status_class = after["Delivery Status"].astype("string").map(DELIVERY_STATUS_TO_DELAY_CLASS)
    status_comparable = expected_status_class.notna()
    status_mismatch = status_comparable & (after["delay_class"].astype("string") != expected_status_class)

    # The stated source meaning is 1=late and 0=not late, so the comparison is
    # intentionally against delay_gap > 0 rather than against Delivery Status.
    expected_late_risk = (after["delay_gap"] > 0).astype("int64")
    late_risk_mismatch = after["Late_delivery_risk"] != expected_late_risk

    order_status_counts = after["Order Status"].astype("string").value_counts(dropna=False)
    validity_counts = after["is_valid_order"].value_counts(dropna=False)
    delivery_status_counts = after["Delivery Status"].astype("string").value_counts(dropna=False)

    return {
        "rows_before": len(before),
        "rows_after": len(after),
        "missing_before": before.isna().sum().loc[lambda values: values.gt(0)].to_dict(),
        "missing_after": after.isna().sum().loc[lambda values: values.gt(0)].to_dict(),
        "delivery_status_counts": delivery_status_counts.to_dict(),
        "delay_class_counts": after["delay_class"].astype("string").value_counts().to_dict(),
        "order_status_counts": order_status_counts.to_dict(),
        "valid_order_count": int(validity_counts.get(True, 0)),
        "non_valid_order_count": int(validity_counts.get(False, 0)),
        "status_comparable_count": int(status_comparable.sum()),
        "status_not_comparable_count": int((~status_comparable).sum()),
        "delivery_status_mismatch_count": int(status_mismatch.sum()),
        "delivery_status_mismatch_examples": after.loc[
            status_mismatch,
            ["Delivery Status", "delay_gap", "delay_class", "Late_delivery_risk", "Order Status"],
        ].head(10),
        "late_risk_mismatch_count": int(late_risk_mismatch.sum()),
        "late_risk_mismatch_by_delivery_status": after.loc[
            late_risk_mismatch, "Delivery Status"
        ].astype("string").value_counts(dropna=False).to_dict(),
        "late_risk_mismatch_examples": after.loc[
            late_risk_mismatch,
            ["Delivery Status", "delay_gap", "delay_class", "Late_delivery_risk", "Order Status"],
        ].head(10),
    }


def _markdown_table(dataframe: pd.DataFrame) -> str:
    """Render a small DataFrame without adding a reporting dependency."""
    if dataframe.empty:
        return "No mismatches found."
    headers = [str(column) for column in dataframe.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in dataframe.astype("string").fillna("").itertuples(index=False, name=None):
        lines.append("| " + " | ".join(str(value).replace("|", "\\|") for value in row) + " |")
    return "\n".join(lines)


def write_quality_report(quality: dict[str, Any], report_path: str | Path = DEFAULT_REPORT_PATH) -> Path:
    """Write the stage-one audit, including both required consistency checks."""
    path = Path(report_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    status_counts = quality["delivery_status_counts"]
    lines = [
        "# APL Logistics data quality report",
        "",
        "## Scope",
        "",
        "This report covers data preparation only. The source contains no date or timestamp column; no date range was created or inferred.",
        "",
        "## Row retention",
        "",
        f"- Rows loaded: {quality['rows_before']:,}",
        f"- Rows saved after cleaning: {quality['rows_after']:,}",
        "- Rows dropped: 0",
        "",
        "## Missing values",
        "",
        f"- Before cleaning: {quality['missing_before']}",
        "- `Customer Lname`: 8 null values were filled with `Unknown`; this is a non-analytic display/identifier field.",
        "- `Customer Zipcode`: 3 null values were retained as missing (nullable numeric) to avoid inventing geography.",
        f"- Remaining missing values: {quality['missing_after']}",
        "",
        "## Order validity decision",
        "",
        "All source rows are retained. `is_valid_order` is `False` for `SUSPECTED_FRAUD`, `CANCELED`, and `PENDING_PAYMENT` order statuses, allowing delivery KPIs to exclude unresolved/non-realized orders while preserving reconciliation and lineage.",
        f"- Valid orders: {quality['valid_order_count']:,}",
        f"- Retained but flagged non-valid orders: {quality['non_valid_order_count']:,}",
        f"- Flagged-status rows: SUSPECTED_FRAUD={quality['order_status_counts'].get('SUSPECTED_FRAUD', 0):,}; CANCELED={quality['order_status_counts'].get('CANCELED', 0):,}; PENDING_PAYMENT={quality['order_status_counts'].get('PENDING_PAYMENT', 0):,}.",
        "",
        "## Delay/status consistency check",
        "",
        "`delay_gap = Days for shipping (real) - Days for shipment (scheduled)`. Classification uses the exact rule: `delay_gap > 0` = `Delayed`; `delay_gap = 0` = `On-time`; `delay_gap < 0` = `Early`.",
        "",
        f"- Derived delay classes: {quality['delay_class_counts']}",
        f"- Delivery Status comparison: {quality['status_comparable_count']:,} comparable rows; {quality['delivery_status_mismatch_count']:,} mismatches.",
        f"- `Shipping canceled` rows: {status_counts.get('Shipping Canceled', 0):,}; these are reported but not scored against an Early/On-time/Delayed class because cancellation has no equivalent delay class.",
        "- Mapping used: `Late delivery` -> `Delayed`; `Advance shipping` -> `Early`; `Shipping on time` -> `On-time`.",
        f"- Late_delivery_risk comparison (expected `1` exactly when `delay_gap > 0`): {quality['late_risk_mismatch_count']:,} mismatches across all {quality['rows_after']:,} rows.",
        f"- Late-risk mismatch breakdown by Delivery Status: {quality['late_risk_mismatch_by_delivery_status']}",
        "- Interpretation: the reported late-risk mismatches are retained as an audit finding. They occur on cancelled shipments, for which a positive raw shipping-gap is not a meaningful completed-delivery lateness outcome.",
        "",
        "### Delivery Status mismatch examples (up to 10)",
        "",
        _markdown_table(quality["delivery_status_mismatch_examples"]),
        "",
        "### Late_delivery_risk mismatch examples (up to 10)",
        "",
        _markdown_table(quality["late_risk_mismatch_examples"]),
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def save_processed_data(dataframe: pd.DataFrame, output_dir: str | Path = DEFAULT_PROCESSED_DIR) -> tuple[Path, Path]:
    """Save both portable CSV and typed Parquet forms of the cleaned dataset."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    csv_path = directory / "APL_Logistics_cleaned.csv"
    parquet_path = directory / "APL_Logistics_cleaned.parquet"
    dataframe.to_csv(csv_path, index=False, encoding="utf-8")
    dataframe.to_parquet(parquet_path, index=False)
    return csv_path, parquet_path


def prepare_data(input_path: str | Path | None = None) -> PrepResult:
    """Reusable API: load, validate, clean, derive fields, and calculate audits."""
    raw, resolved_path = load_raw_data(input_path)
    validated = validate_and_cast_types(raw)
    cleaned = clean_data(validated)
    quality = build_quality_summary(raw, cleaned)
    if len(raw) != len(cleaned):
        raise RuntimeError("Data preparation must not change row count.")
    return PrepResult(dataframe=cleaned, quality=quality, input_path=resolved_path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=None, help="Path to APL_Logistics.csv")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT_PATH)
    args = parser.parse_args()

    result = prepare_data(args.input)
    csv_path, parquet_path = save_processed_data(result.dataframe, args.output_dir)
    report_path = write_quality_report(result.quality, args.report)
    print(f"Loaded: {result.input_path}")
    print(f"Saved: {csv_path}")
    print(f"Saved: {parquet_path}")
    print(f"Report: {report_path}")
    print(f"Delivery Status mismatches: {result.quality['delivery_status_mismatch_count']:,}")
    print(f"Late_delivery_risk mismatches: {result.quality['late_risk_mismatch_count']:,}")


if __name__ == "__main__":
    main()
