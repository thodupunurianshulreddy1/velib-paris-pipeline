"""Export the dbt marts to CSV for Power BI: python -m velib.export [--out exports]

Power BI on the web (app.powerbi.com) can build a report from uploaded CSV files with a
free school/work account, which is why the marts are shipped as files.
"""

import argparse
import logging
import sys
from pathlib import Path

from velib.config import Settings
from velib.sinks import make_sink

log = logging.getLogger("velib.export")

MARTS = ["dim_station", "mart_area_daily", "mart_station_hourly", "mart_problem_stations"]


def export(sink, settings: Settings, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    prefix = f"`{settings.gcp_project}.velib_marts`" if settings.sink == "bigquery" else "velib_marts"
    written = []
    for mart in MARTS:
        df = sink.query(f"select * from {prefix}.{mart}")
        path = out_dir / f"{mart}.csv"
        df.to_csv(path, index=False)
        log.info("%s: %d rows -> %s", mart, len(df), path)
        written.append(path)
    return written


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default="exports", type=Path)
    args = p.parse_args(argv)
    settings = Settings()
    export(make_sink(settings), settings, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
