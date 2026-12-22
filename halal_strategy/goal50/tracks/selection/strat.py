"""Track SELECTION, frozen rule: "BTC core, ETH-class satellite". Spot, long-only, never above 100% invested, cash earns 0%. Decide on the UTC close of day t, trade at the open of t+1.
1 REGIME (the baseline's, unchanged): BTC close <= SMA50 -> all cash. SMA50 < BTC <= SMA200 -> 50% of equity, BTC only. BTC above both -> budget = clip(80% / BTC 20d vol, 35%, 100%).
2 WHICH ALT: exactly one, the most liquid non-BTC coin of the universe at that time (90-day average dollar volume, >= 200 days of history). In the design window it was ETH on 99% of days (XRP on 11 days, never held).
3 WHEN: in the bull regime, only while (a) at least 40% of the alts have beaten BTC over 60 days (alt demand is broad, not one coin) and (b) the alt closes above its own SMA50. Then alt share of the budget = fraction of the look-backs 14/30/60/90 days
  over which it beat BTC (0, 1/4, 1/2, 3/4 or 1). The rest of the budget is ALWAYS in BTC, never idle.
4 TRADING: re-decide on Sunday's close, on any regime change, and on the day a held alt closes below its SMA50. Skip changes smaller than 5% of equity. No stops, no profit lock, no other coins."""
import functools, glob, os
from dataclasses import dataclass, replace
import numpy as np, pandas as pd
import universe as U
from common import DATA

@dataclass(frozen=True)
class R:
    hs: tuple = (14, 30, 60, 90); sma: int = 50; breadth: float = .4; bn: int = 60; ln: int = 90; mindays: int = 200; band: float = .05
    fast: int = 50; slow: int = 200; bear: float = .5; vt: float = .8; vlo: float = .35; vn: int = 20; weekday: int = 6; fee: float = .0015; delay: int = 0

@functools.lru_cache(maxsize=4)
def data(coins):
    """CryptoData plus .V = daily dollar volume per column (crypto_pit files; NaN where unknown)"""
    D = U.crypto(coins); V = {}
    for g in sorted(glob.glob(str(DATA / "crypto_pit/*.parquet"))): v = pd.read_parquet(g, columns=["v"]).v; v.index = pd.DatetimeIndex(v.index); V[os.path.basename(g)[:-8]] = v
    D.V = pd.DataFrame({c: V.get(c.split("#")[0], pd.Series(dtype=float)).reindex(D.idx) for c in D.names}, index=D.idx).astype(float); return D

def back(x, n): y = np.full_like(x, np.nan); y[n:] = x[:-n]; return y
def signals(D, p):
    """target weights W[t] from information up to the close of t, BTC regime, alt-above-SMA flags"""
    C, B = D.C, D.btc; T, N = C.shape; rel = np.log(C) - np.log(C[:, [B]]); f, s = D.sma(p.fast)[:, B], D.sma(p.slow)[:, B]
    reg = np.where((C[:, B] <= f) | ~np.isfinite(s), 0, np.where(C[:, B] > s, 2, 1))
    el = (D.age >= p.mindays) & np.isfinite(C); el[:, B] = False; dv = D.V.rolling(p.ln, min_periods=min(60, p.ln)).mean().values; dv = np.where(el, dv, np.nan)
    j = np.where(np.isfinite(dv).any(1), np.argmax(np.nan_to_num(dv, nan=-1.), 1), D.names.index("ETH")); j = np.where(el[np.arange(T), j], j, -1)     # no volume data (before 2017-11): ETH, the largest alt then
    past = rel - back(rel, p.bn); br = ((past > 0) & el).sum(1) / np.maximum((el & np.isfinite(past)).sum(1), 1); above = C > D.sma(p.sma)
    vote = np.mean([np.nan_to_num(rel - back(rel, h), nan=-1.) > 0 for h in p.hs], 0); W = np.zeros((T, N)); r = np.arange(T); on = (reg == 2) & (br >= p.breadth) & (j >= 0) & above[r, j]
    W[r[on], j[on]] = vote[on, j[on]]; W[:, B] = 1 - W.sum(1); cap = np.nan_to_num(np.clip(p.vt / D.vol(p.vn)[:, B], p.vlo, 1.))
    return W * np.select([reg == 0, reg == 1], [0., p.bear], cap)[:, None], reg, above

def run(D, start, end, p=R(), detail=False):
    idx, C, O, B = D.idx, D.C, D.O, D.btc; i0 = idx.searchsorted(pd.Timestamp(start)); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; W, reg, above = signals(D, p); N = C.shape[1]
    cash, n = 1., np.zeros(N); last = pd.DataFrame(C[:i0]).ffill().fillna(0).values[-1]; nav = np.full(len(idx), np.nan); q, H, orders, turn = [], np.zeros((len(idx), N)), {}, 0.
    for t in range(i0 - 1, i1 + 1):
        if q and q[0][0] <= t:                                                # fills at today's open; units were fixed at the decision close
            _, w, units = q.pop(0); live = np.isfinite(O[t]) & (O[t] > 0); px = np.where(live, O[t], last); cur = n * px; d = np.where(np.isnan(w), 0., np.nan_to_num(units) * px - cur)
            sell = -np.minimum(d, 0); cash += sell.sum() * (1 - p.fee); buy = np.where(live, np.maximum(d, 0), 0); need = buy.sum() * (1 + p.fee); buy = buy * min(1., cash / need) if need > 0 else buy; cash -= buy.sum() * (1 + p.fee)
            n = np.where(w == 0, 0., n + (buy - sell) / np.where(px > 0, px, 1)); turn += (buy.sum() + sell.sum()) / nav[t - 1]
        last = np.where(np.isfinite(C[t]), C[t], last); v = n * last; eq = cash + v.sum(); nav[t] = eq; H[t] = v / eq
        if t == i1: break
        held = n > 0; held[B] = False
        if idx[t].dayofweek == p.weekday or t == i0 - 1 or reg[t] != reg[t - 1] or (held & ~above[t]).any():
            cur = v / eq
            for _, w, _ in q: cur = np.where(np.isnan(w), cur, w)             # orders still on the way (delay > 0)
            w = np.where((np.abs(W[t] - cur) < p.band) & ~((W[t] == 0) & (cur > 0)), np.nan, W[t])
            if np.isfinite(w).any(): q.append((t + 1 + p.delay, w, w * eq / np.where(last > 0, last, np.nan))); orders[idx[t]] = pd.Series(w, D.names).dropna()
    s = pd.Series(np.r_[1., nav[i0:i1 + 1]], index=idx[i0 - 1:i1 + 1])
    return s if not detail else dict(nav=s, H=pd.DataFrame(H, idx, D.names).iloc[i0:i1 + 1], orders=orders, turn=turn / ((i1 - i0) / 365.25))

def params(draw):
    """draw 0 = frozen; draw >= 1 = every numeric parameter moved by up to +-20%, and a random decision weekday"""
    if not draw: return R()
    r = np.random.default_rng(draw); j = lambda v: v * r.uniform(.8, 1.2); i = lambda v: int(round(j(v))); d = R()
    return R(hs=tuple(i(h) for h in d.hs), sma=i(d.sma), breadth=j(d.breadth), bn=i(d.bn), ln=i(d.ln), mindays=i(d.mindays), band=j(d.band), fast=i(d.fast), slow=i(d.slow), bear=j(d.bear), vt=j(d.vt), vlo=j(d.vlo), vn=i(d.vn), weekday=int(r.integers(0, 7)))
def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0): p = params(draw); return run(data(coins), start, end, replace(p, fee=p.fee * fee_mult, delay=delay))
