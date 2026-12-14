"""End-to-end ingestion into a temporary DuckDB file, with the HTTP calls replaced by fixtures."""

import time

from velib import config, feeds, ingest
from velib.sinks import DuckDBSink


def test_ingest_all_into_duckdb(tmp_path, monkeypatch, status_payload, information_payload):
    for p in (status_payload, information_payload):
        p["lastUpdatedOther"] = int(time.time()) - 60
    payloads = {config.STATION_STATUS_URL: status_payload, config.STATION_INFORMATION_URL: information_payload}
    monkeypatch.setattr(feeds, "fetch", lambda url: payloads[url])

    sink = DuckDBSink(str(tmp_path / "test.duckdb"))
    n_info = ingest.ingest_stations(sink)
    n_status = ingest.ingest_status(sink)
    ingest.ingest_status(sink)  # a second 15-minute snapshot appends

    assert n_info == n_status == len(status_payload["data"]["stations"])
    status_rows = sink.query("select count(*) as n from velib_raw.raw_station_status")["n"][0]
    assert status_rows == 2 * n_status

    info = sink.query("select area_name, area_match from velib_raw.raw_station_information")
    assert info["area_name"].notna().all()
    ingest.ingest_stations(sink)  # the station list is replaced, not appended
    assert sink.query("select count(*) as n from velib_raw.raw_station_information")["n"][0] == n_info
