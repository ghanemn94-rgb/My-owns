"""Group passive_scalps: S1_DEEP_LIMIT, S2_CAPITULATION, S6_RESIDUAL_30MIN_LOSER on 2015-2020 minute cubes, strict one-turn cash account, orders reserve cash while they rest.
usage: python3 passive_scalps.py grid | improve1 | improve2 | improve3 | check       (writes results/scalp/passive_scalps.csv)

Conventions. bar m = minute m after 09:30. Orders are decided at the CLOSE of bar mp and are live from bar mp+1. Prices are raw. A = ATR20 of the prior close, pc = prior close.
Every order holds 1/K of start-of-day equity from placement until it fills (then for the rest of the day: 'cash') or expires. One filled trade per stock per day. No order is chosen by whether it fills.
Bad prints: a bar whose close is >20% from the last close and whose successor returns to within 10% of that last close is ignored. A low (high) that sticks out more than 0.5 ATR below (above) both the bar's own open/close and the last close, and is not approached to within half of that distance by the next bar, cannot fill a limit order; it still triggers stops."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import numpy as np, pandas as pd, numba as nb, lib, intra as I
W = f'{lib.ROOT}/work/ps'; OUT = os.path.join(I.HERE, 'results/scalp/passive_scalps.csv'); YEARS = range(2015, 2021); END = '2020-12-31'; BIG = 9999; EQ = 5e4

# ---------------------------------------------------------------- data
def cache(D):
    os.makedirs(W, exist_ok=True)
    for y in YEARS:
        if os.path.exists(f'{W}/x{y}.npy'): continue
        Y = I.year(y, D); m = Y.el & (Y.adv >= 1e8) & (Y.pc >= 20) & np.isfinite(Y.atr) & np.isfinite(Y.pc); rows = np.where(m)[0]; rows = rows[np.argsort(Y.t[rows], kind='stable')]; np.save(f'{W}/x{y}.npy', np.asarray(Y.X[rows]))
        pd.DataFrame({k: getattr(Y, k)[rows] for k in ['t', 'j', 'd', 'ticker', 'pc', 'atr', 'adv', 'mc', 'mom6', 'v50', 's20', 's50', 's200', 'or5', 'or30', 'spyup']}).to_parquet(f'{W}/i{y}.parquet')
KEYS = ['t', 'j', 'd', 'ticker', 'pc', 'atr', 'adv', 'mc', 'mom6', 'v50', 's20', 's50', 's200', 'or5', 'or30', 'spyup']
def cache_wide(D):
    """extra names for the 'wide' cells: ADV $20-100M or price $10-20, ATR20/price >= 3%, halal at the prior close"""
    for y in YEARS:
        if os.path.exists(f'{W}/iw{y}.parquet'): continue
        Y = I.year(y, D); m = Y.el & (Y.adv >= 2e7) & (Y.pc >= 10) & np.isfinite(Y.atr) & np.isfinite(Y.pc) & (Y.atr / Y.pc >= .03) & ~((Y.adv >= 1e8) & (Y.pc >= 20)); rows = np.where(m)[0]; rows = rows[np.argsort(Y.t[rows], kind='stable')]; np.save(f'{W}/xw{y}.npy', np.asarray(Y.X[rows])); pd.DataFrame({k: getattr(Y, k)[rows] for k in KEYS}).to_parquet(f'{W}/iw{y}.parquet')
@nb.njit(parallel=True, cache=True)
def clean(X, atr, last):
    """in place on X: bad bars -> nan, bars after the session end -> nan. returns limit-fill low/high (XL, XH)"""
    n = len(X); XL = np.full((n, 390), np.nan, np.float32); XH = np.full((n, 390), np.nan, np.float32); nbad = np.zeros(n, np.int64)
    for i in nb.prange(n):
        X[i, last[i] + 1:, :] = np.nan; lc = np.nan
        for m in range(390):
            c = X[i, m, 3]
            if np.isnan(c): continue
            nx = -1
            for q in range(m + 1, 390):
                if not np.isnan(X[i, q, 3]): nx = q; break
            if not np.isnan(lc) and abs(c / lc - 1) > .2 and nx > 0 and abs(X[i, nx, 3] / lc - 1) < .1: X[i, m, :] = np.nan; nbad[i] += 1; continue
            o, h, l = X[i, m, 0], X[i, m, 1], X[i, m, 2]; b = min(o, c); u = max(o, c)
            if not np.isnan(lc): b = min(b, lc); u = max(u, lc)
            XL[i, m] = l; XH[i, m] = h; w = .5 * atr[i]
            if b - l > w and not (nx > 0 and X[i, nx, 2] <= b - .5 * (b - l)): XL[i, m] = b; nbad[i] += 1
            if h - u > w and not (nx > 0 and X[i, nx, 1] >= u + .5 * (h - u)): XH[i, m] = u; nbad[i] += 1
            lc = c
    return XL, XH, nbad
class Yr: pass
def load_year(y, wick=True, wide=False):
    """wick=False: only the >20% bad-bar rule is applied, every raw low/high can fill (sensitivity)"""
    X = np.load(f'{W}/x{y}.npy'); ix = pd.read_parquet(f'{W}/i{y}.parquet'); Z = Yr(); Z.core = np.ones(len(ix), bool)
    if wide: iw = pd.read_parquet(f'{W}/iw{y}.parquet'); xw = np.load(f'{W}/xw{y}.npy'); a = pd.concat([ix, iw], ignore_index=True); q = np.argsort(a.t.values, kind='stable'); Z.core = (np.arange(len(a)) < len(ix))[q]; ix = a.iloc[q].reset_index(drop=True); X = np.concatenate([X, xw])[q]; del xw
    Z.X, Z.ix, Z.n = X, ix, len(ix); f = lambda k: ix[k].values.astype('float64')
    Z.t = ix.t.values; Z.pc, Z.atr, Z.adv, Z.mc = f('pc'), f('atr'), f('adv'), f('mc'); Z.a = Z.atr / Z.pc; Z.AB = (Z.adv >= 1e9) | (Z.mc >= 1e10); Z.spyup = f('spyup'); Z.mom6 = f('mom6'); Z.s200 = f('s200'); Z.s20 = f('s20'); Z.s50 = f('s50')
    has = pd.DataFrame(~np.isnan(X[:, 211:, 3])).groupby(Z.t).mean().mean(axis=1); half = set(has.index[has < .4]); Z.last = np.where(pd.Series(Z.t).isin(half), 209, 389).astype(np.int64)          # early closes are on the exchange calendar
    Z.L, Z.H, bad = clean(X, Z.atr, Z.last); Z.nbad = bad.sum(); Z.L, Z.H = (Z.L, Z.H) if wick else (X[:, :, 2].copy(), X[:, :, 1].copy()); C = pd.DataFrame(X[:, :, 3].T).ffill().values.T.astype('float64'); Z.C = C; fo = np.nanargmax(~np.isnan(X[:, :, 0]), axis=1); Z.open = X[np.arange(Z.n), fo, 0].astype('float64'); Z.gap = Z.open / Z.pc - 1
    Z.cv = np.nancumsum(np.nan_to_num(X[:, :, 4]).astype('float64'), axis=1); Z.play = (np.abs(Z.gap) >= .04) | (Z.cv[:, 4] / f('or5') >= 2); Z.rv30 = Z.cv[:, 29] / f('or30')
    Z.ud, Z.di = np.unique(Z.t, return_inverse=True); cnt = np.bincount(Z.di); R = C / Z.open[:, None] - 1; Z.ew = np.vstack([np.nanmean(R[(Z.di == k) & Z.core], axis=0) for k in range(len(Z.ud))]); return Z                   # equal-weight return since the open, universe = all A-C names >= $20

# ---------------------------------------------------------------- simulation
@nb.njit(cache=True)
def manage(X, XH, i, mf, p, stop, target, pn, T, last):
    """entered in bar mf at p. stop checked first, also in the entry bar (raw low); target only after the entry bar and only on a trade-through of pn; time exit at the first open at or after mf+T; else closing print. reasons 1 stop 2 target 3 time 4 close"""
    if not np.isnan(stop) and X[i, mf, 2] <= stop: return mf, min(p, stop), 1
    lm = mf; lp = X[i, mf, 3]
    for m in range(mf + 1, last + 1):
        o = X[i, m, 0]
        if np.isnan(o): continue
        if m >= mf + T: return m, o, 3
        if not np.isnan(stop) and X[i, m, 2] <= stop: return m, min(o, stop), 1
        if not np.isnan(target) and XH[i, m] >= target + pn: return m, max(o, target), 2
        lm = m; lp = X[i, m, 3]
    return lm, lp, 4
@nb.njit(cache=True)
def fill(X, XL, i, a, b, lim, pn):
    for m in range(a, b + 1):
        if not np.isnan(XL[i, m]) and XL[i, m] <= lim - pn: return m, min(X[i, m, 0], lim)
    return -1, np.nan
@nb.njit(cache=True)
def nextbar(X, i, a, last):
    for m in range(a, last + 1):
        if not np.isnan(X[i, m, 0]): return m
    return -1

# order record columns: row, mp, mx, mi, mo, pi, po, reason, score, limit-entry flag
@nb.njit(cache=True)
def s1(X, XL, XH, C, rows, atr, a, pn, last, k, f, T, re, m0, m1, sl, armed, scale):
    """rows = names chosen for the day at the close of bar m0. re=0: one order live to m1; re=n: cancel and re-price every n bars. sl = stop distance below the fill in ATR (nan none). armed>0: submit only after a bar's low is within armed*ATR of the limit. scale = per-row multiplier of k*ATR"""
    out = []
    for q in range(len(rows)):
        i = rows[q]; e1 = min(m1, last[i] - 59); mp = m0
        while mp < e1:
            P = C[i, mp]; mx = e1 if re == 0 else min(mp + re, e1); D = k * atr[i] * scale[q]; lim = P - D; a0 = mp
            if armed > 0:
                a0 = -1
                for m in range(mp + 1, mx):
                    if X[i, m, 2] <= lim + armed * atr[i]: a0 = m; break
            if a0 >= 0 and not np.isnan(P):
                mf, p = fill(X, XL, i, a0 + 1, mx, lim, pn[i])
                if mf >= 0:
                    mo, po, w = manage(X, XH, i, mf, p, p - sl * atr[i], (p + f * (P - p)) if f > 0 else np.nan, pn[i], T, last[i]); out.append((i, a0, mx, mf, mo, p, po, w, a[i], 1)); break
                out.append((i, a0, mx, -1, -1, np.nan, np.nan, 0, a[i], 1))
            if re == 0: break
            mp = mx
    return out
@nb.njit(cache=True)
def s2(X, XL, XH, C, cv, rows, atr, a, pn, last, x, passive, T, vm, m0, m1, tf, slp, wait, gate):
    out = []
    for q in range(len(rows)):
        i = rows[q]; e1 = min(m1, last[i] - 59); m = m0
        while m <= e1:
            if np.isnan(X[i, m, 3]) or not (C[i, m] / C[i, m - 5] - 1 <= -x * a[i]) or not ((cv[i, m] - cv[i, m - 5]) >= vm * 5 * cv[i, m] / (m + 1)) or not gate[i, m]: m += 1; continue
            F = 1e18; ref = C[i, m - 5]; sc = (1 - C[i, m] / ref) / a[i]
            for b in range(m - 5, m + 1):
                if not np.isnan(X[i, b, 2]): F = min(F, X[i, b, 2])
            if passive:
                mf, p = fill(X, XL, i, m + 1, m + wait, F, pn[i])
                if mf < 0: out.append((i, m, m + wait, -1, -1, np.nan, np.nan, 0, sc, 1)); m += wait + 1; continue
                st = F - slp * atr[i]; mp = m
            else:
                ph = X[i, m, 1]; mp = -1
                for b in range(m + 1, m + wait + 1):
                    if np.isnan(X[i, b, 3]): continue
                    F = min(F, X[i, b, 2])
                    if X[i, b, 3] > ph: mp = b; break
                    ph = X[i, b, 1]
                mf = nextbar(X, i, mp + 1, last[i]) if mp >= 0 else -1
                if mf < 0: m += wait + 1; continue
                p = X[i, mf, 0]; st = F - slp * atr[i]
            tg = p + tf * (ref - p) if (p < ref and tf > 0) else np.nan
            mo, po, w = manage(X, XH, i, mf, p, st, tg, pn[i], T, last[i]); out.append((i, mp, mf if not passive else m + wait, mf, mo, p, po, w, sc, int(passive))); break
    return out
@nb.njit(cache=True)
def s6(X, XL, XH, ii, mm, sc, lim, atr, pn, last, passive, H, live, tf, ref, sl):
    """orders given: stock row ii, decision bar mm, score, limit price"""
    out = []
    for q in range(len(ii)):
        i, m = ii[q], mm[q]
        if passive:
            mx = min(m + live, last[i] - 1); mf, p = fill(X, XL, i, m + 1, mx, lim[q], pn[i])
            if mf < 0: out.append((i, m, mx, -1, -1, np.nan, np.nan, 0, sc[q], 1)); continue
        else:
            mf = nextbar(X, i, m + 1, last[i]); mx = mf
            if mf < 0: continue
            p = X[i, mf, 0]
        tg = p + tf * (ref[q] - p) if (tf > 0 and p < ref[q]) else np.nan
        mo, po, w = manage(X, XH, i, mf, p, p - sl * atr[i], tg, pn[i], H, last[i]); out.append((i, m, mx, mf, mo, p, po, w, sc[q], int(passive)))
    return out
@nb.njit(cache=True)
def allocate(t, s, mp, mx, mi, mo, K, cash):
    """orders sorted by day, decision bar, score. An order takes a slot if one is free at its decision bar. filled -> slot gone for the day (cash) or free again after the sale (recycle); unfilled -> free again once it expires at the close of bar mx"""
    n = len(t); out = np.zeros(n, nb.boolean); cur = -1; fr = np.zeros(K, np.int64); done = np.zeros(4096, np.int64); nd = 0
    for i in range(n):
        if t[i] != cur: cur = t[i]; fr[:] = -1; nd = 0
        dup = False
        for q in range(nd):
            if done[q] == s[i]: dup = True; break
        if dup: continue
        for k in range(K):
            if fr[k] <= mp[i]:
                out[i] = True; fr[k] = (100000 if cash else mo[i]) if mi[i] >= 0 else mx[i]
                if mi[i] >= 0: done[nd] = s[i]; nd += 1
                break
    return out

# ---------------------------------------------------------------- costs + statistics
COL = ['row', 'mp', 'mx', 'mi', 'mo', 'pi', 'po', 'why', 'score', 'lim']
def frame(o, Z, level, K):
    """orders of one year -> DataFrame with day, stock, costs"""
    d = pd.DataFrame(np.array(o, dtype='float64').reshape(-1, 10), columns=COL); r = d.row.values.astype(int); d['t'] = Z.t[r]; d['j'] = Z.ix.j.values[r]; d['ticker'] = Z.ix.ticker.values[r]; d['d'] = Z.ix.d.values[r]; f = d.mi.values >= 0; px, adv, mc, play = Z.pc[r], Z.adv[r], Z.mc[r], Z.play[r]; n = EQ / K; lv = 'opt' if level == 'opt' else 'base'
    sc = lambda m, o: I.side_cost(px, adv, mc, np.maximum(m, 0), o, lv, n, play); d['c_in'] = np.where(d.lim == 1, sc(d.mi.values, 'limit'), sc(d.mi.values, 'market')); w = d.why.values
    d['c_out'] = np.select([w == 1, w == 2, w == 3], [sc(d.mo.values, 'stop'), sc(d.mo.values, 'limit'), sc(d.mo.values, 'market')], sc(d.mo.values, 'close')); mi = np.maximum(d.mi.values.astype(int), 0); d['vol'] = np.where(f, np.nan_to_num(Z.X[r, mi, 4]) * d.pi.values, 0.); d['atrp'] = Z.a[r]; d['adv'] = adv; d['row'] = r; return d
def pens(Z, level): return I.pen(Z.pc, Z.adv, Z.mc, 'opt' if level == 'opt' else 'base') if level != 'touch' else np.zeros(Z.n)
def evaluate(d, K, days, dates, mode='cash', mult=1.0):
    d = d.sort_values(['t', 'mp', 'score', 'j'], ascending=[True, True, False, True], kind='stable').reset_index(drop=True); a = lambda c: d[c].values.astype(np.int64); tk = allocate(a('t'), a('j'), a('mp'), a('mx'), a('mi'), a('mo'), K, mode == 'cash'); T = d[tk]; G = T[T.mi >= 0].copy()
    G['gross'] = G.po / G.pi - 1; G['net'] = G.po * (1 - mult * G.c_out) / (G.pi * (1 + mult * G.c_in)) - 1; by = lambda x: (x.groupby(G.t).sum() / K).reindex(days, fill_value=0.); r, rg = by(G.net), by(G.gross); s = I.stats(r, rg, G, K)
    cl = lambda x: x.mean() / (np.sqrt(((x - x.mean()).groupby(G.t).sum() ** 2).sum()) / len(x)) if len(x) > 5 else np.nan; s['t_stat'] = cl(G.gross); s['t_net'] = cl(G.net); s['deployment'] = len(G) / len(days) / K; s['fill_rate'] = len(G) / max(len(T), 1); gm = lambda q: 100 * (np.exp(np.log1p(q).mean()) - 1); yr = dates[days].year
    for y in YEARS: s[f'y{y}'] = gm(r[yr == y])
    s['years_pos'] = sum(s[f'y{y}'] > 0 for y in YEARS); dd = dates[days]; s['ex_covid'] = gm(r[~((dd >= '2020-02-01') & (dd <= '2020-04-30'))]); s['ex_top5'] = gm(r.sort_values().iloc[:-5]); cap = np.minimum(1, .01 * G.vol / (EQ / K)); s['day_net_volcap'] = gm(by(G.net * cap)); s['stop_share'] = (G.why == 1).mean(); s['hold'] = (G.mo - G.mi).median()
    return s, G, r

# ---------------------------------------------------------------- order generators: (Z, params, level) -> order list
def top(Z, m, key, K):
    """rows of the K highest key values per day inside mask m"""
    q = pd.DataFrame(dict(i=np.where(m)[0], t=Z.t[m], k=key[m])).dropna().sort_values(['t', 'k'], ascending=[True, False], kind='stable'); return q.groupby('t').head(K).i.values.astype(np.int64)
def ewat(Z, m): return Z.ew[Z.di, m]
def g_s1(Z, p, level):
    m = Z.AB & (Z.pc >= p.get('px', 50)) & np.isfinite(Z.a)
    if p.get('allbuckets'): m = (Z.pc >= p.get('px', 50))
    m0 = p.get('m0', 29); m = m & (Z.core | bool(p.get('wide')))
    if p.get('nogap'): m = m & (np.abs(Z.gap) < .04)
    if p.get('up'): m = m & (Z.pc > Z.s200)
    if p.get('spyup'): m = m & (Z.spyup == 1)
    if p.get('spydn'): m = m & (Z.spyup == 0)
    if 'ewlo' in p: m = m & (ewat(Z, m0) <= p['ewlo'])
    if 'ewhi' in p: m = m & (ewat(Z, m0) >= p['ewhi'])
    if 'atrmin' in p: m = m & (Z.a >= p['atrmin'])
    if 'gapmin' in p: m = m & (Z.gap >= p['gapmin'])
    if p.get('conly'): m = m & ~Z.AB
    key = Z.a if p.get('rank', 'atr') == 'atr' else {'rv': Z.rv30, 'drop': -(Z.C[:, m0] / Z.open - 1) / Z.a, 'adv': Z.adv, 'mom': Z.mom6, 'lowatr': -Z.a}[p['rank']]
    rows = np.where(m)[0] if p.get('armed') else top(Z, m, key, p.get('K', 5)); return s1(Z.X, Z.L, Z.H, Z.C, rows, Z.atr, Z.a, pens(Z, level), Z.last, p['k'], p['f'], p['T'], p.get('re', 0), m0, p.get('m1', 330), p.get('sl', np.nan), p.get('armed', 0.), np.ones(len(rows)))
def g_s2(Z, p, level):
    m = (Z.pc >= p.get('px', 20)) & Z.core & (Z.a >= p.get('atrmin', 0))
    if p.get('ab'): m = m & Z.AB
    if p.get('nogap'): m = m & (np.abs(Z.gap) < .04)
    if p.get('up'): m = m & (Z.pc > Z.s200)
    g = np.ones((Z.n, 390), bool)
    if 'ew5' in p: e = Z.ew.copy(); e[:, 5:] = (1 + Z.ew[:, 5:]) / (1 + Z.ew[:, :-5]) - 1; g = (e <= p['ew5'])[Z.di]
    if 'ewday' in p: g = g & (Z.ew <= p['ewday'])[Z.di]
    return s2(Z.X, Z.L, Z.H, Z.C, Z.cv, np.where(m)[0], Z.atr, Z.a, pens(Z, level), Z.last, p['x'], p['passive'], p['T'], p.get('vm', 3.), p.get('m0', 15), p.get('m1', 330), p.get('tf', .5), p.get('slp', .25 if p['passive'] else .05), p.get('wait', 10), g)
def g_s6(Z, p, level):
    m = Z.AB & (Z.pc >= p.get('px', 30)) & Z.core
    if p.get('allbuckets'): m = (Z.pc >= p.get('px', 30)) & Z.core
    idx = np.where(m)[0]; di = Z.di[idx]; ii, mm, ss, ll, rf = [], [], [], [], []; lb = p.get('lb', 30)
    for c in p.get('cps', (59, 119, 179, 239, 299)):
        P0 = Z.C[idx, c - lb] if c - lb >= 0 else Z.open[idx]; R = Z.C[idx, c] / P0 - 1; med = pd.Series(R).groupby(di).transform('median').values; u = (R - med) / Z.a[idx]; ok = (u <= -p['U']) & (c < Z.last[idx] - 1)
        if p.get('nogap', True): ok &= np.abs(Z.gap[idx]) < .04
        if p.get('up'): ok &= Z.pc[idx] > Z.s200[idx]
        if 'med' in p: ok &= med <= p['med']
        if 'medhi' in p: ok &= med >= p['medhi']
        if 'ewday' in p: ok &= Z.ew[di, c] <= p['ewday']
        if 'atrmin' in p: ok &= Z.a[idx] >= p['atrmin']
        k = idx[ok]; ii.append(k); mm.append(np.full(len(k), c)); ss.append(-u[ok] * (Z.a[k] if p.get('raw') else 1)); ll.append(Z.C[k, c] - p.get('off', .1) * Z.atr[k]); rf.append(P0[ok])
    ii, mm = np.concatenate(ii).astype(np.int64), np.concatenate(mm).astype(np.int64); return s6(Z.X, Z.L, Z.H, ii, mm, np.concatenate(ss), np.concatenate(ll), Z.atr, pens(Z, level), Z.last, p['passive'], p['H'], p.get('live', 30), p.get('tf', 0.), np.concatenate(rf), p.get('sl', np.nan))
GEN = dict(S1_DEEP_LIMIT=g_s1, S2_CAPITULATION=g_s2, S6_RESIDUAL_30MIN_LOSER=g_s6)
def grid():
    c = [('S1_DEEP_LIMIT', dict(k=k, f=f, T=T, re=re)) for k in (.5, .75, 1.) for f in (.5, 1.) for T in (60, BIG) for re in (0, 30)]
    c += [('S2_CAPITULATION', dict(x=x, passive=p, T=T)) for x in (.3, .5, .75) for p in (False, True) for T in (30, 60, BIG)]
    return c + [('S6_RESIDUAL_30MIN_LOSER', dict(U=U, H=H, passive=p)) for U in (.4, .7) for H in (30, 60, BIG) for p in (False, True)]
def run(cells, phase, keep=False, modes=('cash', 'recycle'), wick=True):
    D = lib.load(design=True); cache(D); wide = any(p.get('wide') for _, p in cells); cache_wide(D) if wide else None; dates = D['dates']; days = np.where((dates.year >= YEARS[0]) & (dates <= END))[0]; acc = {}
    for y in YEARS:
        Z = load_year(y, wick, wide); print(y, Z.n, 'bad prints handled', Z.nbad, flush=True)
        for n, (i, p) in enumerate(cells):
            passive = i == 'S1_DEEP_LIMIT' or p['passive']
            for lv in ('base', 'opt') + (('touch',) if passive else ()): acc.setdefault((n, lv), []).append(frame(GEN[i](Z, p, lv), Z, lv, p.get('K', 5)))
        del Z
    rec, keepd = [], {}
    for n, (i, p) in enumerate(cells):
        K = p.get('K', 5); ps = ' '.join(f"{a}={'close' if b == BIG else b}" for a, b in p.items())
        for lv, src, mult, mode in [('base', 'base', 1., 'cash'), ('opt', 'opt', 1., 'cash'), ('basex2', 'base', 2., 'cash'), ('touch_basecost', 'touch', 1., 'cash')] + ([('base', 'base', 1., 'recycle')] if 'recycle' in modes else []):
            if (n, src) not in acc: continue
            s, G, r = evaluate(pd.concat(acc[(n, src)], ignore_index=True), K, days, dates, mode, mult); rec.append(dict(id=i, phase=phase, params=ps, K=K, mode=mode, level=lv, **s))
            if keep and mode == 'cash' and lv in ('base', 'opt'): keepd[(n, lv)] = (G, r)
    return pd.DataFrame(rec), keepd, dates, days
def save(R, phase):
    if os.path.exists(OUT): o = pd.read_csv(OUT); R = pd.concat([o[o.phase != phase], R], ignore_index=True)
    R['gap_to_030'] = R.day_net - .30; R['gap_to_016'] = R.day_net - .16; first = ['id', 'params', 'mode', 'level', 'day_net', 'day_gross', 'CAGR', 'DD', 'sharpe', 'trades', 'per_day', 'win', 'gross_bp', 'net_bp', 't_stat', 'breakeven_bp_side', 'deployment'] + [f'y{y}' for y in YEARS]; R[first + [c for c in R if c not in first]].to_csv(OUT, index=False, float_format='%.6g')
def show(R, level=('base', 'opt'), mode='cash'):
    pd.set_option('display.width', 250, 'display.max_columns', 40, 'display.max_rows', 500, 'display.max_colwidth', 70); q = R[R.level.isin(level) & (R['mode'] == mode)]; print(q[['id', 'params', 'level', 'day_net', 'day_gross', 'DD', 'trades', 'deployment', 'fill_rate', 'win', 'gross_bp', 'net_bp', 't_stat', 't_net', 'years_pos', 'ex_covid', 'ex_top5', 'day_net_volcap', 'hold']].assign(id=q.id.str[:2]).round(3).to_string(index=False))
S1 = 'S1_DEEP_LIMIT'; V = dict(k=.5, f=0., T=BIG, allbuckets=True, px=20)                       # V: buckets A-C, price >= $20, no target, hold to the closing print
def improve1():
    return [(S1, dict(k=.5, f=0., T=BIG)), (S1, V), (S1, {**V, 'k': .75}), (S1, {**V, 'k': .3}), (S1, {**V, 'm0': 9}), (S1, {**V, 'f': 1.}), (S1, {**V, 'K': 2}), (S1, {**V, 'K': 10}), (S1, {**V, 'rank': 'rv'}), (S1, {**V, 'gapmin': .02}), (S1, {**V, 'atrmin': .04}), (S1, {**V, 'spydn': 1})]
def improve2():
    a = dict(V, armed=.15, atrmin=.04, k=.75); w = dict(V, wide=1, px=10, atrmin=.04, k=.75)
    return [(S1, dict(k=.75, f=1., T=BIG, armed=.15)), (S1, a), (S1, {**a, 'K': 2}), (S1, {**a, 'k': .5}), (S1, {**a, 'k': 1.}), (S1, {**a, 'atrmin': .06}), (S1, {**a, 'atrmin': .03}), (S1, w), (S1, {**w, 'armed': .15}), (S1, {**w, 'armed': .15, 'k': 1.}),
            ('S6_RESIDUAL_30MIN_LOSER', dict(U=.4, H=BIG, passive=False, allbuckets=True, px=20, atrmin=.03)), ('S2_CAPITULATION', dict(x=.3, passive=False, T=BIG, atrmin=.03))]
def improve3():
    a = dict(V, armed=.15, atrmin=.04, k=1.); w = dict(V, wide=1, px=10, atrmin=.04, k=1.5, armed=.15)
    return [(S1, {**a, 'K': 2}), (S1, {**a, 'K': 1}), (S1, {**a, 'k': 1.25, 'K': 2}), (S1, {**a, 'atrmin': .06, 'K': 2}), (S1, {**a, 'atrmin': .03, 'K': 2}), (S1, w)]
BEST = dict(V, armed=.15, atrmin=.04, k=1., K=2)
def check():
    """robustness of the already chosen cell; not used to choose anything"""
    v = [('chosen', BEST), ('armed .05', {**BEST, 'armed': .05}), ('armed .30', {**BEST, 'armed': .3}), ('anchor 09:45', {**BEST, 'm0': 14}), ('anchor 10:30', {**BEST, 'm0': 59}), ('stop 1 ATR', {**BEST, 'sl': 1.}), ('orders end 13:00', {**BEST, 'm1': 210}), ('no 4% gaps', {**BEST, 'nogap': 1}), ('exit 60 min', {**BEST, 'T': 60}), ('spyup only', {**BEST, 'spyup': 1})]
    R, K, dates, days = run([(S1, p) for _, p in v], 'check', keep=True, modes=('cash',)); R2, K2, *_ = run([(S1, BEST)], 'check_nowick', keep=True, modes=('cash',), wick=False); save(R, 'check'); save(R2, 'check_nowick'); show(R); show(R2)
    G, r = K[(0, 'base')]; pd.to_pickle((G, r, K[(0, 'opt')], K2[(0, 'base')], dates, days), f'{W}/best.pkl')
if __name__ == '__main__':
    if sys.argv[1] == 'check': check()
    if sys.argv[1] == 'improve3':
        R, *_ = run(improve3(), 'improve3'); save(R, 'improve3'); show(R)
    if sys.argv[1] == 'improve2':
        R, *_ = run(improve2(), 'improve2'); save(R, 'improve2'); show(R)
    if sys.argv[1] == 'improve1':
        R, *_ = run(improve1(), 'improve1'); save(R, 'improve1'); show(R)
    if sys.argv[1] == 'grid':
        R, *_ = run(grid(), 'grid'); save(R, 'grid'); show(R)
