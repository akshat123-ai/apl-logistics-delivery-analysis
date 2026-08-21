"""Stage 2 exploratory analysis for APL Logistics delivery performance.

This module reads the Stage 1 Parquet output and delegates all delivery KPI
calculations to ``src.kpi_engine`` or its shared valid-order filter. It creates
static figures and analysis tables only; no dashboard, model, or date-based
analysis is included.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.kpi_engine import (
    average_delivery_delay,
    late_delivery_risk_ratio,
    on_time_delivery_rate,
    regional_delay_index,
    shipping_mode_efficiency_index,
    valid_orders_only,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "APL_Logistics_cleaned.parquet"
OUTPUT_ROOT = PROJECT_ROOT / "outputs"
CHART_DIR = OUTPUT_ROOT / "eda_charts"
TABLE_DIR = OUTPUT_ROOT / "eda_tables"
FINDINGS_PATH = OUTPUT_ROOT / "eda_findings.md"

PERCENT_COLUMNS = [
    "share_of_valid_orders_pct", "on_time_delivery_rate_pct", "late_delivery_risk_ratio_pct",
    "volume_share_pct", "volume_weighted_on_time_contribution_pct",
    "volume_weighted_late_risk_contribution_pct", "share_of_total_orders_pct",
    "share_of_excluded_orders_pct", "percent_difference_vs_not_late",
]


def _write_table(dataframe: pd.DataFrame, filename: str) -> Path:
    """Write a reproducible EDA table without rounding away analytical precision."""
    path = TABLE_DIR / filename
    dataframe.to_csv(path, index=False, encoding="utf-8", float_format="%.6f")
    return path


def _format_pct(value: float) -> str:
    return f"{value:.2f}%"


def _group_delivery_performance(dataframe: pd.DataFrame, group_column: str) -> pd.DataFrame:
    """Return a complete delivery metric table by one categorical dimension.

    The shared valid-order filter is applied here so EDA breakdowns cannot leak
    cancelled, fraud, or pending-payment records into a delivery KPI.
    """
    valid = valid_orders_only(dataframe)
    staged = valid.assign(
        _early=valid["delay_class"].astype("string").eq("Early"),
        _on_time_exact=valid["delay_class"].astype("string").eq("On-time"),
        _delayed=valid["delay_class"].astype("string").eq("Delayed"),
        _met_schedule=valid["delay_gap"].le(0),
    )
    result = staged.groupby(group_column, observed=True, dropna=False).agg(
        valid_order_volume=("delay_gap", "size"),
        early_orders=("_early", "sum"),
        on_time_orders=("_on_time_exact", "sum"),
        delayed_orders=("_delayed", "sum"),
        on_time_or_early_orders=("_met_schedule", "sum"),
        average_delay_gap_days=("delay_gap", "mean"),
        median_delay_gap_days=("delay_gap", "median"),
        late_delivery_risk_ratio_pct=("Late_delivery_risk", lambda values: values.eq(1).mean() * 100),
    ).reset_index()
    result["share_of_valid_orders_pct"] = result["valid_order_volume"] / len(valid) * 100
    result["on_time_delivery_rate_pct"] = (
        result["on_time_or_early_orders"] / result["valid_order_volume"] * 100
    )
    return result.sort_values("valid_order_volume", ascending=False, ignore_index=True)


def _save_breakdown_chart(table: pd.DataFrame, group_column: str, filename: str) -> None:
    """Save a two-panel, labelled delivery rate and delay chart for a breakdown."""
    plot_data = table.sort_values("late_delivery_risk_ratio_pct", ascending=True).copy()
    # Seaborn otherwise renders every unused pandas category (notably all
    # countries) even when the supplied table has already been limited to top 15.
    plot_data[group_column] = plot_data[group_column].astype("string")
    fig, axes = plt.subplots(1, 2, figsize=(15, max(4.8, len(plot_data) * 0.42)), constrained_layout=True)
    sns.barplot(
        data=plot_data, y=group_column, x="late_delivery_risk_ratio_pct", hue=group_column,
        palette="Reds_r", legend=False, ax=axes[0],
    )
    axes[0].set_title(f"Late Delivery Risk Ratio by {group_column}\n(valid orders only)")
    axes[0].set_xlabel("Late delivery risk ratio (%)")
    axes[0].set_ylabel(group_column)
    axes[0].set_xlim(0, 100)

    sns.barplot(
        data=plot_data, y=group_column, x="average_delay_gap_days", hue=group_column,
        palette="Blues_r", legend=False, ax=axes[1],
    )
    axes[1].axvline(0, color="black", linewidth=1)
    axes[1].set_title(f"Average Delay Gap by {group_column}\n(valid orders only)")
    axes[1].set_xlabel("Average delay_gap (days; positive = late)")
    axes[1].set_ylabel("")
    fig.savefig(CHART_DIR / filename, dpi=220, bbox_inches="tight")
    plt.close(fig)


def _delay_distribution_table(valid: pd.DataFrame) -> pd.DataFrame:
    stats = valid["delay_gap"].describe(percentiles=[0.05, 0.25, 0.5, 0.75, 0.95])
    return stats.rename_axis("statistic").reset_index(name="delay_gap_days")


def _business_outcomes_by_risk(dataframe: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare business outcomes across late-risk groups after valid-order filtering."""
    valid = valid_orders_only(dataframe)
    metrics = ["Order Item Profit Ratio", "Benefit per order", "Sales"]
    grouped = valid.groupby("Late_delivery_risk", observed=True).agg(
        valid_order_volume=("delay_gap", "size"),
        **{
            f"{metric}_mean": (metric, "mean")
            for metric in metrics
        },
        **{
            f"{metric}_median": (metric, "median")
            for metric in metrics
        },
    ).reset_index()
    grouped["late_risk_group"] = np.where(
        grouped["Late_delivery_risk"].eq(1), "Late risk = 1", "Late risk = 0"
    )
    baseline = grouped.loc[grouped["Late_delivery_risk"].eq(0)].iloc[0]
    late = grouped.loc[grouped["Late_delivery_risk"].eq(1)].iloc[0]
    comparisons = []
    for metric in metrics:
        not_late_mean = float(baseline[f"{metric}_mean"])
        late_mean = float(late[f"{metric}_mean"])
        difference = late_mean - not_late_mean
        comparisons.append(
            {
                "business_metric": metric,
                "not_late_mean": not_late_mean,
                "late_risk_mean": late_mean,
                "late_minus_not_late": difference,
                "percent_difference_vs_not_late": difference / abs(not_late_mean) * 100
                if not_late_mean != 0 else np.nan,
                "direction": "Higher for late-risk orders" if difference > 0 else "Lower for late-risk orders",
            }
        )
    return grouped, pd.DataFrame(comparisons)


def _region_mode_risk_table(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Calculate volume-weighted late-risk impact by region and shipping mode."""
    valid = valid_orders_only(dataframe)
    result = valid.groupby(["Order Region", "Shipping Mode"], observed=True).agg(
        valid_order_volume=("delay_gap", "size"),
        late_delivery_risk_ratio_pct=("Late_delivery_risk", lambda values: values.eq(1).mean() * 100),
        average_delay_gap_days=("delay_gap", "mean"),
    ).reset_index()
    result["volume_share_pct"] = result["valid_order_volume"] / len(valid) * 100
    # This is the group's share of all valid orders that are late: rate x volume.
    # It ranks operational exposure rather than a high percentage on a tiny base.
    result["volume_weighted_late_risk_contribution_pct"] = (
        result["late_delivery_risk_ratio_pct"] * result["volume_share_pct"] / 100
    )
    return result.sort_values(
        ["volume_weighted_late_risk_contribution_pct", "valid_order_volume"],
        ascending=False,
        ignore_index=True,
    )


def _write_findings(
    baseline: pd.DataFrame,
    delay_summary: pd.DataFrame,
    mode: pd.DataFrame,
    region: pd.DataFrame,
    market: pd.DataFrame,
    segment: pd.DataFrame,
    country_top15: pd.DataFrame,
    risk_comparison: pd.DataFrame,
    combinations: pd.DataFrame,
    excluded: pd.DataFrame,
    sanity: pd.DataFrame,
    total_orders: int,
    valid_orders: int,
) -> None:
    """Write concise, traceable Stage 2 findings without paper-style narrative."""
    delayed = baseline.loc[baseline["delay_class"].eq("Delayed")].iloc[0]
    on_time = baseline.loc[baseline["delay_class"].eq("On-time")].iloc[0]
    early = baseline.loc[baseline["delay_class"].eq("Early")].iloc[0]
    mean_delay = delay_summary.loc[delay_summary["statistic"].eq("mean"), "delay_gap_days"].iloc[0]
    median_delay = delay_summary.loc[delay_summary["statistic"].eq("50%"), "delay_gap_days"].iloc[0]
    lowest_mode = mode.sort_values("on_time_delivery_rate_pct").iloc[0]
    highest_mode = mode.sort_values("on_time_delivery_rate_pct", ascending=False).iloc[0]
    highest_region = region.sort_values("late_delivery_risk_ratio_pct", ascending=False).iloc[0]
    highest_market = market.sort_values("late_delivery_risk_ratio_pct", ascending=False).iloc[0]
    highest_segment = segment.sort_values("late_delivery_risk_ratio_pct", ascending=False).iloc[0]
    highest_country = country_top15.sort_values("late_delivery_risk_ratio_pct", ascending=False).iloc[0]
    top_combo = combinations.iloc[0]
    raw_rate = sanity.loc[sanity["population"].eq("All orders (unfiltered reference)"), "on_time_delivery_rate_pct"].iloc[0]
    filtered_rate = sanity.loc[sanity["population"].eq("Valid orders only (KPI)"), "on_time_delivery_rate_pct"].iloc[0]
    rate_difference = filtered_rate - raw_rate

    outcome_lines = []
    for row in risk_comparison.itertuples(index=False):
        direction = "higher" if row.late_minus_not_late > 0 else "lower"
        precision = 4 if row.business_metric == "Order Item Profit Ratio" else 2
        outcome_lines.append(
            f"- Valid-orders-only: late-risk orders had mean {row.business_metric} of "
            f"{row.late_risk_mean:.{precision}f} versus {row.not_late_mean:.{precision}f} for not-late orders "
            f"({abs(row.late_minus_not_late):.{precision}f} {direction}; "
            f"{abs(row.percent_difference_vs_not_late):.2f}% difference). "
            f"[eda_tables/business_outcomes_late_risk_comparison.csv]"
        )

    excluded_lines = []
    for row in excluded.to_dict(orient="records"):
        excluded_lines.append(
            f"- All-orders context: {row['Order Status']} accounted for "
            f"{row['excluded_order_count']:,} excluded orders ({row['share_of_total_orders_pct']:.2f}% of total volume; "
            f"{row['share_of_excluded_orders_pct']:.2f}% of excluded orders). "
            f"[eda_tables/excluded_order_breakdown.csv]"
        )

    lines = [
        "# APL Logistics EDA findings (Stage 2)",
        "",
        "- Scope: delivery-performance findings are computed on valid orders only (`is_valid_order == True`) unless explicitly labelled all-orders context.",
        f"- Valid-orders-only baseline: {valid_orders:,} of {total_orders:,} orders ({valid_orders / total_orders * 100:.2f}%) were eligible for delivery KPIs; {total_orders - valid_orders:,} non-valid orders were excluded. [eda_tables/overall_delivery_performance_baseline.csv; eda_tables/excluded_order_breakdown.csv]",
        f"- Valid-orders-only: {delayed['order_count']:,} orders ({delayed['share_of_valid_orders_pct']:.2f}%) were Delayed; {on_time['order_count']:,} ({on_time['share_of_valid_orders_pct']:.2f}%) were exactly On-time; {early['order_count']:,} ({early['share_of_valid_orders_pct']:.2f}%) were Early. [eda_tables/overall_delivery_performance_baseline.csv]",
        f"- Valid-orders-only: on-time delivery rate (met schedule, including Early) was {_format_pct(filtered_rate)}; late delivery risk ratio was {_format_pct(100 - filtered_rate)}. [eda_tables/overall_delivery_performance_baseline.csv]",
        f"- Valid-orders-only: delay_gap mean was {mean_delay:.2f} days and median was {median_delay:.2f} days. [eda_tables/delay_gap_summary_stats.csv]",
        f"- Valid-orders-only: {highest_mode['Shipping Mode']} had the highest on-time delivery rate ({highest_mode['on_time_delivery_rate_pct']:.2f}%, n={int(highest_mode['valid_order_volume']):,}); {lowest_mode['Shipping Mode']} had the lowest ({lowest_mode['on_time_delivery_rate_pct']:.2f}%, n={int(lowest_mode['valid_order_volume']):,}). [eda_tables/shipping_mode_efficiency_index.csv]",
        f"- Valid-orders-only: {highest_region['Order Region']} had the highest regional late-risk ratio ({highest_region['late_delivery_risk_ratio_pct']:.2f}%, n={int(highest_region['valid_order_volume']):,}). [eda_tables/order_region_delivery_performance.csv]",
        f"- Valid-orders-only: {highest_market['Market']} had the highest market late-risk ratio ({highest_market['late_delivery_risk_ratio_pct']:.2f}%, n={int(highest_market['valid_order_volume']):,}). [eda_tables/market_delivery_performance.csv]",
        f"- Valid-orders-only: {highest_segment['Customer Segment']} had the highest customer-segment late-risk ratio ({highest_segment['late_delivery_risk_ratio_pct']:.2f}%, n={int(highest_segment['valid_order_volume']):,}). [eda_tables/customer_segment_delivery_performance.csv]",
        f"- Valid-orders-only, top-15 countries by volume: {highest_country['Order Country']} had the highest late-risk ratio ({highest_country['late_delivery_risk_ratio_pct']:.2f}%, n={int(highest_country['valid_order_volume']):,}). [eda_tables/order_country_top15_delivery_performance.csv]",
        f"- Valid-orders-only: {top_combo['Order Region']} / {top_combo['Shipping Mode']} had the largest volume-weighted late-risk contribution ({top_combo['volume_weighted_late_risk_contribution_pct']:.2f}% of all valid orders; risk rate {top_combo['late_delivery_risk_ratio_pct']:.2f}%, n={int(top_combo['valid_order_volume']):,}). [eda_tables/top10_region_shipping_mode_late_risk.csv]",
        *outcome_lines,
        *excluded_lines,
        f"- Filter sanity check: valid-orders-only KPI on-time delivery rate was {_format_pct(filtered_rate)} versus {_format_pct(raw_rate)} on an all-orders unfiltered reference, a {abs(rate_difference):.2f}-percentage-point {'increase' if rate_difference > 0 else 'decrease'} after filtering. This confirms delivery KPIs are not using all orders. [eda_tables/on_time_rate_filter_sanity_check.csv]",
        "- Time-trend analysis was not performed: the available dataset has no date or timestamp column. [outputs/data_quality_report.md]",
        "",
    ]
    FINDINGS_PATH.write_text("\n".join(lines), encoding="utf-8")


def run_eda(input_path: Path = INPUT_PATH) -> None:
    """Generate all Stage 2 EDA charts, CSV tables, and factual findings."""
    if not input_path.exists():
        raise FileNotFoundError(f"Stage 1 Parquet data was not found: {input_path}")
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", context="notebook")

    data = pd.read_parquet(input_path)
    valid = valid_orders_only(data)
    total_orders = len(data)
    excluded_count = total_orders - len(valid)

    # Overall baseline: delay classes are mutually exclusive; OTD additionally
    # treats Early as success because it met or beat the scheduled delivery day.
    baseline = valid["delay_class"].astype("string").value_counts().reindex(
        ["Early", "On-time", "Delayed"], fill_value=0
    ).rename_axis("delay_class").reset_index(name="order_count")
    baseline["share_of_valid_orders_pct"] = baseline["order_count"] / len(valid) * 100
    baseline["on_time_delivery_rate_pct"] = on_time_delivery_rate(data)
    baseline["late_delivery_risk_ratio_pct"] = late_delivery_risk_ratio(data)
    delay_means = average_delivery_delay(data)
    baseline["average_delay_delayed_orders_only_days"] = delay_means["delayed_orders_only_days"]
    baseline["average_delay_all_valid_orders_days"] = delay_means["all_valid_orders_days"]
    _write_table(baseline, "overall_delivery_performance_baseline.csv")

    fig, ax = plt.subplots(figsize=(8, 5.5), constrained_layout=True)
    colors = ["#55a868", "#4c72b0", "#c44e52"]
    bars = ax.bar(baseline["delay_class"], baseline["order_count"], color=colors)
    for bar, row in zip(bars, baseline.itertuples(index=False)):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{row.order_count:,}\n({row.share_of_valid_orders_pct:.1f}%)", ha="center", va="bottom")
    ax.set_title("Delivery Class Distribution (Valid Orders Only)")
    ax.set_xlabel("Derived delivery class")
    ax.set_ylabel("Order count")
    fig.savefig(CHART_DIR / "overall_delivery_class_distribution.png", dpi=220, bbox_inches="tight")
    plt.close(fig)

    delay_summary = _delay_distribution_table(valid)
    _write_table(delay_summary, "delay_gap_summary_stats.csv")
    fig, ax = plt.subplots(figsize=(10, 5.5), constrained_layout=True)
    sns.histplot(valid["delay_gap"], discrete=True, stat="percent", color="#4c72b0", ax=ax)
    ax.axvline(0, color="#c44e52", linewidth=1.5, label="Scheduled delivery threshold")
    ax.set_title("Delay Gap Distribution (Valid Orders Only)")
    ax.set_xlabel("delay_gap (actual shipping days - scheduled shipping days)")
    ax.set_ylabel("Orders (%)")
    ax.legend()
    fig.savefig(CHART_DIR / "delay_gap_distribution_valid_orders.png", dpi=220, bbox_inches="tight")
    plt.close(fig)

    mode = shipping_mode_efficiency_index(data)
    _write_table(mode, "shipping_mode_efficiency_index.csv")
    _save_breakdown_chart(mode.rename(columns={"average_delay_gap_days": "average_delay_gap_days"}), "Shipping Mode", "delivery_performance_by_shipping_mode.png")

    # Use both the reusable Regional Delay Index and the fuller EDA table, joining
    # the former to retain its explicitly documented regional-delay definition.
    region = _group_delivery_performance(data, "Order Region").merge(
        regional_delay_index(data, "Order Region")[["Order Region", "regional_delay_index_days"]],
        on="Order Region", how="left"
    )
    _write_table(region, "order_region_delivery_performance.csv")
    _save_breakdown_chart(region, "Order Region", "delivery_performance_by_order_region.png")

    market = _group_delivery_performance(data, "Market").merge(
        regional_delay_index(data, "Market")[["Market", "regional_delay_index_days"]],
        on="Market", how="left"
    )
    _write_table(market, "market_delivery_performance.csv")
    _save_breakdown_chart(market, "Market", "delivery_performance_by_market.png")

    segment = _group_delivery_performance(data, "Customer Segment")
    _write_table(segment, "customer_segment_delivery_performance.csv")
    _save_breakdown_chart(segment, "Customer Segment", "delivery_performance_by_customer_segment.png")

    country_top15 = _group_delivery_performance(data, "Order Country").head(15).copy()
    _write_table(country_top15, "order_country_top15_delivery_performance.csv")
    _save_breakdown_chart(country_top15, "Order Country", "delivery_performance_by_order_country_top15.png")

    business_groups, business_comparison = _business_outcomes_by_risk(data)
    _write_table(business_groups, "business_outcomes_by_late_risk.csv")
    _write_table(business_comparison, "business_outcomes_late_risk_comparison.csv")
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.5), constrained_layout=True)
    metrics = ["Order Item Profit Ratio", "Benefit per order", "Sales"]
    for axis, metric in zip(axes, metrics):
        plot_data = business_groups[["late_risk_group", f"{metric}_mean"]]
        sns.barplot(data=plot_data, x="late_risk_group", y=f"{metric}_mean", hue="late_risk_group", palette="Set2", legend=False, ax=axis)
        axis.set_title(f"Mean {metric}\n(valid orders only)")
        axis.set_xlabel("Late delivery risk group")
        axis.set_ylabel(f"Mean {metric}")
    fig.savefig(CHART_DIR / "business_outcomes_by_late_delivery_risk.png", dpi=220, bbox_inches="tight")
    plt.close(fig)

    combinations = _region_mode_risk_table(data)
    top_combinations = combinations.head(10).copy()
    _write_table(combinations, "region_shipping_mode_late_risk.csv")
    _write_table(top_combinations, "top10_region_shipping_mode_late_risk.csv")
    chart_data = top_combinations.iloc[::-1].copy()
    chart_data["combination"] = chart_data["Order Region"].astype(str) + " / " + chart_data["Shipping Mode"].astype(str)
    fig, ax = plt.subplots(figsize=(11, 6.5), constrained_layout=True)
    sns.barplot(data=chart_data, y="combination", x="volume_weighted_late_risk_contribution_pct", hue="combination", palette="Reds_r", legend=False, ax=ax)
    ax.set_title("Top Region/Shipping-Mode Late-Risk Exposure\n(volume-weighted; valid orders only)")
    ax.set_xlabel("Share of all valid orders that are late (%)")
    ax.set_ylabel("Order Region / Shipping Mode")
    fig.savefig(CHART_DIR / "top_region_shipping_mode_late_risk.png", dpi=220, bbox_inches="tight")
    plt.close(fig)

    excluded = data.loc[~data["is_valid_order"].eq(True), "Order Status"].astype("string").value_counts().rename_axis("Order Status").reset_index(name="excluded_order_count")
    excluded["share_of_total_orders_pct"] = excluded["excluded_order_count"] / total_orders * 100
    excluded["share_of_excluded_orders_pct"] = excluded["excluded_order_count"] / excluded_count * 100
    _write_table(excluded, "excluded_order_breakdown.csv")

    # The unfiltered reference deliberately does not call a KPI: it exists solely
    # to demonstrate how including invalid orders changes the rate denominator.
    raw_on_time_rate = float(data["delay_gap"].le(0).mean() * 100)
    sanity = pd.DataFrame(
        {
            "population": ["Valid orders only (KPI)", "All orders (unfiltered reference)"],
            "order_count": [len(valid), len(data)],
            "on_time_delivery_rate_pct": [on_time_delivery_rate(data), raw_on_time_rate],
        }
    )
    sanity["difference_from_valid_kpi_percentage_points"] = (
        sanity["on_time_delivery_rate_pct"] - sanity.loc[0, "on_time_delivery_rate_pct"]
    )
    _write_table(sanity, "on_time_rate_filter_sanity_check.csv")

    _write_findings(
        baseline, delay_summary, mode, region, market, segment, country_top15,
        business_comparison, top_combinations, excluded, sanity, total_orders, len(valid),
    )
    print(f"EDA completed: {TABLE_DIR}")
    print(f"Charts completed: {CHART_DIR}")
    print(f"Findings: {FINDINGS_PATH}")


if __name__ == "__main__":
    run_eda()
