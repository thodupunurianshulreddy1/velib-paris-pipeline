# Vélib' Paris pipeline

[![CI](https://github.com/thodupunurianshulreddy1/velib-paris-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/thodupunurianshulreddy1/velib-paris-pipeline/actions/workflows/ci.yml)

An end-to-end data pipeline on Paris's bike-share network. Every 15 minutes it records how many
bikes and free docks each of the ~1,500 Vélib' stations has, loads the snapshots into **BigQuery**,
models them with **dbt**, tests them, and serves the results to a **Power BI** report.

It answers one operational question: **where and when do riders find a station they can't use**,
with no bike to take or no dock to return to?

![Fill rate of every Vélib' station](docs/station_fill_map.png)

## Architecture

```mermaid
flowchart LR
    A[Vélib' GBFS feeds<br/>station_status · station_information] -->|every 15 min| B[Python ingestion<br/>validate · locate arrondissement]
    B -->|BigQuery load jobs| C[(velib_raw<br/>append-only snapshots)]
    C --> D[dbt staging<br/>dedupe · type]
    D --> E[dbt marts<br/>star schema + aggregates]
    E --> F[CSV export]
    F --> G[Power BI report]
    H[GitHub Actions<br/>schedules · CI] -.-> B
    H -.-> D
```

| Layer | Tooling | What it does |
|---|---|---|
| Ingestion | Python, `requests` | Pulls the two GBFS feeds, rejects stale or malformed feeds, validates every record |
| Enrichment | Pure-Python point-in-polygon | Assigns each station its Paris arrondissement or suburban commune, offline |
| Storage | BigQuery (DuckDB locally) | Append-only raw snapshots, partitioned by day |
| Transformation | dbt | Staging views, a star schema and three marts, with 33 data tests |
| Orchestration & CI | GitHub Actions | 15-minute ingestion, daily build, lint + unit tests + `dbt build` on every push |
| BI | Power BI (web) | One-page report: map, problem stations, hourly rhythm |

## Data model

| Model | Grain | Notes |
|---|---|---|
| `stg_station_status` | station × poll | Drops duplicate loads of the same feed snapshot |
| `dim_station` | station | Name, capacity, coordinates, arrondissement/commune, how the area was matched |
| `fct_station_snapshots` | station × poll | Paris local time, weekday/weekend, `is_empty`, `is_full`, fill rate |
| `mart_area_daily` | area × day | Share of time stations were empty/full, e-bike share |
| `mart_station_hourly` | station × day type × hour | Each station's daily rhythm over the last 28 days |
| `mart_problem_stations` | station | Ranked by share of time unusable, labelled *mostly empty*, *mostly full* or *both* |

## Data quality

Checks run at two levels.

**At ingestion** (`src/velib/feeds.py`): a feed older than 3 hours, with no stations, or with
more than 2% invalid records fails the run instead of loading bad data. Records are checked
for negative counts, missing timestamps, coordinates outside Île-de-France, and bike-type
counts that don't add up.

**In dbt:** uniqueness of every grain, not-null keys, referential integrity between fact and
dimension, ranges for every share, source freshness (warn after 1 h, error after 6 h without
a new snapshot), and a custom capacity test.

Building the checks surfaced three real properties of the feed:

1. **Bikes + free docks can exceed a station's stated capacity.** On the first live load, 25
   stations reported up to 19 more places than their capacity. The `assert_counts_within_capacity`
   test reports these as a warning rather than failing the pipeline.
2. **Station codes encode the arrondissement.** Paris stations are numbered below 21000 with the
   arrondissement as the leading digits (12114 → 12e). This agreed with the polygon lookup for 98%
   of Paris stations, and the disagreements sat on arrondissement borders where the open boundary
   files are coarse, so the code is used for Paris and polygons for the suburbs.
3. **Simplified boundaries leave slivers.** A suburban station on a border can fall between two
   shapes; it is then assigned to the nearest area within 600 m and flagged `area_match = 'nearest'`.

## Run it locally (no cloud account needed)

```bash
python -m venv .venv && source .venv/bin/activate
make install
make test        # unit tests
make local       # pull the live feeds once into velib.duckdb
make dbt         # build and test every model on DuckDB
make export      # write the marts to exports/*.csv
```

The dbt project has two targets: `local` (DuckDB) and `prod` (BigQuery). The few SQL
differences between them (time zones, weekday numbering, date arithmetic) live in
`dbt/macros/`.

## Deploy on BigQuery for free

1. In the [Google Cloud console](https://console.cloud.google.com/), create a project. The
   BigQuery sandbox needs no credit card.
2. **IAM → Service accounts → Create**, grant *BigQuery Data Editor* and *BigQuery Job User*,
   then **Keys → Add key → JSON**.
3. In the GitHub repo: **Settings → Secrets and variables → Actions**
   - secret `GCP_SA_KEY` = the JSON key's contents
   - variable `GCP_PROJECT` = the project ID
4. **Actions** tab: run *Daily station refresh* once by hand, then let *Ingest station status*
   run on its schedule.

**Free-tier notes.** Ingestion uses BigQuery load jobs, which are free and allowed in the
sandbox; models are tables and views because the sandbox does not allow `MERGE`. At ~1,500
stations × 96 polls a day the raw table grows by about 12 MB a day, well inside the 10 GB
of free storage. In the sandbox, tables expire after 60 days, so the history is a rolling
window unless billing is enabled (the free tier still applies). GitHub pauses scheduled
workflows in a repository with no activity for 60 days.

## Power BI

See [`powerbi/README.md`](powerbi/README.md): how to load the exported marts into Power BI on
the web (works on a Mac), the DAX measures, and the report layout.

## Repository layout

```
src/velib/         ingestion package: feeds, validation, area lookup, sinks, export
src/velib/data/    Paris arrondissement and suburban commune boundaries
dbt/               dbt project: staging, marts, macros, tests
tests/             pytest unit tests and real feed fixtures
scripts/           boundary builder, fixture loader for CI
.github/workflows/ CI, 15-minute ingestion, daily build
powerbi/           report guide and DAX measures
```

## Data sources

- Vélib' Métropole open data, GBFS feeds:
  [station_information](https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole/station_information.json),
  [station_status](https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole/station_status.json).
  See Vélib' Métropole's open-data terms before reusing the data.
- Commune boundaries: [gregoiredavid/france-geojson](https://github.com/gregoiredavid/france-geojson).
- Paris arrondissement boundaries: [codeforgermany/click_that_hood](https://github.com/codeforgermany/click_that_hood).

## Next steps

- Add weather (Météo-France open data) to separate demand drops caused by rain from structural shortages.
- Forecast next-hour availability per station from `fct_station_snapshots`.
- Move the export to a scheduled Power BI refresh once a BigQuery gateway is available.

---

Built by Anshul Reddy Thodupunuri · MIT licence
