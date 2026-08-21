# APL Logistics data quality report

## Scope

This report covers data preparation only. The source contains no date or timestamp column; no date range was created or inferred.

## Row retention

- Rows loaded: 180,519
- Rows saved after cleaning: 180,519
- Rows dropped: 0

## Missing values

- Before cleaning: {'Customer Lname': 8, 'Customer Zipcode': 3}
- `Customer Lname`: 8 null values were filled with `Unknown`; this is a non-analytic display/identifier field.
- `Customer Zipcode`: 3 null values were retained as missing (nullable numeric) to avoid inventing geography.
- Remaining missing values: {'Customer Zipcode': 3}

## Order validity decision

All source rows are retained. `is_valid_order` is `False` for `SUSPECTED_FRAUD`, `CANCELED`, and `PENDING_PAYMENT` order statuses, allowing delivery KPIs to exclude unresolved/non-realized orders while preserving reconciliation and lineage.
- Valid orders: 132,933
- Retained but flagged non-valid orders: 47,586
- Flagged-status rows: SUSPECTED_FRAUD=4,062; CANCELED=3,692; PENDING_PAYMENT=39,832.

## Delay/status consistency check

`delay_gap = Days for shipping (real) - Days for shipment (scheduled)`. Classification uses the exact rule: `delay_gap > 0` = `Delayed`; `delay_gap = 0` = `On-time`; `delay_gap < 0` = `Early`.

- Derived delay classes: {'Delayed': 103400, 'Early': 43366, 'On-time': 33753}
- Delivery Status comparison: 172,765 comparable rows; 0 mismatches.
- `Shipping canceled` rows: 7,754; these are reported but not scored against an Early/On-time/Delayed class because cancellation has no equivalent delay class.
- Mapping used: `Late delivery` -> `Delayed`; `Advance shipping` -> `Early`; `Shipping on time` -> `On-time`.
- Late_delivery_risk comparison (expected `1` exactly when `delay_gap > 0`): 4,423 mismatches across all 180,519 rows.
- Late-risk mismatch breakdown by Delivery Status: {'Shipping Canceled': 4423}
- Interpretation: the reported late-risk mismatches are retained as an audit finding. They occur on cancelled shipments, for which a positive raw shipping-gap is not a meaningful completed-delivery lateness outcome.

### Delivery Status mismatch examples (up to 10)

No mismatches found.

### Late_delivery_risk mismatch examples (up to 10)

| Delivery Status | delay_gap | delay_class | Late_delivery_risk | Order Status |
| --- | --- | --- | --- | --- |
| Shipping Canceled | 1 | Delayed | 0 | CANCELED |
| Shipping Canceled | 1 | Delayed | 0 | CANCELED |
| Shipping Canceled | 1 | Delayed | 0 | CANCELED |
| Shipping Canceled | 1 | Delayed | 0 | SUSPECTED_FRAUD |
| Shipping Canceled | 1 | Delayed | 0 | SUSPECTED_FRAUD |
| Shipping Canceled | 1 | Delayed | 0 | SUSPECTED_FRAUD |
| Shipping Canceled | 1 | Delayed | 0 | SUSPECTED_FRAUD |
| Shipping Canceled | 1 | Delayed | 0 | SUSPECTED_FRAUD |
| Shipping Canceled | 1 | Delayed | 0 | SUSPECTED_FRAUD |
| Shipping Canceled | 1 | Delayed | 0 | SUSPECTED_FRAUD |
