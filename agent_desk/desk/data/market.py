"""الأسعار كما كانت معروفة لحظة معيّنة. View يرفض أي سعر من المستقبل بدل أن يعيده."""
import datetime as dt
import urllib.error
import urllib.parse

from ..core import NY, PRIVATE, UTC, DeskError, canonical, cfg, close_at, day, open_at, shift
from . import net

import json


class LookaheadError(DeskError):
    pass


def crypto_json(url):
    try:
        return net.get_json(url)
    except (OSError, ValueError) as e:
        raise DeskError(f"تعذر المصدر {url.split('/')[2]}: {type(e).__name__}") from None


def fill_close(r, k):
    """المصدر يترك إغلاق آخر جلسة فارغاً لساعات، بينما سعر 16:00 الرسمي منشور في meta. يُستخدم فقط إن كان وقته بعد الإغلاق فعلاً."""
    m, t = r.get("meta", {}), (r.get("timestamp") or [None])[-1]
    if t and k["close"][-1] is None and m.get("regularMarketPrice") and m.get("regularMarketTime"):
        d, at = dt.datetime.fromtimestamp(t, NY).date(), dt.datetime.fromtimestamp(m["regularMarketTime"], NY)
        if at.date() == d and at >= close_at(d):
            k["close"][-1] = m["regularMarketPrice"]


class LiveMarket:
    """المصادر العامة. تخزين مؤقت يومي في private/cache."""

    def __init__(self, cache=True, days=560):
        self.mem, self.cache, self.days = {}, cache, days

    def us(self, sym):
        """[{d,o,c,v}], توزيعات {تاريخ: مبلغ}, تجزئات {تاريخ: نسبة}. الأسعار معدّلة للتجزئة فقط."""
        if sym in self.mem:
            return self.mem[sym]
        now = dt.datetime.now(UTC)
        f = PRIVATE / "cache" / f"{now:%Y%m%d%H}-{self.days}-{sym}.json"
        if self.cache and f.exists():
            raw = json.loads(f.read_text())
        else:
            q = urllib.parse.quote(sym.replace(".", "-"))
            p1 = int((now - dt.timedelta(self.days)).timestamp())
            url = f"https://query2.finance.yahoo.com/v8/finance/chart/{q}?period1={p1}&period2={int(now.timestamp()) + 86400}&interval=1d&events=div,splits"
            to_day = lambda t: dt.datetime.fromtimestamp(int(t), NY).date().isoformat()
            try:
                r = net.get_json(url)["chart"]["result"][0]
                k, ev = r["indicators"]["quote"][0], r.get("events", {})
                fill_close(r, k)
                raw = {
                    "bars": [{"d": to_day(t), "o": o, "c": c, "v": v or 0} for t, o, c, v in zip(r["timestamp"], k["open"], k["close"], k["volume"]) if o and c],
                    "div": {to_day(x["date"]): x["amount"] for x in ev.get("dividends", {}).values()},
                    "split": {to_day(x["date"]): x["numerator"] / x["denominator"] for x in ev.get("splits", {}).values()},
                }
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise DeskError(f"{sym}: {e}") from None
                raw = {"bars": [], "div": {}, "split": {}}          # رمز غير موجود: بلا أسعار، لا عطل
            except (OSError, KeyError, IndexError, TypeError, ValueError) as e:
                raise DeskError(f"تعذر سعر {sym}: {type(e).__name__}") from None
            if self.cache:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(canonical(raw))
        out = self.mem[sym] = raw["bars"], raw["div"], raw["split"]
        return out

    def coin_days(self, coin):
        """[(يوم UTC، إغلاق Binance)] للأيام المكتملة، آخر 1000 يوم أو أكثر إن طلب المكتب تاريخاً أطول."""
        if ("days", coin) not in self.mem:
            url, out = f"https://data-api.binance.vision/api/v3/klines?symbol={coin}USDT&interval=1d&limit=1000", []
            now = dt.datetime.now(UTC).timestamp() * 1000
            t = int(now - max(999, self.days) * 86400000)
            while True:
                k = crypto_json(f"{url}&startTime={t}")
                out += [(dt.datetime.fromtimestamp(x[0] / 1000, UTC).date(), float(x[4])) for x in k if x[6] < now]
                if len(k) < 1000:
                    break
                t = k[-1][0] + 86400000
            self.mem["days", coin] = out
        return self.mem["days", coin]

    def coin_second_source(self, coin):
        if ("second", coin) not in self.mem:
            r = crypto_json(f"https://api.exchange.coinbase.com/products/{coin}-USD/candles?granularity=86400")
            self.mem["second", coin] = {dt.datetime.fromtimestamp(x[0], UTC).date(): float(x[4]) for x in r}
        return self.mem["second", coin]

    def btc_days(self):
        return self.coin_days("BTC")

    def btc_second_source(self):
        return self.coin_second_source("BTC")

    def btc_hour_open(self, when):
        t = int(when.timestamp() * 1000)
        k = crypto_json(f"https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&startTime={t}&limit=1")
        return float(k[0][1]) if k and k[0][0] == t else None

    def btc_hours(self, start):
        return self.coin_hours("BTC", start)

    def coin_hours(self, coin, start):
        """{وقت بداية الساعة: سعر افتتاحها} من start حتى الآن."""
        have = self.mem.get(("hours", coin))
        if not have or have[0] > start:
            t, out = int(start.timestamp() * 1000), {}
            while True:
                k = crypto_json(f"https://data-api.binance.vision/api/v3/klines?symbol={coin}USDT&interval=1h&startTime={t}&limit=1000")
                out |= {dt.datetime.fromtimestamp(x[0] / 1000, UTC): float(x[1]) for x in k}
                if len(k) < 1000:
                    break
                t = k[-1][0] + 3600000
            have = self.mem["hours", coin] = (start, out)
        return have[1]

    def mvrv(self):
        a = (dt.datetime.now(UTC) - dt.timedelta(60)).date()
        r = crypto_json(f"https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=CapMVRVCur&frequency=1d&page_size=100&start_time={a}")
        return {day(x["time"]): float(x["CapMVRVCur"]) for x in r["data"]}


class View:
    """نافذة على السوق مقطوعة عند asof."""

    def __init__(self, market, asof):
        self.m, self.asof, self.seen = market, asof.astimezone(UTC), None

    def _mark(self, t):
        t = t.astimezone(UTC)
        if t > self.asof:
            raise LookaheadError(f"محاولة قراءة سعر من {t} بينما القرار عند {self.asof}")
        self.seen = max(self.seen or t, t)

    def closes(self, sym, n=None):
        """إغلاقات الجلسات المكتملة، معدّلة للتوزيعات والتجزئة المعروفة وقتها."""
        bars, div, split = self.m.us(sym)
        rows = [b for b in bars if close_at(day(b["d"])) <= self.asof]
        if not rows:
            return []
        self._mark(close_at(day(rows[-1]["d"])))
        later = 1.0                                   # تجزئة لاحقة لا تغيّر العوائد، لكنها تغيّر مستوى السعر
        for d, x in split.items():
            if open_at(day(d)) > self.asof:
                later *= x
        out, adj = [], 1.0
        for i in range(len(rows) - 1, -1, -1):
            b = rows[i]
            out.append((day(b["d"]), b["c"] * later * adj, b["v"] * b["c"], b["c"] * later))
            if b["d"] in div and i:
                adj *= 1 - div[b["d"]] / rows[i - 1]["c"]
        out.reverse()
        return out[-n:] if n else out

    def last_session(self):
        """آخر جلسة أغلقت قبل asof."""
        d = shift(self.asof.astimezone(NY).date(), 0)
        while close_at(d) > self.asof:
            d = shift(d, -1)
        return d

    def fresh(self, sym):
        """هل عندنا إغلاق آخر جلسة فعلاً؟"""
        c = self.closes(sym, 1)
        return bool(c) and c[-1][0] == self.last_session()

    def last(self, sym):
        """آخر إغلاق غير معدّل للتوزيعات، لتقييم المركز وحساب الكمية."""
        c = self.closes(sym)
        return c[-1][3] if c else None

    def open(self, sym, d):
        t = open_at(d)
        self._mark(t + dt.timedelta(minutes=15))
        bars, _, split = self.m.us(sym)
        later = 1.0
        for s, x in split.items():
            if open_at(day(s)) > self.asof:
                later *= x
        for b in bars:
            if b["d"] == d.isoformat():
                return b["o"] * later
        return None

    def actions(self, sym, after, until):
        """توزيعات وتجزئات تاريخ استحقاقها ضمن (after, until] ومعروفة عند asof."""
        _, div, split = self.m.us(sym)
        out = []
        for d in sorted({*div, *split}):
            if after < day(d) <= until and open_at(day(d)) <= self.asof:
                self._mark(open_at(day(d)))
                if d in split:
                    out.append(("split", day(d), split[d]))
                if d in div:
                    later = 1.0
                    for s, x in split.items():
                        if open_at(day(s)) > self.asof:
                            later *= x
                    out.append(("dividend", day(d), div[d] * later))
        return out

    def btc(self, n=None):
        rows = [(d, c) for d, c in self.m.btc_days() if dt.datetime.combine(d + dt.timedelta(1), dt.time(), UTC) <= self.asof]
        if rows:
            self._mark(dt.datetime.combine(rows[-1][0] + dt.timedelta(1), dt.time(), UTC))
        return rows[-n:] if n else rows

    def btc_agrees(self):
        """هل المصدر الثاني يوافق آخر إغلاق؟ (الفرق، هل ضمن الحد)"""
        d, c = self.btc(1)[0]
        other = self.m.btc_second_source().get(d)
        if other is None:
            return None, False
        gap = abs(other / c - 1)
        return gap, gap <= cfg("rules")["data"]["crypto_max_source_gap"]

    def coin(self, coin):
        """إغلاقات 00:00 UTC المكتملة لأي عملة."""
        rows = [(d, c) for d, c in self.m.coin_days(coin) if dt.datetime.combine(d + dt.timedelta(1), dt.time(), UTC) <= self.asof]
        if rows:
            self._mark(dt.datetime.combine(rows[-1][0] + dt.timedelta(1), dt.time(), UTC))
        return rows

    def coin_agrees(self, coin):
        """هل Coinbase يوافق آخر إغلاق؟ سعر Binance بالـUSDT، فيُحوَّل إلى الدولار أولاً حتى لا يُحسب ابتعاد USDT عن الدولار خطأً في السعر."""
        d, c = self.coin(coin)[-1]
        other, usdt = self.m.coin_second_source(coin).get(d), self.m.coin_second_source("USDT").get(d)
        gap = None if other is None or usdt is None else abs(other / (c * usdt) - 1)
        return gap, gap is not None and gap <= cfg("rules")["data"]["crypto_max_source_gap"]

    def coin_hours(self, coin, start):
        """{ساعة: سعر افتتاحها} لما بدأ قبل asof فقط."""
        return {t: p for t, p in self.m.coin_hours(coin, start).items() if t <= self.asof}

    def btc_hour_open(self, when):
        self._mark(when)
        return self.m.btc_hour_open(when)

    def btc_at_close(self, days):
        """{جلسة: سعر البيتكوين لحظة إغلاقها}. توقف المنصة حتى 24 ساعة يأخذ آخر سعر قبله."""
        out = {}
        if days:
            hours = self.m.btc_hours(close_at(min(days)).astimezone(UTC) - dt.timedelta(1))
        for d in days:
            t = close_at(d).astimezone(UTC)
            self._mark(t)
            out[d] = next((hours[x] for k in range(25) if (x := t - dt.timedelta(hours=k)) in hours), None)
        return out

    def mvrv(self):
        """آخر قراءة مكتملة قبل يوم القرار."""
        rows = {d: v for d, v in self.m.mvrv().items() if d < self.asof.date()}
        return max(rows.items()) if rows else None
