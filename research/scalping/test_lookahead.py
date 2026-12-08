"""Look-ahead test: no signal may depend on prices that come after it.

  python test_lookahead.py CACHE_CRYPTO CACHE_STOCKS [--cuts 25]

For many random cut-off bars T, every bar AFTER T is replaced (a price jump, a different random
walk, random volume). Each strategy is recomputed on the altered data; its entry signals, exit
signals and the stop / target levels at entry bars up to and including T must be identical.
Deliberately leaky control rules go through the same harness and must be caught, which shows the
test can detect the errors it is looking for. Adapted from the independent audit of this code.
"""
import os
import sys
import tempfile

import numpy as np

import run_stocks as rs
import strategies_crypto as sc
import strategies_stocks as ss
from engine import Market, rmax, shift

KEYS = ("ts", "o", "h", "l", "c", "v", "tb")


def eqnan(a, b):
    return (a == b) | (np.isnan(a) & np.isnan(b))


def path(n, rng):
    return np.exp(rng.normal(0, 0.015) + np.cumsum(rng.normal(0, 0.003, n)))


def spec_diff(A, B, T):
    """Name of the first field that differs at bars <= T, or None."""
    s = slice(0, T + 1)
    ea = np.asarray(A["entry"])[s]
    if not np.array_equal(ea, np.asarray(B["entry"])[s]):
        return "entry"
    for k in ("stop", "target"):
        if (A[k] is None) != (B[k] is None):
            return k
        if A[k] is not None and not eqnan(A[k][s][ea], B[k][s][ea]).all():
            return k
    if (A["exit"] is None) != (B["exit"] is None):
        return "exit"
    if A["exit"] is not None and not np.array_equal(np.asarray(A["exit"])[s], np.asarray(B["exit"])[s]):
        return "exit"
    return None


# ----------------------------------------------------------------------------- leaky controls
def leaky_pdh(m, tf, k):  # today's high used as the "previous-day high"
    i, g = sc.Ind(m, tf), sc._day_grid(m)
    pdh = g["h"].max(1)[i.day] * 0.999
    return sc.spec(m, tf, (i.c > pdh) & (shift(i.c) <= pdh), stop=i.c - k * i.atr(), hold=1440)


def leaky_orb(m):  # range high taken over the whole session
    g = sc._day_grid(m)
    rh = g["h"][:, 810:1290].max(1) * 0.999
    mod2 = np.arange(1440)[None, :]
    return dict(entry=((mod2 >= 869) & (g["c"] > rh[:, None])).ravel(), stop=None, target=None, exit=None, max_hold=480)


def leaky_channel(m, tf, n):  # channel includes the next bar
    i = sc.Ind(m, tf)
    return sc.spec(m, tf, i.c > np.roll(rmax(i.h, n), -1) * 0.9995, hold=1440)


def leaky_first_minute(m, tf):  # signal placed on the bar's first minute instead of its close
    i = sc.Ind(m, tf)
    out = np.zeros(m.n, bool)
    out[m.bars(tf)["idx"] - (tf - 1)] = i.c > i.hh(20)
    return dict(entry=out, stop=None, target=None, exit=None, max_hold=60)


def leaky_stop(m, tf, n):  # next bar's ATR in the stop level
    i = sc.Ind(m, tf)
    return sc.spec(m, tf, i.c > i.hh(n), stop=i.c - 2.0 * np.roll(i.atr(), -1), hold=1440)


LEAKY = {"LEAKY same-day high as previous-day high": (leaky_pdh, [dict(tf=5, k=2.0)]), "LEAKY full-session range": (leaky_orb, [{}]),
         "LEAKY next-bar channel": (leaky_channel, [dict(tf=15, n=20)]), "LEAKY signal on first minute": (leaky_first_minute, [dict(tf=15)]),
         "LEAKY next-bar ATR in stop": (leaky_stop, [dict(tf=15, n=20)])}


# ----------------------------------------------------------------------------- crypto
def crypto(cache, sym, start, days, cuts, seed, tmp):
    d = np.load(f"{cache}/{sym}.npz")
    a = int(np.searchsorted(d["ts"], np.datetime64(start, "s").astype(np.int64)))
    base = {k: d[k][a:a + days * 1440].copy() for k in KEYS}

    def market(arr):
        p = os.path.join(tmp, "m.npz")
        np.savez(p, **arr)
        return Market(p)

    rules = {k: (v[0], v[1]) for k, v in {**sc.STRATEGIES, **sc.PAXG_ONLY}.items()}
    rules.update(LEAKY)
    mA = market(base)
    A = {(n, pi): fn(mA, **p) for n, (fn, params) in rules.items() for pi, p in enumerate(params)}
    rng = np.random.default_rng(seed)
    flagged = {n: 0 for n in rules}
    for T in np.sort(rng.integers(int(days * 0.6) * 1440, days * 1440 - 10, cuts)):
        T = int(T)
        alt = {k: v.copy() for k, v in base.items()}
        n_after = len(base["ts"]) - (T + 1)
        f = path(n_after, rng)
        for k in "ohlc":
            alt[k][T + 1:] *= f
        alt["v"][T + 1:] = alt["v"][T + 1:] * rng.lognormal(0, 1.5, n_after) + rng.random(n_after)
        alt["tb"][T + 1:] = alt["v"][T + 1:] * rng.random(n_after)
        mB = market(alt)
        for n, (fn, params) in rules.items():
            flagged[n] += any(spec_diff(A[(n, pi)], fn(mB, **p), T) for pi, p in enumerate(params))
    return flagged


# ----------------------------------------------------------------------------- stocks
def leaky_stock_close(s, spy):  # today's closing price used during the day
    return dict(entry=s.sig(s.C5 < s.dclose[:, None] * 0.999), stop=None, target=None, exit=None, max_hold=ss.M, score=s.rvol5)


def leaky_stock_score(s, spy):  # ranking score uses the whole day's volume
    return dict(entry=s.sig((ss.K == 6) & (s.C5 > s.O5)), stop=None, target=None, exit=None, max_hold=ss.M, score=s.V.sum(1))


STOCK_LEAKY = {"LEAKY today's close used intraday": (leaky_stock_close, [{}], "5m"), "LEAKY full-day volume as score": (leaky_stock_score, [{}], "5m")}


def stocks(cache, names, days, cuts, seed):
    raw = {n: np.load(f"{cache}/{n}.npz") for n in names + ["SPY"]}
    common = sorted(set.intersection(*[set(r["days"]) for r in raw.values()]))[-days:]

    def cut(r):
        keep = np.isin(r["days"], common)
        return {k: r[k][keep].copy() for k in ("days", "o", "h", "l", "c", "v")}

    base = {n: cut(r) for n, r in raw.items()}
    D = len(common)

    def syms(data):
        return {n: ss.Sym(n, v, np.ones(D, bool)) for n, v in data.items()}

    sA = syms(base)
    rules = {**ss.STRATEGIES, **STOCK_LEAKY}
    A = {(name, pi, n): fn(sA[n], sA["SPY"], **p) for name, (fn, params, _) in rules.items()
         for pi, p in enumerate(params) for n in names}
    rng = np.random.default_rng(seed)
    flagged = {name: 0 for name in rules}
    for T in np.sort(rng.integers(int(D * 0.6) * ss.M, D * ss.M - 10, cuts)):
        T = int(T)
        alt = {}
        for n, v in base.items():
            w = {k: (x.copy() if k != "days" else x) for k, x in v.items()}
            n_after = D * ss.M - (T + 1)
            f = path(n_after, rng)
            for k in "ohlc":
                flat = w[k].reshape(-1)
                flat[T + 1:] *= f
            w["v"].reshape(-1)[T + 1:] *= rng.lognormal(0, 1.5, n_after)
            alt[n] = w
        sB = syms(alt)
        day_T = T // ss.M
        for name, (fn, params, _) in rules.items():
            bad = False
            for pi, p in enumerate(params):
                for n in names:
                    a, b = A[(name, pi, n)], fn(sB[n], sB["SPY"], **p)
                    bad |= spec_diff(a, b, T) is not None
                    # the ranking score must be known by the time of the entry it ranks
                    sa, sb = np.asarray(a["score"], float), np.asarray(b["score"], float)
                    known = np.arange(D) < day_T
                    known[day_T] = bool(np.asarray(a["entry"])[day_T * ss.M:T + 1].any())
                    bad |= not eqnan(sa[known], sb[known]).all()
            flagged[name] += bad
    return flagged


if __name__ == "__main__":
    ccache, scache = sys.argv[1:3]
    cuts = int(sys.argv[sys.argv.index("--cuts") + 1]) if "--cuts" in sys.argv else 60
    ok = True


    def report(label, fl):
        real = {n: v for n, v in fl.items() if not n.startswith("LEAKY")}
        leaky = {n: v for n, v in fl.items() if n.startswith("LEAKY")}
        print(f"{label}: {len(real)} strategies, {cuts} cuts: changes before the cut in {sum(v > 0 for v in real.values())} strategies"
              f" {[n for n, v in real.items() if v]}; leaky controls caught {sum(v > 0 for v in leaky.values())}/{len(leaky)}")
        return sum(real.values()) == 0 and all(v > 0 for v in leaky.values())


    with tempfile.TemporaryDirectory() as tmp:
        for sym, start, seed in (("BTCUSDT", "2024-03-01", 1), ("PAXGUSDT", "2025-09-01", 2)):
            ok &= report(sym, crypto(ccache, sym, start, 40, cuts, seed, tmp))
    ok &= report("stocks (" + ", ".join(rs.UNIVERSE[:4]) + ")", stocks(scache, rs.UNIVERSE[:4], 60, cuts, 3))
    print("PASSED" if ok else "FAILED")
    sys.exit(0 if ok else 1)
