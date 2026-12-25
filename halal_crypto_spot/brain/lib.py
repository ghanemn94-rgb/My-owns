"""One Bitcoin account, many strategies, one learning 'brain'. Spot, long only, no borrowing: weight in [0, 1], idle cash earns 0.
Everything is decided on a common 4-hour clock (UTC 00,04,...,20). The weight at index t is decided at the CLOSE of 4h bar t (time t+4h) and traded at the OPEN of the next 4h bar.
Cost per side: 0.20% (BRIEF). A system whose weight only ever changes at the 20:00 bar (= 00:00 UTC close) may use 0.15% (DAILY).
DESIGN data = 2012-01-01..2020-12-31. 2021 onwards is LOCKED until FROZEN_BRAIN.json, lib.py, exam.py, feeds.py, experts/ and brains/ are committed.

Expert module (experts/<name>.py):  experts(D) -> pd.DataFrame, index = D.bars('4h').index, one column per expert, values = target weight in [0, 1], NaN = 'no opinion yet' (warm-up / no data).
Brain module  (brains/<name>.py):   weights(D, E) -> pd.Series on the same index; E = all experts side by side (build it with lib.all_experts(D)). DECIDE = '4h' or '1D'.
D = Data(): D.bars(freq) price bars o,h,l,c,v indexed by OPEN time. D.feed(name, freq) = latest outside information known at each bar's CLOSE, aligned to D.bars(freq)."""
import subprocess, pathlib, functools, importlib, numpy as np, pandas as pd, numba as nb
HERE = pathlib.Path(__file__).resolve().parent; RAW = HERE.parent / "data" / "raw" / "brain"; BRIEF, DAILY = .0020, .0015; FEEDS = ("chain", "fear", "wiki", "eurusd", "realyield", "vix", "spx")


def unlocked():
    g = lambda *a: subprocess.run(["git", "-C", str(HERE), *a], capture_output=True, text=True).stdout
    return "FROZEN_BRAIN.json" in g("ls-files") and not g("status", "--porcelain", "--", "lib.py", "exam.py", "feeds.py", "FROZEN_BRAIN.json", "experts", "brains").strip()


@functools.lru_cache(maxsize=32)
def _raw(name, part):
    if part != "design" and not unlocked(): raise PermissionError("2021 onwards is LOCKED until the system is frozen and committed")
    return pd.read_parquet(RAW / f"{part}_{name}.parquet")


class Data:
    """All information available up to time `cut` (exclusive end of the last closed bar)."""
    def __init__(self, part="design", cut=None): self.part, self.cut, self._b = part, None if cut is None else pd.Timestamp(cut), {}

    def bars(self, freq="4h"):
        if freq not in self._b:
            d = _raw("5m", self.part); d = d if self.cut is None else d[:self.cut - pd.Timedelta("5min")]
            r = d if freq == "5min" else d.resample(freq, label="left", closed="left").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}); end = d.index[-1] + pd.Timedelta("5min")
            self._b[freq] = r[r.index + pd.Timedelta(freq if freq[0].isdigit() else "1" + freq) <= end]      # closed bars only
        return self._b[freq].copy()

    def feed(self, name, freq="4h"):
        f = _raw(name, self.part); f = f if self.cut is None else f[:self.cut]; i = self.bars(freq).index; close = i + pd.Timedelta(freq if freq[0].isdigit() else "1" + freq); r = f.reindex(close, method="ffill"); r.index = i; return r


def experts_of(name, D): x = importlib.import_module("experts." + name).experts(D); assert x.index.equals(D.bars("4h").index) and ((x >= -1e-9) & (x <= 1 + 1e-9) | x.isna()).all().all(), name; return x.add_prefix(name + ".")
def all_experts(D, names=None): return pd.concat([experts_of(n, D) for n in (names or sorted(p.stem for p in (HERE / "experts").glob("*.py")))], axis=1)


@nb.njit(cache=True)
def _run(O, C, W, cost):
    T = len(O); cash = 1.; q = 0.; cur = 0.; eq = np.empty(T); to = np.zeros(T)
    for t in range(T):
        if t > 0 and not np.isnan(W[t - 1]):
            w = min(max(W[t - 1], 0.), 1.)
            if abs(w - cur) > 1e-9:                                # trade only when the target changes
                e = cash + q * O[t]; d = w * e - q * O[t]
                if d > 0: d = d / (1 + cost * w)
                else: d = d / (1 - cost * w)
                d = min(max(d, -q * O[t]), cash / (1 + cost)); cash -= d + abs(d) * cost; q += d / O[t]; to[t] = abs(d) / e; cur = w
        eq[t] = cash + q * C[t]
    return eq, to


def run(w, D, cost=BRIEF):
    """Target weights on the 4h clock -> daily net returns. .attrs: turnover per day (share of the account traded, one side) and average exposure."""
    b = D.bars("4h"); assert w.index.equals(b.index), "weights must sit on the 4h bars"; w = w.astype(float).ffill().fillna(0.)
    if cost == DAILY: ch = w.diff().abs() > 1e-9; assert (w.index.hour[ch] == 20).all(), "0.15% is only for once-a-day decisions at 00:00 UTC"
    eq, to = _run(b["o"].to_numpy(), b["c"].to_numpy(), w.to_numpy(), cost); d = pd.Series(eq, b.index).resample("1D").last(); r = d / d.shift().fillna(1.) - 1
    r.attrs = {}; run.turnover = pd.Series(to, b.index).resample("1D").sum(); run.exposure = w.shift(1).fillna(0.).resample("1D").mean(); return r


def gross(E, D):
    """Return of each expert over 4h bar t if held with the weight decided at t-1 (open to next open), before cost. Row t is fully known only at the open of bar t+1, i.e. at the close of bar t."""
    b = D.bars("4h"); nxt = b["o"].shift(-1); nxt.iloc[-1] = b["c"].iloc[-1]; r = nxt / b["o"] - 1; return E.shift(1).mul(r, axis=0)


def geo(r): return 100 * np.expm1(np.log1p(r).mean()) if len(r) else np.nan
def dd(r): e = (1 + r).cumprod(); return 100 * (e / e.cummax().clip(lower=1) - 1).min()
def sharpe(r): return float(r.mean() / r.std() * 365**.5) if r.std() > 0 else np.nan
def stats(r, a="2014", b="2020"): x = r[a:b]; return dict(net=round(float(geo(x)), 4), dd=round(float(dd(x)), 1), sharpe=round(sharpe(x), 2), years={int(y): round(float(geo(v)), 3) for y, v in x.groupby(x.index.year)})
def hold(D): return run(pd.Series(1., D.bars("4h").index), D, BRIEF)
def daily_to_4h(s, D): return s.set_axis(s.index + pd.Timedelta("20h")).reindex(D.bars("4h").index).ffill()      # a signal from closed daily bar d becomes known at d 24:00 = close of the 20:00 bar
def sma50(D): c = D.bars("1D")["c"]; return run(daily_to_4h((c > c.rolling(50).mean()).astype(float), D), D, DAILY)


def prefix_test(f, cuts=("2015-03-10 08:00", "2016-11-01 00:00", "2018-02-06 12:00", "2019-07-01 04:00", "2020-03-13 00:00")):
    """f(D) -> Series/DataFrame on the 4h clock. Everything decided before a cut must be identical when the later data does not exist."""
    full = pd.DataFrame(f(Data()))
    for T in map(pd.Timestamp, cuts):
        p = pd.DataFrame(f(Data(cut=T))); a = full.reindex(p.index).fillna(-9).to_numpy(float); b = p.fillna(-9).to_numpy(float)
        if not np.allclose(a, b, atol=1e-6): k = np.argwhere(~np.isclose(a, b, atol=1e-6)); raise AssertionError(f"LOOKAHEAD at cut {T}: {len(k)} cells differ, first {p.index[k[0][0]]} in {p.columns[k[0][1]]}")
    return True
