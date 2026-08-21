"""Run the Stage 2 APL Logistics EDA and write its tables, charts, and findings."""

import sys
from pathlib import Path

# Allow the documented ``python scripts/run_eda.py`` invocation from project root.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.eda_analysis import run_eda


if __name__ == "__main__":
    run_eda()
