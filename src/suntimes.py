"""Sunset / Maghrib times for Dubai, from the NOAA solar position equations.

No external prayer-time library is needed. Maghrib is taken as astronomical
sunset (sun's upper limb at the horizon, -0.833 deg for refraction) plus a
fixed precautionary offset, rounded to the minute. The offset and the result
are checked against published Dubai timetables in
``data/calendar/maghrib_verification.csv`` (see ``src/calendar_data.py``).
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta

DUBAI_LAT = 25.2048
DUBAI_LON = 55.2708
UTC_OFFSET_H = 4  # Gulf Standard Time, no daylight saving


def _julian_day(d: date) -> float:
    return datetime(d.year, d.month, d.day).toordinal() + 1721424.5


def sunset_utc_minutes(d: date, lat: float = DUBAI_LAT, lon: float = DUBAI_LON,
                       zenith: float = 90.833) -> float:
    """Minutes after 00:00 UTC of sunset on date ``d`` (NOAA algorithm,
    two iterations so the solar position is taken near sunset itself)."""
    t_utc = 12 * 60 - 4 * lon  # first guess: solar noon
    for _ in range(3):
        jd = _julian_day(d) + t_utc / 1440.0
        jc = (jd - 2451545.0) / 36525.0
        l0 = (280.46646 + jc * (36000.76983 + jc * 0.0003032)) % 360
        m = 357.52911 + jc * (35999.05029 - 0.0001537 * jc)
        e = 0.016708634 - jc * (0.000042037 + 0.0000001267 * jc)
        c = (math.sin(math.radians(m)) * (1.914602 - jc * (0.004817 + 0.000014 * jc))
             + math.sin(math.radians(2 * m)) * (0.019993 - 0.000101 * jc)
             + math.sin(math.radians(3 * m)) * 0.000289)
        true_long = l0 + c
        omega = 125.04 - 1934.136 * jc
        app_long = true_long - 0.00569 - 0.00478 * math.sin(math.radians(omega))
        mean_obliq = 23 + (26 + (21.448 - jc * (46.815 + jc * (0.00059 - jc * 0.001813))) / 60) / 60
        obliq = mean_obliq + 0.00256 * math.cos(math.radians(omega))
        decl = math.degrees(math.asin(math.sin(math.radians(obliq)) * math.sin(math.radians(app_long))))
        y = math.tan(math.radians(obliq / 2)) ** 2
        eqtime = 4 * math.degrees(
            y * math.sin(2 * math.radians(l0))
            - 2 * e * math.sin(math.radians(m))
            + 4 * e * y * math.sin(math.radians(m)) * math.cos(2 * math.radians(l0))
            - 0.5 * y * y * math.sin(4 * math.radians(l0))
            - 1.25 * e * e * math.sin(2 * math.radians(m))
        )
        cos_ha = (math.cos(math.radians(zenith)) / (math.cos(math.radians(lat)) * math.cos(math.radians(decl)))
                  - math.tan(math.radians(lat)) * math.tan(math.radians(decl)))
        ha = math.degrees(math.acos(cos_ha))
        t_utc = 720 - 4 * (lon - ha) - eqtime
    return t_utc


def sunset_local(d: date) -> datetime:
    mins = sunset_utc_minutes(d) + UTC_OFFSET_H * 60
    return datetime(d.year, d.month, d.day) + timedelta(minutes=mins)


def maghrib_local(d: date, offset_min: int = 0) -> datetime:
    """Maghrib in Dubai local time, rounded to the nearest minute."""
    t = sunset_local(d) + timedelta(minutes=offset_min)
    return (t + timedelta(seconds=30)).replace(second=0, microsecond=0)
