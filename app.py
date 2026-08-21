"""APL Logistics delivery-performance dashboard (Stage 3)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from matplotlib import pyplot as plt

from src.kpi_engine import (
    average_delivery_delay,
    geographic_delay_index,
    late_delivery_risk_ratio,
    on_time_delivery_rate,
    regional_delay_index,
    regional_market_delay_index,
    shipping_mode_efficiency_index,
    valid_orders_only,
)


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_PATH = PROJECT_ROOT / "data" / "processed" / "APL_Logistics_cleaned.parquet"
MODE_COLORS = {"Standard Class": "#2A9D8F", "Same Day": "#457B9D", "Second Class": "#E9C46A", "First Class": "#E76F51"}
CLASS_COLORS = {"Early": "#2A9D8F", "On-time": "#457B9D", "Delayed": "#E76F51"}


st.set_page_config(page_title="APL Logistics | Delivery Performance", page_icon="🚚", layout="wide")


@st.cache_data(show_spinner="Loading cleaned delivery data...")
def load_data(path: str) -> pd.DataFrame:
    """Load the typed Stage 1 Parquet output once per data-file change."""
    return pd.read_parquet(path)


@st.cache_data(show_spinner=False)
def geographic_points_for_map(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Cache the valid-order geographic aggregation provided by the KPI engine."""
    return geographic_delay_index(dataframe)


def filter_data(
    dataframe: pd.DataFrame,
    modes: list[str],
    geography_level: str,
    geography_values: list[str],
    segments: list[str],
) -> pd.DataFrame:
    """Apply user filters only; KPI functions retain responsibility for validity filtering."""
    result = dataframe.loc[
        dataframe["Shipping Mode"].astype("string").isin(modes)
        & dataframe["Customer Segment"].astype("string").isin(segments)
    ]
    if geography_level != "All" and geography_values:
        column = "Order Region" if geography_level == "Order Region" else "Market"
        result = result.loc[result[column].astype("string").isin(geography_values)]
    elif geography_level != "All":
        result = result.iloc[0:0]
    return result.copy()


def show_no_data_message(valid_count: int) -> None:
    """Prevent misleading empty scorecards or charts for sparse selections."""
    if valid_count == 0:
        st.warning("Not enough data for this selection: it contains no valid orders after the delivery-KPI exclusion rule.")
    else:
        st.warning(f"Not enough data for this selection: only {valid_count:,} valid orders remain (minimum display threshold: 5).")


def make_delivery_class_table(valid: pd.DataFrame) -> pd.DataFrame:
    """Prepare a display breakdown after the shared KPI validity filter has run."""
    counts = valid["delay_class"].astype("string").value_counts().reindex(
        ["Early", "On-time", "Delayed"], fill_value=0
    )
    table = counts.rename_axis("Delivery class").reset_index(name="Orders")
    table["Share of valid orders (%)"] = table["Orders"] / len(valid) * 100
    return table


def render_overview(filtered: pd.DataFrame, valid: pd.DataFrame) -> None:
    st.header("1. Delivery Performance Overview")
    on_time_rate = on_time_delivery_rate(filtered)
    risk_rate = late_delivery_risk_ratio(filtered)
    delays = average_delivery_delay(filtered)
    scorecards = st.columns(3)
    scorecards[0].metric("On-time delivery rate", f"{on_time_rate:.2f}%", help="Met schedule: delay_gap <= 0, including early deliveries.")
    scorecards[1].metric("Late delivery risk ratio", f"{risk_rate:.2f}%", help="Valid-order share where Late_delivery_risk = 1.")
    scorecards[2].metric("Average delay (delayed only)", f"{delays['delayed_orders_only_days']:.2f} days", help="Mean delay_gap for valid orders with delay_gap > 0.")
    st.caption(f"Average delay_gap across all valid orders: {delays['all_valid_orders_days']:.2f} days (early orders reduce this value).")

    table = make_delivery_class_table(valid)
    figure, axis = plt.subplots(figsize=(8, 4.4))
    bars = axis.bar(table["Delivery class"], table["Orders"], color=[CLASS_COLORS[value] for value in table["Delivery class"]])
    for bar, row in zip(bars, table.itertuples(index=False)):
        axis.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), f"{row[2]:.1f}%", ha="center", va="bottom")
    axis.set_title("Derived Delivery Class Distribution (Valid Orders Only)")
    axis.set_xlabel("Derived delivery class")
    axis.set_ylabel("Valid order count")
    st.pyplot(figure, clear_figure=True, use_container_width=True)
    st.dataframe(table, use_container_width=True, hide_index=True)


def render_risk_analysis(filtered: pd.DataFrame, valid: pd.DataFrame) -> None:
    st.header("2. Delay Risk Analysis Dashboard")
    left, right = st.columns([1, 2])
    risk_distribution = (
        valid["Late_delivery_risk"].map({0: "No late risk", 1: "Late risk"}).value_counts()
        .rename_axis("Late-risk status").reset_index(name="Orders")
    )
    with left:
        figure, axis = plt.subplots(figsize=(5.5, 4.7))
        axis.pie(risk_distribution["Orders"], labels=risk_distribution["Late-risk status"], autopct="%1.1f%%", startangle=90, colors=["#2A9D8F", "#E76F51"])
        axis.set_title("Late Delivery Risk Distribution\n(Valid Orders Only)")
        st.pyplot(figure, clear_figure=True, use_container_width=True)
    with right:
        figure, axis = plt.subplots(figsize=(8.5, 4.7))
        bins = np.arange(valid["delay_gap"].min() - 0.5, valid["delay_gap"].max() + 1.5, 1)
        axis.hist(valid["delay_gap"], bins=bins, color="#457B9D", edgecolor="white")
        axis.axvline(0, color="#E76F51", linewidth=2, label="Scheduled threshold")
        axis.set_title("Delay Gap Distribution (Valid Orders Only)")
        axis.set_xlabel("delay_gap (actual days - scheduled days)")
        axis.set_ylabel("Valid order count")
        axis.legend()
        st.pyplot(figure, clear_figure=True, use_container_width=True)
    st.caption(f"Late delivery risk ratio for this selection: {late_delivery_risk_ratio(filtered):.2f}%.")


def render_shipping_mode(filtered: pd.DataFrame) -> None:
    st.header("3. Shipping Mode Comparison")
    mode_table = shipping_mode_efficiency_index(filtered)
    st.caption("Interpretation note: First Class's 0% on-time rate reflects a fixed 1-day promise versus a fixed 2-day actual time in the source; this is an SLA-calibration issue, not evidence that the First Class logistics team is failing. Same Day has a fixed zero-day schedule, but its actual shipping days vary between zero and one day.")
    left, right = st.columns(2)
    with left:
        figure, axis = plt.subplots(figsize=(7.2, 4.8))
        bars = axis.bar(mode_table["Shipping Mode"], mode_table["on_time_delivery_rate_pct"], color=[MODE_COLORS.get(value, "#457B9D") for value in mode_table["Shipping Mode"]])
        for bar, value in zip(bars, mode_table["on_time_delivery_rate_pct"]):
            axis.text(bar.get_x() + bar.get_width() / 2, value, f"{value:.1f}%", ha="center", va="bottom")
        axis.set_title("SLA Compliance: On-time Delivery Rate by Mode")
        axis.set_xlabel("Shipping mode")
        axis.set_ylabel("On-time delivery rate (%)")
        axis.set_ylim(0, 105)
        axis.tick_params(axis="x", rotation=20)
        st.pyplot(figure, clear_figure=True, use_container_width=True)
    with right:
        figure, axis = plt.subplots(figsize=(7.2, 4.8))
        bars = axis.bar(mode_table["Shipping Mode"], mode_table["average_delay_gap_days"], color=[MODE_COLORS.get(value, "#457B9D") for value in mode_table["Shipping Mode"]])
        for bar, value in zip(bars, mode_table["average_delay_gap_days"]):
            axis.text(bar.get_x() + bar.get_width() / 2, value, f"{value:.2f}", ha="center", va="bottom")
        axis.axhline(0, color="#263238", linewidth=1)
        axis.set_title("Average Delay Gap by Shipping Mode")
        axis.set_xlabel("Shipping mode")
        axis.set_ylabel("Average delay_gap (days)")
        axis.tick_params(axis="x", rotation=20)
        st.pyplot(figure, clear_figure=True, use_container_width=True)
    st.dataframe(mode_table.round(3), use_container_width=True, hide_index=True)


def render_regional_market(filtered: pd.DataFrame) -> None:
    st.header("4. Regional & Market Heatmaps")
    region_table = regional_delay_index(filtered, "Order Region")
    market_table = regional_delay_index(filtered, "Market")
    pair_table = regional_market_delay_index(filtered)
    pivot = pair_table.pivot(index="Order Region", columns="Market", values="regional_market_delay_index_days")
    figure, axis = plt.subplots(figsize=(12, max(5, len(pivot.index) * 0.32)))
    # A missing region/market pair is not a zero-delay outcome. Preserve NaN,
    # mask it, and render it neutral so only real pairs use the delay colormap.
    heat_values = np.ma.masked_invalid(pivot.to_numpy(dtype=float))
    heatmap_cmap = plt.colormaps["RdYlGn_r"].copy()
    heatmap_cmap.set_bad(color="lightgray")
    image = axis.imshow(heat_values, cmap=heatmap_cmap, aspect="auto")
    axis.set_xticks(range(len(pivot.columns)), labels=pivot.columns.astype(str), rotation=45, ha="right")
    axis.set_yticks(range(len(pivot.index)), labels=pivot.index.astype(str))
    axis.set_title("Regional/Market Delay Heatmap (Valid Orders Only)")
    axis.set_xlabel("Market")
    axis.set_ylabel("Order Region")
    colorbar = figure.colorbar(image, ax=axis)
    colorbar.set_label("Average delay_gap (days)")
    st.pyplot(figure, clear_figure=True, use_container_width=True)

    points = geographic_points_for_map(filtered)
    if not points.empty:
        st.subheader("Geographic Delivery Delay Map")
        st.caption("Markers are source latitude/longitude points, sized by valid-order volume. Map position represents the available order-level coordinates; detailed delay values remain in the regional and market tables below.")
        st.map(points, latitude="Latitude", longitude="Longitude", size="valid_order_volume", use_container_width=True)

    left, right = st.columns(2)
    with left:
        st.subheader("Regional Delay Index")
        st.dataframe(region_table.round(3), use_container_width=True, hide_index=True)
    with right:
        st.subheader("Market Efficiency")
        st.dataframe(market_table.round(3), use_container_width=True, hide_index=True)


def main() -> None:
    st.title("APL Logistics Delivery Performance Dashboard")
    st.markdown("**About this dashboard:** Live delivery-performance analysis using the Stage 1 cleaned order dataset. On-time delivery means actual shipping met or beat the scheduled days (`delay_gap <= 0`); all KPI functions exclude unresolved/non-realized orders internally.")
    st.info("Temporal filtering is unavailable because the source dataset has no date or timestamp column. A future data-enrichment step is required for date-range analysis.")

    if not DATA_PATH.exists():
        st.error(f"Cleaned Parquet data not found: {DATA_PATH}")
        st.stop()
    data = load_data(str(DATA_PATH))

    with st.sidebar:
        st.header("Global filters")
        mode_options = sorted(data["Shipping Mode"].astype("string").dropna().unique().tolist())
        selected_modes = st.multiselect("Shipping Mode", mode_options, default=mode_options)
        geography_level = st.selectbox("Order Region / Market selector", ["All", "Order Region", "Market"])
        if geography_level == "All":
            geography_values: list[str] = []
            st.caption("No region or market restriction applied.")
        else:
            geography_column = "Order Region" if geography_level == "Order Region" else "Market"
            geography_options = sorted(data[geography_column].astype("string").dropna().unique().tolist())
            geography_values = st.multiselect(geography_level, geography_options, default=geography_options)
        segment_options = sorted(data["Customer Segment"].astype("string").dropna().unique().tolist())
        selected_segments = st.multiselect("Customer Segment", segment_options, default=segment_options)
        st.caption("Date-range selector unavailable: the current data has no date/timestamp field.")

    filtered = filter_data(data, selected_modes, geography_level, geography_values, selected_segments)
    # This is a count for transparency and chart rendering, not a duplicate KPI.
    # KPI functions below receive `filtered` and apply this same rule internally.
    valid = valid_orders_only(filtered)
    excluded = len(filtered) - len(valid)
    st.caption(f"Based on {len(valid):,} valid orders in the current selection; {excluded:,} unresolved/non-realized orders are excluded from delivery KPIs. Default all-data view: 132,933 valid orders and 47,586 excluded.")

    if len(valid) < 5:
        show_no_data_message(len(valid))
        st.stop()

    overview_tab, risk_tab, mode_tab, geography_tab = st.tabs(
        ["Delivery Overview", "Delay Risk", "Shipping Modes", "Regional & Market"]
    )
    with overview_tab:
        render_overview(filtered, valid)
    with risk_tab:
        render_risk_analysis(filtered, valid)
    with mode_tab:
        render_shipping_mode(filtered)
    with geography_tab:
        render_regional_market(filtered)


if __name__ == "__main__":
    main()
