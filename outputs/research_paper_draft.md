# Delivery Performance and Delay-Risk Analysis for APL Logistics

**Prepared for:** APL Logistics / KWE Group  
**Prepared by:** [Intern Name]  
**Programme:** Unified Mentor Internship  
**Date:** 7 August 2026  

---

## Executive Summary

This analysis examines delivery performance in 132,933 valid APL Logistics order records from a 180,519-row delivery/order dataset. The remaining 47,586 records are retained for reconciliation but excluded from delivery KPIs because their `SUSPECTED_FRAUD`, `CANCELED`, or `PENDING_PAYMENT` status does not represent a completed delivery outcome. The valid-order on-time delivery rate—defined as meeting or beating the scheduled shipping days—is 42.79%, while 57.21% of valid orders are delayed. The mean delay gap across valid orders is 0.56 days, and delayed orders are 1.61 days late on average. [Table: `overall_delivery_performance_baseline.csv`; chart: `overall_delivery_class_distribution.png`]

Shipping-mode results need operational interpretation rather than a simple ranking. Standard Class carries 79,340 valid orders (59.68% of valid volume) and has the highest on-time rate at 60.31%. First Class has a measured 0.00% on-time rate across 20,606 orders, but this is a deterministic SLA-design result: every First Class order is scheduled for one day and records two actual shipping days. It should therefore be addressed by recalibrating the promised delivery window, not by characterising the mode as inconsistent operational execution. [Table: `shipping_mode_efficiency_index.csv`; chart: `delivery_performance_by_shipping_mode.png`]

The largest volume-weighted late-risk exposure is Central America / Standard Class: 12,758 valid orders, a 39.61% late-risk rate, and a 3.80% contribution to all valid orders that are late. This makes it a priority for focused diagnostic work despite its late-risk rate being below several low-volume combinations. [Table: `top10_region_shipping_mode_late_risk.csv`; chart: `top_region_shipping_mode_late_risk.png`]

Late-risk orders have slightly lower mean order-item profit ratio (0.1208 versus 0.1223), benefit per order (22.07 versus 22.58), and sales (203.48 versus 204.51) than not-late orders. The respective differences are 1.29%, 2.27%, and 0.50% lower. These are modest observational associations, not evidence that lateness alone causes the differences. [Table: `business_outcomes_late_risk_comparison.csv`; chart: `business_outcomes_by_late_delivery_risk.png`]

## 1. Background and Problem Statement

APL Logistics requires a reliable view of delivery performance that distinguishes completed delivery outcomes from operationally unresolved or non-realised orders. The immediate business question is not merely how many orders are flagged late, but where delivery commitments are being missed, how those outcomes vary by shipping mode and geographic hierarchy, and whether late-risk orders are associated with measurable commercial differences.

The analysis therefore establishes a consistent delivery-performance baseline, compares the scheduled and actual shipping-day fields, and identifies high-volume late-risk exposures. It also avoids treating all delivery-status records as interchangeable: cancelled, suspected-fraud, and pending-payment records have been retained in the dataset but excluded from delivery KPI denominators because their recorded day counts do not describe a completed delivery outcome.

## 2. Data Description

The source is `APL_Logistics.csv`, a delivery/order-level extract containing 180,519 rows and 40 columns. The analysis uses the Stage 1 cleaned Parquet dataset and focuses on `Days for shipping (real)`, `Days for shipment (scheduled)`, `Delivery Status`, `Late_delivery_risk`, `Shipping Mode`, `Order Region`, `Market`, `Customer Segment`, `Order Country`, `Sales`, `Order Item Profit Ratio`, and `Benefit per order`.

Of the 180,519 records, 132,933 (73.64%) are valid for delivery-performance KPIs. The 47,586 excluded records comprise 39,832 `PENDING_PAYMENT` orders, 4,062 `SUSPECTED_FRAUD` orders, and 3,692 `CANCELED` orders. These records remain available for operational-volume context, but not for delivery-rate calculations. [Table: `excluded_order_breakdown.csv`; table: `overall_delivery_performance_baseline.csv`]

The source has no date or timestamp column. Consequently, this study is a cross-sectional delivery-performance analysis: it cannot establish trends over time, seasonality, before/after change effects, or a date-range view of performance. [Report: `data_quality_report.md`; findings: `eda_findings.md`]

## 3. Methodology

### 3.1 Delivery-validity rule

Every delivery KPI uses `is_valid_order == True`. This flag is false for `SUSPECTED_FRAUD`, `CANCELED`, and `PENDING_PAYMENT` order statuses. The rule is applied within the reusable KPI functions, rather than left to each analysis consumer, so delivery calculations do not accidentally include unresolved or non-realised orders. This is especially important because 4,423 cancelled-shipment records have a `Late_delivery_risk` value inconsistent with their raw day-count gap; a cancelled shipment's raw day count is not a meaningful completed-delivery outcome. [Report: `data_quality_report.md`; source: `src/kpi_engine.py`]

### 3.2 Delay calculation and classification

The core calculation is:

`delay_gap = Days for shipping (real) - Days for shipment (scheduled)`

Orders are classified as **Delayed** when `delay_gap > 0`, **On-time** when `delay_gap = 0`, and **Early** when `delay_gap < 0`. The Stage 1 audit found zero mismatches between this classification and comparable existing `Delivery Status` values. [Report: `data_quality_report.md`; source: `src/data_prep.py`]

### 3.3 KPI definitions

- **On-time delivery rate:** `100 × count(delay_gap <= 0) / count(valid orders)`. Early orders are included because they meet or beat the scheduled delivery time.
- **Average delivery delay:** reported both as the mean positive `delay_gap` among delayed valid orders and as the mean `delay_gap` across all valid orders, where early orders reduce the average.
- **Late delivery risk ratio:** `100 × count(Late_delivery_risk = 1) / count(valid orders)`.
- **Shipping Mode Efficiency Index:** the order-volume-weighted on-time delivery rate within each shipping mode; each order has equal weight.
- **Regional Delay Index:** the order-volume-weighted mean `delay_gap` for a region or market; positive values indicate that group is late on average.

These definitions are implemented in `src/kpi_engine.py` and are used consistently in the supporting tables and dashboard.

## 4. Findings

### 4.1 Overall delivery-performance baseline

Among valid orders, 76,055 orders (57.21%) are Delayed, 24,874 (18.71%) are exactly On-time, and 32,004 (24.08%) are Early. Combining On-time and Early orders gives an on-time delivery rate of 42.79%; the late delivery risk ratio is 57.21%. [Table: `overall_delivery_performance_baseline.csv`; chart: `overall_delivery_class_distribution.png`]

The mean delay gap is 0.56 days and the median is 1.00 day. The distribution ranges from -2 to 4 days, with the 95th percentile at 3 days. Delayed orders only have a mean delay of 1.61 days. [Table: `delay_gap_summary_stats.csv`; table: `overall_delivery_performance_baseline.csv`; chart: `delay_gap_distribution_valid_orders.png`]

The validity exclusion is consequential for methodological consistency even though the headline rate difference is small: the valid-order on-time rate is 42.79%, compared with 42.72% when all orders are used without the validity rule, a difference of 0.07 percentage points. [Table: `on_time_rate_filter_sanity_check.csv`]

### 4.2 Shipping-mode efficiency analysis

Standard Class is the largest valid-order mode with 79,340 orders (59.68% of valid volume). It has a 60.31% on-time rate, a 39.69% late-risk ratio, and an average delay gap of -0.01 days. [Table: `shipping_mode_efficiency_index.csv`; chart: `delivery_performance_by_shipping_mode.png`]

Same Day records 7,198 valid orders, a 52.15% on-time rate, a 47.85% late-risk ratio, and a 0.48-day average delay gap. Its scheduled shipping time is fixed at zero days, while actual shipping days vary between zero and one day; therefore this result is not wholly deterministic. [Table: `shipping_mode_efficiency_index.csv`; chart: `delivery_performance_by_shipping_mode.png`]

Second Class records 25,789 valid orders and a 20.44% on-time rate. Its 79.56% late-risk ratio and 1.98-day average delay gap warrant examination because actual shipping days vary within the mode, while its scheduled shipping time is fixed. [Table: `shipping_mode_efficiency_index.csv`; chart: `delivery_performance_by_shipping_mode.png`]

First Class records 20,606 valid orders, a 0.00% on-time rate, a 100.00% late-risk ratio, and a 1.00-day average delay gap. Every First Class order is scheduled for exactly one day and actually takes exactly two days. This is an SLA-calibration issue: the stated promise is definitionally unachievable in the observed data. It should not be interpreted as evidence of variable or failing First Class fulfilment execution. [Table: `shipping_mode_efficiency_index.csv`; chart: `delivery_performance_by_shipping_mode.png`]

### 4.3 Regional and market diagnostics

Order Region is a strict subcategory of Market: each of the 23 regions maps to exactly one of the five markets. Regional and market results should therefore be read as granular and aggregate views of the same geographic hierarchy, not as independent explanatory dimensions.

At the regional level, South Of Usa has the highest late-risk ratio at 60.10% across 2,942 valid orders, with an average delay gap of 0.63 days. East Africa follows at 59.65% across 1,331 orders. [Table: `order_region_delivery_performance.csv`; chart: `delivery_performance_by_order_region.png`]

At the market level, Usca has the highest late-risk ratio at 57.84% across 19,185 valid orders and an average delay gap of 0.59 days. Latam has the lowest market late-risk ratio at 56.37% across 38,128 orders, although its rate still exceeds half of its valid-order volume. [Table: `market_delivery_performance.csv`; chart: `delivery_performance_by_market.png`]

For the 15 highest-volume order countries, Germany (raw field label: `Alemania`) has the highest late-risk ratio at 59.18% across 7,082 valid orders; its on-time rate is 40.82%. [Table: `order_country_top15_delivery_performance.csv`; chart: `delivery_performance_by_order_country_top15.png`]

The most material region/mode exposure by volume-weighted late-risk contribution is Central America / Standard Class. Its 12,758 valid orders represent 9.60% of valid volume; its 39.61% late-risk rate translates to a 3.80% contribution to all valid orders that are late. Western Europe / Standard Class is next at 3.48%. This prioritisation balances risk rate and order volume rather than elevating a high percentage on a small base. [Table: `top10_region_shipping_mode_late_risk.csv`; chart: `top_region_shipping_mode_late_risk.png`]

### 4.4 Customer-segment impact analysis

Customer-segment differences are narrow. Home Office has the highest late-risk ratio at 57.63% across 23,717 valid orders and an on-time rate of 42.37%. Consumer has 68,648 valid orders and a 57.20% late-risk ratio; Corporate has 40,568 valid orders and the lowest segment late-risk ratio at 56.99%. [Table: `customer_segment_delivery_performance.csv`; chart: `delivery_performance_by_customer_segment.png`]

The small spread across segments—0.65 percentage points between Home Office and Corporate late-risk ratios—does not support a broad segment-specific operational conclusion on its own. [Table: `customer_segment_delivery_performance.csv`]

## 5. Business Impact Discussion

For valid orders, the not-late group contains 56,878 orders and the late-risk group contains 76,055 orders. Mean Order Item Profit Ratio is 0.122333 for not-late orders and 0.120759 for late-risk orders, a difference of -0.001574 (-1.29%). Mean Benefit per order is 22.579495 versus 22.067370, a difference of -0.512125 (-2.27%). Mean Sales are 204.507762 versus 203.480890, a difference of -1.026872 (-0.50%). [Tables: `business_outcomes_by_late_risk.csv`; `business_outcomes_late_risk_comparison.csv`; chart: `business_outcomes_by_late_delivery_risk.png`]

The direction of these associations is consistently lower for late-risk orders, but the measured differences are small. This dataset is observational and does not identify whether delivery risk itself, order mix, geography, product mix, customer selection, or another omitted factor explains the differences. The appropriate business response is to monitor these outcomes alongside delivery interventions, not to claim a large immediate profit effect from the observed cross-sectional comparison.

## 6. Recommendations

1. **Recalibrate the First Class promise before treating it as an execution problem.** The observed one-day schedule versus fixed two-day actual time produces a 0.00% on-time rate by construction across 20,606 valid orders. Review the external promise and SLA definition; a realistic promised window should be validated before attempting fulfilment-speed interventions. [Table: `shipping_mode_efficiency_index.csv`]
2. **Prioritise Central America / Standard Class for diagnostic action.** It contributes 3.80% of all valid late orders, the largest volume-weighted exposure, from 12,758 orders. Break this combination down in a future enriched extract by carrier, fulfilment node, route, product category, and service commitment before choosing an intervention. [Table: `top10_region_shipping_mode_late_risk.csv`]
3. **Protect and replicate the Standard Class operating pattern where evidence supports it.** Standard Class handles 59.68% of valid orders and has a 60.31% on-time rate. Identify the process elements, routing choices, and promise-setting rules associated with this result before transferring them to modes with variable timing. [Table: `shipping_mode_efficiency_index.csv`]
4. **Review Second Class schedule alignment and execution variation.** Second Class has a 79.56% late-risk ratio and a 1.98-day average delay gap across 25,789 valid orders, while retaining genuine day-level variation. Analyse its planned-versus-actual distribution with carrier and warehouse data to distinguish scheduling error from execution variability. [Table: `shipping_mode_efficiency_index.csv`; chart: `delivery_performance_by_shipping_mode.png`]
5. **Use Usca and South Of Usa as geographic diagnostic starting points.** Usca has the highest market late-risk ratio (57.84%; 19,185 valid orders), while South Of Usa has the highest regional ratio (60.10%; 2,942 valid orders). Because region is nested within market, investigate them through one hierarchy-aware workflow rather than two independent escalation streams. [Tables: `market_delivery_performance.csv`; `order_region_delivery_performance.csv`]
6. **Maintain the validity rule in all operational reporting.** Keep the 47,586 pending-payment, suspected-fraud, and cancelled orders visible as a separate operational-volume measure, but exclude them from delivery-rate denominators. This prevents cancelled-shipment day counts from distorting delivery performance. [Table: `excluded_order_breakdown.csv`; report: `data_quality_report.md`]
7. **Enrich future extracts for causal and temporal monitoring.** Add order, dispatch, promised-delivery, and delivered timestamps; carrier, warehouse/node, route, and exception-reason fields; and explicit service-level commitments. This would allow trend monitoring and root-cause testing that the current cross-sectional extract cannot support.

## 7. Limitations

- **No temporal data:** the source has no date/timestamp field, so performance trends, seasonality, and intervention effects over time cannot be analysed.
- **No root-cause operations data:** carrier, warehouse, route, dispatch, inventory, exception, and service-commitment fields are unavailable. The analysis can locate exposures but cannot identify a causal operational mechanism.
- **Observational design:** the business-outcome comparisons describe associations between late-risk status and average outcomes; they do not establish that delivery delay caused the measured differences.
- **Mode-level schedule structure:** scheduled shipping days are fixed within every shipping mode. First Class also has a fixed two-day actual shipping time, so its rate specifically reflects a structurally unachievable one-day promise. Same Day, Second Class, and Standard Class vary in actual shipping days, limiting conclusions about root causes without operational data.
- **Nested geography:** regions are strict subcategories of markets, so regional and market differences should not be treated as independent factors or added together.

## 8. Conclusion

The valid-order baseline shows that 57.21% of analysed deliveries are delayed, with a 0.56-day mean delay gap and a 1.61-day mean delay among delayed orders. Standard Class delivers the strongest observed on-time result while carrying the largest share of valid volume. The most actionable volume-weighted exposure is Central America / Standard Class, where a 39.61% late-risk rate affects 12,758 valid orders and contributes 3.80% of all valid late orders. [Tables: `overall_delivery_performance_baseline.csv`; `shipping_mode_efficiency_index.csv`; `top10_region_shipping_mode_late_risk.csv`]

The analysis supports disciplined promise management as well as operational investigation. First Class should be treated as an SLA-calibration problem, not automatically as a fulfilment-performance failure. The modest negative associations between late-risk status and profit ratio, benefit per order, and sales justify monitoring commercial outcomes, while their small magnitude and the observational design caution against causal claims. Future timestamped and operationally enriched data is required to turn these cross-sectional priorities into tested root-cause interventions.
