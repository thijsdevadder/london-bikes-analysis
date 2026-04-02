"""
store.py – Persist and query the merged dataset using DuckDB.

DuckDB is an embedded analytical database that supports the full SQL standard
and can read Parquet files directly.  It is an excellent fit for a local DE
project because it requires no external server and integrates natively with
pandas and PyArrow.

What this module does
---------------------
1. Open (or create) the persistent DuckDB database at data/processed/.
2. Register the Parquet output from the Spark transform as a DuckDB table.
3. Run a set of SQL summary queries that back the visualisations and the
   dashboard.
4. Export every query result as a pandas DataFrame so downstream code never
   needs to touch DuckDB directly.
"""

import logging
import pandas as pd
import duckdb

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from config import DUCKDB_PATH, MERGED_PARQUET, MERGED_CSV

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)


# ── Connection helper ─────────────────────────────────────────────────────────

def get_connection() -> duckdb.DuckDBPyConnection:
    """Return a persistent DuckDB connection."""
    log.info("Opening DuckDB at %s", DUCKDB_PATH)
    return duckdb.connect(str(DUCKDB_PATH))


# ── Setup ─────────────────────────────────────────────────────────────────────

def setup_database(con: duckdb.DuckDBPyConnection):
    """
    Create (or replace) the main `bike_rentals` table from the Parquet file.
    Using CREATE OR REPLACE TABLE so re-running is idempotent.
    """
    # Prefer Parquet; fall back to CSV if Parquet dir is not yet available
    parquet_path = str(MERGED_PARQUET)
    csv_path     = str(MERGED_CSV)

    try:
        con.execute(f"""
            CREATE OR REPLACE TABLE bike_rentals AS
            SELECT *
            FROM read_parquet('{parquet_path}/*.parquet')
            ORDER BY date
        """)
        source = "Parquet"
    except Exception:
        log.warning("Parquet not found, falling back to CSV.")
        con.execute(f"""
            CREATE OR REPLACE TABLE bike_rentals AS
            SELECT *
            FROM read_csv_auto('{csv_path}', header=true)
            ORDER BY date
        """)
        source = "CSV"

    n = con.execute("SELECT COUNT(*) FROM bike_rentals").fetchone()[0]
    log.info("bike_rentals table loaded (%s, %d rows)", source, n)


# ── SQL queries ───────────────────────────────────────────────────────────────

QUERIES = {

    # ── Overall descriptive stats ─────────────────────────────────────────
    "summary_stats": """
        SELECT
            COUNT(*)                            AS total_days,
            ROUND(AVG(hires), 0)                AS avg_hires,
            ROUND(MEDIAN(hires), 0)             AS median_hires,
            MIN(hires)                          AS min_hires,
            MAX(hires)                          AS max_hires,
            ROUND(AVG(temp_mean_c), 2)          AS avg_temp_c,
            SUM(is_holiday)                     AS total_holidays,
            SUM(is_weekend)                     AS total_weekend_days
        FROM bike_rentals
    """,

    # ── Monthly averages ──────────────────────────────────────────────────
    "monthly_avg": """
        SELECT
            month,
            month_name,
            ROUND(AVG(hires), 0)          AS avg_hires,
            ROUND(AVG(temp_mean_c), 1)    AS avg_temp_c,
            COUNT(*)                      AS n_days
        FROM bike_rentals
        GROUP BY month, month_name
        ORDER BY month
    """,

    # ── Yearly averages ───────────────────────────────────────────────────
    "yearly_avg": """
        SELECT
            year,
            ROUND(AVG(hires), 0)          AS avg_hires,
            ROUND(AVG(temp_mean_c), 1)    AS avg_temp_c,
            COUNT(*)                      AS n_days
        FROM bike_rentals
        GROUP BY year
        ORDER BY year
    """,

    # ── Weekday averages ──────────────────────────────────────────────────
    "weekday_avg": """
        SELECT
            weekday,
            weekday_name,
            ROUND(AVG(hires), 0)          AS avg_hires,
            COUNT(*)                      AS n_days
        FROM bike_rentals
        GROUP BY weekday, weekday_name
        ORDER BY weekday
    """,

    # ── Holiday vs. normal-day comparison ────────────────────────────────
    "holiday_comparison": """
        SELECT
            CASE WHEN is_holiday = 1 THEN 'Public holiday'
                 ELSE 'Normal day' END    AS day_type,
            ROUND(AVG(hires), 0)          AS avg_hires,
            ROUND(MEDIAN(hires), 0)       AS median_hires,
            COUNT(*)                      AS n_days
        FROM bike_rentals
        GROUP BY is_holiday
        ORDER BY is_holiday
    """,

    # ── Temperature-band averages ─────────────────────────────────────────
    "temp_band_avg": """
        SELECT
            temp_cat,
            ROUND(AVG(hires), 0)          AS avg_hires,
            COUNT(*)                      AS n_days
        FROM bike_rentals
        GROUP BY temp_cat
        ORDER BY MIN(temp_mean_c)
    """,

    # ── Full daily time-series (for the Streamlit dashboard) ─────────────
    "daily_series": """
        SELECT
            date,
            hires,
            temp_mean_c,
            is_holiday,
            is_weekend,
            year,
            month,
            month_name,
            weekday,
            weekday_name,
            temp_cat
        FROM bike_rentals
        ORDER BY date
    """,

    # ── Pearson correlation: hires ~ temperature ──────────────────────────
    "correlation": """
        SELECT
            ROUND(
                CORR(hires, temp_mean_c),
            4)  AS pearson_r
        FROM bike_rentals
    """,

    # ── Weekend vs. weekday ───────────────────────────────────────────────
    "weekend_comparison": """
        SELECT
            CASE WHEN is_weekend = 1 THEN 'Weekend' ELSE 'Weekday' END AS day_type,
            ROUND(AVG(hires), 0)   AS avg_hires,
            ROUND(MEDIAN(hires), 0) AS median_hires,
            COUNT(*)               AS n_days
        FROM bike_rentals
        GROUP BY is_weekend
        ORDER BY is_weekend
    """,
}


def run_queries(con: duckdb.DuckDBPyConnection) -> dict[str, pd.DataFrame]:
    """Execute all named queries and return results as a dict of DataFrames."""
    results: dict[str, pd.DataFrame] = {}
    for name, sql in QUERIES.items():
        log.info("Running query: %s", name)
        results[name] = con.execute(sql).df()
    return results


def custom_query(con: duckdb.DuckDBPyConnection, sql: str) -> pd.DataFrame:
    """Run an ad-hoc SQL query and return a pandas DataFrame."""
    return con.execute(sql).df()


# ── Entry point ───────────────────────────────────────────────────────────────

def run_storage() -> dict[str, pd.DataFrame]:
    """Set up DuckDB and run all pre-defined queries."""
    con = get_connection()
    setup_database(con)
    results = run_queries(con)
    con.close()
    log.info("Storage step complete.")
    return results


if __name__ == "__main__":
    results = run_storage()
    for name, df in results.items():
        print(f"\n── {name} ──")
        print(df.to_string(index=False))
