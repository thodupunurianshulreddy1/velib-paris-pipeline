"""Entry point: python -m velib.ingest {status,stations,all}

status    every 15 minutes: append one availability snapshot per station
stations  daily: replace the station list (name, position, capacity, arrondissement/commune)
"""

import argparse
import logging
import sys
from datetime import UTC, datetime

from velib import config, feeds
from velib.config import Settings
from velib.geo import AreaLocator
from velib.sinks import make_sink

log = logging.getLogger("velib.ingest")


def ingest_status(sink) -> int:
    now = datetime.now(UTC).isoformat()
    rows = feeds.parse_status(feeds.fetch(config.STATION_STATUS_URL), ingested_at=now)
    return sink.write(config.STATUS_TABLE, rows, config.STATUS_SCHEMA)


def ingest_stations(sink) -> int:
    now = datetime.now(UTC).isoformat()
    locate = AreaLocator.default()
    rows = feeds.parse_information(feeds.fetch(config.STATION_INFORMATION_URL), ingested_at=now, locate=locate)
    unmatched = sum(r["area_code"] is None for r in rows)
    if unmatched:
        log.warning("%d of %d stations matched no arrondissement/commune", unmatched, len(rows))
    return sink.write(config.INFORMATION_TABLE, rows, config.INFORMATION_SCHEMA, replace=True)


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["status", "stations", "all"])
    args = p.parse_args(argv)
    sink = make_sink(Settings())
    try:
        if args.what in ("stations", "all"):
            log.info("stations: wrote %d rows", ingest_stations(sink))
        if args.what in ("status", "all"):
            log.info("status: wrote %d rows", ingest_status(sink))
    except feeds.FeedError as e:
        log.error("%s", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
