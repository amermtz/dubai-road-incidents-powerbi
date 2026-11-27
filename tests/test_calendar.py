from datetime import date

import pandas as pd
import pytest

from calendar_data import (MAGHRIB_OFFSET_MIN, MAGHRIB_TOLERANCE_MIN,
                           PRESS_MAGHRIB_2026, build_maghrib)
from enrich import calendar_table
from suntimes import maghrib_local, sunset_local


def test_sunset_is_plausible_for_dubai():
    # Dubai sunset ranges from about 17:30 (late Nov) to about 19:15 (late Jun)
    assert sunset_local(date(2026, 11, 27)).strftime("%H:%M") < "17:40"
    assert sunset_local(date(2026, 6, 21)).strftime("%H:%M") > "19:05"


def test_maghrib_matches_published_ramadan_2026_times():
    for ds, published in PRESS_MAGHRIB_2026.items():
        calc = maghrib_local(date.fromisoformat(ds), MAGHRIB_OFFSET_MIN)
        p = pd.Timestamp(f"{ds} {published}")
        assert abs((pd.Timestamp(calc) - p).total_seconds()) / 60 <= MAGHRIB_TOLERANCE_MIN, ds


def test_maghrib_table_covers_every_day():
    m = build_maghrib()
    d = pd.to_datetime(m.date)
    assert (d.diff().dropna().dt.days == 1).all()
    assert d.min() <= pd.Timestamp("2026-11-01") and d.max() >= pd.Timestamp("2027-12-31")


@pytest.mark.parametrize("day,expected", [
    (date(2026, 11, 10), "School day"),                    # Tuesday in term 1
    (date(2026, 11, 14), "Weekend"),                       # Saturday
    (date(2026, 12, 2), "Public holiday"),                 # National Day
    (date(2026, 12, 16), "Working day, school holiday"),   # winter break
    (date(2026, 10, 13), "Working day, school holiday"),   # mid-term break
])
def test_day_type(day, expected):
    cal = calendar_table(pd.Series([day]))
    assert cal.day_type.iloc[0] == expected


def test_ramadan_flag():
    cal = calendar_table(pd.Series([date(2027, 2, 20), date(2027, 4, 20)]))
    assert cal.is_ramadan.tolist() == [True, False]
