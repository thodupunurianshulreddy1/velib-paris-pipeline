"""Where raw rows are written: a local DuckDB file for development and CI, BigQuery in production."""

import json
import logging

from velib.config import Settings

log = logging.getLogger(__name__)

_DUCKDB_TYPES = {
    "TIMESTAMP": "TIMESTAMPTZ",
    "INT64": "BIGINT",
    "STRING": "VARCHAR",
    "BOOL": "BOOLEAN",
    "FLOAT64": "DOUBLE",
}


class DuckDBSink:
    def __init__(self, path: str):
        import duckdb

        self.con = duckdb.connect(path)
        self.con.execute("SET TimeZone = 'UTC'")
        self.con.execute("CREATE SCHEMA IF NOT EXISTS velib_raw")

    def write(self, table: str, rows: list[dict], schema: list[tuple[str, str]], replace: bool = False) -> int:
        cols = ", ".join(f"{n} {_DUCKDB_TYPES[t]}" for n, t in schema)
        if replace:
            self.con.execute(f"DROP TABLE IF EXISTS velib_raw.{table}")
        self.con.execute(f"CREATE TABLE IF NOT EXISTS velib_raw.{table} ({cols})")
        names = [n for n, _ in schema]
        self.con.executemany(
            f"INSERT INTO velib_raw.{table} ({', '.join(names)}) VALUES ({', '.join('?' for _ in names)})",
            [[r[n] for n in names] for r in rows],
        )
        return len(rows)

    def query(self, sql: str):
        return self.con.execute(sql).fetchdf()


class BigQuerySink:
    """Uses load jobs only: they are free and allowed in the BigQuery sandbox (streaming inserts and DML are not)."""

    def __init__(self, project: str, dataset: str, location: str = "EU"):
        from google.cloud import bigquery

        self.bq = bigquery
        self.client = bigquery.Client(project=project)
        self.dataset = f"{project}.{dataset}"
        ds = bigquery.Dataset(self.dataset)
        ds.location = location
        self.client.create_dataset(ds, exists_ok=True)

    def write(self, table: str, rows: list[dict], schema: list[tuple[str, str]], replace: bool = False) -> int:
        bq = self.bq
        job_config = bq.LoadJobConfig(
            schema=[bq.SchemaField(n, t) for n, t in schema],
            source_format=bq.SourceFormat.NEWLINE_DELIMITED_JSON,
            write_disposition=bq.WriteDisposition.WRITE_TRUNCATE if replace else bq.WriteDisposition.WRITE_APPEND,
            time_partitioning=None if replace else bq.TimePartitioning(field="snapshot_at", type_="DAY"),
        )
        # Round-trip through JSON so every value is a plain JSON type.
        payload = [json.loads(json.dumps(r)) for r in rows]
        job = self.client.load_table_from_json(payload, f"{self.dataset}.{table}", job_config=job_config)
        job.result()
        log.info("loaded %d rows into %s.%s", len(rows), self.dataset, table)
        return len(rows)

    def query(self, sql: str):
        return self.client.query(sql).to_dataframe()


def make_sink(settings: Settings):
    if settings.sink == "bigquery":
        if not settings.gcp_project:
            raise SystemExit("GCP_PROJECT must be set when VELIB_SINK=bigquery")
        return BigQuerySink(settings.gcp_project, settings.bq_dataset, settings.bq_location)
    if settings.sink == "duckdb":
        return DuckDBSink(settings.duckdb_path)
    raise SystemExit(f"unknown VELIB_SINK {settings.sink!r} (use duckdb or bigquery)")
