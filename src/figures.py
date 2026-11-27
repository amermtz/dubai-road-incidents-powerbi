"""Static figures for the README and memo (report/figures/*.png).

These are quick, reproducible views of the SQL results. The Power BI report
is the main dashboard; these exist so the repo reads well without it.
"""
from __future__ import annotations

import geopandas as gpd
import h3
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from shapely.geometry import Polygon  # noqa: E402

from common import BOUNDARY, FIGURES, RESULTS  # noqa: E402

INK = "#1f2933"
MUTED = "#7b8794"
ACCENT = "#c0392b"
BLUE = "#2f6f9f"

plt.rcParams.update({
    "figure.dpi": 150, "savefig.bbox": "tight", "font.size": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.titleweight": "bold", "axes.titlesize": 10.5, "axes.titlelocation": "left",
})


def _r(name: str) -> pd.DataFrame:
    return pd.read_csv(RESULTS / f"{name}.csv")


def heatmap() -> None:
    d = _r("01_when__hour_by_weekday")
    m = d.pivot(index="weekday_num", columns="hour", values="incidents_per_day")
    labels = d.drop_duplicates("weekday_num").set_index("weekday_num").weekday.str[:3]
    fig, ax = plt.subplots(figsize=(9, 3.2))
    im = ax.imshow(m.values, aspect="auto", cmap="Reds")
    ax.set_yticks(range(len(m.index)), labels.loc[m.index])
    ax.set_xticks(range(0, 24, 2), [f"{h:02d}" for h in range(0, 24, 2)])
    ax.set_xlabel("Hour of day (Dubai time)")
    ax.set_title("Average incidents per hour, by weekday")
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
    cb.set_label("incidents per hour", color=INK)
    fig.savefig(FIGURES / "heatmap_hour_weekday.png")
    plt.close(fig)


def hourly() -> None:
    d = _r("01_when__hourly_profile")
    fig, ax = plt.subplots(figsize=(8, 3))
    colors = [ACCENT if h in {6, 7, 8, 13, 14, 15} else BLUE for h in d.hour]
    ax.bar(d.hour, d.incidents_per_day, color=colors, width=0.8)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("Hour of day (Dubai time)")
    ax.set_ylabel("incidents per hour")
    ax.set_title("Average day: incidents per hour (red = school-run hours)")
    fig.savefig(FIGURES / "hourly_profile.png")
    plt.close(fig)


def daily() -> None:
    d = _r("01_when__daily_trend")
    d["date"] = pd.to_datetime(d.date)
    fig, ax = plt.subplots(figsize=(8, 3))
    ax.plot(d.date, d.incidents, color=BLUE, marker="o", ms=3, label="all incidents")
    ax.plot(d.date, d.crashes, color=ACCENT, marker="o", ms=3, label="collisions")
    wk = d[d.day_type == "Weekend"]
    ax.scatter(wk.date, wk.incidents, s=40, facecolors="none", edgecolors=INK, label="weekend")
    ax.set_ylim(bottom=0)
    ax.set_ylabel("per day")
    ax.set_title("Incidents per day")
    ax.legend(frameon=False, ncol=3, loc="lower left")
    fig.autofmt_xdate()
    fig.savefig(FIGURES / "daily_trend.png")
    plt.close(fig)


def hex_map() -> None:
    d = _r("02_where_hex__hex_all")
    top = _r("02_where_hex__top20_hexagons")
    polys = [Polygon([(lon, lat) for lat, lon in h3.cell_to_boundary(c)]) for c in d.h3_cell]
    g = gpd.GeoDataFrame(d, geometry=polys, crs="EPSG:4326")
    b = gpd.read_file(BOUNDARY)
    fig, ax = plt.subplots(figsize=(7, 6.2))
    b.boundary.plot(ax=ax, color=MUTED, linewidth=0.6)
    g.plot(ax=ax, column="incidents", cmap="Reds", linewidth=0, legend=True,
           legend_kwds={"label": "incidents per hexagon", "shrink": 0.6})
    for _, r in top.head(5).iterrows():
        ax.annotate(f"#{r['rank']}", (r.mean_lon, r.mean_lat), fontsize=7, color=INK,
                    xytext=(4, 4), textcoords="offset points")
    ax.set_xlim(54.95, 55.65)
    ax.set_ylim(24.75, 25.38)
    ax.set_axis_off()
    ax.set_title("Incidents per H3 hexagon (resolution 8), top 5 labelled")
    fig.savefig(FIGURES / "hex_map.png")
    plt.close(fig)


def roads() -> None:
    d = _r("03_where_roads__top20_roads_per_km").head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    ax.barh(d.road_en.fillna(d.road), d.incidents_per_km, color=BLUE)
    for y, (v, n, km) in enumerate(zip(d.incidents_per_km, d.incidents, d.road_km)):
        ax.text(v, y, f"  {v:.1f}  ({n} in {km:.1f} km)", va="center", fontsize=7, color=MUTED)
    ax.set_xlabel("incidents per km of road")
    ax.set_title("Named major roads by incidents per km (>= 2 km, >= 10 incidents)")
    ax.set_xlim(0, d.incidents_per_km.max() * 1.45)
    fig.savefig(FIGURES / "roads_per_km.png")
    plt.close(fig)


def run() -> list[str]:
    FIGURES.mkdir(parents=True, exist_ok=True)
    for f in (heatmap, hourly, daily, hex_map, roads):
        f()
    out = sorted(p.name for p in FIGURES.glob("*.png"))
    print("figures:", out)
    return out


if __name__ == "__main__":
    run()
