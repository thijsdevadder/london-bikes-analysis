"""
dashboard.py – Interactive Streamlit dashboard for London bike rentals.

Run with:
    streamlit run src/dashboard.py

Or via Docker:
    docker compose up dashboard
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.dates as mdates
import seaborn as sns
import duckdb
import streamlit as st

# ── Path setup ────────────────────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))
from config import DUCKDB_PATH, MERGED_CSV

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="London Bike Rentals",
    page_icon="🚲",
    layout="wide",
)

BLUE   = "#2C7BB6"
RED    = "#D7191C"
ORANGE = "#FDAE61"
sns.set_theme(style="whitegrid")


# ── Data loading (cached) ─────────────────────────────────────────────────────

@st.cache_data(ttl=3600)
def load_data() -> pd.DataFrame:
    try:
        con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
        df = con.execute("SELECT * FROM bike_rentals ORDER BY date").df()
        con.close()
    except Exception:
        df = pd.read_csv(MERGED_CSV, parse_dates=["date"])
    df["date"] = pd.to_datetime(df["date"])
    return df


# ── Sidebar filters ───────────────────────────────────────────────────────────

def sidebar_filters(df: pd.DataFrame):
    st.sidebar.header("🔧 Filters")

    years = sorted(df["year"].unique().tolist())
    selected_years = st.sidebar.multiselect(
        "Year(s)", years, default=years, key="years"
    )

    day_types = st.sidebar.multiselect(
        "Day type",
        ["Weekday", "Weekend", "Public holiday"],
        default=["Weekday", "Weekend", "Public holiday"],
        key="day_types",
    )

    temp_range = st.sidebar.slider(
        "Temperature range (°C)",
        float(df["temp_mean_c"].min()),
        float(df["temp_mean_c"].max()),
        (float(df["temp_mean_c"].min()), float(df["temp_mean_c"].max())),
    )

    return selected_years, day_types, temp_range


def apply_filters(df, selected_years, day_types, temp_range):
    mask = (
        df["year"].isin(selected_years) &
        df["temp_mean_c"].between(*temp_range)
    )
    type_mask = pd.Series([False] * len(df), index=df.index)
    if "Weekday"        in day_types:
        type_mask |= (df["is_weekend"] == 0) & (df["is_holiday"] == 0)
    if "Weekend"        in day_types:
        type_mask |= (df["is_weekend"] == 1)
    if "Public holiday" in day_types:
        type_mask |= (df["is_holiday"] == 1)
    return df[mask & type_mask].copy()


# ── KPI row ───────────────────────────────────────────────────────────────────

def kpi_row(df: pd.DataFrame):
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📅 Days", f"{len(df):,}")
    c2.metric("🚲 Avg daily hires", f"{df['hires'].mean():,.0f}")
    c3.metric("🌡️ Avg temperature", f"{df['temp_mean_c'].mean():.1f} °C")
    pearson = df["hires"].corr(df["temp_mean_c"])
    c4.metric("📈 Temp–Hires correlation", f"{pearson:.3f}")


# ── Chart helpers ─────────────────────────────────────────────────────────────

def chart_time_series(df: pd.DataFrame):
    st.subheader("📆 Daily hire counts over time")
    monthly = df.set_index("date").resample("MS")["hires"].mean().reset_index()

    fig, ax = plt.subplots(figsize=(12, 4))
    ax.plot(monthly["date"], monthly["hires"], color=BLUE, linewidth=1.8)
    ax.fill_between(monthly["date"], monthly["hires"], alpha=0.15, color=BLUE)
    ax.axvspan(pd.Timestamp("2020-03-23"), pd.Timestamp("2021-07-19"),
               alpha=0.12, color=RED, label="COVID-19 lockdowns")
    ax.set_ylabel("Monthly avg. daily hires")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend()
    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


def chart_temp_scatter(df: pd.DataFrame):
    st.subheader("🌡️ Temperature vs. hire count")
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.scatter(df["temp_mean_c"], df["hires"],
               alpha=0.2, s=8, color=BLUE, rasterized=True)
    z = np.polyfit(df["temp_mean_c"], df["hires"], 1)
    x_line = np.linspace(df["temp_mean_c"].min(), df["temp_mean_c"].max(), 200)
    ax.plot(x_line, np.poly1d(z)(x_line), color=RED, linewidth=2,
            label=f"r = {df['hires'].corr(df['temp_mean_c']):.3f}")
    ax.set_xlabel("Mean daily temperature (°C)")
    ax.set_ylabel("Daily bike hires")
    ax.legend()
    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


def chart_monthly(df: pd.DataFrame):
    st.subheader("📅 Monthly average hires")
    monthly = df.groupby("month")["hires"].mean().reset_index()
    month_names = ["Jan","Feb","Mar","Apr","May","Jun",
                   "Jul","Aug","Sep","Oct","Nov","Dec"]
    fig, ax = plt.subplots(figsize=(7, 4))
    colors = plt.cm.RdYlGn(np.linspace(0.15, 0.85, 12))
    ax.bar(month_names, monthly["hires"], color=colors, edgecolor="white")
    ax.set_ylabel("Avg daily hires")
    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


def chart_weekday(df: pd.DataFrame):
    st.subheader("📊 Average hires by day of week")
    wd = df.groupby("weekday")["hires"].mean().reset_index()
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    colors = [BLUE if i < 5 else ORANGE for i in range(7)]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(names, wd["hires"], color=colors, edgecolor="white")
    ax.set_ylabel("Avg daily hires")
    patches = [mpatches.Patch(color=BLUE,   label="Weekday"),
               mpatches.Patch(color=ORANGE, label="Weekend")]
    ax.legend(handles=patches)
    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


def chart_holiday_box(df: pd.DataFrame):
    st.subheader("🎉 Public holidays vs. normal days")
    groups = [df[df["is_holiday"] == 0]["hires"].values,
              df[df["is_holiday"] == 1]["hires"].values]
    fig, ax = plt.subplots(figsize=(5, 4))
    bp = ax.boxplot(groups, labels=["Normal day", "Public holiday"],
                    patch_artist=True, widths=0.5,
                    medianprops=dict(color=RED, linewidth=2))
    for patch, color in zip(bp["boxes"], [BLUE, ORANGE]):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)
    ax.set_ylabel("Daily bike hires")
    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


# ── Main app ──────────────────────────────────────────────────────────────────

def main():
    st.title("🚲 London Bike Rentals – Interactive Dashboard")
    st.markdown(
        "Explore how **temperature**, **public holidays**, and **seasonality** "
        "affect daily cycle hires from the Santander Cycles scheme (2018–2025)."
    )

    df_full = load_data()
    selected_years, day_types, temp_range = sidebar_filters(df_full)
    df = apply_filters(df_full, selected_years, day_types, temp_range)

    if df.empty:
        st.warning("No data matches the current filters. Please adjust the sidebar.")
        return

    kpi_row(df)
    st.divider()

    # Row 1
    col1, col2 = st.columns([2, 1])
    with col1:
        chart_time_series(df)
    with col2:
        chart_holiday_box(df)

    # Row 2
    col3, col4 = st.columns(2)
    with col3:
        chart_temp_scatter(df)
    with col4:
        chart_monthly(df)

    # Row 3
    chart_weekday(df)

    # Raw data expander
    with st.expander("📋 Raw data (filtered)"):
        st.dataframe(
            df[["date","hires","temp_mean_c","is_holiday","is_weekend",
                "year","month_name","weekday_name","temp_cat"]]
            .sort_values("date", ascending=False),
            use_container_width=True,
        )


if __name__ == "__main__":
    main()
