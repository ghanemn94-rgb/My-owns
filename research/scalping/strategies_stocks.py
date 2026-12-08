"""Long-only intraday strategy library for U.S. stocks (regular session, flat by the close).

Bars are 1-minute (days x 390 grids); signals are evaluated on 5-minute closes unless noted and
filled at the next 1-minute open. Every position is closed by 15:59 ET. One trade per stock per
day, so the same cash is never recycled intraday (cash-account / T+1 settlement constraint).
"""
import numpy as np
import pandas as pd

from engine import NAN, atr, crossed_up, ema, rsi, rstd, shift, sma, supertrend

M, B5 = 390, 78  # minutes and 5-minute bars per session
K = np.arange(B5)[None, :]


def _prior_mean(x, n):
    """Mean of the previous n days (excludes today)."""
    return pd.Series(x).rolling(n).mean().shift(1).to_numpy()


class Sym:
    def __init__(self, name, d, keep, base=None):
        """d holds (sessions x 390) grids for one stock. `keep` marks the sessions that are
        simulated; `base` marks every real session (default: the kept ones). A session in base but
        not in keep (an early close) is never traded, yet it still is "yesterday" for the next one,
        so gaps, previous-day levels, the daily ATR and relative volume use the true prior session."""
        self.name = name
        base = keep if base is None else base
        sub = keep[base]  # simulated sessions among all sessions
        Oa, Ha, La, Ca, Va = (d[k][base] for k in "ohlcv")
        dopen, dclose, dhigh, dlow = Oa[:, 0], Ca[:, -1], Ha.max(1), La.min(1)
        pclose, phigh, plow = shift(dclose), shift(dhigh), shift(dlow)
        tr = np.maximum(dhigh - dlow, np.maximum(np.abs(dhigh - pclose), np.abs(dlow - pclose)))
        atr_d = _prior_mean(tr, 14)  # known before today's open
        f5 = Va[:, :5].sum(1)
        rvol5 = f5 / np.maximum(_prior_mean(f5, 14), 1e-9)
        drange = dhigh - dlow
        nr7_prev = shift((drange <= pd.Series(drange).rolling(7).min().to_numpy()).astype(float)) > 0
        self.pclose, self.phigh, self.plow, self.atr_d, self.rvol5 = pclose[sub], phigh[sub], plow[sub], atr_d[sub], rvol5[sub]
        self.gap = (dopen / pclose - 1.0)[sub]
        self.nr7_prev = nr7_prev[sub]  # the previous session had the narrowest range of the last seven
        self.prev_ret = (pclose / shift(pclose) - 1.0)[sub]  # previous session's close-to-close return ...
        self.prev_unit = (shift(atr_d) / shift(pclose))[sub]  # ... and the daily ATR (as a fraction) known before it
        self.sma20_prev = shift(sma(dclose, 20))[sub]  # 20-session average close up to the previous session
        self.O, self.H, self.L, self.C, self.V = Oa[sub], Ha[sub], La[sub], Ca[sub], Va[sub]
        self.days = d["days"][keep]
        D = self.D = len(self.days)
        self.o, self.h, self.l, self.c, self.v = (x.ravel() for x in (self.O, self.H, self.L, self.C, self.V))
        self.dopen, self.dclose = self.O[:, 0], self.C[:, -1]
        self.dhigh, self.dlow = self.H.max(1), self.L.min(1)
        # 5-minute bars
        r = lambda x: x.reshape(D, B5, 5)
        self.O5, self.C5 = self.O[:, ::5], self.C[:, 4::5]
        self.H5, self.L5, self.V5 = r(self.H).max(2), r(self.L).min(2), r(self.V).sum(2)
        tp = (self.H + self.L + self.C) / 3.0
        cv = np.cumsum(self.V, axis=1)
        ref = tp[:, :1]  # deviations from the first price keep single-price runs exact
        vw = np.where(cv > 0, ref + np.cumsum((tp - ref) * self.V, axis=1) / np.maximum(cv, 1e-9), self.C)
        self.VW5 = vw[:, 4::5]  # session VWAP known at each 5-minute close
        c5, h5, l5 = self.C5.ravel(), self.H5.ravel(), self.L5.ravel()
        g = lambda x: x.reshape(D, B5)
        self.A5 = g(atr(h5, l5, c5, 14))
        self.c5, self.h5, self.l5 = c5, h5, l5
        self.g = g
        self.last_bar = np.repeat(np.arange(D) * M + M - 2, M)  # exit on the 15:58 bar close
        self.next_ok = np.repeat((np.arange(D) + 1) * M, M)
        self.runhi_prev = np.concatenate([np.full((D, 1), NAN), np.maximum.accumulate(self.H5, axis=1)[:, :-1]], axis=1)
        self.runlo = np.minimum.accumulate(self.L5, axis=1)

    # 5-minute (D x 78) arrays -> flat 1-minute arrays placed on each bar's closing minute
    def sig(self, s5):
        out = np.zeros((self.D, M), dtype=bool)
        out[:, 4::5] = s5
        return out.ravel()

    def lvl(self, x5):
        out = np.full((self.D, M), NAN)
        out[:, 4::5] = x5
        return out.ravel()

    def col(self, k, cond):
        s = np.zeros((self.D, B5), dtype=bool)
        s[:, k] = cond
        return s

    def spec(self, s5, stop5=None, target5=None, exit5=None, hold=M, score=None):
        """A rule's stop and target are part of the signal: while either is still undefined (the
        daily ATR needs 15 sessions of history) there is no signal, never a trade without its stop."""
        for lv in (stop5, target5):
            if lv is not None:
                s5 = s5 & ~np.isnan(np.broadcast_to(lv, (self.D, B5)))
        return dict(entry=self.sig(s5), stop=None if stop5 is None else self.lvl(np.broadcast_to(stop5, (self.D, B5))),
                    target=None if target5 is None else self.lvl(np.broadcast_to(target5, (self.D, B5))),
                    exit=None if exit5 is None else self.sig(exit5), max_hold=hold,
                    score=self.rvol5 if score is None else score)


def c_(x):
    return x[:, None]


# ----------------------------------------------------------------------------- opening / breakout
def orb5_in_play(s, spy, stop_mode, rv_min):
    """Zarattini-Barbon-Aziz style: first 5-minute candle is up and the stock is 'in play'."""
    cond = (s.C5[:, 0] > s.O5[:, 0]) & (s.rvol5 >= rv_min)
    stop = s.L5[:, 0] if stop_mode == "low" else s.C5[:, 0] - 0.10 * s.atr_d
    return s.spec(s.col(0, cond), stop5=c_(stop))


def orb_range(s, spy, rng, stop_mode, tgt):
    n = rng // 5
    rh, rl = s.H5[:, :n].max(1), s.L5[:, :n].min(1)
    stop = rl if stop_mode == "low" else (rh + rl) / 2.0
    s5 = (s.C5 > c_(rh)) & (K >= n) & (K <= 29)
    target = None if not tgt else c_(rh + tgt * (rh - stop))
    return s.spec(s5, stop5=c_(stop), target5=target)


def gap_and_go(s, spy, g):
    cond = (s.gap >= g) & (s.C5[:, 0] > s.O5[:, 0])
    return s.spec(s.col(0, cond), stop5=c_(s.L5[:, 0]), score=s.gap)


def gap_down_reversal(s, spy, g, wait):
    n = wait // 5
    cond = (s.gap <= -g) & (s.C5[:, n - 1] > s.O5[:, 0])
    return s.spec(s.col(n - 1, cond), stop5=c_(s.L5[:, :n].min(1)), target5=c_(s.pclose), score=-s.gap)


def pdh_breakout(s, spy, k):
    s5 = (s.C5 > c_(s.phigh)) & (c_(s.dopen) <= c_(s.phigh)) & (K <= 54)
    return s.spec(s5, stop5=s.C5 - k * s.A5)


def nr7_day_orb(s, spy, rng):
    n = rng // 5
    rh, rl = s.H5[:, :n].max(1), s.L5[:, :n].min(1)
    s5 = (s.C5 > c_(rh)) & (K >= n) & (K <= 29) & c_(s.nr7_prev)
    return s.spec(s5, stop5=c_(rl))


def hod_breakout(s, spy, start_k, volmult):
    vavg_prev = np.concatenate([np.full((s.D, 1), NAN), (np.cumsum(s.V5, axis=1) / (K + 1))[:, :-1]], axis=1)
    s5 = (s.C5 > s.runhi_prev) & (K >= start_k) & (K <= 66) & (s.V5 > volmult * vavg_prev)
    return s.spec(s5, stop5=s.C5 - 1.5 * s.A5)


def midday_breakout(s, spy, stop_mode):
    rh, rl = s.H5[:, 24:48].max(1), s.L5[:, 24:48].min(1)
    stop = rl if stop_mode == "low" else (rh + rl) / 2.0
    s5 = (s.C5 > c_(rh)) & (K >= 48) & (K <= 66)
    return s.spec(s5, stop5=c_(stop))


def power_hour_breakout(s, spy, k):
    s5 = (s.C5 > s.runhi_prev) & (K >= 66) & (K <= 74)
    return s.spec(s5, stop5=s.C5 - k * s.A5)


def red_to_green(s, spy, max_k):
    prev5 = np.concatenate([s.O5[:, :1], s.C5[:, :-1]], axis=1)
    s5 = c_(s.dopen < s.pclose) & (s.C5 > c_(s.pclose)) & (prev5 <= c_(s.pclose)) & (K <= max_k)
    return s.spec(s5, stop5=s.runlo)


def volume_spike_1m(s, spy, mult, hold):
    vavg = shift(sma(s.v, 20))
    mod = np.tile(np.arange(M), s.D)
    atr_d = np.repeat(s.atr_d, M)
    entry = (s.v > mult * vavg) & (s.c - s.o > 0.05 * atr_d) & (s.c - s.l >= 0.75 * (s.h - s.l)) & (mod >= 5) & (mod <= 360)
    return dict(entry=entry, stop=s.l.copy(), target=None, exit=None, max_hold=hold, score=s.rvol5)


# ----------------------------------------------------------------------------- trend / momentum
def vwap_trend(s, spy, start_k, need_green):
    s5 = (s.C5 > s.VW5) & (K >= start_k) & (K <= 60)
    if need_green:
        s5 = s5 & c_(s.C5[:, 0] > s.O5[:, 0])
    return s.spec(s5, exit5=s.C5 < s.VW5)


def noise_area_momentum(s, spy, mult):
    """Zarattini-Aziz-Barbon: break above the average intraday move of the last 14 full sessions ('noise area')."""
    move = np.abs(s.C5 / c_(s.dopen) - 1.0)
    sigma = pd.DataFrame(move).rolling(14).mean().shift(1).to_numpy()
    ub = c_(np.maximum(s.dopen, s.pclose)) * (1.0 + mult * sigma)
    s5 = (s.C5 > ub) & ((K + 1) % 6 == 0) & (K <= 71)
    return s.spec(s5, exit5=s.C5 < np.maximum(ub, s.VW5))


def first30_momentum(s, spy, k, exit_k):
    cond = (s.C5[:, 5] / s.dopen - 1.0) >= k * s.atr_d / s.dopen
    return s.spec(s.col(5, cond), stop5=c_(s.C5[:, 5] - 0.5 * s.atr_d), hold=(exit_k - 6) * 5)


def late_day_momentum(s, spy, thr):
    """Gao-Han-Li-Zhou adapted to single stocks: first half-hour and day-to-15:30 returns both up."""
    r_first = s.C5[:, 5] / s.pclose - 1.0
    r_day = s.C5[:, 71] / s.pclose - 1.0
    cond = (r_first > 0) & (r_day > thr * s.atr_d / s.pclose)
    return s.spec(s.col(71, cond), score=r_day / np.maximum(s.atr_d / s.pclose, 1e-9))


def relative_strength(s, spy, x):
    rs = (s.C5[:, 11] / s.dopen - 1.0) - (spy.C5[:, 11] / spy.dopen - 1.0)
    unit = s.atr_d / s.dopen
    cond = (rs >= x * unit) & (spy.C5[:, 11] > spy.VW5[:, 11])
    return s.spec(s.col(11, cond), stop5=c_(s.C5[:, 11] - 0.5 * s.atr_d), score=rs / np.maximum(unit, 1e-9))


def ema_cross_vwap(s, spy, k):
    e9, e20 = s.g(ema(s.c5, 9)), s.g(ema(s.c5, 20))
    s5 = s.g(crossed_up(e9.ravel(), e20.ravel())) & (s.C5 > s.VW5) & (K >= 4) & (K <= 66)
    return s.spec(s5, stop5=s.C5 - k * s.A5, exit5=e9 < e20)


def supertrend_vwap(s, spy, mult):
    d = supertrend(s.h5, s.l5, s.c5, 10, mult)
    flip = s.g((d > 0) & (shift(d) < 0))
    s5 = flip & (s.C5 > s.VW5) & (K >= 2) & (K <= 66)
    return s.spec(s5, exit5=s.g(d < 0))


def vwap_pullback(s, spy, k):
    vw_prev = np.concatenate([np.full((s.D, 6), NAN), s.VW5[:, :-6]], axis=1)
    trend = (s.C5 > c_(s.dopen)) & (s.VW5 > vw_prev)
    s5 = trend & (s.L5 <= s.VW5 * 1.0005) & (s.C5 > s.VW5) & (s.C5 > s.O5) & (K >= 6) & (K <= 60)
    return s.spec(s5, stop5=s.VW5 - k * c_(s.atr_d))


# ----------------------------------------------------------------------------- mean reversion
def vwap_reversion(s, spy, z):
    s5 = (s.C5 < s.VW5 - z * s.A5) & (K >= 6) & (K <= 66)
    return s.spec(s5, stop5=s.C5 - 2.0 * s.A5, exit5=s.C5 >= s.VW5)


def rsi2_pullback(s, spy, thr):
    r2, m50, m5 = s.g(rsi(s.c5, 2)), s.g(sma(s.c5, 50)), s.g(sma(s.c5, 5))
    s5 = (r2 < thr) & (s.C5 > s.VW5) & (s.C5 > m50) & (K >= 6) & (K <= 66)
    return s.spec(s5, stop5=s.C5 - 2.5 * s.A5, exit5=s.C5 > m5)


def bollinger_reversion(s, spy, k):
    mid, sd, r14 = s.g(sma(s.c5, 20)), s.g(rstd(s.c5, 20)), s.g(rsi(s.c5, 14))
    s5 = (s.C5 < mid - k * sd) & (r14 < 30) & (K >= 12) & (K <= 66)
    return s.spec(s5, stop5=s.C5 - 2.5 * s.A5, exit5=s.C5 >= mid)


def opening_drive_fade(s, spy, k, hold):
    cond = (s.C5[:, 2] / s.dopen - 1.0) <= -k * s.atr_d / s.dopen
    return s.spec(s.col(2, cond), stop5=c_(s.C5[:, 2] - 0.5 * s.atr_d), exit5=s.C5 >= s.VW5, hold=hold,
                  score=-(s.C5[:, 2] / s.dopen - 1.0))


def turnaround_day(s, spy, k):
    r_prev = s.prev_ret
    cond = (r_prev <= -k * s.prev_unit) & (s.C5[:, 0] > s.O5[:, 0])
    return s.spec(s.col(0, cond), stop5=c_(s.L5[:, 0]), score=-r_prev)


def grid(**kw):
    out = [{}]
    for k in kw:
        out = [dict(d, **{k: v}) for d in out for v in kw[k]]
    return out


STRATEGIES = {
    "5-min opening-range breakout, stocks in play": (orb5_in_play, grid(stop_mode=["low", "atr10"], rv_min=[1.0, 1.5, 2.0]), "5m"),
    "15/30-min opening-range breakout": (orb_range, grid(rng=[15, 30], stop_mode=["low", "mid"], tgt=[0, 2.0]), "5m"),
    "Gap-and-go": (gap_and_go, grid(g=[0.005, 0.01, 0.02]), "5m"),
    "Gap-down reversal (gap fill)": (gap_down_reversal, grid(g=[0.005, 0.01, 0.02], wait=[5, 15]), "5m"),
    "Previous-day-high breakout": (pdh_breakout, grid(k=[1.5, 3.0]), "5m"),
    "NR7 day + opening-range breakout": (nr7_day_orb, grid(rng=[15, 30]), "5m"),
    "High-of-day breakout with volume": (hod_breakout, grid(start_k=[12, 24], volmult=[1.5, 2.5]), "5m"),
    "Midday consolidation breakout": (midday_breakout, grid(stop_mode=["low", "mid"]), "5m"),
    "Power-hour breakout": (power_hour_breakout, grid(k=[1.5, 3.0]), "5m"),
    "Red-to-green reclaim": (red_to_green, grid(max_k=[6, 18]), "5m"),
    "1-minute volume-spike momentum": (volume_spike_1m, grid(mult=[5.0, 10.0], hold=[10, 30]), "1m"),
    "VWAP trend following": (vwap_trend, grid(start_k=[0, 5], need_green=[False, True]), "5m"),
    "Noise-area intraday momentum": (noise_area_momentum, grid(mult=[1.0, 1.5, 2.0]), "5m (30m checks)"),
    "First-30-minute momentum": (first30_momentum, grid(k=[0.3, 0.5], exit_k=[30, 78]), "5m"),
    "Late-day momentum (last 30 min)": (late_day_momentum, grid(thr=[0.0, 0.5, 1.0]), "5m"),
    "Relative strength vs SPY": (relative_strength, grid(x=[0.25, 0.5, 1.0]), "5m"),
    "EMA 9/20 cross above VWAP": (ema_cross_vwap, grid(k=[2.0, 3.0]), "5m"),
    "Supertrend flip above VWAP": (supertrend_vwap, grid(mult=[2.0, 3.0]), "5m"),
    "First pullback to VWAP in uptrend": (vwap_pullback, grid(k=[0.1, 0.25]), "5m"),
    "VWAP deviation reversion": (vwap_reversion, grid(z=[2.0, 3.0, 4.0]), "5m"),
    "RSI(2) pullback above VWAP": (rsi2_pullback, grid(thr=[5, 10]), "5m"),
    "Bollinger lower-band reversion": (bollinger_reversion, grid(k=[2.0, 2.5]), "5m"),
    "Opening-drive fade": (opening_drive_fade, grid(k=[0.5, 0.75, 1.0], hold=[60, 180]), "5m"),
    "Turnaround after a big down day": (turnaround_day, grid(k=[1.0, 1.5, 2.0]), "5m"),
}
