"""Event-driven long-only, unlevered portfolio simulator. Signals known at close t-1 (or by the stated fill time on t) -> filled on t. Cash earns 0%."""
import numpy as np, pandas as pd
from numba import njit

@njit(cache=True)
def _sim(O, H, L, C, FILL, score, typ, stop0, atr, xsig, regime, ma_tr, cost, adv, spsk, lastidx, P, K, cash0, max_part, park_cost, slip_stop, t0, t1, haircut):
    """P[type] = [trail_atr, max_hold, take_profit, exit_on_regime, breakeven_at, weight_mult]; xsig[type,t,j] = exit at next open."""
    T, N = O.shape; pos = np.full(K, -1); sh = np.zeros(K); ep = np.zeros(K); ec = np.zeros(K); st = np.zeros(K); hi = np.zeros(K); et = np.zeros(K, np.int64); ty = np.zeros(K, np.int64)
    pend = np.zeros(K, np.int64); lastp = np.zeros(K); cash = cash0; parked = 0.0; eq = np.full(T, np.nan); expo = np.zeros(T); turn = np.zeros(T); TR = []
    held = np.zeros(N, np.bool_); eqp = cash0
    for t in range(t0, t1):
        # --- parking asset marks (open-to-open ignored: earns close-to-close return while parked)
        if parked > 0 and not np.isnan(spsk[t]): parked *= 1 + spsk[t]
        # --- exits at the open
        for k in range(K):
            j = pos[k]
            if j < 0: continue
            px = 0.0; why = 0
            if t > lastidx[j]:
                px = lastp[k] * (1 - haircut[j]); why = 9
            elif pend[k] > 0 and not np.isnan(O[t, j]):
                px = O[t, j]; why = pend[k]
            if px > 0:
                g = sh[k] * px; f = g * cost[t, j]; cash += g - f; turn[t] += g; TR.append((et[k], t, j, ty[k], ep[k], px, sh[k], g - f - ec[k], why)); pos[k] = -1; held[j] = False; pend[k] = 0
        # --- entries on day t using scores stamped t-1
        if regime[t - 1] > 0 or True:
            free = 0
            for k in range(K): free += pos[k] < 0
            if free > 0:
                row = score[t - 1]; idx = np.where(~np.isnan(row))[0]
                if len(idx) > 0:
                    idx = idx[np.argsort(-row[idx])]; q = 0
                    for j in idx:
                        if free == 0: break
                        if held[j] or np.isnan(FILL[t, j]) or t > lastidx[j]: continue
                        tt = typ[t - 1, j]
                        if P[tt, 3] >= 1 and regime[t - 1] <= 0: continue
                        s0 = stop0[t - 1, j]; px = FILL[t, j]
                        if not np.isnan(s0) and px <= s0: continue
                        if parked > 0: x = parked; parked = 0.0; cash += x * (1 - park_cost)
                        tgt = min(eqp * P[tt, 5] / K, cash / (1 + cost[t, j]), max_part * adv[t - 1, j])
                        if tgt < 0.25 * eqp / K and tgt < 500: continue
                        for k in range(K):
                            if pos[k] < 0: break
                        pos[k] = j; held[j] = True; sh[k] = tgt / px; ep[k] = px; ec[k] = tgt * (1 + cost[t, j]); cash -= ec[k]; turn[t] += tgt; et[k] = t; ty[k] = tt; hi[k] = px; pend[k] = 0; lastp[k] = px
                        st[k] = s0 if not np.isnan(s0) else -1.0; free -= 1
        # --- intraday stops / targets, then close-of-day decisions
        v = 0.0
        for k in range(K):
            j = pos[k]
            if j < 0: continue
            if np.isnan(C[t, j]): v += sh[k] * lastp[k]; continue
            tt = ty[k]; o = O[t, j] if t > et[k] else ep[k]
            px = 0.0; why = 0
            if st[k] > 0 and L[t, j] < st[k]: px = min(o, st[k]) * (1 - slip_stop); why = 1
            elif P[tt, 2] > 0 and H[t, j] >= ep[k] * (1 + P[tt, 2]) : px = max(o, ep[k] * (1 + P[tt, 2])); why = 2
            if px > 0:
                g = sh[k] * px; f = g * cost[t, j]; cash += g - f; turn[t] += g; TR.append((et[k], t, j, tt, ep[k], px, sh[k], g - f - ec[k], why)); pos[k] = -1; held[j] = False; continue
            c = C[t, j]; lastp[k] = c; v += sh[k] * c; hi[k] = max(hi[k], c)
            if P[tt, 0] > 0 and not np.isnan(atr[t, j]): st[k] = max(st[k], hi[k] - P[tt, 0] * atr[t, j])
            if P[tt, 4] > 0 and hi[k] >= ep[k] * (1 + P[tt, 4]): st[k] = max(st[k], ep[k])
            if xsig[tt, t, j]: pend[k] = 3
            elif P[tt, 1] > 0 and t - et[k] + 1 >= P[tt, 1]: pend[k] = 4
            elif P[tt, 3] >= 2 and regime[t] <= 0: pend[k] = 5
        # --- park idle cash in sukuk ETF only while the regime filter is off
        if regime[t] <= 0 and parked == 0 and cash > 100 and t + 1 < T and not np.isnan(spsk[min(t + 1, T - 1)]) and v < 0.5 * eqp: parked = cash * (1 - park_cost); cash = 0.0
        elif regime[t] > 0 and parked > 0: cash += parked * (1 - park_cost); parked = 0.0
        eqp = cash + v + parked; eq[t] = eqp; expo[t] = v / eqp
    for k in range(K):                      # mark open positions as trades at the end
        if pos[k] >= 0: j = pos[k]; g = sh[k] * lastp[k]; TR.append((et[k], t1 - 1, j, ty[k], ep[k], lastp[k], sh[k], g * (1 - cost[t1 - 1, j]) - ec[k], 8))
    return eq, expo, turn, TR

COL = ['t_in', 't_out', 'j', 'type', 'p_in', 'p_out', 'shares', 'pnl', 'why']

class Book:
    """Holds price matrices and runs strategies on [start, end]."""
    def __init__(s, D, cost_mult=1.0, max_part=0.01):
        s.D = D; s.cm = cost_mult; s.max_part = max_part
    def run(s, score, types, stop0=None, typ=None, K=4, start='2015-01-01', end='2020-12-31', fill='o', regime=None, cash0=50_000., cost_mult=None, slip_stop=0.0005, park=True, ban=None, max_part=None):
        D = s.D; T, N = D['c'].shape; cm = s.cm if cost_mult is None else cost_mult
        score = np.asarray(score, 'float64').copy(); score[~D['elig']] = np.nan
        if ban is not None: score[:, ban] = np.nan
        P = np.array([[y.get('trail', 0), y.get('hold', 0), y.get('tp', 0), y.get('reg', 0), y.get('be', 0), y.get('w', 1.0)] for y in types], 'float64')
        xs = np.stack([y['exit'] if y.get('exit') is not None else np.zeros((T, N), bool) for y in types])
        typ = np.zeros((T, N), 'int8') if typ is None else typ; stop0 = np.full((T, N), np.nan) if stop0 is None else np.asarray(stop0, 'float64')
        regime = np.ones(T) if regime is None else np.asarray(regime, 'float64'); dt = D['dates']; t0 = max(1, dt.searchsorted(pd.Timestamp(start))); t1 = dt.searchsorted(pd.Timestamp(end), side='right')
        spsk = D['spsk'] if park else np.full(T, np.nan)
        eq, ex, tu, TR = _sim(D['o'], D['h'], D['l'], D['c'], D[fill], score, typ, stop0, D['atr'], xs, regime, D['c'], D['cost'] * cm, D['adv'], spsk, D['lastidx'], P, K, cash0, s.max_part if max_part is None else max_part, 0.0003 * cm, slip_stop * cm, t0, t1, D['haircut'])
        tr = pd.DataFrame(TR, columns=COL); tr['ticker'] = D['meta'].ticker.values[tr.j.values.astype(int)] if len(tr) else []; tr['in'] = dt[tr.t_in.values.astype(int)] if len(tr) else []; tr['out'] = dt[tr.t_out.values.astype(int)] if len(tr) else []
        return Res(pd.Series(eq[t0:t1], dt[t0:t1]), tr, ex[t0:t1], tu[t0:t1], cash0)

class Res:
    def __init__(s, eq, tr, ex, tu, c0): s.eq, s.tr, s.ex, s.tu, s.c0 = eq, tr, ex, tu, c0; s.r = eq.pct_change(); s.r.iloc[0] = eq.iloc[0] / c0 - 1
    def stats(s): return stats(s.r, s.tr, s.ex, s.tu, s.eq)

def stats(r, tr=None, ex=None, tu=None, eq=None):
    n = len(r); g = float((1 + r).prod()); cagr = g ** (252 / n) - 1; e = (1 + r).cumprod(); dd = float((e / e.cummax().clip(lower=1) - 1).min())
    o = dict(net_day_geo=100 * (g ** (1 / n) - 1), net_day_avg=100 * r.mean(), CAGR=100 * cagr, end50k=50_000 * g, maxDD=100 * dd, sharpe=r.mean() / r.std() * 252 ** .5 if r.std() > 0 else 0, calmar=cagr / -dd if dd < 0 else np.nan, vol=100 * r.std() * 252 ** .5)
    if tr is not None and len(tr):
        w = tr.pnl > 0; o.update(trades=len(tr), win=100 * w.mean(), PF=tr.pnl[w].sum() / max(1e-9, -tr.pnl[~w].sum()), hold=float((tr.t_out - tr.t_in).mean()), expo=float(np.mean(ex)), turn_yr=float((tu / eq.values).sum() / n * 252 / 2))
    return o
