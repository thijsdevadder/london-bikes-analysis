# ── Base image: Python 3.11 with OpenJDK 17 for PySpark ──────────────────────
FROM python:3.11-slim

# Java is required by Apache Spark
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        openjdk-17-jdk-headless \
        procps \
    && rm -rf /var/lib/apt/lists/*

ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
ENV PATH="${JAVA_HOME}/bin:${PATH}"

# ── Working directory ─────────────────────────────────────────────────────────
WORKDIR /app

# ── Python dependencies ───────────────────────────────────────────────────────
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Copy project files ────────────────────────────────────────────────────────
COPY . .

# ── Ensure data directories exist inside the container ───────────────────────
RUN mkdir -p data/raw data/processed data/figures

# ── Default command: run the full pipeline ────────────────────────────────────
CMD ["python", "main.py"]
