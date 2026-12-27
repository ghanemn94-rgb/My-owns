"""Forward test for PAXG alone, on prices that did not exist when the rules were fixed (2026-12-27). No orders, no account, no money.

    python3 -m scalper.paxg.forward                       # everything since 2026-12-28
    python3 -m scalper.paxg.forward --from 2026-07-01 --to 2026-11-30   # old months, only to see that it works

Reads the public price files of data.binance.vision (PAXGUSDT coin, XAUUSDT perpetual as the gold price), about 3 MB a month.
Run it whenever you like: the result is always counted from the first day. Rules and pass line: ../research/freeze/FREEZE10.md. Do not change them."""
import argparse, datetime as dt, io, math, os, urllib.error, urllib.request, zipfile
import numpy as np
from . import backtest as bt
from .core import Account, Premium, quotes, gold_open, CENTRAL, HARSH, SELL, BUY

START, JUDGE, WARMUP = "2026-12-28", 182, 14          # first counted day, days before the verdict, days read before the start
RULES = (("60/0", 60., 0.), ("200/0", 200., 0.))      # sell limit and buy limit, bp over fair value
URL = "https://data.binance.vision/data/"; COIN, GOLD = ("spot", "PAXGUSDT"), ("futures/um", "XAUUSDT"); D1 = dt.timedelta(1)


class Real(Account):
    """core.Account with its one defect repaired: a fill can only happen at a price that traded in that minute"""
    def minute(s, t, high, low, qv, tbq, fair, tick, last, sell=SELL, buy=BUY):
        S, B = quotes(fair, tick, sell, buy); rng = max(high - low, tick)
        if s.oz * last > 1 and high >= S + tick - 1e-9:
            p = max(S, low); x = min(s.oz, s.share * tbq * min(1., (high - S) / rng) / p)
            if x > 0: s.oz -= x; s.usd += x * p * (1 - s.fee); s.fills.append((t, "SELL", p, x)); return
        if s.usd > 1 and low <= B - tick + 1e-9:
            p = min(B, high); u = min(s.usd, s.share * (qv - tbq) * min(1., (B - low) / rng))
            if u > 0: s.usd -= u; s.oz += u / p * (1 - s.fee); s.fills.append((t, "BUY", p, u / p))


def fetch(market, name, span, stamp, folder):
    """one price file as an array t o h l c volume quote-volume trades taker-buy-quote (t = open time, UTC ms); None if it is not published"""
    n = f"{name}-1m-{stamp}.zip"; path = os.path.join(folder, market.replace("/", "_") + "_" + n)
    if not os.path.exists(path):
        try: b = urllib.request.urlopen(f"{URL}{market}/{span}/klines/{name}/1m/{n}", timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            raise
        zipfile.ZipFile(io.BytesIO(b)).testzip()
        with open(path + ".part", "wb") as f: f.write(b)
        os.replace(path + ".part", path)
    z = zipfile.ZipFile(path); rows = [r.split(",") for r in z.read(z.namelist()[0]).decode().splitlines() if r[:1].isdigit()]
    a = np.array([[float(r[i]) for i in (0, 1, 2, 3, 4, 5, 7, 8, 10)] for r in rows])
    if a[0, 0] > 1e14: a[:, 0] //= 1000               # coin files count in microseconds
    return a


def load(src, a, b, folder):
    """minutes of days a..b; whole months where they are published, else day by day, up to the first day that is missing"""
    out, d = [], a
    while d <= b:
        m = (d.replace(day=1) + dt.timedelta(32)).replace(day=1); x = fetch(*src, "monthly", f"{d:%Y-%m}", folder) if m <= dt.datetime.now(dt.timezone.utc).date() else None
        if x is not None: out.append(x); d = m; continue
        x = fetch(*src, "daily", f"{d}", folder)
        if x is None: break
        out.append(x); d += D1
    if not out: return np.empty((0, 9)), a - D1
    lo, hi = (int(dt.datetime(v.year, v.month, v.day, tzinfo=dt.timezone.utc).timestamp() * 1000) for v in (a, min(d, b + D1)))
    x = np.concatenate(out); return x[(x[:, 0] >= lo) & (x[:, 0] < hi)], min(d - D1, b)


def grid(coin, gold):
    t0 = int(coin[0, 0]); n = int((coin[-1, 0] - t0) // bt.MIN) + 1; g = {"t": t0 + np.arange(n) * bt.MIN}
    def put(x, col, fill): v = np.full(n, fill); k = ((x[:, 0] - t0) // bt.MIN).astype(int); q = (k >= 0) & (k < n); v[k[q]] = x[q, col]; return v
    for k, c in (("h", 2), ("l", 3), ("c", 4)): g[k] = put(coin, c, np.nan)
    for k, c in (("qv", 6), ("n", 7), ("tbq", 8)): g[k] = put(coin, c, 0.)
    g["gold"] = put(gold[gold[:, 7] > 0], 4, np.nan); return g


def fair_values(g):
    """gold is the perpetual, live day and night; the slow premium learns only while world gold is open"""
    p, X, P, F, slot = Premium(), None, None, [], {}
    for t, c, n, x in zip(g["t"].tolist(), g["c"].tolist(), g["n"].tolist(), g["gold"].tolist()):
        if n > 0: P = c
        if x == x:
            X = x; k = t // 900000
            if k not in slot: slot[k] = gold_open(k * 900000)
            if n > 0 and slot[k]: p.add(math.log(c / x))
        F.append(p.fair(X) or math.nan)
    return np.array(F)


def test(g, start):
    """-> {(rule, "normal" | "careful"): result of backtest.run}. careful = 15 % of the volume, 10 bp fee, orders one minute older"""
    old, bt.Account = bt.Account, Real
    try: F = fair_values(g); return {(n, w): bt.run(None, None, start, sell=s, buy=b, lag=l, g=g, F=F, **k) for n, s, b in RULES for w, l, k in (("normal", 1, CENTRAL), ("careful", 2, HARSH))}
    finally: bt.Account = old


def numbers(x, n=None):
    """of the first n days, or of all"""
    r, h = x["r"][:n], x["hold"][:n]; e = np.log1p(r) - np.log1p(h); f = lambda z: 100 * (np.cumprod(1 + z) / np.maximum.accumulate(np.r_[1, np.cumprod(1 + z)])[1:] - 1).min()
    t = lambda z: z.mean() / z.std(ddof=1) * len(z) ** .5 if len(z) > 2 and z.std() > 1e-9 else 0.
    return dict(days=len(r), mean=100 * r.mean(), hold=100 * h.mean(), extra=100 * e.mean(), t_extra=t(e), t_mean=t(r), total=100 * (np.prod(1 + r) - 1), total_hold=100 * (np.prod(1 + h) - 1), fall=f(r), fall_hold=f(h), fills=len(x["fills"]))


def verdict(s):
    """s = numbers(careful result, JUDGE): only the first 182 days count, so nobody can wait for a lucky moment"""
    if s["days"] < JUDGE: return f"مبكر على الحكم، باقي {JUDGE - s['days']} يوم"
    if s["mean"] >= .30 and s["t_mean"] > 2 and s["extra"] > 0: return "وصلت 0.3% يوميًا"
    if s["extra"] > 0 and s["t_extra"] > 2: return "أفضل من المسك، ولم تصل 0.3%"
    return "لم تنجح"


def main():
    p = argparse.ArgumentParser(description="PAXG forward test on public prices. No orders."); day = dt.date.fromisoformat
    p.add_argument("--from", dest="a", type=day, default=day(START)); p.add_argument("--to", dest="b", type=day); p.add_argument("--data", default=os.path.join(os.path.expanduser("~"), ".cache", "paxg_forward"))
    o = p.parse_args(); os.makedirs(o.data, exist_ok=True); b = o.b or dt.datetime.now(dt.timezone.utc).date() - D1
    if b < o.a: return print(f"الاختبار يبدأ {o.a}. لا يوجد يوم مكتمل بعد، شغّله لاحقًا.")
    w = o.a - dt.timedelta(WARMUP); (c, c1), (x, x1) = load(COIN, w, b, o.data), load(GOLD, w, b, o.data); b = min(c1, x1)
    if b < o.a: return print("ملفات الأسعار لهذه الأيام لم تُنشر بعد، شغّله لاحقًا.")
    end = int(dt.datetime(b.year, b.month, b.day, tzinfo=dt.timezone.utc).timestamp() * 1000) + bt.DAY; g = grid(c[c[:, 0] < end], x)
    print(f"PAXG | {o.a} -> {b}" + ("" if o.a == day(START) else "   (تجربة تشغيل على أيام أخرى، وليست الاختبار الرسمي)"))
    for (n, k), r in test(g, str(o.a)).items():
        s = numbers(r)
        if n == RULES[0][0] and k == "normal": print(f"hold    | {s['hold']:+.3f} %/day | total {s['total_hold']:+.1f} % | fall {s['fall_hold']:.1f} %")
        print(f"{n:6s} {k:8s} | {s['mean']:+.3f} %/day | total {s['total']:+.1f} % | fall {s['fall']:.1f} % | vs hold {s['extra']:+.3f} (t {s['t_extra']:+.1f}) | fills {s['fills']}" + (f" | {verdict(numbers(r, JUDGE))}" if k == "careful" and o.a == day(START) else ""))


if __name__ == "__main__": main()
