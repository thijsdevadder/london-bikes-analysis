"""
ingest.py – Data ingestion layer.

Responsibilities:
  1. Load TfL daily cycle-hire counts from the local Excel file.
  2. Load UK public-holiday dates from the local CSV file.
  3. Fetch historical daily mean temperatures for London from the
     Open-Meteo Archive API (free, no key required).

Each function returns a clean pandas DataFrame and saves a CSV copy to
data/raw/ so the downstream Spark job can read from disk.
"""

import logging
import requests
import pandas as pd
from pathlib import Path

from config import (
    TFL_XLSX, HOLIDAYS_CSV, RAW_DIR,
    ANALYSIS_START, ANALYSIS_END,
    OPEN_METEO_URL, LONDON_LAT, LONDON_LON, LONDON_TZ,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)


# ── 1. TfL cycle hires ────────────────────────────────────────────────────────

def load_tfl_hires() -> pd.DataFrame:
    """
    Parse the TfL Excel spreadsheet.

    The workbook layout has a header block followed by daily rows in
    columns B (date) and C (number of hires).  Row index 6 is where the
    data starts (0-based).

    Returns
    -------
    pd.DataFrame with columns: date (datetime64), hires (int64)
    """
    log.info("Loading TfL cycle-hire data from %s", TFL_XLSX)

    raw = pd.read_excel(TFL_XLSX, sheet_name="Data", header=None)
    df = raw.iloc[6:, [1, 2]].copy()
    df.columns = ["date", "hires"]

    df["date"]  = pd.to_datetime(df["date"], errors="coerce")
    df["hires"] = pd.to_numeric(df["hires"], errors="coerce")
    df = df.dropna(subset=["date", "hires"]).reset_index(drop=True)
    df["hires"] = df["hires"].astype(int)

    # Filter to analysis window
    df = df[(df["date"] >= ANALYSIS_START) & (df["date"] <= ANALYSIS_END)]
    df = df.sort_values("date").reset_index(drop=True)

    log.info("TfL hires: %d rows  (%s → %s)", len(df),
             df["date"].min().date(), df["date"].max().date())

    out = RAW_DIR / "tfl_hires.csv"
    df.to_csv(out, index=False)
    log.info("Saved → %s", out)
    return df


# ── 2. UK public holidays ─────────────────────────────────────────────────────

def load_holidays() -> pd.DataFrame:
    """
    Load UK national holidays from the bundled CSV.

    Returns
    -------
    pd.DataFrame with columns: date (datetime64), title (str)
    """
    log.info("Loading UK holidays from %s", HOLIDAYS_CSV)

    df = pd.read_csv(HOLIDAYS_CSV)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])

    df = df[(df["date"] >= ANALYSIS_START) & (df["date"] <= ANALYSIS_END)]
    df = df[["date", "title"]].sort_values("date").reset_index(drop=True)

    log.info("Holidays: %d rows  (%s → %s)", len(df),
             df["date"].min().date(), df["date"].max().date())

    out = RAW_DIR / "uk_holidays.csv"
    df.to_csv(out, index=False)
    log.info("Saved → %s", out)
    return df


# ── 3. Open-Meteo temperature ─────────────────────────────────────────────────

def fetch_temperature(start: str = ANALYSIS_START,
                      end: str   = ANALYSIS_END) -> pd.DataFrame:
    """
    Retrieve daily mean 2 m air temperature for London from the
    Open-Meteo Historical Archive API.

    Parameters
    ----------
    start, end : ISO-8601 date strings (YYYY-MM-DD)

    Returns
    -------
    pd.DataFrame with columns: date (datetime64), temp_mean_c (float64)
    """
    log.info("Fetching London temperature from Open-Meteo (%s → %s)", start, end)

    params = {
        "latitude":    LONDON_LAT,
        "longitude":   LONDON_LON,
        "start_date":  start,
        "end_date":    end,
        "daily":       "temperature_2m_mean",
        "timezone":    LONDON_TZ,
    }

    resp = requests.get(OPEN_METEO_URL, params=params, timeout=30)
    resp.raise_for_status()
    payload = resp.json()

    df = pd.DataFrame({
        "date":        pd.to_datetime(payload["daily"]["time"]),
        "temp_mean_c": payload["daily"]["temperature_2m_mean"],
    })
    df = df.dropna().reset_index(drop=True)

    log.info("Temperature: %d rows  (mean = %.1f °C)",
             len(df), df["temp_mean_c"].mean())

    out = RAW_DIR / "london_temperature.csv"
    df.to_csv(out, index=False)
    log.info("Saved → %s", out)
    return df


# ── Entry point ───────────────────────────────────────────────────────────────

def run_ingestion():
    """Run all three ingestion steps and return the three DataFrames."""
    tfl      = load_tfl_hires()
    holidays = load_holidays()
    temp     = fetch_temperature()
    log.info("Ingestion complete.")
    return tfl, holidays, temp


if __name__ == "__main__":
    run_ingestion()
