import pytest

from velib import feeds

INGESTED = "2026-12-14T13:45:00+00:00"


def test_parse_status_merges_bike_types(status_payload, feed_now):
    rows = feeds.parse_status(status_payload, INGESTED, now=feed_now)
    assert len(rows) == len(status_payload["data"]["stations"])
    for r in rows:
        assert r["mechanical_available"] + r["ebike_available"] == r["bikes_available"]
        assert isinstance(r["is_renting"], bool)
        assert r["snapshot_at"].endswith("+00:00")


def test_stale_feed_is_rejected(status_payload, feed_now):
    with pytest.raises(feeds.FeedError, match="stale"):
        feeds.parse_status(status_payload, INGESTED, now=feed_now + 4 * 3600)


def test_missing_timestamp_is_rejected(status_payload, feed_now):
    del status_payload["lastUpdatedOther"]
    with pytest.raises(feeds.FeedError, match="timestamp"):
        feeds.parse_status(status_payload, INGESTED, now=feed_now)


def test_empty_feed_is_rejected(status_payload, feed_now):
    status_payload["data"]["stations"] = []
    with pytest.raises(feeds.FeedError, match="no stations"):
        feeds.parse_status(status_payload, INGESTED, now=feed_now)


def test_too_many_invalid_records_fail_the_run(status_payload, feed_now):
    status_payload["data"]["stations"][0]["num_bikes_available"] = -1
    # 1 bad record out of 5 is 20%, well above the 2% tolerance.
    with pytest.raises(feeds.FeedError, match="invalid"):
        feeds.parse_status(status_payload, INGESTED, now=feed_now)


def test_a_few_invalid_records_are_dropped(status_payload, feed_now, monkeypatch):
    monkeypatch.setattr(feeds.config, "MAX_INVALID_SHARE", 0.25)
    bad = status_payload["data"]["stations"][0]
    bad["num_bikes_available_types"] = [{"mechanical": 99}, {"ebike": 0}]  # no longer sums to the total
    rows = feeds.parse_status(status_payload, INGESTED, now=feed_now)
    assert bad["station_id"] not in {r["station_id"] for r in rows}
    assert len(rows) == len(status_payload["data"]["stations"]) - 1


def test_parse_information_adds_area(information_payload, feed_now):
    calls = []

    def locate(lon, lat, code):
        calls.append(code)
        return {
            "area_code": "75116",
            "area_name": "Paris 16e",
            "departement": "75",
            "is_paris": True,
            "area_match": "station_code",
        }

    rows = feeds.parse_information(information_payload, INGESTED, locate=locate, now=feed_now)
    assert len(rows) == len(information_payload["data"]["stations"])
    assert all(r["area_name"] == "Paris 16e" for r in rows)
    assert len(calls) == len(rows)


def test_information_rejects_coordinates_outside_region(information_payload, feed_now):
    for s in information_payload["data"]["stations"]:
        s["lat"], s["lon"] = 45.76, 4.83  # Lyon
    with pytest.raises(feeds.FeedError, match="invalid"):
        feeds.parse_information(information_payload, INGESTED, locate=lambda *a: None, now=feed_now)
