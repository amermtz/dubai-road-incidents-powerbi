"""Shared paths and small helpers."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ARCHIVE = DATA / "archive" / "incidents_archive.csv"
CATEGORY_MAP = DATA / "category_map.csv"
CAL = DATA / "calendar"
OSM_DIR = DATA / "osm"
BOUNDARY = OSM_DIR / "dubai_boundary.geojson"
EDGES = OSM_DIR / "dubai_drive_edges.parquet"
PROCESSED = DATA / "processed"
CLEAN = PROCESSED / "incidents_clean.parquet"
ENRICHED = PROCESSED / "incidents_enriched.parquet"
ROADS = PROCESSED / "roads.parquet"
RESULTS = ROOT / "results"
SQL_DIR = ROOT / "sql"
POWERBI_DATA = ROOT / "powerbi" / "data"
REPORT = ROOT / "report"
FIGURES = REPORT / "figures"

# Rough box around the Emirate of Dubai (incl. Hatta), used only to detect
# swapped coordinates. The real filter is the OSM boundary polygon.
LAT_RANGE = (24.5, 25.5)
LON_RANGE = (54.8, 56.3)

H3_RES = 8
LOCAL_TZ = "Asia/Dubai"


def write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
