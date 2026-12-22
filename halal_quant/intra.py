"""Intraday research kit on minute cubes.
Design lock: open_years(2015..2020) always works; any year >= 2021 raises unless FROZEN_INTRADAY.json exists.

Y = year(y, D)  -> object with X (n,390,5: o,h,l,c,v; NaN = no trade in that minute), t (row in daily panel), j (column in daily panel D), d (dates) and lagged daily features in RAW price units:
   pc prior close, atr prior 20d ATR, adv prior 20d dollar volume, mc prior market cap, el prior-close halal eligibility, mom6 prior 126d momentum rank (0-1), v50 prior 50d mean share volume, big (large-cap bucket), hs 'half-spread+fee' base cost per side
minute index: 0 = 09:30 bar ... 389 = 15:59 bar. A signal computed with bar m may trade no earlier than the OPEN of bar m+1.
"""
import os, json, numpy as np, pandas as pd, numba as nb, lib
R = lib.ROOT; HERE = os.path.dirname(os.path.abspath(__file__)); O, H, L, C, V = range(5)

class year:
    def __init__(s, y, D):
        if y >= 2021 and not os.path.exists(f'{HERE}/FROZEN_INTRADAY.json'): raise RuntimeError('minute OOS is locked until FROZEN_INTRADAY.json is committed')
        P = f"{R}/{'minute_design' if y <= 2020 else 'minute_oos'}"; s.X = np.load(f'{P}/{y}.npy', mmap_mode='r'); ix = pd.read_parquet(f'{P}/{y}_ix.parquet'); col = pd.Series(np.arange(len(D['meta'])), index=D['meta'].sid); row = pd.Series(np.arange(len(D['dates'])), index=D['dates'])
        s.ix = ix; s.y = y; s.d = ix.d.values; s.t = row.reindex(ix.d).fillna(-1).values.astype('int64'); s.j = col.reindex(ix.sid).fillna(-1).values.astype('int64'); s.ticker = ix.ticker.values; s.nmin = ix.nmin.values
        ok = (s.t > 0) & (s.j >= 0); t, j = np.where(ok, s.t, 1), np.where(ok, s.j, 0); f = D['raw_c'][t, j] / D['c'][t, j]                         # adjusted -> raw units of the day (a split factor, not a signal)
        g = lambda a: np.where(ok, a[t - 1, j], np.nan); s.pc = np.where(ok, D['pc'][t, j], np.nan) * f; s.atr = g(D['atr']) * f; s.adv = g(D['adv']); s.mc = g(D['mc']); s.el = ok & (np.where(ok, D['elig'][t - 1, j], False)); s.cost = g(D['cost'])
        if '_mom6' not in D: D['_mom6'] = lib.rank(lib.ret(D['c'], 126), D['liq']); D['_v50'] = lib.sma(D['v'], 50); D['_s20'] = lib.sma(D['c'], 20); D['_s50'] = lib.sma(D['c'], 50); D['_s200'] = lib.sma(D['c'], 200); D['_or5'] = lib.sma(D['orv5'], 14); D['_or30'] = lib.sma(D['orv30'], 14)
        s.mom6 = g(D['_mom6']); s.v50 = g(D['_v50']) / f; s.s20 = g(D['_s20']) * f; s.s50 = g(D['_s50']) * f; s.s200 = g(D['_s200']) * f; s.or5 = g(D['_or5']) / f; s.or30 = g(D['_or30']) / f; s.big = (s.mc >= 10e9) & (s.adv >= 100e6)
        spy = D['SPY']; m = (spy > spy.rolling(200).mean()).values.astype(float); s.spyup = np.where(ok, m[t - 1], np.nan)

@nb.njit(cache=True)
def walk(X, r, m0, p0, stop, target, trail, tmax, passive_tp=True, tick=0.01):
    """Manage one long trade. Entered during/at the open of bar m0 at price p0. stop/target absolute prices (nan = none), trail = distance below highest CLOSE so far (nan = none), tmax = last bar; time exit at that bar's close (389 = the closing print).
    Conservative: stop is checked before target, also on the entry bar; target not allowed on the entry bar; a target needs a trade-through of one tick; a gap below the stop fills at the bar open. returns (exit bar, exit price, reason 1=stop 2=target 3=time)"""
    hi = p0; last = p0; lm = m0
    for m in range(m0, tmax + 1):
        o = X[r, m, 0]
        if np.isnan(o): continue
        h, l, c = X[r, m, 1], X[r, m, 2], X[r, m, 3]; s = stop
        if not np.isnan(trail): s = hi - trail if np.isnan(stop) else max(stop, hi - trail)
        if not np.isnan(s) and l <= s: return m, (min(o, s) if m > m0 else min(p0, s)), 1
        if m > m0 and not np.isnan(target) and h >= target + (tick if passive_tp else 0.0): return m, max(o, target), 2
        hi = max(hi, c); last = c; lm = m
    return lm, last, 3

@nb.njit(cache=True)
def fill_limit(X, r, m0, m1, lim, tick=0.01):
    """First bar in [m0,m1] that trades THROUGH a resting buy limit by >= one tick. returns (bar, fill price) or (-1, nan). A gap below the limit fills at the bar open."""
    for m in range(m0, m1 + 1):
        o = X[r, m, 0]
        if np.isnan(o): continue
        if X[r, m, 2] <= lim - tick: return m, min(o, lim)
    return -1, np.nan

def book(T, K=5, mode='cash', cost=None, cash0=5e4, days=None, weight=None):
    """Portfolio from candidate trades. T: DataFrame with t (day row), m_in, m_out, p_in, p_out, score, c_in, c_out (per-side cost fractions). All trades are same-day.
    Each trade takes 1/K of start-of-day equity. mode 'cash': every dollar can be used once per day (T+1 settlement, so at most K trades a day). mode 'recycle': proceeds are reusable from the next minute (needs a margin-type account, no borrowing): at most K open at once.
    Signals are taken in time order; ties by higher score. cost: None = use c_in/c_out, float = flat per-side bp. returns dict with daily returns r (Series over `days`), stats and the taken trades."""
    T = T.sort_values(['t', 'm_in', 'score'], ascending=[True, True, False]).reset_index(drop=True); t, a, b = T.t.values.astype('int64'), T.m_in.values.astype('int64'), T.m_out.values.astype('int64'); take = _take(t, a, b, K, mode == 'cash'); G = T[take].copy()
    ci = G.c_in.values if cost is None else cost / 1e4; co = G.c_out.values if cost is None else cost / 1e4; G['gross'] = G.p_out / G.p_in - 1; G['net'] = G.p_out * (1 - co) / (G.p_in * (1 + ci)) - 1
    days = np.unique(t) if days is None else np.asarray(days); r = (G.groupby('t').net.sum() / K).reindex(days, fill_value=0.0); rg = (G.groupby('t').gross.sum() / K).reindex(days, fill_value=0.0); return dict(r=r, G=G, s=stats(r, rg, G, K))
@nb.njit(cache=True)
def _take(t, a, b, K, cash):
    n = len(t); out = np.zeros(n, nb.boolean); cur = -1; used = 0; end = np.zeros(K, nb.int64)
    for i in range(n):
        if t[i] != cur: cur = t[i]; used = 0; end[:] = -1
        if cash:
            if used < K: out[i] = True; used += 1
        else:
            for k in range(K):
                if end[k] < a[i]: out[i] = True; end[k] = b[i]; break
    return out
def stats(r, rg, G, K):
    e = (1 + r).cumprod(); n = len(r); g = np.log(e.iloc[-1]) / n if e.iloc[-1] > 0 else -1; dd = (e / np.maximum(e.cummax(), 1) - 1).min(); be = 1e4 * G.gross.mean() / 2 if len(G) else np.nan; x = G.gross
    return dict(day_net=100 * (np.exp(g) - 1), day_gross=100 * (np.exp(np.log1p(rg).mean()) - 1), CAGR=100 * (np.exp(252 * g) - 1), DD=100 * dd, sharpe=r.mean() / r.std() * 252 ** .5 if r.std() > 0 else 0, trades=len(G), per_day=len(G) / n, win=100 * (G.net > 0).mean() if len(G) else np.nan, gross_bp=1e4 * x.mean() if len(G) else np.nan, t_stat=x.mean() / x.std() * len(x) ** .5 if len(G) > 2 else np.nan, breakeven_bp_side=be, net_bp=1e4 * G.net.mean() if len(G) else np.nan)
def costs(Y, r, kind='base', side='market'):
    """per-side cost fraction incl. broker fee (~1 bp) for stock-day rows r. 'opt' = best realistic case, 'base' = 5 bp large / 10 bp others, 'user' = the 10 bp intraday floor of the brief (15 bp below $100M ADV). side 'limit' = resting order that needs a trade-through: fee only (opt 1 bp, base 2 bp, user 5 bp)."""
    big = Y.big[r]
    if side == 'limit': return np.full(len(r), dict(opt=1e-4, base=2e-4, user=5e-4)[kind])
    return np.where(big, *dict(opt=(2e-4, 5e-4), base=(5e-4, 10e-4), user=(10e-4, 15e-4))[kind])

# ---------- researched cost model (SEC 2022 Table 9 half-spreads, time-of-day factor, per-share commission) ----------
def half_spread(px, adv, mc, level='base'):
    """day-average half-spread in fraction of price. buckets: ADV>=1B | mcap>=10B & ADV>=100M | ADV>=100M | rest; half-cent tick floor."""
    px, adv, mc = map(np.asarray, (px, adv, mc)); b = level == 'base'; h = np.select([adv >= 1e9, (mc >= 10e9) & (adv >= 1e8), adv >= 1e8], [1.5, 3., 5.] if b else [.7, 1., 2.5], 10. if b else 5.) / 1e4; return np.maximum(h, (.005 if b else .0018) / px)
def commission(px, notional, level='base'):
    """per side, fraction. base = $0.015/share, min $1.89, +15% VAT (assumed standard Abyan rate); opt = $0.005/share, min $1."""
    q = notional / np.asarray(px); return np.maximum(.015 * q, 1.89) * 1.15 / notional if level == 'base' else np.maximum(.005 * q, 1.) / notional
def side_cost(px, adv, mc, m, order='market', level='base', notional=1e4, play=False):
    """per-side cost fraction. m = minute bar of the fill (0..389). order: market | stop (extra half-spread in base) | limit (commission only; use pen() as the trade-through) | close (closing print). play = stock in play (gap>=4% or first-5-min relative volume>=2): wider spread before 10:00. Swing fills at the daily open: use order='open'."""
    h = half_spread(px, adv, mc, level); k = commission(px, notional, level); b = level == 'base'
    if order == 'limit': return k
    if order == 'close': ab = (np.asarray(adv) >= 1e9) | ((np.asarray(mc) >= 10e9) & (np.asarray(adv) >= 1e8)); return np.where(ab, 3. if b else 1.5, 5.5 if b else 3.) / 1e4 + k      # fixed before the freeze: mid-caps (mcap < $10B) pay the C/D rate
    if order == 'open': return h * (2. if b else 1.5) + k
    f = np.maximum(.6, .6 * (390 / np.maximum(np.asarray(m, float), 5)) ** .4); f = f if b else 1 + (f - 1) / 2; s = h * f; s = np.where(np.asarray(play) & (np.asarray(m) < 30), np.maximum(s, 9e-4 if b else 5e-4), s); return s * (2 if order == 'stop' and b else 1) + k
def pen(px, adv, mc, level='base'): """trade-through (in $) needed before a resting limit counts as filled"""; return np.maximum(.01, half_spread(px, adv, mc, 'base') * np.asarray(px)) if level == 'base' else np.full(np.shape(px), .01)
