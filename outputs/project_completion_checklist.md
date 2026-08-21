# APL Logistics Project Completion Checklist

## Deliverables

- [x] **Data preparation:** `src/data_prep.py` produces the cleaned Parquet and CSV outputs, derived delay fields, validity flag, and `outputs/data_quality_report.md`.
- [x] **EDA and KPI engine:** `src/kpi_engine.py`, `src/eda_analysis.py`, `outputs/eda_tables/`, `outputs/eda_charts/`, and `outputs/eda_findings.md` are reproducible from the cleaned Parquet file.
- [x] **Research paper:** [research_paper_draft.md](research_paper_draft.md) is complete, references existing EDA artifacts, and uses readable percentage/day precision.
- [x] **Dashboard:** [app.py](../app.py) starts successfully with `streamlit run app.py`; it loads the processed Parquet data, applies global filters, and protects delivery KPIs through the shared validity filter.
- [x] **Government stakeholder executive summary:** [executive_summary.md](executive_summary.md) is complete and consistent with the research-paper figures.
- [x] **Reproduction guide:** [README.md](../README.md) documents data preparation, EDA, and dashboard steps in sequence.

## Final QA results

- [x] Re-ran `python src/data_prep.py`: 180,519 rows retained; 0 comparable Delivery Status mismatches; 4,423 late-risk mismatches remain explicitly confined to cancelled shipments.
- [x] Re-ran `python scripts/run_eda.py`: EDA tables, charts, and findings regenerated successfully.
- [x] Recomputed core results directly from the processed Parquet through `src/kpi_engine.py` and matched the EDA tables: 132,933 valid orders, 42.786968% on-time delivery rate, 57.213032% late-risk ratio, 1.608520 delayed-order average delay, and 0.558612 all-valid-order average delay gap.
- [x] Cross-checked regional, market, segment, top-country, region/mode, and business-outcome table values against direct calculations from the cleaned data.
- [x] Verified numeric claims used in `research_paper_draft.md` and `executive_summary.md` against the regenerated EDA outputs.
- [x] Verified every paper chart reference exists in `outputs/eda_charts/`; the executive summary has no chart-file references.
- [x] Re-started the Streamlit app and received HTTP 200. Shipping Mode, Customer Segment, and Order Region filters changed the live valid-order population; all four dashboard modules rendered without browser console errors. The zero-shipping-mode state displayed the required not-enough-data message.

## Known open items resolved

- [x] **Unused Plotly dependency:** removed `plotly==5.24.1` from `requirements.txt`; no project source file imports Plotly. `pyarrow==17.0.0` remains pinned for Parquet support.
- [x] **Paper precision:** percentages in the research paper are displayed to one or two decimal places and day figures to two decimal places.
- [x] **Chart references:** all referenced `.png` files were checked against `outputs/eda_charts/`.
- [x] **Timing-variance correction:** final QA found that Same Day has a fixed zero-day schedule but actual shipping days of zero or one day (standard deviation 0.499571 among valid orders). The earlier deterministic-Same-Day wording was corrected in the paper, dashboard caption, and dashboard README. First Class remains structurally fixed at a one-day schedule and two-day actual time.

## Known limitations

- The dataset has no date or timestamp field, so it cannot show trends, seasonality, or before/after change effects.
- Carrier, warehouse, route, dispatch, inventory, exception, and explicit service-level data are unavailable; the analysis identifies exposures but cannot prove root causes.
- Business-outcome comparisons are observational. They do not establish that delivery delay caused the modest differences in profit ratio, benefit per order, or sales.
- Scheduled shipping days are fixed within every shipping mode. First Class also has fixed actual shipping days, while Same Day, Second Class, and Standard Class vary in actual days; this constrains operational interpretation by mode.
- Order Region is nested within Market, so the two geographic levels are complementary views of one hierarchy rather than independent factors.
