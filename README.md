# Australian Extreme-Weather Data Pipeline

An end-to-end **ETL pipeline** that ingests Australian disaster/extreme-weather events from the
[AIDR](https://knowledge.aidr.org.au/) knowledge base, normalizes and quality-corrects them, loads
them into a relational database with **idempotent upserts**, and derives analytics using **SQL
window functions** — refreshed **weekly** by a scheduled GitHub Action.

[![CI](https://github.com/iffataz/extreme-weather-australia/actions/workflows/ci.yml/badge.svg)](https://github.com/iffataz/extreme-weather-australia/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

> **Clone-and-run in under a minute.** No database to provision — the pipeline defaults to a local
> SQLite file. Postgres is a drop-in production target via a single environment variable.

---

## Architecture

```mermaid
flowchart LR
    A[AIDR API<br/>Umbraco search endpoint] -->|POST + retries| B[fetch<br/>extract]
    B --> C[normalize + corrections<br/>transform / data quality]
    C -->|idempotent upsert| D[(Database<br/>SQLite dev · Postgres prod)]
    D --> E[SQL analytics<br/>window functions]
    D --> F[charts + notebook<br/>visualization]
    S([GitHub Actions<br/>weekly cron]) -.->|scrape · refresh · analytics| B

    classDef store fill:#2a78d6,stroke:#184f95,color:#fff;
    class D store;
```

**Pipeline stages** (`src/aidr_scraper/`): `fetch` → `normalize` + `corrections` → `storage`
(load) → `transform` / `analytics_sql` (analytics), orchestrated by a Typer CLI in `main.py`.

---

## Sample insights

Generated with `python -m aidr_scraper.main charts` from the loaded data (2005–2025):

| | |
|---|---|
| ![Events by hazard type](charts/events_by_hazard.png) | ![Events per year](charts/events_by_year.png) |
| ![Insured losses by state](charts/losses_by_state.png) | ![Events by state](charts/events_by_state.png) |

- **Bushfires and floods dominate by frequency**, together making up more than half of all recorded events.
- **Insured losses are far more concentrated than event counts** — Queensland's major cyclones and
  floods drive the bulk of total insurance cost, so *how often* and *how costly* tell different stories.

A narrative walkthrough with inline analysis lives in [`notebooks/analysis.ipynb`](notebooks/analysis.ipynb).

---

## What this project demonstrates

| Area | In this repo |
|------|--------------|
| **ETL design** | Clean extract → transform → load layering, each stage isolated and independently testable |
| **Idempotent loads** | Upsert on `resource_id` (Postgres `ON CONFLICT` / SQLite `ON CONFLICT`) — re-running never duplicates |
| **SQL window functions** | `ROW_NUMBER() OVER (PARTITION BY region, year ORDER BY insurance_cost DESC …)` picks the most significant event per state per year |
| **Data quality** | A dedicated correction layer overrides known-bad upstream records; non-Australian regions filtered out |
| **Orchestration** | Scheduled weekly GitHub Action runs the full pipeline against a production database |
| **Dev/prod parity** | Identical code path on SQLite (local) and Postgres (prod), switched by one env var |
| **Testing + CI** | `pytest` suite covering normalization, upsert idempotency, and all analytics queries; runs on every push |
| **Visualization** | Reproducible chart generation + an exploratory notebook |

---

## Quick start

```bash
# 1. Set up a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Make the package importable (no install step needed)
export PYTHONPATH=src            # Windows PowerShell: $env:PYTHONPATH = "src"

# 3. Run the pipeline (fetch → normalize → load into ./data/aidr.db)
python -m aidr_scraper.main scrape

# 4. Derive analytics and render charts
python -m aidr_scraper.main analytics-sql
python -m aidr_scraper.main charts
```

With no configuration, everything runs against a local SQLite database at `data/aidr.db`.

## CLI reference

| Command | What it does |
|---------|--------------|
| `scrape` | Fetch events from the AIDR API, normalize, and upsert into the database |
| `analytics` | Print event counts by category |
| `analytics-sql` | Run the four SQL analytics queries and persist results as tables |
| `refresh-views` | Rebuild the category-counts summary table |
| `charts` | Render PNG charts into `charts/` |
| `sample-csv` | Preview normalized rows as CSV (stdout or `--output`) |

Every command accepts `--database-url` to target a specific database; run any command with
`--help` for options.

## Configuration

Copy `.env.example` to `.env` to override defaults (all optional):

| Variable | Default | Purpose |
|----------|---------|---------|
| `DATABASE_URL` | `sqlite:///data/aidr.db` | SQLAlchemy URL; set to a `postgresql+psycopg2://…` URL for production |
| `AIDR_API_URL` | AIDR resource search endpoint | Override the source API |
| `AIDR_TIMEOUT` | `30` | HTTP request timeout (seconds) |

## Data schema

Events are stored in `aidr_disaster_events` (indexed on category, region, start_date, last_updated):

| Column | Type | Notes |
|--------|------|-------|
| `resource_id` | int | Upstream ID — unique key for upserts |
| `title`, `category`, `region`, `location` | text | Australian regions only |
| `latitude`, `longitude` | float | |
| `start_date`, `end_date`, `last_updated` | datetime | |
| `deaths`, `injuries` | int | |
| `insurance_cost`, `homes_destroyed`, `businesses_destroyed` | int | Impact metrics |

## Running against Postgres (production)

Set `DATABASE_URL` and the same commands run unchanged:

```bash
export DATABASE_URL="postgresql+psycopg2://user:password@host:5432/aidr"
python -m aidr_scraper.main scrape
```

The weekly [`scrape-weekly.yml`](.github/workflows/scrape-weekly.yml) workflow does exactly this
against a `DATABASE_URL` repo secret every Monday.

## Tests

```bash
PYTHONPATH=src pytest
```

## Tech stack

Python 3.11+ · SQLAlchemy 2.0 · Typer · pandas · matplotlib · pytest · SQLite / PostgreSQL · GitHub Actions

## Project layout

```
src/aidr_scraper/    fetch · normalize · corrections · storage · transform · analytics_sql · visualize · main (CLI)
tests/               pytest suite
notebooks/           exploratory analysis notebook
charts/              generated chart images
migrations/          SQL DDL for the events table
.github/workflows/   ci.yml (tests) · scrape-weekly.yml (scheduled pipeline)
```

## License

[MIT](LICENSE)
