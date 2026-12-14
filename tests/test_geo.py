import pytest

from velib.geo import AreaLocator


@pytest.fixture(scope="module")
def locate():
    return AreaLocator.default()


def test_point_inside_paris_arrondissement(locate):
    area = locate(2.2945, 48.8584)  # Eiffel Tower
    assert area["area_name"] == "Paris 7e"
    assert area["is_paris"] is True
    assert area["area_match"] == "inside"


def test_point_in_suburban_commune(locate):
    area = locate(2.4410, 48.8620)  # Montreuil town hall
    assert area["area_name"] == "Montreuil"
    assert area["departement"] == "93"


def test_paris_station_code_gives_arrondissement(locate):
    # Porte de Vincennes station: on the Paris border, numbered in the 12e.
    area = locate(2.415514, 48.846454, "12115")
    assert area["area_name"] == "Paris 12e"
    assert area["area_match"] == "station_code"


def test_suburban_station_code_falls_back_to_polygons(locate):
    area = locate(2.4537451531298, 48.798922410229, "40001")  # Hôpital Mondor, Créteil
    assert area["area_name"] == "Créteil"
    assert area["area_match"] == "inside"


def test_point_far_away_matches_nothing(locate):
    assert locate(4.83, 45.76) is None  # Lyon


@pytest.mark.parametrize("code", ["", "abc", "999", "21001", "40001"])
def test_station_code_rule_only_applies_to_paris_numbers(locate, code):
    assert locate.from_station_code(code) is None
