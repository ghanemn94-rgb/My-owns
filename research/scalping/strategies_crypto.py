"""Long-only intraday strategy library for 24/7 spot markets (BTC/USDT, PAXG/USDT).

Every strategy returns a spec for engine.simulate():
  entry / exit : bool arrays on the 1-minute grid (signal on bar close, fill next open)
  stop / target: price levels fixed at the signal bar
  max_hold     : bars (minutes); last_bar / next_ok: optional session limits
Thresholds are expressed in ATR / volatility units so the same rules apply to both assets.
"""
import numpy as np

from engine import (NAN, adx, atr, crossed_up, ema, rmax, rmin, rsi, rstd, shift, sma, supertrend,
                    wilder)

DAY = 1440


class Ind:
    """Cached indicators on tf-minute bars."""

    def __init__(self, m, tf):
        self.m, self.tf, self.b = m, tf, m.bars(tf)
        for k in ("o", "h", "l", "c", "v", "tb", "mod", "day", "dow"):
            setattr(self, k, self.b[k])

    def _(self, name, n, fn):
        return self.m.memo((name, self.tf, n), fn)

    def ema(self, n): return self._("ema", n, lambda: ema(self.c, n))
    def sma(self, n): return self._("sma", n, lambda: sma(self.c, n))
    def std(self, n): return self._("std", n, lambda: rstd(self.c, n))
    def atr(self, n=14): return self._("atr", n, lambda: atr(self.h, self.l, self.c, n))
    def rsi(self, n): return self._("rsi", n, lambda: rsi(self.c, n))
    def vavg(self, n=20): return self._("vavg", n, lambda: shift(sma(self.v, n)))  # excludes the current bar
    def hh(self, n): return self._("hh", n, lambda: shift(rmax(self.h, n)))  # prior n bars only
    def ll(self, n): return self._("ll", n, lambda: shift(rmin(self.l, n)))


def spec(m, tf, entry, stop=None, target=None, exit_=None, hold=DAY, last_bar=None, next_ok=None):
    entry = np.asarray(entry, dtype=bool)
    return dict(entry=m.up(tf, entry, False, bool),
                stop=None if stop is None else m.up(tf, stop),
                target=None if target is None else m.up(tf, target),
                exit=None if exit_ is None else m.up(tf, np.asarray(exit_, dtype=bool), False, bool),
                max_hold=int(hold), last_bar=last_bar, next_ok=next_ok)


# ----------------------------------------------------------------------------- trend / momentum
def ema_cross(m, tf, fast, slow, k):
    i = Ind(m, tf)
    ef, es = i.ema(fast), i.ema(slow)
    entry = crossed_up(ef, es) & (i.c > i.ema(200))
    return spec(m, tf, entry, stop=i.c - k * i.atr(), exit_=ef < es, hold=DAY)


def macd_momentum(m, tf, k):
    i = Ind(m, tf)
    macd = i.ema(12) - i.ema(26)
    hist = macd - m.memo(("macdsig", tf), lambda: ema(macd, 9))
    entry = crossed_up(hist, np.zeros(len(hist))) & (i.c > i.ema(200))
    return spec(m, tf, entry, stop=i.c - k * i.atr(), exit_=hist < 0, hold=DAY)


def supertrend_flip(m, tf, mult):
    i = Ind(m, tf)
    d = m.memo(("st", tf, mult), lambda: supertrend(i.h, i.l, i.c, 10, mult))
    entry = (d > 0) & (shift(d) < 0)
    return spec(m, tf, entry, exit_=d < 0, hold=3 * DAY)


def donchian_breakout(m, tf, n, k):
    i = Ind(m, tf)
    hh = i.hh(n)
    entry = (i.c > hh) & (shift(i.c) <= shift(hh))
    return spec(m, tf, entry, stop=i.c - k * i.atr(), exit_=i.c < i.ll(max(n // 2, 5)), hold=3 * DAY)


def adx_di(m, tf, thr):
    i = Ind(m, tf)
    a, pdi, mdi = m.memo(("adx", tf), lambda: adx(i.h, i.l, i.c, 14))
    entry = crossed_up(pdi, mdi) & (a > thr)
    return spec(m, tf, entry, stop=i.c - 2.0 * i.atr(), exit_=mdi > pdi, hold=DAY)


def heikin_ashi(m, tf, k):
    i = Ind(m, tf)
    hac = (i.o + i.h + i.l + i.c) / 4.0
    hao = shift(wilder(hac, 2), 1, hac[0])  # ha_open[t] = (ha_open[t-1] + ha_close[t-1]) / 2
    green = hac > hao
    no_lower_wick = i.l >= hao
    entry = green & (shift(green) > 0) & (shift(green, 2) == 0) & no_lower_wick & (i.c > i.ema(50))
    return spec(m, tf, entry, stop=i.c - k * i.atr(), exit_=~green, hold=DAY)


def bb_squeeze_breakout(m, tf, q):
    import pandas as pd
    i = Ind(m, tf)
    mid, sd = i.sma(20), i.std(20)
    width = 4.0 * sd / mid
    low_w = m.memo(("bbq", tf, q), lambda: pd.Series(width).rolling(120).quantile(q).to_numpy())
    squeezed = shift((width <= low_w).astype(float)) > 0
    entry = squeezed & (i.c > mid + 2.0 * sd)
    return spec(m, tf, entry, stop=mid, exit_=i.c < mid, hold=48 * tf)


def nr7_breakout(m, tf, rr):
    i = Ind(m, tf)
    rng = i.h - i.l
    nr_prev = shift((rng <= rmin(rng, 7)).astype(float)) > 0
    ph, pl = shift(i.h), shift(i.l)
    entry = nr_prev & (i.c > ph)
    return spec(m, tf, entry, stop=pl, target=i.c + rr * (i.c - pl), hold=12 * tf)


def volume_ignition(m, tf, mult, hold):
    i = Ind(m, tf)
    rng = i.h - i.l
    entry = (i.v > mult * i.vavg()) & (i.c - i.o > 1.0 * shift(i.atr())) & (i.c - i.l >= 0.75 * rng)
    return spec(m, tf, entry, stop=i.l, hold=hold * tf)


def taker_imbalance(m, tf, thr, hold):
    i = Ind(m, tf)
    v3 = sma(i.v, 3) * 3.0
    ratio = sma(i.tb, 3) * 3.0 / np.maximum(v3, 1e-12)
    entry = (ratio > thr) & (v3 > 1.5 * 3.0 * i.vavg()) & (i.c > i.ema(20))
    return spec(m, tf, entry, stop=i.c - 2.0 * i.atr(), hold=hold * tf)


# ----------------------------------------------------------------------------- mean reversion
def rsi2_pullback(m, tf, thr, k):
    i = Ind(m, tf)
    entry = (i.rsi(2) < thr) & (i.c > i.sma(200))
    return spec(m, tf, entry, stop=i.c - k * i.atr(), exit_=i.c > i.sma(5), hold=24 * tf)


def bb_reversion(m, tf, k, use_rsi):
    i = Ind(m, tf)
    mid = i.sma(20)
    entry = i.c < mid - k * i.std(20)
    if use_rsi:
        entry = entry & (i.rsi(14) < 30)
    return spec(m, tf, entry, stop=i.c - 2.5 * i.atr(), exit_=i.c >= mid, hold=36 * tf)


def keltner_reversion(m, tf, k):
    i = Ind(m, tf)
    mid = i.ema(20)
    entry = i.c < mid - k * i.atr(20)
    return spec(m, tf, entry, stop=i.c - 2.0 * i.atr(20), exit_=i.c >= mid, hold=36 * tf)


def stoch_oversold(m, tf, k):
    i = Ind(m, tf)
    lo, hi = rmin(i.l, 14), rmax(i.h, 14)
    ks = sma(100.0 * (i.c - lo) / np.maximum(hi - lo, 1e-12), 3)
    d = sma(ks, 3)
    entry = crossed_up(ks, d) & (ks < 20) & (i.c > i.sma(200))
    return spec(m, tf, entry, stop=i.c - k * i.atr(), exit_=ks > 80, hold=24 * tf)


def zscore_reversal(m, tf, n, z, hold):
    i = Ind(m, tf)
    lr = np.log(i.c)
    sd1 = m.memo(("lrsd", tf), lambda: rstd(np.diff(lr, prepend=lr[0]), 500))
    r = lr - shift(lr, n)
    entry = r < -z * sd1 * np.sqrt(n)
    return spec(m, tf, entry, stop=i.c - 4.0 * i.atr(), hold=hold * tf)


def climax_reversal(m, tf, mult, hold):
    i = Ind(m, tf)
    drop = i.o - i.c
    entry = (i.v > mult * i.vavg()) & (drop > 2.0 * shift(i.atr()))
    return spec(m, tf, entry, stop=i.l - 0.5 * i.atr(), target=i.c + 0.5 * drop, hold=hold * tf)


def dip_ladder(m, tf, kdip):
    """Single-entry dip buy: buy kdip daily-sigmas below the 24h high, take half back, stop one more.
    (One full-size entry with a hard stop; not a multi-rung grid or averaging-down ladder.)"""
    i = Ind(m, tf)
    per_day = DAY // tf
    lr = np.log(i.c)
    sig_d = m.memo(("sigd", tf), lambda: rstd(np.diff(lr, prepend=lr[0]), 7 * per_day) * np.sqrt(per_day))
    ref = i.hh(per_day)
    dip = kdip * sig_d
    entry = (i.c <= ref * (1.0 - dip)) & (shift(i.c) > shift(ref) * (1.0 - shift(dip)))
    return spec(m, tf, entry, stop=i.c * (1.0 - dip), target=i.c * (1.0 + 0.5 * dip), hold=DAY)


# ----------------------------------------------------------------------------- VWAP (anchored 00:00 UTC)
def vwap_reclaim(m, tf, volmult, k):
    i = Ind(m, tf)
    vw = m.day_vwap(tf)
    entry = crossed_up(i.c, vw) & (i.v > volmult * i.vavg()) & (i.mod >= 60)
    return spec(m, tf, entry, stop=i.c - k * i.atr(), exit_=i.c < vw, hold=12 * 60)


def vwap_reversion(m, tf, z):
    i = Ind(m, tf)
    vw = m.day_vwap(tf)
    dev = i.c - vw
    sd = m.memo(("vwsd", tf), lambda: rstd(dev, DAY // tf))
    entry = (dev < -z * sd) & (i.mod >= 120)
    return spec(m, tf, entry, stop=i.c - 3.0 * i.atr(), exit_=i.c >= vw, hold=6 * 60)


# ----------------------------------------------------------------------------- calendar / session
def _day_grid(m):
    return m.memo("grid2d", lambda: dict(h=m.h.reshape(m.n_days, DAY), l=m.l.reshape(m.n_days, DAY),
                                         c=m.c.reshape(m.n_days, DAY)))


def time_of_day(m, hour, hold_h):
    entry = m.mod == (hour * 60 - 1) % DAY
    return dict(entry=entry, stop=None, target=None, exit=None, max_hold=hold_h * 60, last_bar=None, next_ok=None)


def intraday_tsmom(m, t_dec, look, hold, thr):
    """If the return over the `look` minutes up to decision time is above thr, hold for `hold` minutes."""
    r = m.c / shift(m.c, look) - 1.0
    entry = (m.mod == t_dec - 1) & (r > thr)
    return dict(entry=entry, stop=None, target=None, exit=None, max_hold=hold, last_bar=None, next_ok=None)


def session_orb(m, start, rng, stop_mode, sess=480):
    g = _day_grid(m)
    rh = g["h"][:, start:start + rng].max(1)
    rl = g["l"][:, start:start + rng].min(1)
    mod2 = np.arange(DAY)[None, :]
    ok = (mod2 >= start + rng - 1) & (mod2 < start + sess - 30) & ((mod2 + 1) % 5 == 0)
    entry = (ok & (g["c"] > rh[:, None])).ravel()
    stop_lvl = rl if stop_mode == "low" else (rh + rl) / 2.0
    stop = np.repeat(stop_lvl, DAY)
    base = np.repeat(np.arange(m.n_days) * DAY, DAY)
    return dict(entry=entry, stop=stop, target=None, exit=None, max_hold=sess,
                last_bar=np.minimum(base + start + sess - 1, m.n - 1), next_ok=base + DAY)


def pdh_breakout(m, tf, k):
    i = Ind(m, tf)
    g = _day_grid(m)
    pdh = np.concatenate([[NAN], g["h"].max(1)[:-1]])[i.day]
    entry = (i.c > pdh) & (shift(i.c) <= pdh) & (i.mod < DAY - tf)  # no signal on the day's last bar
    base = np.repeat(np.arange(m.n_days) * DAY, DAY)
    return spec(m, tf, entry, stop=i.c - k * i.atr(), hold=DAY, last_bar=base + DAY - 1, next_ok=base + DAY)


def pivot_bounce(m, tf, k):
    i = Ind(m, tf)
    g = _day_grid(m)
    H, L, C = g["h"].max(1), g["l"].min(1), g["c"][:, -1]
    P = (H + L + C) / 3.0
    S1 = 2.0 * P - H
    p = np.concatenate([[NAN], P[:-1]])[i.day]
    s1 = np.concatenate([[NAN], S1[:-1]])[i.day]
    entry = (i.l <= s1) & (i.c > s1) & (i.mod < DAY - tf)  # no signal on the day's last bar
    base = np.repeat(np.arange(m.n_days) * DAY, DAY)
    return spec(m, tf, entry, stop=s1 - k * i.atr(), target=p, hold=DAY, last_bar=base + DAY - 1)


def weekend_reversion(m, x, tgt_frac):
    """PAXG trades through the weekend while the gold market is shut (from Friday 21:00 UTC in
    summer / 22:00 in winter until Sunday 22:00 / 23:00 UTC). Entries are taken from Friday 22:00
    to Sunday 21:00 UTC, which lies inside the closure all year. Buy a weekend dip of x below the
    Friday-22:00 price; exit on reversion, at the stop, or at Monday 00:00 UTC at the latest."""
    tf = 5
    i = Ind(m, tf)
    fri = (i.dow == 4) & (i.mod == 1320 - tf)  # bar closing at Friday 22:00 UTC
    ref = np.where(fri, i.c, NAN)
    import pandas as pd
    ref = pd.Series(ref).ffill().to_numpy()
    in_win = ((i.dow == 4) & (i.mod >= 1320)) | (i.dow == 5) | ((i.dow == 6) & (i.mod < 1260))
    entry = in_win & (i.c < ref * (1.0 - x)) & (shift(i.c) >= ref * (1.0 - x))
    # forced exit Monday 00:00 UTC (one to two hours after the gold market reopens)
    week_end = np.flatnonzero((m.dow == 6) & (m.mod == DAY - 1))
    pos = np.searchsorted(week_end, np.arange(m.n))
    last_bar = np.where(pos < len(week_end), week_end[np.minimum(pos, len(week_end) - 1)], m.n - 1)
    return spec(m, tf, entry, stop=i.c * (1.0 - 2.0 * x), target=ref * (1.0 - x * (1.0 - tgt_frac)),
                hold=3 * DAY, last_bar=last_bar)


# ----------------------------------------------------------------------------- registry
def grid(**kw):
    keys = list(kw)
    out = [{}]
    for k in keys:
        out = [dict(d, **{k: v}) for d in out for v in kw[k]]
    return out


STRATEGIES = {
    # name: (function, parameter grid, timeframe label)
    "EMA cross trend scalp": (ema_cross, grid(tf=[5, 15], fast=[9, 20], slow=[50], k=[2.0, 3.0]), "5m/15m"),
    "MACD histogram momentum": (macd_momentum, grid(tf=[5, 15, 60], k=[2.0, 3.0]), "5m-1h"),
    "Supertrend flip": (supertrend_flip, grid(tf=[5, 15, 60], mult=[2.0, 3.0]), "5m-1h"),
    "Donchian channel breakout": (donchian_breakout, grid(tf=[15, 60], n=[20, 55], k=[2.0, 3.0]), "15m/1h"),
    "ADX + DI trend entry": (adx_di, grid(tf=[5, 15, 60], thr=[20, 30]), "5m-1h"),
    "Heikin-Ashi continuation": (heikin_ashi, grid(tf=[5, 15, 60], k=[2.0, 3.0]), "5m-1h"),
    "Bollinger squeeze breakout": (bb_squeeze_breakout, grid(tf=[5, 15, 60], q=[0.1, 0.25]), "5m-1h"),
    "NR7 narrow-range breakout": (nr7_breakout, grid(tf=[15, 60], rr=[1.5, 3.0]), "15m/1h"),
    "Volume-spike momentum ignition": (volume_ignition, grid(tf=[1, 5], mult=[3.0, 5.0], hold=[5, 15]), "1m/5m"),
    "Taker-buy order-flow imbalance": (taker_imbalance, grid(tf=[1, 5], thr=[0.65, 0.75], hold=[3, 12]), "1m/5m"),
    "RSI(2) pullback in uptrend": (rsi2_pullback, grid(tf=[5, 15, 60], thr=[5, 10], k=[3.0]), "5m-1h"),
    "Bollinger lower-band reversion": (bb_reversion, grid(tf=[5, 15, 60], k=[2.0, 2.5], use_rsi=[False, True]), "5m-1h"),
    "Keltner channel reversion": (keltner_reversion, grid(tf=[5, 15, 60], k=[2.0, 3.0]), "5m-1h"),
    "Stochastic oversold cross": (stoch_oversold, grid(tf=[5, 15, 60], k=[2.0, 3.0]), "5m-1h"),
    "Short-horizon z-score reversal": (zscore_reversal, grid(tf=[1, 5], n=[1, 3], z=[3.0, 4.0], hold=[5, 15]), "1m/5m"),
    "Volume-climax reversal": (climax_reversal, grid(tf=[1, 5, 15], mult=[3.0, 5.0], hold=[6, 24]), "1m-15m"),
    "Volatility-scaled dip buy": (dip_ladder, grid(tf=[5], kdip=[1.0, 1.5, 2.0, 3.0]), "5m"),
    "VWAP reclaim with volume": (vwap_reclaim, grid(tf=[5, 15], volmult=[1.5, 2.5], k=[1.5, 3.0]), "5m/15m"),
    "VWAP deviation reversion": (vwap_reversion, grid(tf=[5, 15], z=[2.0, 3.0]), "5m/15m"),
    "Time-of-day window": (time_of_day, grid(hour=[0, 3, 6, 9, 12, 15, 18, 21], hold_h=[1, 3]), "1m (hourly)"),
    "Intraday time-series momentum": (intraday_tsmom, [dict(t_dec=1410, look=1410, hold=30, thr=0.0),
                                                       dict(t_dec=1410, look=1410, hold=30, thr=0.005),
                                                       dict(t_dec=1200, look=1200, hold=240, thr=0.0),
                                                       dict(t_dec=1200, look=1200, hold=240, thr=0.01),
                                                       dict(t_dec=780, look=780, hold=240, thr=0.0),
                                                       dict(t_dec=780, look=780, hold=240, thr=0.01)], "1m (daily)"),
    "Session opening-range breakout": (session_orb, grid(start=[0, 420, 810], rng=[30, 60], stop_mode=["low", "mid"]), "5m"),
    "Previous-day-high breakout": (pdh_breakout, grid(tf=[5, 15], k=[2.0, 3.0]), "5m/15m"),
    "Pivot S1 bounce": (pivot_bounce, grid(tf=[5, 15], k=[1.0, 2.0]), "5m/15m"),
}

PAXG_ONLY = {
    "Weekend dislocation reversion": (weekend_reversion, grid(x=[0.002, 0.003, 0.005, 0.008], tgt_frac=[0.5, 1.0]), "5m"),
}
