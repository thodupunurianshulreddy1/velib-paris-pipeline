import copy
import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def status_payload():
    return copy.deepcopy(_load("station_status"))


@pytest.fixture
def information_payload():
    return copy.deepcopy(_load("station_information"))


@pytest.fixture
def feed_now(status_payload):
    """A 'current time' 10 minutes after the fixture's snapshot, so it is not stale."""
    return status_payload["lastUpdatedOther"] + 600
