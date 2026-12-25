"""Night stocks with free Yahoo prices.   python -m scalper.night names   renews the list of candidates (once a month is enough)"""
import csv, datetime as dt, io, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from . import night_core as C, us_core as U, yahoo as Y

HERE = os.path.dirname(__file__); NAMES = os.path.join(HERE, "night_names.txt"); CACHE = os.path.join(HERE, "night_history.npz"); LOG = os.path.join(HERE, "night_log")
READY = 376                                             # minutes after 09:30 (15:46): the bar that ends at 15:45 is complete
BARS = 75                                               # five-minute bars that count: 09:30 .. 15:45
SPREAD = (2e-4, 1e-4)                                   # paper cost of buying before the bell and of selling in the opening auction, before commission
EDGE = 12e-4                                            # gain of a night before costs that may be counted on: half of the 24 bp measured in the past
LIST = "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt"


def many(symbols, interval, rng, workers=8):
    """Yahoo answers of many symbols; a symbol that fails is left out"""
    def one(s):
        try: return Y.fetch(s.replace(".", "-"), interval, rng, 3)
        except Exception: return None
    with ThreadPoolExecutor(workers) as ex: return {s: r for s, r in zip(symbols, ex.map(one, symbols)) if r and r.get("timestamp")}


def daily(raw):
    """-> {day: (open, close, volume)}"""
    q = raw["indicators"]["quote"][0]; return {Y.ny(t).date(): (o, c, v or 0) for t, o, c, v in zip(raw["timestamp"], q["open"], q["close"], q["volume"]) if o and c}


def table(H, days, symbols):
    """dict of daily() -> open, close, dollar volume shaped (days, symbols)"""
    A = np.full((3, len(days), len(symbols)), np.nan); ix = {d: i for i, d in enumerate(days)}
    for j, s in enumerate(symbols):
        for d, (o, c, v) in H.get(s, {}).items():
            if d in ix: A[:, ix[d], j] = o, c, c*v
    return A


def history(today, sessions=360):
    """daily open, close and dollar volume of every candidate for the sessions before `today`. Kept in a file, so only the first call of a day downloads"""
    if os.path.exists(CACHE):
        with np.load(CACHE) as z:
            if str(z["today"]) == str(today): return z["days"], z["symbols"], z["A"]
    names = ["SPY"]+open(NAMES).read().split(); H = {s: daily(r) for s, r in many(names, "1d", "2y").items()}
    if "SPY" not in H or len(H) < .8*len(names): raise RuntimeError("Yahoo did not send enough daily prices, try again")
    days = sorted(d for d in H["SPY"] if d < today)[-sessions:]; symbols = [s for s in names if s in H]; A = table(H, days, symbols); np.savez_compressed(CACHE, today=str(today), days=np.array(days, "datetime64[D]"), symbols=np.array(symbols), A=A)
    return np.array(days, "datetime64[D]"), np.array(symbols), A


def latest(raw, now):
    """last price and the bar it belongs to"""
    _, a, n = Y.cube(raw, now, True); c = U.fill(a)["c"][-1]; return float(c[n[-1]-1]), int(n[-1]-1)


def pools(A):
    """typical dollar volume (median of the 21 sessions before each day, one more row than A: today), its rank, and the mask of stocks that may be ranked"""
    _, c, dv = A; add = lambda x: np.vstack([x, np.full(x.shape[1], np.nan)]); adv = np.full(add(dv).shape, np.nan)
    for d in range(15, len(adv)): x = dv[max(0, d-21):d]; g = np.isfinite(x).sum(0) >= 15; adv[d, g] = np.nanmedian(x[:, g], 0)
    order = np.argsort(np.argsort(-np.nan_to_num(adv, nan=-1), 1, kind="stable"), 1, kind="stable")+1
    age = np.cumsum(np.isfinite(add(c)), 0); return adv, order, (C.lag(add(c), 1) > 5) & (age >= 60)


def scores(A, today, spy):
    """A: open, close, dollar volume before today. today: (7, stocks) open, 10:00, 13:00, 15:00, 15:45, high, low, and dollars traded in row 7. spy: open, close (before today), open and 15:45 price today.
    -> expected extra overnight return (NaN outside the pool) and the rank by volume, both for today"""
    o, c, _ = A; adv, order, fine = pools(A); O = np.vstack([o, today[0]]); L = np.vstack([c, np.full(c.shape[1], np.nan)]); pc = C.lag(L, 1); night, day = O/pc-1, L/O-1; night = np.where(night > 2, np.nan, night)
    pool = (order <= C.POOL) & fine & (C.volatility(night, day) > .004); pool[-1] &= np.isfinite(today[4]); last = lambda x: np.vstack([np.full(o.shape, np.nan), x]); t = {k: last(today[i]) for i, k in enumerate(("open", "p10", "p13", "p15", "now", "high", "low"))}
    with np.errstate(all="ignore"): volume = last(today[7])/adv
    X = C.stock_facts(night, day, t, volume, pool, 1)[-1]; so, sc, so1, sn1 = spy; M = C.market_facts(np.r_[so, so1], np.r_[sc, np.nan], np.r_[np.full(len(so), np.nan), sn1], t["now"]/pc-1, pool)[-1]
    with np.load(C.MODEL) as z: m = {k: z[k] for k in z.files}
    g = np.nonzero(pool[-1])[0]; s = np.full(o.shape[1], np.nan); s[g] = C.predict(m, np.column_stack([X[g], np.tile(M, (len(g), 1))])) if len(g) else np.nan; return s, order[-1]


def path(raw, day, now=None):
    """today's 8 numbers of one stock from its 5-minute bars up to 15:45; None when a bar around 15:45 is missing"""
    days, a, _ = Y.cube(raw, now)
    if day not in days: return None
    i = days.index(day); a = {k: v[i:i+1] for k, v in a.items()}
    if not np.isfinite(a["c"][0, BARS-6:BARS]).any(): return None
    dv = np.nansum(a["c"][0, :BARS]*a["v"][0, :BARS]); a = U.fill(a); c = a["c"][0]; return a["o"][0, 0], c[5], c[41], c[65], c[BARS-1], np.nanmax(a["h"][0, :BARS]), np.nanmin(a["l"][0, :BARS]), dv


def first_trade(symbol, bought, now):
    """first price of the session after `bought` = (day, price paid), as a multiple of the price paid; None when that session has not started.
    Only splits that Yahoo lists are taken out: guessing them from the size of the jump would hide a crash"""
    raw = Y.fetch(symbol.replace(".", "-"), "5m", "1mo"); days, a, _ = Y.cube(raw, now, True); day, paid = bought; names = [str(d) for d in days]
    if day not in names or names.index(day)+1 >= len(names): return None
    k = np.prod([x["numerator"]/x["denominator"] for x in raw.get("events", {}).get("splits", {}).values() if str(Y.ny(x["date"]).date()) > day and x["date"] <= now.timestamp()]); return float(U.fill(a)["o"][names.index(day)+1, 0]*k/paid)


def fee(money, price, plan):
    """commission of one order in dollars. plan: (dollars a share, minimum dollars an order, percent of the amount)"""
    return max(plan[0]*money/price, plan[1])+plan[2]/100*money


def shares(capital, price, plan):
    """shares of the money for tonight: 10 stocks (18 % .. 2 %), or 5 stocks with 20 % each when that saves more than 0.02 % in commissions. [] when the commissions eat the gain that may be counted on.
    price: prices of the 10 best stocks. -> (shares, expected gain of the night after all costs)"""
    best = []
    for w in (C.WEIGHTS, np.full(C.K//2, 2/C.K)): best.append((w, EDGE-sum(SPREAD)-2*sum(fee(x*capital, p, plan) for x, p in zip(w, price))/capital))
    w, gain = best[int(best[1][1]-best[0][1] > 2e-4)]; return (w.tolist() if gain > 0 else []), float(gain)


def picks(now, capital=1e6, plan=(0, 0, 0)):
    """[(symbol, share of the money, last price, number of its 5-minute bar)] for tonight; [] on half days, before 15:46, and when the commissions are too high for this capital"""
    day = now.date(); minute = now.hour*60+now.minute-570
    if not Y.is_session(day) or Y.close_minute(day) < 390 or minute < READY: return []
    days, sym, A = history(day); _, order, fine = pools(A); want = [s for s, r, f in zip(sym, order[-1], fine[-1]) if s != "SPY" and r <= C.POOL+1 and f]; raw = many(["SPY"]+want, "5m", "1d"); T = np.full((8, len(sym)), np.nan)
    for j, s in enumerate(sym):
        p = path(raw[s], day, now) if s in raw else None
        if p: T[:, j] = p
    j = list(sym).index("SPY"); keep = np.arange(len(sym)) != j
    if not np.isfinite(T[4, j]) or np.isfinite(T[4, keep]).sum() < .9*len(want): raise RuntimeError("Yahoo did not send enough prices of today, try again")
    s, order = scores(A[:, :, keep], T[:, keep], (A[0, :, j], A[1, :, j], T[0, j], T[4, j])); s = np.where(order <= C.TOP, s, -np.inf); s = np.where(np.isfinite(s), s, -np.inf); n = sym[keep]; b = C.pick(s)
    os.makedirs(LOG, exist_ok=True); np.savez_compressed(os.path.join(LOG, f"{day}.npz"), symbols=sym, today=T)          # Yahoo keeps 5-minute bars for 60 days; a later refit needs these numbers
    if not np.isfinite(s[b]).all(): return []
    last = [latest(raw[n[i]], now) for i in b]; return [(str(n[i]), w, *x) for i, w, x in zip(b, shares(capital, [x[0] for x in last], plan)[0], last)]


def listed():
    """every listed US stock without funds, warrants, units, preferreds and test issues"""
    text = urllib.request.urlopen(urllib.request.Request(LIST, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode(); bad = ("warrant", "right", "unit", "preferred", "notes", "acquisition")
    return [r["Symbol"] for r in csv.DictReader(io.StringIO(text), delimiter="|") if r["Nasdaq Traded"] == "Y" and r["ETF"] == "N" and r["Test Issue"] == "N" and r["Symbol"].replace(".", "").isalpha() and not any(w in r["Security Name"].lower() for w in bad)]


def renew(size=500):
    """write the `size` most traded stocks of the last month to NAMES"""
    H = {s: daily(r) for s, r in many(listed(), "1d", "1mo").items()}; v = {s: np.mean([c*x for _, c, x in h.values()]) for s, h in H.items() if h}; top = sorted(v, key=v.get, reverse=True)[:size]
    if len(v) < 3000: raise RuntimeError("Yahoo did not send enough prices, the old list is kept")
    with open(NAMES, "w") as f: f.write("\n".join(top)+"\n")
    if os.path.exists(CACHE): os.remove(CACHE)
    print(f"{len(top)} stocks written, from {top[0]} to {top[-1]}")


if __name__ == "__main__":
    if sys.argv[1:] == ["names"]: renew()
    else: print(__doc__)
