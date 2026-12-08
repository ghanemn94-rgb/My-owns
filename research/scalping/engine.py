"""Minimal, look-ahead-safe backtest engine for long-only, unlevered intraday strategies.

Conventions
-----------
* All prices are 1-minute bars. A signal is evaluated on the CLOSE of bar i and the
  order is filled at the OPEN of bar i+1 (never on the signal bar itself).
* Stops and targets are price levels fixed at signal time. Inside a bar the path is
  unknown, so if a stop and a target are both touched in the same bar the STOP is
  assumed to fill first (pessimistic). Gaps through a stop fill at the bar open.
* One position at a time, 100% of the allotted capital, no leverage, no shorting.
* Costs are charged on both sides: net = exit*(1-cost_out) / (entry*(1+cost_in)) - 1.
"""
import numpy as np
import pandas as pd

NAN = np.nan


# ----------------------------------------------------------------------------- indicators
def _s(x):
    return pd.Series(x, copy=False)


def sma(x, n):
    return _s(x).rolling(n).mean().to_numpy()


def ema(x, n):
    return _s(x).ewm(span=n, adjust=False).mean().to_numpy()


def wilder(x, n):
    return _s(x).ewm(alpha=1.0 / n, adjust=False).mean().to_numpy()


def rstd(x, n):
    return _s(x).rolling(n).std().to_numpy()


def rmax(x, n):
    return _s(x).rolling(n).max().to_numpy()


def rmin(x, n):
    return _s(x).rolling(n).min().to_numpy()


def shift(x, k=1, fill=NAN):
    out = np.empty(len(x), dtype=float)
    if k > 0:
        out[:k] = fill
        out[k:] = x[:-k]
    else:
        out[:] = x
    return out


def rsi(c, n):
    """Wilder RSI = 100 * up / (up + down). On a dead-flat tape (both averages ~ 0) it is 50, not 0."""
    d = np.diff(c, prepend=c[0])
    up = wilder(np.maximum(d, 0.0), n)
    dn = wilder(np.maximum(-d, 0.0), n)
    tot = up + dn
    return np.where(tot > 1e-9 * np.abs(c), 100.0 * up / np.maximum(tot, 1e-300), 50.0)


def true_range(h, l, c):
    pc = shift(c, 1, c[0])
    return np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))


def atr(h, l, c, n=14):
    return wilder(true_range(h, l, c), n)


def crossed_up(a, b):
    """a crosses above b on this bar (a_prev <= b_prev and a > b)."""
    pa, pb = shift(a), shift(b)
    return (a > b) & (pa <= pb)


def supertrend(h, l, c, n=10, mult=3.0):
    """Returns direction array (+1 up-trend, -1 down-trend)."""
    a = atr(h, l, c, n)
    mid = (h + l) / 2.0
    ub, lb = mid + mult * a, mid - mult * a
    d = np.ones(len(c))
    fub, flb = ub.copy(), lb.copy()
    for i in range(1, len(c)):
        fub[i] = ub[i] if (ub[i] < fub[i - 1] or c[i - 1] > fub[i - 1]) else fub[i - 1]
        flb[i] = lb[i] if (lb[i] > flb[i - 1] or c[i - 1] < flb[i - 1]) else flb[i - 1]
        if d[i - 1] > 0:
            d[i] = -1.0 if c[i] < flb[i] else 1.0
        else:
            d[i] = 1.0 if c[i] > fub[i] else -1.0
    return d


def adx(h, l, c, n=14):
    up, dn = h - shift(h, 1, h[0]), shift(l, 1, l[0]) - l
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    a = np.maximum(atr(h, l, c, n), 1e-12)
    pdi, mdi = 100 * wilder(pdm, n) / a, 100 * wilder(mdm, n) / a
    dx = 100 * np.abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-12)
    return wilder(dx, n), pdi, mdi


# ----------------------------------------------------------------------------- simulator
def simulate(o, h, l, c, entry, stop=None, target=None, max_hold=1440, exit_sig=None,
             last_bar=None, next_ok=None, chunk=256):
    """Sequential long-only trade simulation. See module docstring for conventions.

    entry[i]   : bool, signal on the close of bar i -> buy at o[i+1]
    stop[i]    : stop price fixed at the signal bar (nan = none)
    target[i]  : limit-sell price fixed at the signal bar (nan = none)
    exit_sig[i]: bool, sell at o[i+1]
    max_hold   : maximum bars in the trade (time exit at the close of the last bar)
    last_bar[i]: last bar a position opened on bar i may be held (e.g. session end)
    next_ok[i] : earliest signal bar allowed after a trade opened on bar i (e.g. next session)
    Returns dict of arrays: sig, ent, ext, epx, xpx, reason (0 stop, 1 target, 2 signal, 3 time).
    """
    n = len(c)
    sig = np.flatnonzero(entry[: n - 1])
    out = []
    cursor, k, ns = 0, 0, len(sig)
    while k < ns:
        j = sig[k]
        if j < cursor:
            k = int(np.searchsorted(sig, cursor))
            continue
        e = j + 1
        lb = min(e + max_hold - 1, n - 1)
        if last_bar is not None:
            lb = min(lb, int(last_bar[e]))
        ep = o[e]
        sp = stop[j] if stop is not None else NAN
        tp = target[j] if target is not None else NAN
        if lb < e or sp >= ep or tp <= ep or not ep > 0:  # too late, or level already breached at the open
            k += 1
            continue
        has_s, has_t = sp == sp, tp == tp
        reason, xbar, xpx = 3, lb, c[lb]
        a = e
        while a <= lb:
            b = min(a + chunk, lb + 1)
            best = 1e18
            if has_s:
                w = l[a:b] <= sp
                i = int(w.argmax())
                if w[i]:
                    best, reason, xbar, xpx = a + i + 0.5, 0, a + i, min(sp, o[a + i])
            if has_t:
                w = h[a:b] >= tp
                i = int(w.argmax())
                if w[i] and a + i + 0.6 < best:
                    best, reason, xbar, xpx = a + i + 0.6, 1, a + i, max(tp, o[a + i])
            if exit_sig is not None:
                w = exit_sig[a:min(b, lb)]  # signal on bar m -> exit at open of m+1 <= lb
                if w.size:
                    i = int(w.argmax())
                    if w[i] and a + i + 1 < best:
                        best, reason, xbar, xpx = a + i + 1.0, 2, a + i + 1, o[a + i + 1]
            if best < 1e18:
                break
            a = b
        out.append((j, e, xbar, ep, xpx, reason))
        cursor = xbar
        if next_ok is not None:
            cursor = max(cursor, int(next_ok[e]))
        k += 1
    if not out:
        z = np.zeros(0)
        return dict(sig=z.astype(int), ent=z.astype(int), ext=z.astype(int), epx=z, xpx=z, reason=z.astype(int))
    a = np.array(out)
    return dict(sig=a[:, 0].astype(int), ent=a[:, 1].astype(int), ext=a[:, 2].astype(int),
                epx=a[:, 3], xpx=a[:, 4], reason=a[:, 5].astype(int))


def net_returns(tr, cost_in, cost_out=None):
    cost_out = cost_in if cost_out is None else cost_out
    return tr["xpx"] * (1.0 - cost_out) / (tr["epx"] * (1.0 + cost_in)) - 1.0


def daily_from_trades(day_of_exit, r, n_days, frac=1.0):
    """Compound trade returns into a daily return series (zero on days with no exits)."""
    d = np.ones(n_days)
    np.multiply.at(d, day_of_exit, 1.0 + frac * r)
    return d - 1.0


def daily_mtm(tr, cost_in, cost_out, day_close, bar_day, n_days, frac=1.0):
    """Daily net return series marked to market at each day's last close.

    A trade's result is spread over the days it was open: the entry cost falls on the entry day,
    the exit cost on the exit day, and in between the position moves with the daily closes. The
    product of a trade's daily factors equals its net return, so means match exit-day booking,
    but drawdown, volatility and co-movement with the asset are those of the real equity curve.
    `frac` is the share of equity in the position (scalar or one value per trade).
    """
    d = np.ones(n_days)
    n = len(tr["ent"])
    if n == 0:
        return d - 1.0
    de, dx = bar_day[tr["ent"]], bar_day[tr["ext"]]
    basis = tr["epx"] * (1.0 + cost_in)
    final = tr["xpx"] * (1.0 - cost_out)
    frac = np.broadcast_to(np.asarray(frac, dtype=float), (n,))
    same = de == dx
    np.multiply.at(d, de[same], 1.0 + frac[same] * (final[same] / basis[same] - 1.0))
    if (~same).any():
        e, x, f, b, fin = de[~same], dx[~same], frac[~same], basis[~same], final[~same]
        np.multiply.at(d, e, 1.0 + f * (day_close[e] / b - 1.0))
        np.multiply.at(d, x, 1.0 + f * (fin / day_close[x - 1] - 1.0))
        k = x - e - 1  # whole days spent in the position
        if k.sum() > 0:
            rep = np.repeat(np.arange(len(e)), k)
            dd = e[rep] + 1 + (np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k))
            np.multiply.at(d, dd, 1.0 + f[rep] * (day_close[dd] / day_close[dd - 1] - 1.0))
    return d - 1.0


def stats(daily, r=None, hold=None, periods=365):
    """Summary of a daily net-return series (every eligible day included, traded or not)."""
    n = len(daily)
    if n == 0:
        return {}
    eq = np.cumprod(1.0 + daily)
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    sd = daily.std(ddof=1) if n > 1 else 0.0
    out = dict(days=int(n), mean_daily=float(daily.mean()), median_daily=float(np.median(daily)),
               sd_daily=float(sd), t=float(daily.mean() / sd * np.sqrt(n)) if sd > 0 else 0.0,
               sharpe=float(daily.mean() / sd * np.sqrt(periods)) if sd > 0 else 0.0,
               total=float(eq[-1] - 1.0), mdd=float((eq / peak - 1.0).min()),
               days_traded=int((daily != 0).sum()), pos_days=float((daily > 0).mean()),
               worst_day=float(daily.min()), best_day=float(daily.max()))
    if r is not None:
        out.update(trades=int(len(r)), win=float((r > 0).mean()) if len(r) else 0.0,
                   avg_trade=float(r.mean()) if len(r) else 0.0)
    if hold is not None and len(hold):
        out.update(avg_hold=float(np.mean(hold)))
    return out


# ----------------------------------------------------------------------------- 24/7 market container
class Market:
    """1-minute bars on a continuous grid (crypto). Caches resampled bars and indicators."""

    def __init__(self, npz_path, start=None, end=None):
        d = np.load(npz_path)
        ts = d["ts"]
        a = 0 if start is None else int(np.searchsorted(ts, np.datetime64(start, "s").astype(np.int64)))
        b = len(ts) if end is None else int(np.searchsorted(ts, np.datetime64(end, "s").astype(np.int64)))
        b = a + (b - a) // 1440 * 1440  # whole UTC days
        self.ts = ts[a:b]
        self.o, self.h, self.l, self.c = (d[k][a:b] for k in "ohlc")
        self.v, self.tb = d["v"][a:b], d["tb"][a:b]
        self.n = b - a
        self.day = (self.ts - self.ts[0]) // 86400
        self.n_days = int(self.day[-1]) + 1
        self.mod = ((self.ts % 86400) // 60).astype(int)  # minute of UTC day
        self.dow = ((self.ts // 86400 + 3) % 7).astype(int)  # 0 = Monday
        self.day_close = self.c.reshape(self.n_days, 1440)[:, -1]  # last close of each UTC day
        self._bars, self._memo = {}, {}

    def bars(self, tf):
        if tf not in self._bars:
            m = self.n // tf
            r = lambda x: x[: m * tf].reshape(m, tf)
            self._bars[tf] = dict(o=r(self.o)[:, 0].copy(), h=r(self.h).max(1), l=r(self.l).min(1),
                                  c=r(self.c)[:, -1].copy(), v=r(self.v).sum(1), tb=r(self.tb).sum(1),
                                  idx=np.arange(m) * tf + tf - 1,  # 1m index of each bar's close
                                  mod=self.mod[: m * tf : tf], day=self.day[: m * tf : tf], dow=self.dow[: m * tf : tf])
        return self._bars[tf]

    def memo(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    def up(self, tf, arr, fill=NAN, dtype=float):
        """Place a per-tf-bar array on the 1m grid at each bar's closing minute."""
        if tf == 1:
            return arr
        out = np.full(self.n, fill, dtype=dtype)
        out[self.bars(tf)["idx"]] = arr
        return out

    def day_vwap(self, tf):
        """Volume-weighted average price anchored at 00:00 UTC, known at each bar close."""
        def f():
            b = self.bars(tf)
            per_day = 1440 // tf
            tp = (b["h"] + b["l"] + b["c"]) / 3.0
            # Sums restart every day and are taken on deviations from the day's first price, so a
            # run of bars printing at a single price gives exactly that price (no rounding noise).
            tp2, v2 = tp.reshape(-1, per_day), b["v"].reshape(-1, per_day)
            ref = tp2[:, :1]
            vv = np.cumsum(v2, axis=1)
            vw = ref + np.cumsum((tp2 - ref) * v2, axis=1) / np.maximum(vv, 1e-12)
            return np.where(vv > 0, vw, b["c"].reshape(-1, per_day)).ravel()
        return self.memo(("vwap", tf), f)


def rank_key(oos_trades, is_mean, oos_mean):
    """Sort key of the ranked tables. Strategies with fewer than 30 out-of-sample trades go last
    (too little evidence to rank), strategies that made money in both the in-sample and the
    out-of-sample period come first, and within each group the higher out-of-sample average
    daily net return ranks higher."""
    return (oos_trades < 30, not (is_mean > 0 and oos_mean > 0), -oos_mean)
