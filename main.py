"""
main.py – End-to-end pipeline orchestrator.

Run the complete pipeline in one command:
    python main.py

Pipeline stages
---------------
1. Ingest   – load/download raw data → data/raw/
2. Transform – PySpark ETL          → data/processed/ (Parquet + CSV)
3. Store    – DuckDB tables          → data/processed/london_bikes.duckdb
4. Analyse  – generate figures       → data/figures/

The dashboard is NOT started here; run it separately with:
    streamlit run src/dashboard.py
"""

import logging
import sys
import time
from pathlib import Path

# Ensure src/ is on the Python path when running from the project root
sys.path.insert(0, str(Path(__file__).parent / "src"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def run_pipeline():
    t0 = time.time()

    # ── Stage 1: Ingestion ────────────────────────────────────────────────
    log.info("=" * 55)
    log.info("STAGE 1 – Ingestion")
    log.info("=" * 55)
    from ingest import run_ingestion
    run_ingestion()

    # ── Stage 2: Spark transform ──────────────────────────────────────────
    log.info("=" * 55)
    log.info("STAGE 2 – PySpark Transform")
    log.info("=" * 55)
    from transform import get_spark, run_transform
    spark = get_spark()
    run_transform(spark)
    spark.stop()
    log.info("Spark session stopped.")

    # ── Stage 3: DuckDB storage ───────────────────────────────────────────
    log.info("=" * 55)
    log.info("STAGE 3 – DuckDB Storage")
    log.info("=" * 55)
    from store import run_storage
    results = run_storage()
    # Print a brief summary to stdout
    log.info("Summary stats:")
    print(results["summary_stats"].to_string(index=False))
    log.info("Pearson r (hires ~ temperature): %s",
             results["correlation"]["pearson_r"].iloc[0])

    # ── Stage 4: Analysis ─────────────────────────────────────────────────
    log.info("=" * 55)
    log.info("STAGE 4 – Analysis & Figures")
    log.info("=" * 55)
    from analyze import run_analysis
    run_analysis()

    # ── Done ──────────────────────────────────────────────────────────────
    elapsed = time.time() - t0
    log.info("=" * 55)
    log.info("Pipeline complete in %.1f s", elapsed)
    log.info("Outputs:")
    log.info("  data/raw/          → raw CSV snapshots")
    log.info("  data/processed/    → Parquet, CSV, DuckDB")
    log.info("  data/figures/      → PNG visualisations")
    log.info("")
    log.info("To launch the dashboard run:")
    log.info("  streamlit run src/dashboard.py")
    log.info("=" * 55)


if __name__ == "__main__":
    run_pipeline()
