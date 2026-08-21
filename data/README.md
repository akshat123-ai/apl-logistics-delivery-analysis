# Data layout

`raw/` is reserved for the immutable source extract and `processed/` for outputs
created by `src/data_prep.py`.

The supplied `APL_Logistics.csv` remains in the project root to avoid duplicating
the 62 MB raw file. The preparation script automatically uses it when a copy is
not present at `data/raw/APL_Logistics.csv`. If the project is later packaged or
shared, place an unmodified copy at that `data/raw/` path.

Do not edit the source CSV in place.
