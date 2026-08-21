# Executive Summary: APL Logistics Delivery Performance

## Purpose

This analysis reviews delivery performance in APL Logistics order data to show where delivery promises are being met and where attention is needed. It uses 132,933 completed or otherwise valid delivery records from a total of 180,519 orders; 47,586 unresolved, cancelled, suspected-fraud, or pending-payment records are kept separate because they do not represent completed deliveries.

## Headline findings

1. **Delivery commitments are missed for more than half of valid orders.** Only 42.79% of valid orders met or beat their scheduled shipping time, while 57.21% were delayed. Delayed orders were 1.61 days late on average. Here, “late-risk ratio” means the share of valid orders flagged as late. [Source: `research_paper_draft.md`; `overall_delivery_performance_baseline.csv`]

2. **Standard Class is the strongest high-volume service option in the data.** It handled 79,340 valid orders (59.68% of valid volume) and achieved a 60.31% on-time rate. This makes protecting the practices behind Standard Class performance important for the overall delivery portfolio. [Source: `shipping_mode_efficiency_index.csv`]

3. **First Class reflects a delivery-promise mismatch, not evidence of a fulfilment-team failure.** Its on-time rate is 0.00% because every observed First Class order promises one day but records two actual shipping days. The priority is to recalibrate the customer promise to a realistic delivery window, then measure performance against that revised promise. [Source: `shipping_mode_efficiency_index.csv`]

4. **Central America / Standard Class is the largest high-volume late-delivery exposure.** This combination covers 12,758 valid orders, has a 39.61% late-risk ratio, and accounts for 3.80% of all valid orders that are late. It should be the first geographic/service combination examined in more operational detail. [Source: `top10_region_shipping_mode_late_risk.csv`]

## Business and operational implication

Late-risk orders show slightly lower average commercial outcomes than not-late orders: benefit per order is 22.07 versus 22.58, and sales are 203.48 versus 204.51. The differences are modest and do not prove that a late delivery caused the outcome, but they support monitoring commercial measures alongside delivery improvement work. [Source: `business_outcomes_late_risk_comparison.csv`]

## Top recommendations

1. **Reset the First Class delivery promise.** Align the stated delivery window with the observed two-day fulfilment time before treating the result as a speed or staffing problem.
2. **Investigate Central America / Standard Class first.** Use additional carrier, warehouse, route, and exception data to determine why this high-volume combination contributes the largest share of late valid orders.
3. **Preserve and learn from Standard Class performance.** Review its service design and planning practices before extending relevant lessons to modes with variable delivery timing.

## Data limitation

The data has no dates or timestamps, so it cannot show whether performance is improving or worsening over time, and it does not contain enough operational detail to prove the cause of any delay.
