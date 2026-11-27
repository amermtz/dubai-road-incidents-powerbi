"""Download the raw inputs.

1. Dubai Police traffic incidents (Data.Dubai open feed). The open feed only
   returns the most recent 7,000 incidents (about three weeks), so every run
   saves a snapshot and merges it into ``data/archive/incidents_archive.csv``.
   Running this daily (see ``.github/workflows/collect.yml``) grows the history.
2. OpenStreetMap drive network and boundary for the Emirate of Dubai (osmnx).
   Saved to ``data/osm`` (committed); only downloaded once unless ``--refresh-osm``.

Usage:
    python scripts/download_data.py            # incidents + OSM (if missing)
    python scripts/download_data.py --incidents-only
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SNAPSHOTS = RAW / "snapshots"
ARCHIVE = ROOT / "data" / "archive" / "incidents_archive.csv"
OSM_DIR = ROOT / "data" / "osm"

# Data.Dubai dataset 469979 = "Traffic Incidents" (Dubai Police, open).
# This is the endpoint the portal's own Download button calls.
DATASET_ID = 469979
FEED_URL = (
    "https://data.dubai/o/dda/data-services/dataset-metadata"
    f"?datasetId={DATASET_ID}&download=true"
)
COLUMNS = ["acci_id", "acci_name", "acci_y", "acci_x", "acci_time", "load_timestamp"]


def fetch_incidents(timeout: int = 120) -> pd.DataFrame:
    resp = requests.get(
        FEED_URL,
        headers={"User-Agent": "dubai-road-incidents-research/1.0"},
        timeout=timeout,
    )
    resp.raise_for_status()
    payload = resp.json()
    if not payload.get("success") or "data" not in payload:
        raise RuntimeError(f"Unexpected feed response: {str(payload)[:300]}")
    df = pd.DataFrame(payload["data"])
    missing = set(COLUMNS) - set(df.columns)
    if missing:
        raise RuntimeError(f"Feed schema changed, missing columns: {missing}")
    return df[COLUMNS].astype(str)


def save_snapshot(df: pd.DataFrame) -> Path:
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M")
    path = SNAPSHOTS / f"incidents_{stamp}.csv.gz"
    df.to_csv(path, index=False, encoding="utf-8", compression="gzip")
    return path


def merge_into_archive(df: pd.DataFrame, archive: Path = ARCHIVE) -> dict:
    """Append rows not already in the archive. Rows are identical across
    snapshots, so de-duplication is on the full row (exact duplicates inside
    the feed itself are kept here and removed, with a log line, in clean.py)."""
    archive.parent.mkdir(parents=True, exist_ok=True)
    new = df.copy()
    new["first_seen"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    if archive.exists():
        old = pd.read_csv(archive, dtype=str, encoding="utf-8")
        seen = set(zip(old.acci_id, old.acci_time, old.acci_name, old.acci_y, old.acci_x))
        key = list(zip(new.acci_id, new.acci_time, new.acci_name, new.acci_y, new.acci_x))
        new = new[[k not in seen for k in key]]
        out = pd.concat([old, new], ignore_index=True)
    else:
        old = pd.DataFrame(columns=new.columns)
        out = new
    out = out.sort_values(["acci_time", "acci_id"]).reset_index(drop=True)
    out.to_csv(archive, index=False, encoding="utf-8")
    return {"archive_rows_before": len(old), "rows_added": len(new), "archive_rows_after": len(out)}


def download_osm(refresh: bool = False) -> None:
    import osmnx as ox

    OSM_DIR.mkdir(parents=True, exist_ok=True)
    boundary_path = OSM_DIR / "dubai_boundary.geojson"
    edges_path = OSM_DIR / "dubai_drive_edges.parquet"
    if edges_path.exists() and boundary_path.exists() and not refresh:
        print(f"OSM cached: {edges_path.relative_to(ROOT)}")
        return
    ox.settings.use_cache = True
    ox.settings.cache_folder = str(OSM_DIR / "cache")
    ox.settings.requests_timeout = 600
    ox.settings.useful_tags_way = list(dict.fromkeys(
        list(ox.settings.useful_tags_way) + ["name:en", "ref", "oneway"]))
    print("Geocoding Dubai boundary ...")
    boundary = ox.geocode_to_gdf("Dubai, United Arab Emirates")
    boundary[["geometry"]].to_file(boundary_path, driver="GeoJSON")
    print("Downloading OSM drive network (several minutes) ...")
    graph = ox.graph_from_polygon(boundary.geometry.iloc[0], network_type="drive", simplify=True)
    edges = ox.graph_to_gdfs(graph, nodes=False).reset_index()
    edges = edges.rename(columns={"name:en": "name_en"})
    keep = ["u", "v", "key", "osmid", "name", "name_en", "ref", "highway", "oneway",
            "length", "geometry"]
    edges = edges[[c for c in keep if c in edges.columns]].copy()
    edges["oneway"] = edges["oneway"].astype(bool)
    for col in ["osmid", "name", "name_en", "ref", "highway"]:
        # list-valued tags (merged ways) -> first value, as a plain string
        edges[col] = edges[col].apply(
            lambda v: (v[0] if isinstance(v, list) and v else v)
        ).astype("string")
    edges.to_parquet(edges_path)
    print(f"Saved {len(edges):,} edges -> {edges_path.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--incidents-only", action="store_true")
    ap.add_argument("--osm-only", action="store_true")
    ap.add_argument("--refresh-osm", action="store_true")
    args = ap.parse_args(argv)

    if not args.osm_only:
        df = fetch_incidents()
        snap = save_snapshot(df)
        stats = merge_into_archive(df)
        stats.update(
            fetched_rows=len(df),
            fetched_min_time=df.acci_time.min(),
            fetched_max_time=df.acci_time.max(),
            snapshot=str(snap.relative_to(ROOT)).replace("\\", "/"),
        )
        print(json.dumps(stats, indent=2))
        log = ROOT / "data" / "archive" / "collection_log.csv"
        row = pd.DataFrame([{"run_at": datetime.now().strftime("%Y-%m-%d %H:%M"), **stats}])
        row.drop(columns=["snapshot"]).to_csv(log, mode="a", header=not log.exists(), index=False)
    if not args.incidents_only:
        download_osm(refresh=args.refresh_osm)
    return 0


if __name__ == "__main__":
    sys.exit(main())
