"""
config.py – Central configuration for the London Bikes pipeline.

All paths, API settings, and analysis parameters live here so the rest of
the code stays free of hard-coded strings.
"""

import os
from pathlib import Path

# ── Root of the repository ───────────────────────────────────────────────────
ROOT_DIR = Path(__file__).parent.parent

# ── Raw data ─────────────────────────────────────────────────────────────────
RAW_DIR       = ROOT_DIR / "data" / "raw"
TFL_XLSX      = ROOT_DIR / "tfl-daily-cycle-hires.xlsx"   # original file location
HOLIDAYS_CSV  = ROOT_DIR / "UK_holiday.csv"                # original file location

# ── Processed data ────────────────────────────────────────────────────────────
PROCESSED_DIR     = ROOT_DIR / "data" / "processed"
MERGED_PARQUET    = PROCESSED_DIR / "london_bikes_merged.parquet"
MERGED_CSV        = PROCESSED_DIR / "london_bikes_merged.csv"

# ── DuckDB database ───────────────────────────────────────────────────────────
DUCKDB_PATH = PROCESSED_DIR / "london_bikes.duckdb"

# ── Figures ───────────────────────────────────────────────────────────────────
FIGURES_DIR = ROOT_DIR / "data" / "figures"

# ── Analysis window ───────────────────────────────────────────────────────────
ANALYSIS_START = "2018-01-01"
ANALYSIS_END   = "2025-12-31"

# ── Open-Meteo API (London) ───────────────────────────────────────────────────
OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
LONDON_LAT     = 51.5085
LONDON_LON     = -0.1257
LONDON_TZ      = "Europe/London"

# ── Spark ─────────────────────────────────────────────────────────────────────
SPARK_APP_NAME = "LondonBikesPipeline"
SPARK_MASTER   = "local[*]"

# ── Ensure output directories exist ───────────────────────────────────────────
for _dir in (RAW_DIR, PROCESSED_DIR, FIGURES_DIR):
    _dir.mkdir(parents=True, exist_ok=True)
