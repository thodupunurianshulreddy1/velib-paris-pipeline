"""Settings and table schemas, shared by every sink."""

import os
from dataclasses import dataclass

GBFS_BASE = "https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole"
STATION_INFORMATION_URL = f"{GBFS_BASE}/station_information.json"
STATION_STATUS_URL = f"{GBFS_BASE}/station_status.json"

# A feed older than this is treated as broken rather than silently loaded.
MAX_FEED_AGE_SECONDS = 3 * 3600
# Share of records allowed to fail validation before the whole run fails.
MAX_INVALID_SHARE = 0.02

STATUS_TABLE = "raw_station_status"
INFORMATION_TABLE = "raw_station_information"

# (name, type) in BigQuery terms; the DuckDB sink maps them.
STATUS_SCHEMA = [
    ("snapshot_at", "TIMESTAMP"),
    ("ingested_at", "TIMESTAMP"),
    ("station_id", "INT64"),
    ("station_code", "STRING"),
    ("bikes_available", "INT64"),
    ("mechanical_available", "INT64"),
    ("ebike_available", "INT64"),
    ("docks_available", "INT64"),
    ("is_installed", "BOOL"),
    ("is_renting", "BOOL"),
    ("is_returning", "BOOL"),
    ("last_reported_at", "TIMESTAMP"),
]

INFORMATION_SCHEMA = [
    ("snapshot_at", "TIMESTAMP"),
    ("ingested_at", "TIMESTAMP"),
    ("station_id", "INT64"),
    ("station_code", "STRING"),
    ("station_name", "STRING"),
    ("latitude", "FLOAT64"),
    ("longitude", "FLOAT64"),
    ("capacity", "INT64"),
    ("area_code", "STRING"),
    ("area_name", "STRING"),
    ("departement", "STRING"),
    ("is_paris", "BOOL"),
    ("area_match", "STRING"),  # "station_code", "inside", "nearest" (border sliver) or NULL (unmatched)
]


@dataclass(frozen=True)
class Settings:
    sink: str = os.getenv("VELIB_SINK", "duckdb")  # "duckdb" (local) or "bigquery"
    duckdb_path: str = os.getenv("VELIB_DUCKDB_PATH", "velib.duckdb")
    gcp_project: str | None = os.getenv("GCP_PROJECT")
    bq_dataset: str = os.getenv("BQ_RAW_DATASET", "velib_raw")
    bq_location: str = os.getenv("BQ_LOCATION", "EU")
