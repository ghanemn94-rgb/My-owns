"""Bitcoin-only lab. Spot, long only, no borrowing: weight always in [0, 1], idle cash earns 0.
DESIGN = Binance BTCUSDT 1-minute bars, 2017-08-17..2020-12-31. Everything else is LOCKED until candidates are frozen and committed:
  old = Bitstamp BTCUSD 2012-01..2017-08 (never used by any study in this repo), new = 2021-01..2026-11 (used six times by earlier studies), dec = 2026-12.
A candidate is a module with position(get) -> pd.Series of target weights. get(freq) gives bars ('1min','5min','1h','4h','1D',...) indexed by bar OPEN time (UTC).
The weight at index t is decided at the CLOSE of bar t and executed at the OPEN of the next bar of the same frequency."""
import sys, json, subprocess, pathlib, functools, importlib, numpy as np, pandas as pd, numba as nb
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent; M1 = ROOT / "data" / "raw" / "m1"; sys.path.insert(0, str(ROOT / "scalping"))
COLS = ["o", "h", "l", "c", "v", "n", "tb"]                     # v = quote volume (USD), n = trades, tb = taker-buy quote volume (n, tb are NaN in `old`)
SPAN = {"design": ("2017-08-17", "2020-12-31 23:59"), "new": ("2021-01-01", "2026-11-30 23:59"), "dec": ("2026-12-01", "2026-12-23 23:59"), "old": ("2012-01-01", "2017-08-16 23:59")}
BRIEF, DAILY = .0020, .0015                                      # cost per side: intraday bars / daily bars


def unlocked():
    g = lambda *a: subprocess.run(["git", "-C", str(HERE), *a], capture_output=True, text=True).stdout
    return "FROZEN_BTC.json" in g("ls-files") and not g("status", "--porcelain", "--", "lib.py", "exam.py", "FROZEN_BTC.json", "cands").strip()


@functools.lru_cache(maxsize=4)
def minutes(part="design"):
    if part != "design" and not unlocked(): raise PermissionError(f"'{part}' is LOCKED until FROZEN_BTC.json, lib.py, exam.py and cands/ are committed")
    if part == "old": return pd.read_parquet(ROOT / "data" / "raw" / "btc_bitstamp_1m.parquet")[SPAN["old"][0]:SPAN["old"][1]]
    end = SPAN[part][1]; ms = pd.date_range("2017-08-01", end, freq="MS"); P = []       # new and dec come with all earlier Binance history as warm-up
    for m in ms: a = np.load(M1 / f"BTC_{str(m)[:7]}.npy").astype(np.float64); P.append(pd.DataFrame(a, pd.date_range(m, periods=len(a), freq="min"), COLS))
    d = pd.concat(P)["2017-08-17 04:00":end]; return d


@functools.lru_cache(maxsize=64)
def bars(freq="1h", part="design"):
    d = minutes(part)
    if freq == "1min": r = d.copy()
    else: r = d.resample(freq, label="left", closed="left").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum", "n": "sum", "tb": "sum"})
    c = r["c"].ffill(); e = r["c"].isna(); r["c"] = c
    for k in "ohl": r[k] = r[k].where(~e, c)                       # exchange outage: flat bar at the last price, zero volume
    r[["v", "n", "tb"]] = r[["v", "n", "tb"]].fillna(0.); return r.dropna(subset=["c"])


@nb.njit(cache=True)
def _run(O, C, W, cost):
    T = len(O); cash = 1.; q = 0.; cur = 0.; eq = np.empty(T); tr = 0; to = 0.
    for t in range(T):
        if t > 0 and not np.isnan(W[t - 1]):
            w = min(max(W[t - 1], 0.), 1.)
            if abs(w - cur) > 1e-9:                                # trade only when the TARGET changes; the size is set on equity at this open
                e = cash + q * O[t]; d = w * e / (1 + cost * w) - q * O[t] if w * e > q * O[t] else w * e - q * O[t]
                cash -= d + abs(d) * cost; q += d / O[t]; to += abs(d) / e; tr += 1; cur = w
                if cash < 0: q += cash / O[t] / (1 + cost); cash = 0.
        eq[t] = cash + q * C[t]
    return eq, tr, to


def run(w, freq, part="design", cost=BRIEF):
    """Target weights -> daily net returns (UTC days) for the part's own dates. Extra info in .attrs."""
    b = bars(freq, part)
    if not w.index.equals(b.index): raise ValueError("weights must be indexed by the bars they trade on (a slower signal run on faster bars would be used before its bar closes)")
    w = w.ffill(); eq, tr, to = _run(b["o"].to_numpy(), b["c"].to_numpy(), w.to_numpy(float), cost); s = pd.Series(eq, b.index)
    d = s.resample("1D").last().ffill(); r = (d / d.shift().fillna(1.) - 1)[SPAN[part][0]:SPAN[part][1]]; k = w.shift(1)[SPAN[part][0]:SPAN[part][1]]; r.attrs = dict(changes_per_day=float((w.diff().abs() > 1e-9)[SPAN[part][0]:SPAN[part][1]].sum()) / max(len(r), 1), exposure=float(k.mean())); return r


@nb.njit(cache=True)
def _limit(O, H, L, C, V, bid, tp, sl, hold, cm, ct, thru, tick, acct):
    """Whole-account resting bid. bid/tp/sl/hold at t-1 rule minute t. Entry: post-only at own price, needs a trade-through. Exit: resting sell at +tp (trade-through),
    stop at -sl (market, at the worse of stop and open, assumed BEFORE the target if both touch), or market at the open after `hold` minutes."""
    T = len(O); cash = 1.; q = 0.; ep = tg = st = 0.; et = 0; hd = 0; eq = np.empty(T); eq[0] = 1.; n = 0; g = np.zeros(T)
    for t in range(1, T):
        if q > 0:
            px = 0.; c = ct
            if t - et >= hd: px = O[t]
            elif st > 0 and L[t] <= st: px = min(st, O[t])
            elif H[t] >= max(tg + tick, tg * (1 + thru)): px = tg; c = cm
            if px > 0: cash += q * px * (1 - c); g[n] = px / ep - 1; n += 1; q = 0.
        elif bid[t - 1] > 0 and V[t] > 0:
            b = np.floor(bid[t - 1] / tick + 1e-6) * tick
            if b < C[t - 1] and L[t] <= min(b - tick, b * (1 - thru)):
                s = min(cash, .1 * V[t] / acct * eq[t - 1]); q = s * (1 - cm) / b; cash -= s; ep = b; et = t; hd = hold[t - 1]; tg = np.ceil(b * (1 + tp[t - 1]) / tick - 1e-6) * tick; st = b * (1 - sl[t - 1]) if sl[t - 1] > 0 else 0.
                if st > 0 and C[t] <= st: cash += q * C[t] * (1 - ct); g[n] = C[t] / ep - 1; n += 1; q = 0.
        eq[t] = cash + q * C[t]
    return eq, g[:n]


def run_limit(bid, tp, sl, hold, part="design", cm=BRIEF, ct=BRIEF, thru=.0002, acct=50000.):
    """All arguments are 1-minute pd.Series (or scalars) decided at that minute's close. Returns daily returns; .attrs has trades and gross per trade."""
    b = bars("1min", part); f = lambda x, t=float: (x.reindex(b.index).to_numpy(t) if isinstance(x, pd.Series) else np.full(len(b), x, t)); eq, g = _limit(*(b[k].to_numpy() for k in ("o", "h", "l", "c", "v")), f(bid), f(tp), f(sl), f(hold), cm, ct, thru, .01, acct)
    d = pd.Series(eq, b.index).resample("1D").last(); r = (d / d.shift().fillna(1.) - 1)[SPAN[part][0]:SPAN[part][1]]; r.attrs = dict(trades_per_day=len(g) / len(d), gross_bp=1e4 * float(g.mean()) if len(g) else np.nan, win=float((g > cm + ct).mean()) if len(g) else np.nan); return r


def geo(r): return 100 * np.expm1(np.log1p(r).mean()) if len(r) else np.nan
def dd(r): e = (1 + r).cumprod(); return 100 * (e / e.cummax().clip(lower=1) - 1).min()
def sharpe(r): return float(r.mean() / r.std() * 365**.5) if r.std() > 0 else np.nan
def stats(r): return dict(net_per_day=round(geo(r), 4), max_dd=round(dd(r), 1), sharpe=round(sharpe(r), 2), years={int(y): round(geo(x), 3) for y, x in r.groupby(r.index.year)}, **{k: round(v, 3) for k, v in r.attrs.items()})
def hold_btc(part="design"): return run(pd.Series(1., bars("1D", part).index), "1D", part, DAILY)
def sma50(part="design"): c = bars("1D", part)["c"]; return run((c > c.rolling(50).mean()).astype(float), "1D", part, DAILY)


def prefix_test(position, freqs=("1min", "5min", "15min", "30min", "1h", "4h", "1D"), cuts=("2018-11-20 07:00", "2019-08-05 16:00", "2020-06-10 09:00")):
    """Lookahead check: weights computed from data cut at time T must equal the weights computed from the full design data, for every bar that closed before T."""
    full = position(lambda f: bars(f)); step = full.index.to_series().diff().median()
    for T in map(pd.Timestamp, cuts):
        part = position(lambda f: bars(f)[lambda b: b.index + pd.Timedelta(f if f[0].isdigit() else "1" + f) <= T]); k = part.index[part.index + step <= T]; a, b = full.reindex(k), part.reindex(k)
        if not np.allclose(a.fillna(-1), b.fillna(-1), atol=1e-9): raise AssertionError(f"LOOKAHEAD: weights before {T} change when later data is removed ({(~np.isclose(a.fillna(-1), b.fillna(-1), atol=1e-9)).sum()} bars)")
    return True
