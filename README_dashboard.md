# APL Logistics Delivery Performance Dashboard

## Prerequisites

- Python 3.10+.
- The Stage 1 cleaned dataset at `data/processed/APL_Logistics_cleaned.parquet`.

## Setup and run

From the project root:

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

Open the local URL displayed by Streamlit (normally `http://localhost:8501`).

## Dashboard methodology

- The app reads the typed Stage 1 Parquet file, not the raw CSV.
- Every delivery KPI calls `src/kpi_engine.py`, which applies
  `is_valid_order == True` internally. User filters narrow the supplied data,
  but cannot put `SUSPECTED_FRAUD`, `CANCELED`, or `PENDING_PAYMENT` rows into
  KPI denominators.
- On-time delivery means `delay_gap <= 0`, including early orders.
- The app has no date-range control because the dataset contains no date or
  timestamp. Adding one would require a future source-data enrichment step.
- The Shipping Mode module explains the fixed First Class timing pattern so its
  result is interpreted as SLA calibration, not an execution-failure conclusion.
  Same Day has a fixed zero-day schedule but varies between zero and one actual
  shipping day in the source data.
