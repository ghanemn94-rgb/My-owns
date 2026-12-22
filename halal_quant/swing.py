"""Swing simulator with resting limit orders and T+1 settled cash. All arrays are [day, stock], split-adjusted. Row t-1 decides, day t trades.
run(D, score, K, entry='open'|'limit', lim=None, stop=None, target=None, xsig=None, hold=0, level='base', ...)
  score[t-1,j]  higher = first; nan = no signal (halal/liquidity eligibility is enforced here)
  lim[t-1,j]    buy-limit price for day t. Fills at min(open, lim) only if low <= lim - pen. At most (free slots) orders rest at once because each reserves settled cash
  stop[t-1,j]   fixed protective stop set at entry (also active on the entry day, conservative); gap fills at the open; extra half-spread
  target[t,j]   sell-limit price valid on day t+1 (so it can change daily); needs trade-through; never on the entry day. tgt_entry = fixed fraction above entry price instead
  xsig[t,j]     sell at the open of t+1;  hold = max sessions held, then sell at the next open
Proceeds of a sale on day t can fund buys only from day t+1. No leverage, idle cash 0%. Delisting: last price with the -30% haircut already used in this project."""
import numpy as np, pandas as pd, numba as nb, intra as I, engine
@nb.njit(cache=True)
def _s(O, H, L, C, score, lim, stop, target, xsig, co, cl, cs, pn, adv, last, hc, K, hold, uselim, tge, t0, t1, cash0, part):
    T, N = O.shape; pos = np.full(K, -1); sh = np.zeros(K); ep = np.zeros(K); st = np.zeros(K); et = np.zeros(K, np.int64); pend = np.zeros(K, np.int64); lp = np.zeros(K); ec = np.zeros(K); cash = cash0; eqp = cash0; eq = np.full(T, np.nan); ex = np.zeros(T); held = np.zeros(N, np.bool_); TR = []; nsig = 0; nfill = 0
    for t in range(t0, t1):
        new = 0.0                                                              # proceeds of today, usable tomorrow
        settled = cash; slots = 0
        for k in range(K): slots += pos[k] < 0                                  # slots free before today's sales: money sold today is not settled
        for k in range(K):
            j = pos[k]
            if j < 0: continue
            px = 0.; w = 0; c = co[t, j]
            if t > last[j]: px = lp[k] * (1 - hc[j]); w = 9
            elif pend[k] > 0 and not np.isnan(O[t, j]): px = O[t, j]; w = pend[k]
            if px > 0: g = sh[k] * px * (1 - c); new += g; TR.append((et[k], t, j, ep[k], px, g - ec[k], g / ec[k] - 1, w)); pos[k] = -1; held[j] = False; pend[k] = 0
        row = score[t - 1]; idx = np.where(~np.isnan(row))[0]
        if slots > 0 and len(idx) > 0:
            idx = idx[np.argsort(-row[idx])]; q = 0; nsig += len(idx)
            for j in idx:
                if q >= slots: break
                if held[j] or np.isnan(O[t, j]) or t > last[j]: continue
                if uselim:
                    q += 1; x = lim[t - 1, j]                                   # the order rests and reserves cash whether or not it fills
                    if np.isnan(x) or not (L[t, j] <= x - pn[t, j]): continue
                    px = min(O[t, j], x); c = cl[t, j] if O[t, j] > x else co[t, j]
                else: px = O[t, j]; c = co[t, j]; q += 1
                s = stop[t - 1, j]
                if not np.isnan(s) and px <= s: continue
                tg = min(eqp / K, settled / (1 + c), part * adv[t - 1, j])
                if tg < .25 * eqp / K: continue
                for k in range(K):
                    if pos[k] < 0: break
                pos[k] = j; held[j] = True; sh[k] = tg / px; ep[k] = px; ec[k] = tg * (1 + c); settled -= ec[k]; et[k] = t; st[k] = -1. if np.isnan(s) else s; lp[k] = px; pend[k] = 0; nfill += 1
        cash = settled; v = 0.
        for k in range(K):
            j = pos[k]
            if j < 0: continue
            if np.isnan(C[t, j]): v += sh[k] * lp[k]; continue
            px = 0.; w = 0; c = 0.; o = O[t, j] if t > et[k] else ep[k]; tg = ep[k] * (1 + tge) if tge > 0 else target[t - 1, j]
            if st[k] > 0 and L[t, j] <= st[k]: px = min(o, st[k]); w = 1; c = cs[t, j]
            elif t > et[k] and not np.isnan(tg) and H[t, j] >= tg + pn[t, j]: px = max(o, tg); w = 2; c = cl[t, j] if o < tg else co[t, j]
            if px > 0: g = sh[k] * px * (1 - c); new += g; TR.append((et[k], t, j, ep[k], px, g - ec[k], g / ec[k] - 1, w)); pos[k] = -1; held[j] = False; continue
            lp[k] = C[t, j]; v += sh[k] * lp[k]
            if xsig[t, j]: pend[k] = 3
            elif hold > 0 and t - et[k] + 1 >= hold: pend[k] = 4
        cash += new; eqp = cash + v; eq[t] = eqp; ex[t] = v / eqp
    for k in range(K):
        if pos[k] >= 0: g = sh[k] * lp[k]; TR.append((et[k], t1 - 1, pos[k], ep[k], lp[k], g - ec[k], g / ec[k] - 1, 8))
    return eq, ex, TR, nsig, nfill
def cost_mats(D, level='base', notional=1e4, mult=1.0):
    k = ('_cm', level, notional)
    if k not in D: a = (D['raw_c'], D['adv'], D['mc']); h = I.half_spread(*a, level); c = I.commission(D['raw_c'], notional, level); f = D['c'] / D['raw_c']; op = np.maximum(h * (2 if level == 'base' else 1.5), D['cost'] if level == 'base' else 0) + c; D[k] = (op, c, op + (h if level == 'base' else 0), I.pen(*a, level) * f)
    o, l, s, p = D[k]; return np.nan_to_num(o, nan=.003) * mult, np.nan_to_num(l, nan=.001) * mult, np.nan_to_num(s, nan=.003) * mult, np.nan_to_num(p, nan=.01)
def run(D, score, K=5, entry='open', lim=None, stop=None, target=None, tgt_entry=0.0, xsig=None, hold=0, level='base', mult=1.0, start='2015-01-01', end='2020-12-31', cash0=5e4, part=.01):
    T, N = D['c'].shape; z = np.full((T, N), np.nan); s = np.where(D['elig'], np.asarray(score, float), np.nan); co, cl, cs, pn = cost_mats(D, level, 5e4 / K, mult); d = D['dates']; t0 = max(1, d.searchsorted(pd.Timestamp(start))); t1 = d.searchsorted(pd.Timestamp(end), side='right'); g = lambda a: z if a is None else np.asarray(a, float)
    eq, ex, TR, ns, nf = _s(D['o'], D['h'], D['l'], D['c'], s, g(lim), g(stop), g(target), np.zeros((T, N), bool) if xsig is None else np.asarray(xsig, bool), co, cl, cs, pn, D['adv'], D['lastidx'], D['haircut'], K, hold, entry == 'limit', tgt_entry, t0, t1, cash0, part)
    tr = pd.DataFrame(TR, columns=['t_in', 't_out', 'j', 'p_in', 'p_out', 'pnl', 'net', 'why']); r = pd.Series(eq[t0:t1], d[t0:t1]).pct_change(); r.iloc[0] = eq[t0] / cash0 - 1; tr['ticker'] = D['meta'].ticker.values[tr.j.astype(int)] if len(tr) else []
    o = engine.stats(r); o.update(trades=len(tr), win=100 * (tr.net > 0).mean() if len(tr) else np.nan, net_bp=1e4 * tr.net.mean() if len(tr) else np.nan, gross_bp=1e4 * (tr.p_out / tr.p_in - 1).mean() if len(tr) else np.nan, hold=(tr.t_out - tr.t_in).mean() if len(tr) else np.nan, expo=ex[t0:t1].mean(), by_year={y: round(100 * ((1 + q).prod() - 1), 1) for y, q in r.groupby(r.index.year)}); return dict(r=r, tr=tr, s=o)
