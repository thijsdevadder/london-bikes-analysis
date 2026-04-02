"""
transform.py – PySpark ETL pipeline.

Pipeline steps
--------------
1. Read the three raw CSV files produced by ingest.py.
2. Cast and clean each dataset inside Spark.
3. Join bike hires ⟵ temperature (inner) then add holiday flag.
4. Derive feature columns (year, month, weekday, is_weekend, temp_cat).
5. Write the merged result as Parquet (columnar, efficient) and CSV.

Why Spark?
----------
Although our dataset is modest today (~2 500 rows), using Spark makes the
pipeline horizontally scalable: if TfL ever releases minute-level data or
we extend to multiple cities the code requires no structural changes.
"""

import logging
import sys
from pathlib import Path

# ── PySpark imports ───────────────────────────────────────────────────────────
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField,
    StringType, IntegerType, DoubleType, DateType,
)

# Allow running this file from both src/ and the project root
sys.path.insert(0, str(Path(__file__).parent))
from config import (
    RAW_DIR, PROCESSED_DIR, MERGED_PARQUET, MERGED_CSV,
    SPARK_APP_NAME, SPARK_MASTER,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)


# ── Spark session ─────────────────────────────────────────────────────────────

def get_spark() -> SparkSession:
    """Create (or reuse) a local SparkSession."""
    spark = (
        SparkSession.builder
        .appName(SPARK_APP_NAME)
        .master(SPARK_MASTER)
        # Reduce shuffle partitions for a small dataset to avoid overhead
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.driver.memory", "2g")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    return spark


# ── Schema definitions ────────────────────────────────────────────────────────

TFL_SCHEMA = StructType([
    StructField("date",  StringType(),  nullable=False),
    StructField("hires", IntegerType(), nullable=False),
])

TEMP_SCHEMA = StructType([
    StructField("date",        StringType(), nullable=False),
    StructField("temp_mean_c", DoubleType(), nullable=False),
])

HOLIDAY_SCHEMA = StructType([
    StructField("date",  StringType(), nullable=False),
    StructField("title", StringType(), nullable=True),
])


# ── Individual loaders ────────────────────────────────────────────────────────

def load_tfl(spark: SparkSession):
    path = str(RAW_DIR / "tfl_hires.csv")
    log.info("Spark reading TfL hires from %s", path)
    return (
        spark.read
        .option("header", "true")
        .schema(TFL_SCHEMA)
        .csv(path)
        .withColumn("date", F.to_date("date"))
        .dropna(subset=["date", "hires"])
    )


def load_temperature(spark: SparkSession):
    path = str(RAW_DIR / "london_temperature.csv")
    log.info("Spark reading temperature from %s", path)
    return (
        spark.read
        .option("header", "true")
        .schema(TEMP_SCHEMA)
        .csv(path)
        .withColumn("date", F.to_date("date"))
        .dropna(subset=["date", "temp_mean_c"])
    )


def load_holidays(spark: SparkSession):
    path = str(RAW_DIR / "uk_holidays.csv")
    log.info("Spark reading holidays from %s", path)
    return (
        spark.read
        .option("header", "true")
        .schema(HOLIDAY_SCHEMA)
        .csv(path)
        .withColumn("date", F.to_date("date"))
        .select("date")
        .dropDuplicates(["date"])
    )


# ── Feature engineering ───────────────────────────────────────────────────────

def add_features(df):
    """
    Enrich the merged DataFrame with derived time and temperature features.

    New columns
    -----------
    year        : calendar year
    month       : 1–12
    month_name  : abbreviated month string (Jan, Feb, …)
    weekday     : 0 = Monday … 6 = Sunday  (ISO weekday − 1)
    weekday_name: abbreviated day string (Mon, Tue, …)
    is_weekend  : 1 if Saturday or Sunday, else 0
    is_holiday  : 1 if the date is a UK public holiday, else 0
    temp_cat    : ordinal temperature band string
    """
    df = (
        df
        .withColumn("year",         F.year("date"))
        .withColumn("month",        F.month("date"))
        .withColumn("month_name",   F.date_format("date", "MMM"))
        # dayofweek returns 1=Sunday … 7=Saturday; we shift to 0=Monday
        .withColumn("weekday",      (F.dayofweek("date") + 5) % 7)
        .withColumn("weekday_name", F.date_format("date", "EEE"))
        .withColumn("is_weekend",
            F.when(F.col("weekday") >= 5, 1).otherwise(0)
        )
    )

    # Temperature categories (matches EDA notebook)
    df = df.withColumn(
        "temp_cat",
        F.when(F.col("temp_mean_c") <  5,  "Cold (<5°C)")
         .when(F.col("temp_mean_c") < 10,  "Cool (5-10°C)")
         .when(F.col("temp_mean_c") < 15,  "Mild (10-15°C)")
         .when(F.col("temp_mean_c") < 20,  "Warm (15-20°C)")
         .otherwise(                        "Hot (>20°C)")
    )

    return df


# ── Main transform ────────────────────────────────────────────────────────────

def run_transform(spark: SparkSession = None):
    """
    Execute the full ETL and return the merged Spark DataFrame.

    Also writes Parquet and CSV snapshots to data/processed/.
    """
    if spark is None:
        spark = get_spark()

    # Load
    tfl_df  = load_tfl(spark)
    temp_df = load_temperature(spark)
    hol_df  = load_holidays(spark)

    # Join: hires + temperature (inner – only days with both records)
    merged = tfl_df.join(temp_df, on="date", how="inner")

    # Add holiday flag (left join → 0/1)
    hol_flag = hol_df.withColumn("is_holiday", F.lit(1))
    merged = (
        merged
        .join(hol_flag, on="date", how="left")
        .withColumn("is_holiday",
            F.when(F.col("is_holiday").isNotNull(), 1).otherwise(0)
        )
    )

    # Feature engineering
    merged = add_features(merged)

    # Sort by date
    merged = merged.orderBy("date")

    log.info("Merged dataset: %d rows", merged.count())

    # ── Persist ───────────────────────────────────────────────────────────────
    parquet_path = str(MERGED_PARQUET)
    csv_path     = str(MERGED_CSV)

    log.info("Writing Parquet → %s", parquet_path)
    merged.write.mode("overwrite").parquet(parquet_path)

    log.info("Writing CSV → %s", csv_path)
    (
        merged
        .coalesce(1)                         # single CSV file
        .write.mode("overwrite")
        .option("header", "true")
        .csv(csv_path + "_spark_tmp")
    )
    # Rename the part-file to a predictable name
    _flatten_spark_csv(csv_path + "_spark_tmp", csv_path)

    log.info("Transform complete.")
    return merged


def _flatten_spark_csv(spark_dir: str, out_path: str):
    """Move the single part-*.csv written by Spark to a clean filename."""
    import shutil, glob
    parts = glob.glob(f"{spark_dir}/part-*.csv")
    if parts:
        shutil.move(parts[0], out_path)
    shutil.rmtree(spark_dir, ignore_errors=True)


if __name__ == "__main__":
    spark = get_spark()
    run_transform(spark)
    spark.stop()
