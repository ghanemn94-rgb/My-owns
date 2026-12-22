"""Strategy families. Each returns kwargs for engine.Book.run: score/types/stop0/typ/regime/K. Row t uses information available at close t."""
import numpy as np, pandas as pd
from lib import *

def _c(D, k, f):                                   # memoise features on the data dict
    q = D.setdefault('_cache', {}); 
    if k not in q: q[k] = f()
    return q[k]
def R(D, n, s=0): return _c(D, ('ret', n, s), lambda: ret(D['c'], n, s))
def SMA(D, n): return _c(D, ('sma', n), lambda: sma(D['c'], n))
def VOL(D, n): return _c(D, ('vol', n), lambda: vol(D['c'], n))
def RK(D, n, s=0): return _c(D, ('rk', n, s), lambda: rank(R(D, n, s), D['liq']))
def HH(D, n): return _c(D, ('hh', n), lambda: rmax(D['h'], n))
def LL(D, n): return _c(D, ('ll', n), lambda: rmin(D['l'], n))
def AV(D, n): return _c(D, ('av', n), lambda: sma(D['v'], n))
def REG(D, k): return _c(D, ('reg', k), lambda: regime(D, k))

def clenow(c, n):
    """annualised slope of log price x R^2 over n days (trend quality)"""
    y = np.log(df(c).ffill(limit=5)); t = pd.Series(np.arange(len(y), dtype=float)); sx = n * (n * n - 1) / 12.0; my = y.rolling(n).mean(); xy = y.mul(t, axis=0).rolling(n).mean().sub(my.mul(t.rolling(n).mean(), axis=0)) * n; b = xy / sx; vy = y.rolling(n).var(ddof=0) * n
    return (np.expm1(b * 252) * (b * xy / vy).clip(0, 1)).values
def SEC_RK(D):
    """percentile rank of the stock's industry (SIC 3-digit, min 4 liquid names, else 2-digit) by average 6-month momentum rank"""
    def f():
        r = RK(D, 126); sic = D['meta'].sic.fillna(0).astype(int).values; out = np.full(r.shape, np.nan); G = {}
        for lev in (100, 10):
            g = sic // lev
            for u in np.unique(g):
                k = g == u; n = np.isfinite(r[:, k]).sum(1); m = np.where(n >= 4, np.nanmean(np.where(np.isfinite(r[:, k]), r[:, k], np.nan), axis=1), np.nan); q = np.where(np.isfinite(m)[:, None], m[:, None], out[:, k]); out[:, k] = q
        return rank(out, D['liq'] & np.isfinite(out))
    return _c(D, ('sec',), f)
def momentum(D, lbs=((126, 0), (63, 0)), vadj=0.0, K=4, M=12, reb='W', near_high=0.75, trend=(50, 200), trail=0.0, reg='spy200', reg_mode=2, minret=0.0, max_ext=None, gmin=None, acc=None, be=0, tp=0, fast_exit=None, refill='R', sector=None, quality=0.0, minatr=0.0):
    """Concentrated cross-sectional leaders: hold top-K by blended momentum rank, sell when out of the top-M at a rebalance / trail / regime off."""
    s = np.nanmean([RK(D, n, k) for n, k in lbs], axis=0)
    if vadj: s = np.nanmean([rank(R(D, n, k) / VOL(D, 63) ** vadj, D['liq']) for n, k in lbs], axis=0)
    if quality: s = (1 - quality) * s + quality * _c(D, ('clenow',), lambda: rank(clenow(D['c'], 90), D['liq']))
    c = D['c']; ok = D['elig'] & (c >= near_high * HH(D, 252)) & (R(D, lbs[0][0], lbs[0][1]) > minret)
    for n in trend: ok &= c > SMA(D, n)
    if minatr: ok &= D['atr'] >= minatr * c
    if sector is not None: ok &= SEC_RK(D) >= sector
    if max_ext: ok &= c < max_ext * SMA(D, 50)
    if gmin is not None: ok &= np.nan_to_num(growth(D)['g'], nan=-9) >= gmin
    if acc is not None: ok &= np.nan_to_num(growth(D)['acc_g'], nan=-9) >= acc
    s = np.where(ok, s, np.nan); pos = pd.DataFrame(-s).rank(axis=1).values; rb = weekly(D) if reb == 'W' else every(D, int(reb))
    score = np.where((pos <= K * 2) & (rb[:, None] if refill == 'R' else True), s, np.nan); ex = rb[:, None] & ~(pos <= M)
    if fast_exit: ex |= c < SMA(D, fast_exit)
    return dict(score=score, types=[dict(exit=ex, trail=trail, reg=reg_mode, be=be, tp=tp)], regime=REG(D, reg), K=K)

def ep_mask(D, gap=.08, rv=3.0, clv=.5, prior=None):
    o, h, l, c, pc = D['o'], D['h'], D['l'], D['c'], D['pc']; g = o / pc - 1; x = D['v'] / lag(AV(D, 50)); cl = (c - l) / np.maximum(h - l, 1e-9)
    m = (g >= gap) & (x >= rv) & (cl >= clv) & (c > pc * (1 + gap * .75)) & D['elig'] & (g < 1.0)
    if prior is not None: m &= lag(R(D, 63)) < prior
    return m, g, x
def pivot(D, gap=.08, rv=3.0, clv=.5, prior=None, K=5, hold=60, trail=4.0, ma=None, reg='none', reg_mode=1, stop='low', rank_by='rv', be=0, gmin=None, rsmin=None):
    """Episodic pivot / PEAD: high-volume gap that holds; buy next open, stop under the event-day low, let runners run."""
    m, g, x = ep_mask(D, gap, rv, clv, prior)
    if gmin is not None: m &= np.nan_to_num(growth(D)['g'], nan=-9) >= gmin
    if rsmin is not None: m &= RK(D, 126) >= rsmin
    sc = dict(rv=x, gap=g, mom=RK(D, 126), dv=D['dv'] / D['mc'])[rank_by]
    ex = (D['c'] < SMA(D, ma)) & ~m if ma else None; st = D['l'] if stop == 'low' else D['c'] - stop * D['atr']
    return dict(score=np.where(m, sc, np.nan), types=[dict(exit=ex, trail=trail, hold=hold, reg=reg_mode, be=be)], stop0=st, regime=REG(D, reg), K=K)

def breakout(D, n=50, rs=.85, tight=.6, vx=1.5, K=5, trail=3.5, hold=0, ma=None, reg='spy200', reg_mode=1, stop=2.0, lb=126, rank_by='rs'):
    """VCP / high-tight flag: RS leader, contracting range, closes above the n-day pivot on volume."""
    c = D['c']; piv = lag(HH(D, n)); r10 = lag((HH(D, 10) - LL(D, 10)) / c); r60 = lag((HH(D, 60) - LL(D, 60)) / c); x = D['v'] / lag(AV(D, 50))
    m = D['elig'] & (c > piv) & (lag(c) <= lag(piv)) & (RK(D, lb) >= rs) & (r10 <= tight * r60) & (x >= vx) & (c > SMA(D, 50)) & (SMA(D, 50) > SMA(D, 200))
    ex = c < SMA(D, ma) if ma else None
    return dict(score=np.where(m, RK(D, lb) if rank_by == 'rs' else x, np.nan), types=[dict(exit=ex, trail=trail, hold=hold, reg=reg_mode)], stop0=c - stop * D['atr'], regime=REG(D, reg), K=K)

def pullback(D, rs=.7, r2=10, K=5, xma=5, hold=8, stop=None, reg='spy200', lb=126, drop=0.0, rank_by='rs'):
    """Short-term mean reversion inside an uptrend: RSI(2) washout in a relative-strength leader; exit on the bounce."""
    c = D['c']; q = _c(D, ('rsi2',), lambda: rsi(D['c'], 2)); m = D['elig'] & (RK(D, lb) >= rs) & (c > SMA(D, 200)) & (q < r2)
    if drop: m &= (HH(D, 10) - c) / D['atr'] >= drop
    return dict(score=np.where(m, RK(D, lb) if rank_by == 'rs' else -q, np.nan), types=[dict(exit=c > SMA(D, xma), hold=hold, reg=1)], stop0=c - stop * D['atr'] if stop else None, regime=REG(D, reg), K=K)

def combine(D, a, b, prio=(1.0, 0.0), K=5, reg_from=0):
    """Two sleeves sharing the same K slots: sleeve a is filled first each day, sleeve b uses what is left, so capital does not sit idle."""
    T, N = D['c'].shape; sa, sb = a['score'], b['score']; f = lambda s: rank(s, ~np.isnan(s)); score = np.where(~np.isnan(sa), f(sa) + prio[0] * 10, np.where(~np.isnan(sb), f(sb) + prio[1] * 10, np.nan))
    typ = np.where(~np.isnan(sa), 0, 1).astype('int8'); z = np.full((T, N), np.nan); st = np.where(typ == 0, a.get('stop0') if a.get('stop0') is not None else z, b.get('stop0') if b.get('stop0') is not None else z)
    return dict(score=score, types=[a['types'][0], b['types'][0]], typ=typ, stop0=st, regime=(a, b)[reg_from]['regime'], K=K)

def gapgo(D, gap=.08, rv=.5, K=5, hold=20, trail=0.0, ma=None, reg='none', reg_mode=1, rank_by='rv', hold_open=True, slip=.001):
    """Same-day episodic pivot: at 10:00 ET buy a >=gap opening gap whose first 30 minutes already traded rv x a normal FULL day and that trades above its open; stop at the 30-minute low. Extra 10 bp entry slippage."""
    o, pc = D['o'], D['pc']; g = o / pc - 1; x = D['orv30'] / lag(AV(D, 50)); m = (g >= gap) & (g < 1) & (x >= rv) & (D['p1000'] > D['orl30'])
    if hold_open: m &= D['p1000'] > o
    up = lambda a: np.vstack([a[1:], np.full(a.shape[1], np.nan)])                        # decision made at 10:00 on day t is stored on row t-1; the fill is the 10:00 print of day t
    if 'fill10' not in D: D['fill10'] = D['p1000'] * (1 + slip)
    sc = dict(rv=x, gap=g)[rank_by]; ex = D['c'] < SMA(D, ma) if ma else None
    return dict(score=up(np.where(m, sc, np.nan)), types=[dict(exit=ex, trail=trail, hold=hold, reg=reg_mode)], stop0=up(D['orl30']), regime=REG(D, reg), K=K, fill='fill10')

def multi(D, sleeves, K=5, reg='spy200', order=None):
    """Several sleeves share K slots and one compounding account. sleeves = [(strategy, kwargs, type overrides)]; earlier sleeves have priority for free slots each morning."""
    T, N = D['c'].shape; score = np.full((T, N), np.nan); typ = np.zeros((T, N), 'int8'); st = np.full((T, N), np.nan); types = []; n = len(sleeves)
    for i, (fn, kw, ov) in enumerate(sleeves):
        a = globals()[fn](D, **kw); m = np.isfinite(a['score']) & D['elig'] & np.isnan(score); r = rank(a['score'], np.isfinite(a['score']) & D['elig']); score[m] = r[m] + 10 * (n - i); typ[m] = i
        if a.get('stop0') is not None: st[m] = a['stop0'][m]
        types.append({**a['types'][0], **ov})
    return dict(score=score, types=types, typ=typ, stop0=st, regime=REG(D, reg), K=K)
