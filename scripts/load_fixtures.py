"""Load the test fixtures into a local DuckDB file as several 15-minute snapshots, so CI can
run `dbt build` end to end without network access or a cloud account.

Usage: python scripts/load_fixtures.py <duckdb_path>
"""

import copy
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from velib import config, feeds
from velib.geo import AreaLocator
from velib.sinks import DuckDBSink

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def main(path: str) -> None:
    status = json.loads((FIXTURES / "station_status.json").read_text(encoding="utf-8"))
    info = json.loads((FIXTURES / "station_information.json").read_text(encoding="utf-8"))
    sink = DuckDBSink(path)
    base = int(time.time()) - 6 * 3600
    info["lastUpdatedOther"] = base
    now = datetime.now(UTC).isoformat()
    sink.write(
        config.INFORMATION_TABLE,
        feeds.parse_information(info, now, AreaLocator.default(), now=base + 60),
        config.INFORMATION_SCHEMA,
        replace=True,
    )
    for i in range(24):  # six hours of 15-minute polls, with a station going empty along the way
        snap = copy.deepcopy(status)
        snap["lastUpdatedOther"] = base + i * 900
        s = snap["data"]["stations"][0]
        if i % 3 == 0:
            s["num_docks_available"] += s["num_bikes_available"]
            s["num_bikes_available"] = s["numBikesAvailable"] = 0
            s["num_bikes_available_types"] = [{"mechanical": 0}, {"ebike": 0}]
        sink.write(
            config.STATUS_TABLE,
            feeds.parse_status(snap, now, now=snap["lastUpdatedOther"] + 60),
            config.STATUS_SCHEMA,
        )
    print(f"loaded fixtures into {path}")


if __name__ == "__main__":
    main(sys.argv[1])
