"""Reusable delivery-performance KPIs for the APL Logistics project.

All delivery-performance functions filter ``is_valid_order == True`` internally.
Callers may pass a dataframe already narrowed by a dashboard or EDA filter, but
they must retain the ``is_valid_order`` column; this module will always remove
non-valid rows before calculating a rate, mean, or index.
"""

from __future__ import annotations

import pandas as pd


VALID_ORDER_COLUMN = "is_valid_order"
REQUIRED_DELIVERY_COLUMNS = {VALID_ORDER_COLUMN, "delay_gap", "Late_delivery_risk"}


def valid_orders_only(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Return a copy restricted to valid orders for delivery-performance analysis.

    This is intentionally called as the first operation in every public KPI.
    ``dataframe`` can be the full cleaned dataset or an already-filtered subset
    (for example, a dashboard selection by market); in either case the input
    must include ``is_valid_order`` and invalid rows will not affect the result.
    """
    missing = REQUIRED_DELIVERY_COLUMNS.difference(dataframe.columns)
    if missing:
        raise KeyError(f"Cannot calculate delivery KPIs; missing columns: {sorted(missing)}")
    return dataframe.loc[dataframe[VALID_ORDER_COLUMN].eq(True)].copy()


def on_time_delivery_rate(dataframe: pd.DataFrame) -> float:
    """Return the valid-order on-time delivery rate as a percentage.

    Formula: ``100 * count(delay_gap <= 0) / count(valid orders)``. Early
    shipments are included because they met or beat the scheduled delivery time.
    ``dataframe`` may already have additional user filters, but this function
    still applies ``is_valid_order == True`` before measuring the KPI.
    """
    valid = valid_orders_only(dataframe)
    if valid.empty:
        return float("nan")
    return float(valid["delay_gap"].le(0).mean() * 100)


def average_delivery_delay(dataframe: pd.DataFrame) -> pd.Series:
    """Return valid-order average delay metrics in days.

    Returns ``delayed_orders_only_days`` (mean ``delay_gap`` where the gap is
    positive) and ``all_valid_orders_days`` (mean gap over all valid orders;
    early orders reduce it). ``dataframe`` may be an additionally filtered
    subset, but invalid orders are always removed internally first.
    """
    valid = valid_orders_only(dataframe)
    delayed = valid.loc[valid["delay_gap"].gt(0), "delay_gap"]
    return pd.Series(
        {
            "delayed_orders_only_days": delayed.mean(),
            "all_valid_orders_days": valid["delay_gap"].mean(),
        },
        dtype="float64",
    )


def late_delivery_risk_ratio(dataframe: pd.DataFrame) -> float:
    """Return the valid-order share with ``Late_delivery_risk == 1`` as a percentage.

    The Stage 1 cancellation inconsistency is why the function filters to valid
    orders before calculating the denominator and numerator. Additional caller
    filters are supported as long as the ``is_valid_order`` column remains.
    """
    valid = valid_orders_only(dataframe)
    if valid.empty:
        return float("nan")
    return float(valid["Late_delivery_risk"].eq(1).mean() * 100)


def shipping_mode_efficiency_index(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Calculate a valid-order, volume-weighted efficiency table by Shipping Mode.

    The mode efficiency index is the order-volume-weighted on-time delivery rate:
    ``100 * count(delay_gap <= 0 within mode) / valid orders within mode``.
    Each delivery receives equal weight, rather than averaging lower-level rates.
    The returned table also exposes volume share and contribution to the overall
    on-time rate. ``dataframe`` may already be narrowed by other filters; this
    function still applies ``is_valid_order == True`` internally first.
    """
    valid = valid_orders_only(dataframe)
    if "Shipping Mode" not in valid.columns:
        raise KeyError("Shipping Mode is required for the mode efficiency index.")
    if valid.empty:
        return pd.DataFrame(
            columns=[
                "Shipping Mode", "valid_order_volume", "on_time_deliveries",
                "on_time_delivery_rate_pct", "late_delivery_risk_ratio_pct",
                "average_delay_gap_days", "volume_share_pct",
                "volume_weighted_on_time_contribution_pct",
            ]
        )

    grouped = valid.assign(_on_time=valid["delay_gap"].le(0)).groupby(
        "Shipping Mode", observed=True, dropna=False
    )
    result = grouped.agg(
        valid_order_volume=("delay_gap", "size"),
        on_time_deliveries=("_on_time", "sum"),
        late_delivery_risk_ratio_pct=("Late_delivery_risk", lambda values: values.eq(1).mean() * 100),
        average_delay_gap_days=("delay_gap", "mean"),
    ).reset_index()
    result["on_time_delivery_rate_pct"] = (
        result["on_time_deliveries"] / result["valid_order_volume"] * 100
    )
    result["volume_share_pct"] = result["valid_order_volume"] / len(valid) * 100
    result["volume_weighted_on_time_contribution_pct"] = (
        result["on_time_delivery_rate_pct"] * result["volume_share_pct"] / 100
    )
    return result[
        [
            "Shipping Mode", "valid_order_volume", "on_time_deliveries",
            "on_time_delivery_rate_pct", "late_delivery_risk_ratio_pct",
            "average_delay_gap_days", "volume_share_pct",
            "volume_weighted_on_time_contribution_pct",
        ]
    ].sort_values("on_time_delivery_rate_pct", ascending=False, ignore_index=True)


def regional_delay_index(dataframe: pd.DataFrame, group_column: str = "Order Region") -> pd.DataFrame:
    """Calculate a valid-order Regional Delay Index for a region or market field.

    Formula: the index is the order-volume-weighted mean ``delay_gap`` in days
    for each value of ``group_column``. Positive values mean the group is late on
    average; negative values mean it is early on average. The table includes
    valid-order volume and late-risk ratio to keep estimates interpretable.
    Pass ``group_column='Market'`` for the market version. Invalid orders are
    removed internally even when ``dataframe`` has already been caller-filtered.
    """
    valid = valid_orders_only(dataframe)
    if group_column not in valid.columns:
        raise KeyError(f"{group_column!r} is required for the regional delay index.")
    if valid.empty:
        return pd.DataFrame(
            columns=[group_column, "valid_order_volume", "regional_delay_index_days",
                     "median_delay_gap_days", "late_delivery_risk_ratio_pct"]
        )
    result = valid.groupby(group_column, observed=True, dropna=False).agg(
        valid_order_volume=("delay_gap", "size"),
        regional_delay_index_days=("delay_gap", "mean"),
        median_delay_gap_days=("delay_gap", "median"),
        late_delivery_risk_ratio_pct=("Late_delivery_risk", lambda values: values.eq(1).mean() * 100),
    ).reset_index()
    return result.sort_values("regional_delay_index_days", ascending=False, ignore_index=True)


def regional_market_delay_index(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Return a valid-order Regional Delay Index for every region/market pair.

    Each pair's index is the order-volume-weighted mean ``delay_gap`` in days;
    positive values are late on average. The returned volume and late-risk ratio
    keep the heatmap interpretable. Callers may supply an already-filtered
    dataframe, but invalid orders are always removed internally first.
    """
    valid = valid_orders_only(dataframe)
    required = {"Order Region", "Market"}
    missing = required.difference(valid.columns)
    if missing:
        raise KeyError(f"Missing columns for region/market delay index: {sorted(missing)}")
    result = valid.groupby(["Order Region", "Market"], observed=True, dropna=False).agg(
        valid_order_volume=("delay_gap", "size"),
        regional_market_delay_index_days=("delay_gap", "mean"),
        late_delivery_risk_ratio_pct=("Late_delivery_risk", lambda values: values.eq(1).mean() * 100),
    ).reset_index()
    return result.sort_values("regional_market_delay_index_days", ascending=False, ignore_index=True)


def geographic_delay_index(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Return valid-order delivery delay aggregates at available latitude/longitude points.

    The geographic index is the order-volume-weighted mean ``delay_gap`` at each
    source coordinate. It supports map markers sized by valid-order volume and
    coloured by average delay. Extra caller filters are supported, but this
    function always applies ``is_valid_order == True`` before aggregation.
    """
    valid = valid_orders_only(dataframe)
    required = {"Latitude", "Longitude"}
    missing = required.difference(valid.columns)
    if missing:
        raise KeyError(f"Missing columns for geographic delay index: {sorted(missing)}")
    valid = valid.dropna(subset=["Latitude", "Longitude"])
    result = valid.groupby(["Latitude", "Longitude"], observed=True, dropna=False).agg(
        valid_order_volume=("delay_gap", "size"),
        geographic_delay_index_days=("delay_gap", "mean"),
        late_delivery_risk_ratio_pct=("Late_delivery_risk", lambda values: values.eq(1).mean() * 100),
    ).reset_index()
    return result.sort_values("valid_order_volume", ascending=False, ignore_index=True)
