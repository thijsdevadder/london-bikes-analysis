# 🚲 London Bike Rentals – Data Engineering Project

> **Research question:** Which factors influence the number of daily city-bike rentals in London?

We combine three datasets – TfL cycle hires, UK public holidays, and historical London temperatures – and analyse the impact of **temperature**, **public holidays**, and **seasonality** on daily rental demand.

---

## Tech Stack

| Layer | Tool |
|---|---|
| Data processing | **Apache Spark (PySpark)** |
| Analytical storage | **DuckDB** (embedded SQL) |
| Visualisation | Matplotlib / Seaborn |
| Dashboard | **Streamlit** |
| Containerisation | **Docker** + Docker Compose |
| Version control | GitHub |

---

## Project Structure

```
london-bikes-analysis/
├── src/
│   ├── config.py          # Central paths and settings
│   ├── ingest.py          # Stage 1 – load raw data
│   ├── transform.py       # Stage 2 – PySpark ETL
│   ├── store.py           # Stage 3 – DuckDB storage & SQL queries
│   ├── analyze.py         # Stage 4 – generate figures
│   └── dashboard.py       # Streamlit interactive dashboard
├── data/
│   ├── raw/               # CSV snapshots from ingestion
│   ├── processed/         # Parquet, CSV, DuckDB
│   └── figures/           # PNG visualisation outputs
├── notebooks/
│   └── london_bikes_analysis.ipynb   # Exploratory notebook
├── main.py                # Orchestrate the full pipeline
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .gitignore
```

---

## Data Sources

| Dataset | Source | Description |
|---|---|---|
| TfL Daily Cycle Hires | [data.london.gov.uk](https://data.london.gov.uk/dataset/number-of-bicycle-hires-2r84d) | Daily count of Santander Cycles hires |
| UK National Holidays | [Kaggle](https://www.kaggle.com/datasets/shivd24coder/uk-national-holidays-dataset) | Official UK public holidays |
| London Temperature | [Open-Meteo Archive API](https://open-meteo.com/) | Daily mean 2 m temperature (free, no key) |

---

## Quick Start

### Option A – Run locally

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the full pipeline (ingest → Spark → DuckDB → figures)
python main.py

# 3. Launch the dashboard
streamlit run src/dashboard.py
```

> **Note:** PySpark requires Java 8 or 17.
> Install with `sudo apt install openjdk-17-jdk` (Linux) or download from [adoptium.net](https://adoptium.net/).

### Option B – Docker

```bash
# Build and run the pipeline
docker compose up pipeline

# Start the dashboard (open http://localhost:8501)
docker compose up dashboard
```

---

## Pipeline Overview

```
Raw data files
   │
   ├── tfl-daily-cycle-hires.xlsx  ──┐
   ├── UK_holiday.csv               ├──▶  ingest.py  ──▶  data/raw/*.csv
   └── Open-Meteo API               ──┘
                                              │
                                              ▼
                                       transform.py (PySpark)
                                       • Clean & cast columns
                                       • Inner join hires + temperature
                                       • Left join holiday flag
                                       • Feature engineering
                                              │
                                              ▼
                                    data/processed/*.parquet + .csv
                                              │
                                              ▼
                                        store.py (DuckDB)
                                       • Load Parquet into SQL table
                                       • Run summary queries
                                              │
                                              ▼
                                       analyze.py
                                       • 6 static PNG figures
                                              │
                                              ▼
                                      dashboard.py (Streamlit)
                                       • Interactive filters
                                       • Live charts
```

---

## Key Findings

- **Temperature** shows a strong positive correlation with daily hires (Pearson r ≈ 0.63).
- **Public holidays** follow a weekend-like pattern with fewer commuter trips.
- **Seasonality** is pronounced: summer months average roughly 2× more hires than winter.
- **COVID-19** (March 2020 – July 2021) caused a significant drop with irregular spikes.

---

## Authors

Data Engineering class project – academic year 2025–2026.
