"""Build src/velib/data/boundaries.geojson: Paris arrondissements + communes of the
departments Vélib' serves (92, 93, 94, 95), in one small file the ingestion job ships with.

Sources (downloaded once, then committed):
  - Paris arrondissements: https://github.com/codeforgermany/click_that_hood (public/data/paris.geojson)
  - Communes: https://github.com/gregoiredavid/france-geojson (departements/<dep>/communes-<dep>.geojson)

Usage: python scripts/build_boundaries.py <download_dir>
"""

import json
import sys
from pathlib import Path

BASE = "https://raw.githubusercontent.com"
FG = f"{BASE}/gregoiredavid/france-geojson/master/departements"
SOURCES = {
    "paris": f"{BASE}/codeforgermany/click_that_hood/main/public/data/paris.geojson",
    "92": f"{FG}/92-hauts-de-seine/communes-92-hauts-de-seine.geojson",
    "93": f"{FG}/93-seine-saint-denis/communes-93-seine-saint-denis.geojson",
    "94": f"{FG}/94-val-de-marne/communes-94-val-de-marne.geojson",
    "95": f"{FG}/95-val-d-oise/communes-95-val-d-oise.geojson",
}

# The Paris file names arrondissements by their historical name, not their number.
ARRONDISSEMENTS = {
    "Louvre": 1,
    "Bourse": 2,
    "Temple": 3,
    "Hôtel-de-Ville": 4,
    "Panthéon": 5,
    "Luxembourg": 6,
    "Palais-Bourbon": 7,
    "Élysée": 8,
    "Opéra": 9,
    "Enclos-St-Laurent": 10,
    "Popincourt": 11,
    "Reuilly": 12,
    "Gobelins": 13,
    "Observatoire": 14,
    "Vaugirard": 15,
    "Passy": 16,
    "Batignolles-Monceau": 17,
    "Butte-Montmartre": 18,
    "Buttes-Chaumont": 19,
    "Ménilmontant": 20,
}


def _round(coords, ndigits=5):
    """Round coordinates (~1 m precision) to keep the file small."""
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], ndigits), round(coords[1], ndigits)]
    return [_round(c, ndigits) for c in coords]


def build(download_dir: Path) -> dict:
    features = []
    files = {k: next(download_dir.glob(f"*{Path(v).name}")) for k, v in SOURCES.items()}

    for f in json.loads(files["paris"].read_text())["features"]:
        n = ARRONDISSEMENTS[f["properties"]["name"]]
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "area_code": f"751{n:02d}",
                    "area_name": f"Paris {n}e" if n > 1 else "Paris 1er",
                    "departement": "75",
                    "is_paris": True,
                },
                "geometry": {"type": f["geometry"]["type"], "coordinates": _round(f["geometry"]["coordinates"])},
            }
        )
    for dep in ("92", "93", "94", "95"):
        for f in json.loads(files[dep].read_text())["features"]:
            features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "area_code": f["properties"]["code"],
                        "area_name": f["properties"]["nom"],
                        "departement": dep,
                        "is_paris": False,
                    },
                    "geometry": {"type": f["geometry"]["type"], "coordinates": _round(f["geometry"]["coordinates"])},
                }
            )
    if len({f["properties"]["area_code"] for f in features}) != len(features):
        raise ValueError("duplicate area codes in boundaries")
    return {"type": "FeatureCollection", "features": features}


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "src" / "velib" / "data" / "boundaries.geojson"
    fc = build(Path(sys.argv[1]))
    out.write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")))
    print(f"wrote {len(fc['features'])} areas to {out} ({out.stat().st_size // 1024} KB)")
