"""Point-in-polygon lookup of the arrondissement or commune a station sits in.

Uses the boundaries shipped in velib/data/boundaries.geojson (built by scripts/build_boundaries.py),
so ingestion needs no external geocoding API.
"""

import json
import math
from functools import lru_cache
from importlib import resources


def _in_ring(x: float, y: float, ring: list) -> bool:
    """Ray casting: is (x, y) inside the closed ring of [lon, lat] points?"""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _in_polygon(x: float, y: float, polygon: list) -> bool:
    """Polygon = outer ring then holes."""
    return _in_ring(x, y, polygon[0]) and not any(_in_ring(x, y, hole) for hole in polygon[1:])


def _bbox(geometry: dict) -> tuple[float, float, float, float]:
    polys = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    xs = [p[0] for poly in polys for p in poly[0]]
    ys = [p[1] for poly in polys for p in poly[0]]
    return min(xs), min(ys), max(xs), max(ys)


def _dist_to_segment_km(x, y, ax, ay, bx, by) -> float:
    """Approximate distance in km from point to segment, on a local equirectangular projection."""
    kx = 111.32 * math.cos(math.radians(y))
    ky = 110.57
    px, py, ax, ay, bx, by = x * kx, y * ky, ax * kx, ay * ky, bx * kx, by * ky
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _dist_to_geometry_km(x: float, y: float, geometry: dict) -> float:
    polys = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    best = float("inf")
    for poly in polys:
        ring = poly[0]
        for i in range(len(ring) - 1):
            best = min(best, _dist_to_segment_km(x, y, ring[i][0], ring[i][1], ring[i + 1][0], ring[i + 1][1]))
    return best


class AreaLocator:
    def __init__(self, features: list[dict]):
        self._areas = [(f["properties"], f["geometry"], _bbox(f["geometry"])) for f in features]
        self._by_code = {f["properties"]["area_code"]: f["properties"] for f in features}

    @classmethod
    @lru_cache(maxsize=1)
    def default(cls) -> "AreaLocator":
        text = resources.files("velib").joinpath("data/boundaries.geojson").read_text(encoding="utf-8")
        return cls(json.loads(text)["features"])

    # The boundary files are simplified, so a few stations on a border fall in a sliver between two
    # shapes. Those are assigned to the nearest area if it is within this distance.
    MAX_NEAREST_KM = 0.6

    def from_station_code(self, station_code: str) -> dict | None:
        """Vélib' numbers Paris stations below 21000, the leading digits being the arrondissement
        (e.g. 12114 -> 12e). Checked against the polygon lookup: they agree for 98% of Paris stations,
        and the disagreements sit on arrondissement borders where the polygons are coarse."""
        if not station_code.isdigit() or not 1000 <= int(station_code) < 21000:
            return None
        n = int(station_code) // 1000
        props = self._by_code.get(f"751{n:02d}")
        return {**props, "area_match": "station_code"} if props else None

    def __call__(self, lon: float, lat: float, station_code: str = "") -> dict | None:
        by_code = self.from_station_code(station_code)
        if by_code:
            return by_code
        for props, geom, (x0, y0, x1, y1) in self._areas:
            if not (x0 <= lon <= x1 and y0 <= lat <= y1):
                continue
            polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
            if any(_in_polygon(lon, lat, p) for p in polys):
                return {**props, "area_match": "inside"}
        dist, props = min(((_dist_to_geometry_km(lon, lat, g), p) for p, g, _ in self._areas), key=lambda t: t[0])
        if dist <= self.MAX_NEAREST_KM:
            return {**props, "area_match": "nearest"}
        return None
