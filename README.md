# APL Logistics Delivery Performance Project

This project prepares APL Logistics order-level data, produces a reproducible
exploratory analysis, and serves a Streamlit delivery-performance dashboard.

## Requirements

Use Python 3.10+ and install the pinned dependencies:

```powershell
python -m pip install -r requirements.txt
```

`pyarrow` is required because the processed dataset is stored as Parquet.

## Reproduce the workflow

Run commands from the project root in this order.

1. Prepare the Stage 1 dataset from the supplied Latin-1 source CSV:

   ```powershell
   python src\data_prep.py
   ```

   This writes `data/processed/APL_Logistics_cleaned.parquet` and
   `outputs/data_quality_report.md`.

2. Produce Stage 2 EDA tables, charts, and factual findings:

   ```powershell
   python scripts\run_eda.py
   ```

   Outputs are written to `outputs/eda_tables/`, `outputs/eda_charts/`, and
   `outputs/eda_findings.md`.

3. Launch the Stage 3 dashboard:

   ```powershell
   streamlit run app.py
   ```

   The dashboard reads the processed Parquet file and uses the valid-order
   filtering built into `src/kpi_engine.py`.

## Deliverables

- Research-paper draft: `outputs/research_paper_draft.md`
- Government stakeholder executive summary: `outputs/executive_summary.md`
- Final completion checklist: `outputs/project_completion_checklist.md`

## Data limitations

The source has no date/timestamp column, so time-series analysis is not
available. Delivery KPIs exclude suspected-fraud, cancelled, and pending-payment
orders because those records do not represent completed delivery outcomes.
