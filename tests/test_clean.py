import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from clean import clean
from common import ARCHIVE, CATEGORY_MAP


def _raw(rows):
    return pd.DataFrame(rows, columns=["acci_id", "acci_name", "acci_y", "acci_x",
                                       "acci_time", "load_timestamp"]).astype(str)


def test_cleaning_rules_and_log():
    cat = "صدم حاجز - بسيط"
    raw = _raw([
        (1, cat, 25.20, 55.27, "2026-11-10 08:00:00", "2026-11-10 16:00:00"),
        (1, cat, 25.20, 55.27, "2026-11-10 08:00:00", "2026-11-10 16:00:00"),  # exact dup
        (2, cat, 55.30, 25.10, "2026-11-10 09:00:00", "2026-11-10 17:00:00"),  # swapped
        (3, cat, 25.40, 56.20, "2026-11-10 10:00:00", "2026-11-10 18:00:00"),  # outside box
        (4, cat, "x", 55.27, "2026-11-10 11:00:00", "2026-11-10 19:00:00"),    # bad coord
    ])
    boundary = gpd.GeoDataFrame(geometry=[box(55.0, 24.9, 55.6, 25.35)], crs="EPSG:4326")
    cats = pd.read_csv(CATEGORY_MAP, encoding="utf-8")
    df, log = clean(raw, boundary, cats)

    assert sorted(df.incident_id) == [1, 2]
    swapped = df.set_index("incident_id").loc[2]
    assert swapped.lat == 25.10 and swapped.lon == 55.30 and swapped.coords_swapped
    by_rule = log.set_index("rule").rows_affected
    assert by_rule["exact duplicate rows"] == 1
    assert by_rule["unparseable time or coordinates"] == 1
    assert by_rule["latitude/longitude swapped -> swapped back"] == 1
    assert by_rule["outside Emirate of Dubai boundary (OSM)"] == 1
    assert str(df.incident_time.dt.tz) == "Asia/Dubai"
    assert (df.category_en == "Hit a barrier (minor)").all()


def test_every_archive_category_is_mapped():
    raw = pd.read_csv(ARCHIVE, dtype=str, encoding="utf-8")
    cats = pd.read_csv(CATEGORY_MAP, encoding="utf-8")
    assert set(raw.acci_name) <= set(cats.category_ar)


def test_category_map_is_consistent():
    cats = pd.read_csv(CATEGORY_MAP, encoding="utf-8")
    assert cats.category_ar.is_unique
    assert set(cats.severity) <= {"Minor", "Severe", "Unspecified"}
    assert set(cats.type_group) <= {"Collision", "Breakdown", "Violation", "Road hazard", "Other"}
    sev = cats.set_index("category_ar").severity
    for ar, s in sev.items():
        if ar.endswith("- بليغ"):
            assert s == "Severe", ar
        elif ar.endswith("- بسيط"):
            assert s == "Minor", ar
    assert (cats.is_crash == (cats.type_group == "Collision")).all()


def test_placeholder_coordinate_is_dropped():
    cat = "صدم حاجز - بسيط"
    rows = [(100 + i, cat, 54.94729546, 25.07575813, f"2026-11-10 0{i % 10}:00:00",
             "2026-11-10 20:00:00") for i in range(12)]
    rows.append((1, cat, 25.20, 55.27, "2026-11-10 08:00:00", "2026-11-10 16:00:00"))
    boundary = gpd.GeoDataFrame(geometry=[box(54.8, 24.9, 55.6, 25.35)], crs="EPSG:4326")
    cats = pd.read_csv(CATEGORY_MAP, encoding="utf-8")
    df, log = clean(_raw(rows), boundary, cats)
    assert df.incident_id.tolist() == [1]
    placeholder = log[log.rule.str.startswith("placeholder")].iloc[0]
    assert placeholder.rows_affected == 12
