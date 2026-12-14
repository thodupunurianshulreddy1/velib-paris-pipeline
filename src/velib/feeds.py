"""Fetch the Vélib' GBFS feeds and turn them into validated rows."""

import logging
import time
from datetime import UTC, datetime

import requests

from velib import config

log = logging.getLogger(__name__)


class FeedError(RuntimeError):
    """The feed is unreachable, stale, or too broken to load."""


def fetch(url: str, retries: int = 3, timeout: int = 30) -> dict:
    """GET a JSON feed, retrying transient failures with backoff."""
    last = None
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(url, timeout=timeout, headers={"User-Agent": "velib-paris-pipeline"})
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            last = e
            log.warning("fetch %s failed (attempt %d/%d): %s", url, attempt, retries, e)
            time.sleep(2**attempt)
    raise FeedError(f"could not fetch {url}: {last}")


def _ts(epoch: int | float) -> str:
    return datetime.fromtimestamp(epoch, tz=UTC).isoformat()


def snapshot_time(payload: dict, now: float | None = None) -> str:
    """Return the feed's own timestamp, refusing feeds that are missing or stale."""
    epoch = payload.get("lastUpdatedOther") or payload.get("last_updated")
    if not isinstance(epoch, (int, float)):
        raise FeedError("feed has no lastUpdatedOther/last_updated timestamp")
    age = (now or time.time()) - epoch
    if age > config.MAX_FEED_AGE_SECONDS:
        raise FeedError(f"feed is stale: last updated {age / 3600:.1f} h ago")
    return _ts(epoch)


def _stations(payload: dict) -> list[dict]:
    try:
        stations = payload["data"]["stations"]
    except (KeyError, TypeError) as e:
        raise FeedError("feed has no data.stations list") from e
    if not isinstance(stations, list) or not stations:
        raise FeedError("feed returned no stations")
    return stations


def _bike_types(raw) -> dict:
    """GBFS 1.x from Vélib' gives [{"mechanical": 4}, {"ebike": 18}]; merge into one dict."""
    out = {}
    for item in raw or []:
        if isinstance(item, dict):
            out.update(item)
    return out


def _is_count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _check(rows: list[dict], errors: list[str], kind: str) -> list[dict]:
    total = len(rows) + len(errors)
    share = len(errors) / total if total else 1.0
    if share > config.MAX_INVALID_SHARE:
        raise FeedError(f"{kind}: {len(errors)}/{total} records invalid ({share:.1%}); first: {errors[:3]}")
    if errors:
        log.warning("%s: dropped %d invalid records, e.g. %s", kind, len(errors), errors[:3])
    return rows


def parse_status(payload: dict, ingested_at: str, now: float | None = None) -> list[dict]:
    """One row per station from station_status.json."""
    snap = snapshot_time(payload, now)
    rows, errors = [], []
    for s in _stations(payload):
        types = _bike_types(s.get("num_bikes_available_types"))
        bikes, docks = s.get("num_bikes_available"), s.get("num_docks_available")
        mech, ebike = types.get("mechanical", 0), types.get("ebike", 0)
        problems = [
            k
            for k, v in (
                ("station_id", s.get("station_id")),
                ("num_bikes_available", bikes),
                ("num_docks_available", docks),
                ("mechanical", mech),
                ("ebike", ebike),
            )
            if not _is_count(v)
        ]
        if not problems and mech + ebike != bikes:
            problems.append("mechanical+ebike != num_bikes_available")
        if not isinstance(s.get("last_reported"), (int, float)):
            problems.append("last_reported")
        if problems:
            errors.append(f"station {s.get('station_id')}: {', '.join(problems)}")
            continue
        rows.append(
            {
                "snapshot_at": snap,
                "ingested_at": ingested_at,
                "station_id": s["station_id"],
                "station_code": str(s.get("stationCode") or ""),
                "bikes_available": bikes,
                "mechanical_available": mech,
                "ebike_available": ebike,
                "docks_available": docks,
                "is_installed": bool(s.get("is_installed")),
                "is_renting": bool(s.get("is_renting")),
                "is_returning": bool(s.get("is_returning")),
                "last_reported_at": _ts(s["last_reported"]),
            }
        )
    return _check(rows, errors, "station_status")


def parse_information(payload: dict, ingested_at: str, locate, now: float | None = None) -> list[dict]:
    """One row per station from station_information.json, enriched with its area via `locate(lon, lat, code)`."""
    snap = snapshot_time(payload, now)
    rows, errors = [], []
    for s in _stations(payload):
        lat, lon, cap = s.get("lat"), s.get("lon"), s.get("capacity")
        problems = []
        if not _is_count(s.get("station_id")):
            problems.append("station_id")
        in_region = (
            isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and 48.0 < lat < 49.5 and 1.5 < lon < 3.5
        )
        if not in_region:
            problems.append("coordinates outside Île-de-France")
        if not _is_count(cap):
            problems.append("capacity")
        if problems:
            errors.append(f"station {s.get('station_id')}: {', '.join(problems)}")
            continue
        area = locate(lon, lat, str(s.get("stationCode") or "")) or {}
        rows.append(
            {
                "snapshot_at": snap,
                "ingested_at": ingested_at,
                "station_id": s["station_id"],
                "station_code": str(s.get("stationCode") or ""),
                "station_name": (s.get("name") or "").strip(),
                "latitude": float(lat),
                "longitude": float(lon),
                "capacity": cap,
                "area_code": area.get("area_code"),
                "area_name": area.get("area_name"),
                "departement": area.get("departement"),
                "is_paris": area.get("is_paris"),
                "area_match": area.get("area_match"),
            }
        )
    return _check(rows, errors, "station_information")
