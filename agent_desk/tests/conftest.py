import datetime as dt
import pathlib
import random
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from desk.core import UTC, is_session  # noqa: E402


class FakeMarket:
    """سوق مصنوع: مسارات ثابتة البذرة، ويعرف «المستقبل» حتى نختبر أن View يخفيه."""

    def __init__(self, symbols, start=dt.date(2025, 6, 2), end=dt.date(2027, 4, 30)):
        days = [start + dt.timedelta(i) for i in range((end - start).days)]
        self.data, self.cal = {}, [d for d in days if is_session(d)]
        for s in symbols:
            r, p, bars = random.Random(s), 100.0, []
            for d in self.cal:
                o = p * (1 + r.gauss(0, 0.006))
                p = o * (1 + r.gauss(0.0005, 0.015))
                bars.append({"d": d.isoformat(), "o": o, "c": p, "v": 5e6})
            self.data[s] = (bars, {}, {})
        r, p, self.days = random.Random("btc"), 50000.0, []
        for d in days:
            p *= 1 + r.gauss(0.0005, 0.03)
            self.days.append((d, p))
        self.other, self.mv = dict(self.days), {d: 0.95 for d in days}

    def us(self, s):
        return self.data[s]

    def btc_days(self):
        return self.days

    def btc_second_source(self):
        return self.other

    def btc_hour_open(self, when):
        return dict(self.days)[when.date() - dt.timedelta(1)] * 1.001

    def btc_hours(self, start):
        """سعر ثابت طوال اليوم، وقفزة 50% بعد آخر إغلاق أمريكي حتى ينكشف من يقرأ إغلاق 00:00 UTC."""
        return {dt.datetime.combine(d, dt.time(h), UTC): p * (1.5 if h > 21 else 1) for d, p in self.days for h in range(24)}

    def mvrv(self):
        return self.mv


HALAL = [f"H{i:02d}" for i in range(40)] + ["SPUS", "GLD"]
OTHER = [f"X{i:02d}" for i in range(20)]


@pytest.fixture
def market():
    return FakeMarket(HALAL + OTHER)


@pytest.fixture
def table():
    kind = lambda s: "etf" if s in ("SPUS", "GLD") else "stock"
    return {s: {"symbol": s, "name": s, "type": kind(s), "status": "HALAL" if s in HALAL else "NOT_HALAL", "checked": "2026-12-30"} for s in HALAL + OTHER}


def utc(*a):
    return dt.datetime(*a, tzinfo=UTC)
