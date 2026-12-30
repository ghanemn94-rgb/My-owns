"""يعيد حساب المحرّك على 2018 حتى اليوم بكود الذراع نفسه.  python -m desk.replay.engine

للاطلاع فقط: القواعد اختيرت بعد رؤية هذه السنوات، فالنتيجة متفائلة. SPUS قبل إطلاقه يُمثَّل بـSPY.
"""
import bisect
import datetime as dt
import sys
from concurrent import futures

from .. import score
from ..arms import engine, rotation
from ..core import NY, UTC, cfg, close_at, shift
from ..data.market import LiveMarket, View, crypto_json

START = dt.date(2018, 1, 1)
API = "https://data-api.binance.vision/api/v3/klines"


class LongMarket(LiveMarket):
    def __init__(self):
        super().__init__(days=(dt.datetime.now(UTC).date() - dt.date(2016, 1, 1)).days)

    def coin_hours(self, coin, start):
        """نفس القراءة على دفعات متوازية."""
        have = self.mem.get(("hours", coin))
        if not have or have[0] > start:
            a, z, step = int(start.timestamp() * 1000), int(dt.datetime.now(UTC).timestamp() * 1000), 1000 * 3600000
            get = lambda t: crypto_json(f"{API}?symbol={coin}USDT&interval=1h&startTime={t}&endTime={t + step - 1}&limit=1000")
            with futures.ThreadPoolExecutor(4) as ex:
                have = self.mem["hours", coin] = (start, {dt.datetime.fromtimestamp(x[0] / 1000, UTC): float(x[1]) for k in ex.map(get, range(a, z, step)) for x in k})
        return have[1]

    def us(self, sym):
        if sym != "SPUS":
            return super().us(sym)
        if "joined" not in self.mem:
            (new, div, split), (old, odiv, _) = super().us("SPUS"), super().us("SPY")
            first = new[0]["d"]
            k = new[0]["c"] / next(b["c"] for b in old if b["d"] == first)
            self.mem["joined"] = ([{**b, "o": b["o"] * k, "c": b["c"] * k} for b in old if b["d"] < first] + new, {d: a * k for d, a in odiv.items() if d < first} | div, split)
        return self.mem["joined"]


class Rows:
    """قرارات في الذاكرة بنفس شكل السجل."""

    def __init__(self, rows):
        self.rows = rows

    def of(self, *types):
        return [r for r in self.rows if r["type"] in types]


def fund_weights(view):
    """{آخر جلسة في الأسبوع: أوزان R1} بنفس دالة R1. قبل بداية ساعات Binance يؤخذ إغلاق اليوم السابق من Yahoo."""
    a, days, d = cfg("arms")["R1"], [], shift(START, -260)
    while close_at(d) <= view.asof:
        days.append(d)
        d = shift(d, 1)
    early = [(dt.date.fromisoformat(b["d"]), b["c"]) for b in view.m.us("BTC-USD")[0]]
    keys, coin = [x for x, _ in early], view.btc_at_close([d for d in days if d > dt.date(2017, 8, 18)])
    px = {rotation.COIN: [coin.get(d) or early[bisect.bisect_left(keys, d) - 1][1] for d in days]}
    for s in a["funds"]:
        at = rotation.carry({x[0]: x[1] for x in view.closes(s)})
        px[s] = [at(d) for d in days]
    n = max(*a["gates"], max(a["lookbacks"]) + 1)
    return {days[i]: rotation.weights({s: c[i - n + 1:i + 1] for s, c in px.items()}) for i in range(n - 1, len(days)) if days[i].isocalendar()[:2] != shift(days[i], 1).isocalendar()[:2]}


def ledger_of(view, hour=3, minute=30):
    """القرار الذي كان سيُختم كل يوم عند hour:minute."""
    funds, rows = fund_weights(view), []
    weeks = sorted(funds)
    for arm in engine.ARMS:
        coins = {c: view.coin(c) for c in cfg("arms")[arm]["coins"]}
        open_ = {c: dict(zip([d for d, _ in r], engine.scores([p for _, p in r]))) for c, r in coins.items()}
        d, end = START, view.asof.date() - dt.timedelta(1)
        while d <= end:
            t = engine.midnight(d + engine.DAY) + dt.timedelta(hours=hour, minutes=minute)
            w = engine.share({c: o[d] for c, o in open_.items()})
            leg = "coins" if w else "funds"
            if not w:
                w = funds[weeks[bisect.bisect_right(weeks, rotation.last_signal(t.astimezone(NY))) - 1]]
            rows.append({"ts": t.isoformat(), "type": "decision", "data": {"arm": arm, "session": str(d), "effective": engine.effective(t).isoformat(), "leg": leg, "weights": w}})
            d += engine.DAY
    return Rows(rows)


def comp(v):
    x = 1.0
    for r in v:
        x *= 1 + r
    return x ** (1 / len(v)) - 1


def main():
    view = View(LongMarket(), dt.datetime.now(UTC))
    led = ledger_of(view)
    for arm in engine.ARMS:
        s = engine.nav_series(led, view, arm)
        m = {k: v for k, v in score.months(s).items() if k[0] >= 2018}
        for a, b in ((2018, 2023), (2024, 2026)):
            v = [x for (y, _), x in sorted(m.items()) if a <= y <= b]
            part = [(d, x) for d, x in s if d and a <= d.year <= b]
            print(f"{arm} {a}-{b}: متوسط {sum(v) / len(v):+.1%} مركّب {comp(v):+.1%} وصل 5٪ {sum(x >= .05 for x in v) / len(v):.0%} خاسر {sum(x < 0 for x in v) / len(v):.0%} أعمق هبوط {engine.drawdown(part)[1]:.0%}")
        print("  السنوات", [f"{(1 + comp(y)) ** len(y) - 1:+.0%}" for z in range(2018, 2027) if (y := [x for (q, _), x in m.items() if q == z])], "أعمق هبوط كامل", f"{engine.drawdown(s)[1]:.0%}")
    return led, view


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
