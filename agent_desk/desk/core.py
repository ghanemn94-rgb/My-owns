"""أدوات مشتركة: المسارات، الإعدادات، الوقت، وتقويم بورصة نيويورك."""
import datetime as dt
import functools
import hashlib
import json
import pathlib
import tomllib
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
PRIVATE = ROOT / "private"
NY, RIYADH, UTC = ZoneInfo("America/New_York"), ZoneInfo("Asia/Riyadh"), dt.UTC


class DeskError(RuntimeError):
    """خطأ يوقف التشغيل بدل أن يمر بصمت."""


@functools.lru_cache
def cfg(name):
    return tomllib.loads((ROOT / "config" / f"{name}.toml").read_text(encoding="utf-8"))


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def day(x):
    return x if isinstance(x, dt.date) and not isinstance(x, dt.datetime) else dt.date.fromisoformat(str(x)[:10])


# ---- NYSE. نمط holidays() منقول من scalper/yahoo.py (بحث سابق)
@functools.lru_cache
def holidays(y):
    def nth(m, w, n):
        first = dt.date(y, m, 1)
        return first + dt.timedelta((w - first.weekday()) % 7 + 7 * (n - 1))

    a, b, c = y % 19, y // 100, y % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    e = h + k - 7 * ((a + 11 * h + 22 * k) // 451) + 114
    easter = dt.date(y, e // 31, e % 31 + 1)
    may31 = dt.date(y, 5, 31)
    out = {nth(1, 0, 3), nth(2, 0, 3), easter - dt.timedelta(2), may31 - dt.timedelta(may31.weekday()), nth(9, 0, 1), nth(11, 3, 4)}
    for d in [dt.date(y, 1, 1), dt.date(y, 7, 4), dt.date(y, 12, 25)] + ([dt.date(y, 6, 19)] if y >= 2022 else []):
        if d.weekday() == 6:
            out.add(d + dt.timedelta(1))
        elif d.weekday() == 5:
            if d.month != 1:                       # السبت 1 يناير لا يُعوَّض
                out.add(d - dt.timedelta(1))
        else:
            out.add(d)
    return frozenset(out)


def is_session(d):
    return d.weekday() < 5 and d not in holidays(d.year)


def shift(d, n):
    """الجلسة رقم n بعد d (سالب = قبل). shift(d, 0) = d إن كانت جلسة، وإلا الجلسة التالية."""
    if n == 0:
        while not is_session(d):
            d += dt.timedelta(1)
        return d
    step = 1 if n > 0 else -1
    while n:
        d += dt.timedelta(step)
        if is_session(d):
            n -= step
    return d


def sessions_between(a, b):
    """عدد الجلسات بعد a وحتى b شاملة."""
    n, d = 0, a
    while d < b:
        d += dt.timedelta(1)
        n += is_session(d)
    return n


def open_at(d):
    return dt.datetime.combine(d, dt.time(9, 30), NY)


def close_at(d):
    friday_after = d.month == 11 and d.weekday() == 4 and 23 <= d.day <= 29
    eve = ((d.month, d.day) == (12, 24) and d.weekday() < 5) or ((d.month, d.day) == (7, 3) and d.weekday() < 4)
    return dt.datetime.combine(d, dt.time(13 if friday_after or eve else 16), NY)


def first_session_of_month(d):
    return is_session(d) and shift(d, -1).month != d.month
