"""
analyze.py – Generate static visualisation figures.

All plots are saved as high-resolution PNG files in data/figures/.
This module reads from the DuckDB database (populated by store.py) so it
is completely decoupled from Spark and can be re-run cheaply.

Figures produced
----------------
fig1_scatter_temperature.png  – scatter + regression: temperature vs hires
fig2_monthly_pattern.png      – dual-axis bar/line for monthly averages
fig3_time_series.png          – full daily time series with COVID annotation
fig4_temp_bands.png           – bar chart: average hires per temperature band
fig5_holiday_weekday.png      – side-by-side boxplots: holiday & weekday effects
fig6_yearly_trend.png         – year-over-year average hires
"""

import logging
import warnings
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")            # non-interactive backend for pipeline use
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.patches as mpatches
import seaborn as sns
import duckdb

sys.path.insert(0, str(Path(__file__).parent))
from config import DUCKDB_PATH, FIGURES_DIR, MERGED_CSV

warnings.filterwarnings("ignore")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

# ── Shared style ──────────────────────────────────────────────────────────────
sns.set_theme(style="whitegrid", palette="muted")
plt.rcParams.update({
    "figure.dpi":   150,
    "font.size":    11,
    "axes.titlesize": 13,
    "axes.labelsize": 11,
})
BLUE   = "#2C7BB6"
RED    = "#D7191C"
ORANGE = "#FDAE61"
GREEN  = "#1A9641"


# ── Data loader ───────────────────────────────────────────────────────────────

def load_data() -> pd.DataFrame:
    """Load the full daily series from DuckDB (or fall back to CSV)."""
    try:
        con = duckdb.connect(str(DUCKDB_PATH))
        df = con.execute("SELECT * FROM bike_rentals ORDER BY date").df()
        con.close()
        log.info("Loaded %d rows from DuckDB", len(df))
    except Exception:
        log.warning("DuckDB unavailable, reading CSV fallback.")
        df = pd.read_csv(MERGED_CSV, parse_dates=["date"])
    return df


# ── Figure 1 – Temperature scatter ───────────────────────────────────────────

def fig1_scatter_temperature(df: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Left: scatter + OLS trend line
    ax = axes[0]
    ax.scatter(df["temp_mean_c"], df["hires"],
               alpha=0.25, s=8, color=BLUE, rasterized=True)
    z = np.polyfit(df["temp_mean_c"], df["hires"], 1)
    x_line = np.linspace(df["temp_mean_c"].min(), df["temp_mean_c"].max(), 200)
    ax.plot(x_line, np.poly1d(z)(x_line), color=RED, linewidth=2,
            label=f"Trend (r = {df['hires'].corr(df['temp_mean_c']):.2f})")
    ax.set_xlabel("Mean daily temperature (°C)")
    ax.set_ylabel("Daily bike hires")
    ax.set_title("Temperature vs. Bike Hires")
    ax.legend()

    # Right: monthly averages – dual axis
    ax2 = axes[1]
    monthly = df.groupby("month").agg(
        avg_hires=("hires", "mean"),
        avg_temp=("temp_mean_c", "mean"),
    ).reset_index()
    month_labels = ["Jan","Feb","Mar","Apr","May","Jun",
                    "Jul","Aug","Sep","Oct","Nov","Dec"]
    ax2_r = ax2.twinx()
    ax2.bar(monthly["month"], monthly["avg_hires"],
            color=BLUE, alpha=0.7, label="Avg hires")
    ax2_r.plot(monthly["month"], monthly["avg_temp"],
               color=RED, marker="o", linewidth=2, label="Avg temp (°C)")
    ax2.set_xticks(range(1, 13))
    ax2.set_xticklabels(month_labels)
    ax2.set_ylabel("Avg daily hires", color=BLUE)
    ax2_r.set_ylabel("Avg temperature (°C)", color=RED)
    ax2.set_title("Monthly patterns: hires & temperature")
    lines = [mpatches.Patch(color=BLUE, label="Avg hires"),
             mpatches.Patch(color=RED,  label="Avg temp")]
    ax2.legend(handles=lines, loc="upper left")

    fig.tight_layout()
    _save(fig, "fig1_scatter_temperature.png")


# ── Figure 2 – Monthly breakdown ─────────────────────────────────────────────

def fig2_monthly_pattern(df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(12, 5))
    monthly = df.groupby("month")["hires"].mean().reset_index()
    colors = plt.cm.RdYlGn(np.linspace(0.15, 0.85, 12))
    ax.bar(monthly["month"], monthly["hires"], color=colors, edgecolor="white")
    month_labels = ["Jan","Feb","Mar","Apr","May","Jun",
                    "Jul","Aug","Sep","Oct","Nov","Dec"]
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(month_labels)
    ax.set_ylabel("Average daily bike hires")
    ax.set_title("Seasonal pattern: average bike hires by month (2018–2025)")
    fig.tight_layout()
    _save(fig, "fig2_monthly_pattern.png")


# ── Figure 3 – Time series ────────────────────────────────────────────────────

def fig3_time_series(df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(14, 5))

    monthly = df.set_index("date").resample("MS")["hires"].mean()
    ax.plot(monthly.index, monthly.values, color=BLUE, linewidth=1.8)
    ax.fill_between(monthly.index, monthly.values, alpha=0.15, color=BLUE)

    # COVID annotation
    ax.axvspan(pd.Timestamp("2020-03-23"), pd.Timestamp("2021-07-19"),
               alpha=0.12, color=RED, label="COVID-19 lockdowns (UK)")
    ax.axvline(pd.Timestamp("2020-03-23"), color=RED, linewidth=0.8, linestyle="--")

    ax.set_ylabel("Monthly avg. daily bike hires")
    ax.set_title("London Santander Cycles – monthly average hires (2018–2025)")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend()
    fig.tight_layout()
    _save(fig, "fig3_time_series.png")


# ── Figure 4 – Temperature bands ─────────────────────────────────────────────

def fig4_temp_bands(df: pd.DataFrame):
    order = ["Cold (<5°C)", "Cool (5-10°C)", "Mild (10-15°C)",
             "Warm (15-20°C)", "Hot (>20°C)"]
    palette = ["#2166AC", "#74ADD1", "#A6D96A", "#F46D43", "#D73027"]

    fig, ax = plt.subplots(figsize=(10, 5))
    band_avg = (
        df.groupby("temp_cat")["hires"]
        .agg(["mean", "count"])
        .reindex(order)
        .reset_index()
    )
    bars = ax.bar(band_avg["temp_cat"], band_avg["mean"],
                  color=palette, edgecolor="white")
    for bar, count in zip(bars, band_avg["count"]):
        ax.text(bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 100,
                f"n={int(count)}", ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("Average daily bike hires")
    ax.set_xlabel("Temperature band")
    ax.set_title("Average bike hires by temperature category")
    fig.tight_layout()
    _save(fig, "fig4_temp_bands.png")


# ── Figure 5 – Holiday & weekday effects ─────────────────────────────────────

def fig5_holiday_weekday(df: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Left: holiday vs. normal day boxplot
    ax = axes[0]
    groups = [df[df["is_holiday"] == 0]["hires"].values,
              df[df["is_holiday"] == 1]["hires"].values]
    bp = ax.boxplot(groups, labels=["Normal day", "Public holiday"],
                    patch_artist=True, widths=0.5,
                    medianprops=dict(color=RED, linewidth=2))
    for patch, color in zip(bp["boxes"], [BLUE, ORANGE]):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)
    ax.set_ylabel("Daily bike hires")
    ax.set_title("Public holiday vs. normal day")

    # Right: weekday bar chart
    ax2 = axes[1]
    wd = df.groupby("weekday")["hires"].mean().reset_index()
    wd_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    colors = [BLUE if i < 5 else ORANGE for i in range(7)]
    ax2.bar(wd_names, wd["hires"], color=colors, edgecolor="white")
    ax2.set_ylabel("Avg daily bike hires")
    ax2.set_title("Average hires by day of the week")
    patches = [mpatches.Patch(color=BLUE,   label="Weekday"),
               mpatches.Patch(color=ORANGE, label="Weekend")]
    ax2.legend(handles=patches)

    fig.tight_layout()
    _save(fig, "fig5_holiday_weekday.png")


# ── Figure 6 – Year-over-year trend ──────────────────────────────────────────

def fig6_yearly_trend(df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(10, 5))
    yearly = df.groupby("year")["hires"].mean().reset_index()
    bar_colors = [RED if y in (2020, 2021) else BLUE for y in yearly["year"]]
    ax.bar(yearly["year"].astype(str), yearly["hires"],
           color=bar_colors, edgecolor="white")
    ax.set_ylabel("Average daily bike hires")
    ax.set_title("Year-over-year average daily bike hires")
    patches = [mpatches.Patch(color=BLUE, label="Normal year"),
               mpatches.Patch(color=RED,  label="COVID years")]
    ax.legend(handles=patches)
    fig.tight_layout()
    _save(fig, "fig6_yearly_trend.png")


# ── Helper ────────────────────────────────────────────────────────────────────

def _save(fig, filename: str):
    path = FIGURES_DIR / filename
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    log.info("Saved figure → %s", path)


# ── Entry point ───────────────────────────────────────────────────────────────

def run_analysis():
    df = load_data()
    df["date"] = pd.to_datetime(df["date"])

    fig1_scatter_temperature(df)
    fig2_monthly_pattern(df)
    fig3_time_series(df)
    fig4_temp_bands(df)
    fig5_holiday_weekday(df)
    fig6_yearly_trend(df)

    log.info("All figures saved to %s", FIGURES_DIR)


if __name__ == "__main__":
    run_analysis()
