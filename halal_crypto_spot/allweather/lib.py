"""All-weather Bitcoin: a different way of trading for every phase of the market. Spot, long only, no borrowing: weight in [0, 1], idle cash earns 0.
CLOCK: 5-minute bars, indexed by OPEN time (UTC). A weight at index t is decided at the CLOSE of 5-minute bar t and traded at the OPEN of the next 5-minute bar.
COST per side: 0.20% of the value traded (BRIEF), whatever the order type. LADDER shows the same rule at lower fees; it is information, never the headline.
DESIGN data = 2012-01-01..2020-12-31. 2021 onwards is LOCKED until FROZEN_ALLWEATHER.json, lib.py, exam.py, phases.py, commanders/ and plays/ are committed.

phases.py            label(D) -> pd.Series of phase names (str) on the 4h clock, known at each 4h bar's close.
plays/<name>.py      play(D, P) -> pd.DataFrame on D.bars('5min').index, one column per variant, values = target weight in [0, 1]. P = phase labels on the 5-minute clock.
commanders/<name>.py weights(D) -> pd.Series on the 5-minute clock: the whole system, one way of deciding which play acts in which phase."""
import subprocess, pathlib, functools, numpy as np, pandas as pd, numba as nb
HERE = pathlib.Path(__file__).resolve().parent; RAW = HERE.parent / "data" / "raw"; BRIEF, DAILY = .0020, .0015; LADDER = (0., .0002, .0005, .0010, .0020, .0040); FIVE = pd.Timedelta("5min")
LOCKED_FILES = ("lib.py", "exam.py", "phases.py", "commanders", "plays", "FROZEN_ALLWEATHER.json")


def unlocked():
    g = lambda *a: subprocess.run(["git", "-C", str(HERE), *a], capture_output=True, text=True).stdout
    return "FROZEN_ALLWEATHER.json" in g("ls-files") and not g("status", "--porcelain", "--", *LOCKED_FILES).strip()


@functools.lru_cache(maxsize=32)
def _raw(name, part):
    if part != "design" and not unlocked(): raise PermissionError("2021 onwards is LOCKED until the system is frozen and committed")
    d = pd.read_parquet(RAW / "brain" / f"design_{name}.parquet" if part == "design" else RAW / "_locked" / f"{part}_{name}.parquet")
    if name == "5m": assert (np.diff(d.index.to_numpy()) == np.timedelta64(5, "m")).all() and d[["o", "h", "l", "c"]].notna().all().all(), "holes in the 5-minute bars would silently switch the system off for 20 days"
    return d


def _td(freq): return pd.Timedelta(freq if freq[0].isdigit() else "1" + freq)


class Data:
    """All information available up to time `cut` (exclusive end of the last closed bar)."""
    def __init__(self, part="design", cut=None): self.part, self.cut, self._b = part, None if cut is None else pd.Timestamp(cut), {}

    def bars(self, freq="5min"):
        """o,h,l,c,v bars by open time; only bars that are already closed. v is in US dollars; it drops about 15-20 times at 2017-08-17 when the source changes from Bitstamp to Binance."""
        if freq not in self._b:
            d = _raw("5m", self.part); d = d if self.cut is None else d[:self.cut - FIVE]
            r = d if freq == "5min" else d.resample(freq, label="left", closed="left").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"})
            self._b[freq] = r[r.index + _td(freq) <= d.index[-1] + FIVE]
        return self._b[freq].copy()

    def feed(self, name, freq="4h"):
        """Latest outside information usable at each bar's close: chain, fear, wiki, eurusd, realyield, vix, spx."""
        f = _raw(name, self.part); f = f if self.cut is None else f[:self.cut]; i = self.bars(freq).index; r = f.reindex(i + _td(freq), method="ffill"); r.index = i; return r


class Shift:
    """The same data seen by a trader whose clock is `hours` behind: every 4-hour bar, day and week starts `hours` later. Times come out moved back by `hours`, but row t is still the same real 5-minute bar, so results can be put back on D's index row by row."""
    def __init__(self, D, hours): self.D, self.off, self._b = D, pd.Timedelta(hours=hours), {}
    def bars(self, freq="5min"):
        if freq not in self._b:
            d = self.D.bars("5min"); d.index = d.index - self.off; r = d if freq == "5min" else d.resample(freq, label="left", closed="left").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}); self._b[freq] = r[r.index + _td(freq) <= d.index[-1] + FIVE]
        return self._b[freq].copy()
    def feed(self, name, freq="4h"):
        f = _raw(name, self.D.part); f = f if self.D.cut is None else f[:self.D.cut]; i = self.bars(freq).index; r = f.reindex(i + self.off + _td(freq), method="ffill"); r.index = i; return r


def to5(s, freq, D):
    """A signal computed from closed bars of `freq` (indexed by open time) -> 5-minute clock. It appears at the last 5-minute bar of that bar, i.e. when the bar closes."""
    s = s.copy(); s.index = s.index + _td(freq) - FIVE; return s.reindex(D.bars("5min").index, method="ffill")


def phase5(D): import phases; return to5(phases.label(D), "4h", D).fillna("warmup")      # phase names on the 5-minute clock, each known when its 4h bar has closed
def plays(D, names=None): import importlib; P = phase5(D); return pd.concat([importlib.import_module("plays." + n).play(D, P).add_prefix(n + ".") for n in (names or sorted(p.stem for p in (HERE / "plays").glob("*.py")))], axis=1)


@nb.njit(cache=True)
def _run(O, C, W, cost):
    T = len(O); cash = 1.; q = 0.; cur = 0.; eq = np.empty(T); to = np.zeros(T)
    for t in range(T):
        if t > 0 and not np.isnan(W[t - 1]):
            w = min(max(W[t - 1], 0.), 1.)
            if abs(w - cur) > 1e-9:                                # trade only when the target changes
                e = cash + q * O[t]; d = w * e - q * O[t]
                d = d / (1 + cost * w) if d > 0 else d / (1 - cost * w)
                d = min(max(d, -q * O[t]), cash / (1 + cost)); cash -= d + abs(d) * cost; q += d / O[t]; to[t] = abs(d) / e; cur = w
        eq[t] = cash + q * C[t]
    return eq, to


def equity(w, D, cost=BRIEF): b = D.bars("5min"); assert w.index.equals(b.index), "weights must sit on the 5-minute bars"; return pd.DataFrame(np.column_stack(_run(b["o"].to_numpy(), b["c"].to_numpy(), w.astype(float).ffill().fillna(0.).to_numpy(), cost)), b.index, ["eq", "to"])


def run(w, D, cost=BRIEF):
    """Target weights on the 5-minute clock -> net daily returns. run.turnover = share of the account traded per day (one side), run.exposure = average weight per day, run.trades = weight changes per day."""
    x = equity(w, D, cost); d = x["eq"].resample("1D").last(); run.turnover = x["to"].resample("1D").sum(); run.trades = (x["to"] > 0).resample("1D").sum(); run.exposure = w.astype(float).ffill().fillna(0.).shift(1).fillna(0.).resample("1D").mean(); return d / d.shift().fillna(1.) - 1


def geo(r): return 100 * np.expm1(np.log1p(r).mean()) if len(r) else np.nan
def dd(r): e = (1 + r).cumprod(); return 100 * (e / e.cummax().clip(lower=1) - 1).min()
def sharpe(r): return float(r.mean() / r.std() * 365**.5) if r.std() > 0 else np.nan
def stats(r, a="2014", b="2020"): x = r[a:b]; return dict(net=round(float(geo(x)), 4), dd=round(float(dd(x)), 1), sharpe=round(sharpe(x), 2), years={int(y): round(float(geo(v)), 3) for y, v in x.groupby(x.index.year)})


def by_phase(w, D, P, cost=BRIEF, a="2014", b="2020"):
    """Where the money was made. For each phase: share of time, % per day earned WHILE in the phase, % per day it adds to the whole account, and what holding Bitcoin earned in it. P = phase on the 5-minute clock; the bar's result belongs to the phase known before the bar."""
    r = np.log(equity(w, D, cost)["eq"]).diff().fillna(0.)[a:b]; h = np.log(D.bars("5min")["c"]).diff().fillna(0.)[a:b]; p = P.shift(1).reindex(r.index); n = len(r) / 288; g = p.groupby(p).size() / 288
    return pd.DataFrame({"share": g / n, "in_phase": 100 * np.expm1(r.groupby(p).sum() / g), "adds": 100 * r.groupby(p).sum() / n, "hold_in_phase": 100 * np.expm1(h.groupby(p).sum() / g)}).round(4)


def run_worst(w, D, cost=BRIEF):
    """The same, but every purchase is filled at the highest and every sale at the lowest price of the next 5-minute bar."""
    b = D.bars("5min"); x = w.astype(float).ffill().fillna(0.); up = x.diff().shift(1).fillna(0.).to_numpy() > 0; d = pd.Series(_run(np.where(up, b["h"], b["l"]), b["c"].to_numpy(), x.to_numpy(), cost)[0], b.index).resample("1D").last(); return d / d.shift().fillna(1.) - 1


def ladder(w, D, a="2014", b="2020"): return {f"{100 * c:.2f}%": round(float(geo(run(w, D, c)[a:b])), 4) for c in LADDER}
def hold(D): return run(pd.Series(1., D.bars("5min").index), D)
def sma50_w(D): c = D.bars("1D")["c"]; return to5((c > c.rolling(50).mean()).astype(float), "1D", D)
def sma50(D): return run(sma50_w(D), D, DAILY)


def prefix_test(f, cuts=("2014-06-10 13:35", "2016-11-01 00:00", "2018-02-06 14:20", "2019-06-27 00:05", "2020-03-13 02:00")):
    """f(D) -> Series/DataFrame on any clock. Everything decided before a cut must be identical when the later data does not exist."""
    full = pd.DataFrame(f(Data()))
    for T in map(pd.Timestamp, cuts):
        p = pd.DataFrame(f(Data(cut=T))); a = full.reindex(p.index)
        for c in p:
            x, y = a[c], p[c]; bad = (x.fillna(-9) - y.fillna(-9)).abs() > 1e-6 if pd.api.types.is_numeric_dtype(y) else x.fillna("-") != y.fillna("-")
            if bad.any(): raise AssertionError(f"LOOKAHEAD at cut {T}: {int(bad.sum())} rows differ in {c}, first {p.index[int(np.argmax(bad.to_numpy()))]}")
    return True
