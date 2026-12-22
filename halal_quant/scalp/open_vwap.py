"""Group open_vwap (design years 2015-2020 only): S3 opening flush + reclaim, S4 VWAP reclaim, S5 abnormal gap down.
usage: open_vwap.py cand   build and cache the candidate trades of every grid cell (work/ov_*.parquet)
       open_vwap.py book   portfolio results -> results/scalp/open_vwap.csv
       open_vwap.py extra | extra2 | extra3   S5 entry-delay table (6 cells) and further cells R1 (16), R2 (14), R3 (2 fill-model checks of the best cell), appended to the same csv
       open_vwap.py sens   re-weightings of the best further cell (not searched, not used to pick anything), rows 'SENS ...'
A signal on bar m trades at the open of the next bar that exists. 'cash' = every dollar once a day; a resting buy limit reserves its slot until it fills or expires."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np, pandas as pd, numba as nb, lib, intra as I, swing as W
WK = f'{lib.ROOT}/work/ov_'; OUT = f'{os.path.dirname(HERE)}/results/scalp/open_vwap.csv'; YRS = range(2015, 2021); nan = np.nan

@nb.njit(parallel=True, cache=True)
def clean(X, lim=.20, conf=.10):
    """Causal bad-print rule: a bar with any price > lim away from the last accepted close is ignored; if the following bar's open and close lie within conf of the ignored bar's close the new level is accepted from that following bar on. Returns bars dropped."""
    k = np.zeros(X.shape[0], np.int64)
    for i in nb.prange(X.shape[0]):
        last = nan; pend = nan
        for m in range(390):
            c = X[i, m, 3]
            if np.isnan(c): continue
            if np.isnan(last): last = c; continue
            bad = max(abs(X[i, m, 0] / last - 1), abs(X[i, m, 1] / last - 1), abs(X[i, m, 2] / last - 1), abs(c / last - 1)) > lim
            if bad and not np.isnan(pend) and abs(X[i, m, 0] / pend - 1) <= conf and abs(c / pend - 1) <= conf: bad = False
            if bad: pend = c; X[i, m, :] = nan; k[i] += 1
            else: last = c; pend = nan
    return k
@nb.njit(cache=True)
def nxt(X, r, m):
    while m < 390 and np.isnan(X[r, m, 0]): m += 1
    return m
# result columns: place bar, last resting bar, entry bar (-1 = never filled), entry price, exit bar, exit price, reason, stop, entry-bar dollar volume
@nb.njit(parallel=True, cache=True)
def s3(X, pc, atr, lv, u, late, wmax, vwap_on=True, tgt=0.):
    n = len(pc); A = np.full((n, 9), nan)
    for i in nb.prange(n):
        f0 = nxt(X, i, 0)
        if f0 > 29: continue
        op = X[i, f0, 0]; S = nan
        for q in range(lv.shape[1]):
            if lv[i, q] < op and (np.isnan(S) or lv[i, q] > S): S = lv[i, q]
        if np.isnan(S): continue
        pv = v = 0.; lo = 1e18; fl = -1
        for m in range(f0, late + 1):
            if np.isnan(X[i, m, 3]): continue
            pv += X[i, m, 4] * (X[i, m, 1] + X[i, m, 2] + X[i, m, 3]) / 3; v += X[i, m, 4]; lo = min(lo, X[i, m, 2]); c = X[i, m, 3]
            if fl >= 0 and c > S and (not vwap_on or c > pv / v):
                st = lo - .01
                if c - st > wmax * atr[i]: break
                e = nxt(X, i, m + 1)
                if e > 388: break
                p = X[i, e, 0]; x, px, w = I.walk(X, i, e, p, st, p + tgt * (p - st) if tgt > 0 else nan, nan, 389); A[i] = np.array([m, m, e, p, x, px, w, st, X[i, e, 4] * p]); break
            if fl < 0 and m <= 29 and X[i, m, 2] <= S - u * atr[i]: fl = m
            if fl < 0 and m >= 29: break
    return A
@nb.njit(parallel=True, cache=True)
def s4(X, pc, atr, pn, N, R, passive, first=30, lastb=270, live=15, day_on=True, minpull=0., tpk=0.):
    """R > 0: sell limit at entry + R*(entry-stop); tpk > 0: sell limit at entry + tpk*ATR; minpull: required depth of the pullback below VWAP in ATR."""
    n = len(pc); A = np.full((n, 9), nan)
    for i in nb.prange(n):
        if np.isnan(X[i, 0, 0]) or (day_on and not X[i, 0, 0] > pc[i]): continue
        pv = v = 0.; run = 0; lo = 1e18; ok = True; c = nan; dep = 0.
        for m in range(lastb + 2):
            if not np.isnan(X[i, m, 3]):
                pv += X[i, m, 4] * (X[i, m, 1] + X[i, m, 2] + X[i, m, 3]) / 3; v += X[i, m, 4]; c = X[i, m, 3]
            if m == 29 and day_on and not c > pv / v: break
            if m < first or np.isnan(X[i, m, 3]): continue
            vw = pv / v
            if c < vw:
                if m > lastb: break
                if run == 0: lo = 1e18; ok = True; dep = 0.
                run += 1; lo = min(lo, X[i, m, 2]); dep = max(dep, (vw - X[i, m, 2]) / atr[i])
                if day_on and X[i, m, 2] <= pc[i]: ok = False
            elif c > vw:
                if run >= N and ok and dep >= minpull:
                    lo = min(lo, X[i, m, 2]); e = -1; mx = m
                    if passive: mx = min(m + live, 388); e, p = I.fill_limit(X, i, m + 1, mx, vw, pn[i])
                    else:
                        e = nxt(X, i, m + 1)
                        if e > 388: break
                        p = X[i, e, 0]
                    if e < 0: A[i, 0] = m; A[i, 1] = mx; A[i, 2] = -1; break
                    tg = p + R * (p - lo) if R > 0 else (p + tpk * atr[i] if tpk > 0 else nan)
                    x, px, w = I.walk(X, i, e, p, lo, tg, nan, 389, True, pn[i]); A[i] = np.array([m, mx, e, p, x, px, w, lo, X[i, e, 4] * p]); break
                run = 0
    return A
@nb.njit(parallel=True, cache=True)
def s5(X, atr, pn, k, H, b0, live, stopk=0., tgtk=0., fm=0):
    """fm (fill model of the limit): 0 = kit rule min(bar open, limit); 1 = never better than the limit, except an order already marketable on its first bar, which pays the spread at the open (flag 1 in the stop column); 2 = no resting order: market buy at the open of the bar after the trade-through.
    k = 0: market buy at the open of bar b0. k > 0: limit at 09:30 open - k*ATR, live bars b0..live. Exit at the open of bar H (H = 390: closing print). Optional stop / sell limit at entry -/+ stopk/tgtk*ATR."""
    n = len(atr); A = np.full((n, 9), nan)
    for i in nb.prange(n):
        op = X[i, 0, 0]; fl = 0.
        if np.isnan(op): continue
        if k > 0:
            mx = min(live, H - 1); e, p = I.fill_limit(X, i, b0, mx, op - k * atr[i], pn[i])
            if e < 0: A[i, 0] = b0 - 1; A[i, 1] = mx; A[i, 2] = -1; continue
            if fm == 1:
                if e == nxt(X, i, b0) and X[i, e, 0] <= op - k * atr[i]: fl = 1.
                else: p = op - k * atr[i]
            if fm == 2:
                e = nxt(X, i, e + 1)
                if e >= min(H, 389): A[i, 0] = b0 - 1; A[i, 1] = mx; A[i, 2] = -1; continue
                p = X[i, e, 0]
        else:
            mx = b0; e = nxt(X, i, b0)
            if e >= min(H, 389): continue
            p = X[i, e, 0]
        x, px, w = I.walk(X, i, e, p, p - stopk * atr[i] if stopk > 0 else nan, p + tgtk * atr[i] if tgtk > 0 else nan, nan, min(H - 1, 389), True, pn[i])
        if w == 3 and H < 390:
            q = nxt(X, i, H)
            if q < 390: x = q; px = X[i, q, 0]; w = 4                                # sold at market at the open of bar H
        A[i] = np.array([b0 - 1, mx, e, p, x, px, w, fl, X[i, e, 4] * p])
    return A

def prep(y, D):
    """rows any of the three rules can use, cleaned bars and the causal features (raw price units of the day)."""
    if '_e9' not in D:
        em = lambda n: pd.DataFrame(D['c']).ffill(limit=5).ewm(span=n, adjust=False, min_periods=n).mean().values
        D['_e9'], D['_e21'] = em(9), em(21); g = D['o'] / D['pc'] - 1; D['_os'] = pd.DataFrame(g).rolling(40, min_periods=30).std().values
        el = np.vstack([np.zeros((1, g.shape[1]), bool), D['elig'][:-1]]); a = g - np.nanmedian(np.where(el, g, nan), axis=1, keepdims=True); D['_osa'] = pd.DataFrame(a).rolling(40, min_periods=30).std().values
    Y = I.year(y, D); r = np.where(Y.el & np.isfinite(Y.pc) & np.isfinite(Y.atr) & (Y.pc >= 10) & ((Y.adv >= 5e7) | Y.big))[0]; X = np.asarray(Y.X[r]); nb_ = clean(X); t, j = Y.t[r], Y.j[r]; f = D['raw_c'][t, j] / D['c'][t, j]; g = lambda k: D[k][t - 1, j] * f
    F = dict(y=np.full(len(r), y), r=r, t=t, j=j, f=f, pc=Y.pc[r], atr=Y.atr[r], adv=Y.adv[r], mc=Y.mc[r], mom=Y.mom6[r], s20=Y.s20[r], s50=Y.s50[r], s200=Y.s200[r], plow=g('l'), e9=g('_e9'), e21=g('_e21'), os=D['_os'][t - 1, j], nbad=nb_, spyup=Y.spyup[r])
    F['op'] = X[:, 0, 0]; F['v5'] = np.nansum(X[:, :5, 4], 1); F['rv5'] = F['v5'] / Y.or5[r]; F['rv30'] = np.nansum(X[:, :30, 4], 1) / Y.or30[r]; F['gap'] = F['op'] / F['pc'] - 1; F['play'] = (np.abs(F['gap']) >= .04) | (F['rv5'] >= 2); F['z'] = F['gap'] / F['os']; F['mgap'] = pd.Series(F['gap']).groupby(t).transform('median').values; F['za'] = (F['gap'] - F['mgap']) / D['_osa'][t - 1, j]; F['pn'] = I.pen(F['pc'], F['adv'], F['mc'], 'base'); F['pno'] = I.pen(F['pc'], F['adv'], F['mc'], 'opt'); F['big'] = Y.big[r] | (F['adv'] >= 1e9)
    F['lead'] = (F['mom'] >= .8) & (F['pc'] > F['s20']) & (F['s20'] > F['s50']) & (F['atr'] / F['pc'] >= .03) & (F['adv'] >= 5e7); return X, F
COL = ['m_sig', 'm_exp', 'm_in', 'p_in', 'm_out', 'p_out', 'why', 'stop', 'bar_dv']; KEEP = ['y', 'r', 't', 'j', 'f', 'pc', 'atr', 'adv', 'mc', 'play', 'gap', 'z', 'mom', 'rv30', 'nbad', 'spyup', 'mgap', 'za']
def tab(A, F, sel, score, otype, topk=0):
    """candidate table. otype = entry order type. topk: keep only the k best scores of each day (a ranking known when the orders go out)."""
    d = pd.DataFrame(A, columns=COL); [d.__setitem__(k, F[k][sel]) for k in KEEP]; d['score'] = score[sel]; d['otype'] = otype
    if topk: d = d[d.groupby('t').score.rank(ascending=False, method='first') <= topk]; d['norders'] = d.groupby('t').t.transform('size')
    return d[np.isfinite(d.m_sig)]
def leader_rows(F): return np.where(F['lead'])[0]
def S5sel(F, Z, tr): return np.where(F['big'] & (F['pc'] >= 20) & (F['z'] <= -Z) & (F['gap'] > -.15) & np.isfinite(F['op']) & (~tr | (F['pc'] > F['s200'])))[0]
def grid_cells():
    c = []
    for u in (.05, .1, .2):
        for late in (29, 59): c.append(('S3_OPENING_FLUSH_RECLAIM', f'undercut={u} latest={late}', dict(u=u, late=late)))
    for uni in ('leaders', 'highvol'):
        for N in (5, 15):
            for R in (3., 0.):
                for ps in (False, True): c.append(('S4_VWAP_RECLAIM', f"N={N} exit={'3R' if R else 'close'} entry={'passive' if ps else 'market'} universe={uni}", dict(N=N, R=R, passive=ps, uni=uni)))
    for Z in (2, 3):
        for H in (15, 30, 120, 390):
            for k in (0., .25):
                for tr in (False, True): c.append(('S5_ABNORMAL_GAP_DOWN', f"Z={Z} exit={'close' if H == 390 else H} entry={'passive' if k else 'market'} trend={'on' if tr else 'off'}", dict(Z=Z, H=H, k=k, tr=tr)))
    return c
def one(X, F, sid, p, lvl):
    pn = F['pn' if lvl == 'base' else 'pno']
    if sid[:2] == 'S3':
        s = leader_rows(F); lv = np.c_[F['plow'], F['e9'], F['e21']]; return tab(s3(X[s], F['pc'][s], F['atr'][s], lv[s], p['u'], p['late'], p.get('wmax', .6)), F, s, F['mom'], 'market')
    if sid[:2] == 'S4':
        s = leader_rows(F) if p['uni'] == 'leaders' else np.where((F['adv'] >= 5e7) & (F['rv30'] >= 2))[0]; return tab(s4(X[s], F['pc'][s], F['atr'][s], pn[s], p['N'], p['R'], p['passive']), F, s, F['mom'] if p['uni'] == 'leaders' else F['rv30'], 'limit' if p['passive'] else 'market')
    s = S5sel(F, p['Z'], p['tr']); return tab(s5(X[s], F['atr'][s], pn[s], p['k'], p['H'], p.get('b0', 1), 30), F, s, -F['z'], 'limit' if p['k'] else 'market', topk=10)

def x5(X, F, p, lvl):
    """generalised S5. sig raw|adj (gap minus the median 09:30 gap of all candidates); mk = needed market gap (None = any); uni AB|all; k entry depth in ATR (0 = market); H exit bar; stopk/tgtk in ATR; tr = close > SMA200"""
    z = F['z'] if p.get('sig', 'raw') == 'raw' else F['za']; ok = (F['big'] & (F['pc'] >= 20)) if p.get('uni', 'AB') == 'AB' else np.ones(len(z), bool); ok &= (z <= -p['Z']) & (F['gap'] > -.15) & np.isfinite(F['op'])
    if p.get('tr'): ok &= F['pc'] > F['s200']
    if p.get('mk') is not None: ok &= F['mgap'] <= p['mk']
    s = np.where(ok)[0]; k = p.get('k', .25); fm = p.get('fm', 0); d = tab(s5(X[s], F['atr'][s], F['pn' if lvl == 'base' else 'pno'][s], k, p.get('H', 120), p.get('b0', 1), p.get('live', 30), p.get('stopk', 0.), p.get('tgtk', 0.), fm), F, s, -z, 'limit' if k and fm < 2 else 'market', topk=p.get('K', 10)); return d.assign(otype=np.where(d.stop == 1, 'market', d.otype)) if fm == 1 else d
def book_w(T, K, cap, level='base', mult=1., days=None, bvcap=0.):
    """all orders go out together at 09:31: weight = min(cap, 1/number of orders), known when they are placed. bvcap: extra cap at this share of the entry bar's dollar volume."""
    w = np.minimum(cap, 1 / np.minimum(T.norders, K)); G = T.assign(w=w)[T.m_in.values >= 0]; w = G.w.values
    if bvcap: w = np.minimum(w, bvcap * G.bar_dv.values / 5e4); G = G.assign(w=w)[w > .005]
    G = pd.concat([add_costs(g, 1 / q, level, mult) for q, g in G.groupby('w')]) if not bvcap else add_costs(G.assign(), 1 / G.w.values, level, mult); G['gross'] = G.p_out / G.p_in - 1; G['net'] = G.p_out * (1 - G.c_out) / (G.p_in * (1 + G.c_in)) - 1
    r = (G.net * G.w).groupby(G.t).sum().reindex(days, fill_value=0.); rg = (G.gross * G.w).groupby(G.t).sum().reindex(days, fill_value=0.); s = I.stats(r, rg, G, K); s['t_stat'] = tstat(G.gross.values, G.t.values); s['deployment'] = G.w.sum() / len(days); return dict(r=r, G=G, s=s)
@nb.njit(cache=True)
def alloc(t, a, ex, filled, b, K, cash):
    """slots in time order. A resting order holds a slot from its signal bar to its expiry; a fill holds it for the rest of the day in cash mode, to its exit bar in recycle mode."""
    n = len(t); out = np.zeros(n, nb.boolean); cur = -1; end = np.zeros(K, nb.int64)
    for i in range(n):
        if t[i] != cur: cur = t[i]; end[:] = -1
        for k in range(K):
            if end[k] <= a[i]: out[i] = True; end[k] = (10000 if cash else b[i]) if filled[i] else ex[i]; break
    return out
def add_costs(T, K, level, mult=1.):
    q = 5e4 / K; a = lambda m, o: I.side_cost(T.p_in.values, T.adv.values, T.mc.values, m, o, level, q, T.play.values); mi, mo, w = T.m_in.values, T.m_out.values, T.why.values
    ci = np.where(T.otype == 'limit', a(mi, 'limit'), a(mi, 'market')); co = np.select([w == 1, w == 2, w == 3], [a(mo, 'stop'), a(mo, 'limit'), a(mo, 'close')], a(mo, 'market')); return T.assign(c_in=ci * mult, c_out=co * mult)
def tstat(x, t): e = pd.Series(x - x.mean()).groupby(t).sum(); return x.mean() * len(x) / np.sqrt((e ** 2).sum()) if len(x) > 2 else nan
def book(T, K, mode='cash', level='base', mult=1., days=None):
    T = T.sort_values(['t', 'm_sig', 'score'], ascending=[True, True, False]); fi = T.m_in.values >= 0; n = lambda c: np.nan_to_num(T[c].values, nan=-1).astype('int64'); G = add_costs(T[alloc(n('t'), n('m_sig'), n('m_exp'), fi, n('m_out'), K, mode == 'cash') & fi], K, level, mult)
    G['gross'] = G.p_out / G.p_in - 1; G['net'] = G.p_out * (1 - G.c_out) / (G.p_in * (1 + G.c_in)) - 1; r = (G.groupby('t').net.sum() / K).reindex(days, fill_value=0.); rg = (G.groupby('t').gross.sum() / K).reindex(days, fill_value=0.); s = I.stats(r, rg, G, K); s['t_stat'] = tstat(G.gross.values, G.t.values); s['deployment'] = len(G) / K / len(days); return dict(r=r, G=G, s=s)
@nb.njit(cache=True)
def _hold(ts, js, pin, st0, w0, pout0, ci, cx0, O, L, C, xs, co, cs, last, hc, K, hold, t0, t1, cash0):
    """multi-day version: entries intraday on day t, afterwards daily bars. Slots and cash are those settled at the start of the day; sale proceeds are usable the next day."""
    pos = np.full(K, -1); sh = np.zeros(K); ep = np.zeros(K); st = np.zeros(K); et = np.zeros(K, np.int64); pend = np.zeros(K, np.bool_); lp = np.zeros(K); ec = np.zeros(K); cash = cash0; eqp = cash0; eq = np.zeros(t1 - t0); ex = np.zeros(t1 - t0); TR = []; i = 0
    while i < len(ts) and ts[i] < t0: i += 1
    for t in range(t0, t1):
        settled = cash; new = 0.; slots = 0; used = 0.
        for k in range(K): slots += pos[k] < 0
        held = [pos[k] for k in range(K)]
        for k in range(K):
            j = pos[k]
            if j < 0: continue
            px = 0.; c = co[t, j]
            if t > last[j]: px = lp[k] * (1 - hc[j])
            elif pend[k] and not np.isnan(O[t, j]): px = O[t, j]
            elif not np.isnan(L[t, j]) and L[t, j] <= st[k]: px = min(O[t, j], st[k]); c = cs[t, j]
            if px > 0: g = sh[k] * px * (1 - c); new += g; TR.append((et[k], t, j, ep[k], px, g / ec[k] - 1)); pos[k] = -1; pend[k] = False
        v = 0.; day0 = 0.
        while i < len(ts) and ts[i] == t:
            j = js[i]
            if slots > 0 and j not in held:
                tg = min(eqp / K, settled / (1 + ci[i]))
                if tg >= .25 * eqp / K:
                    slots -= 1; cst = tg * (1 + ci[i]); settled -= cst; used += cst
                    if w0[i] == 1: g = tg / pin[i] * pout0[i] * (1 - cx0[i]); new += g; TR.append((t, t, j, pin[i], pout0[i], g / cst - 1))
                    else:
                        for k in range(K):
                            if pos[k] < 0: break
                        pos[k] = j; sh[k] = tg / pin[i]; ep[k] = pin[i]; ec[k] = cst; st[k] = st0[i]; et[k] = t; pend[k] = False; lp[k] = pin[i]; held.append(j)
            i += 1
        for k in range(K):
            j = pos[k]
            if j < 0: continue
            if not np.isnan(C[t, j]):
                lp[k] = C[t, j]
                if xs[t, j] or t - et[k] + 1 >= hold: pend[k] = True
            v += sh[k] * lp[k]
        cash = settled + new; eqp = cash + v; eq[t - t0] = eqp; ex[t - t0] = v / eqp
    for k in range(K):
        if pos[k] >= 0: TR.append((et[k], t1 - 1, pos[k], ep[k], lp[k], sh[k] * lp[k] / ec[k] - 1))
    return eq, ex, TR
def hold_book(T, D, K, level, mult=1., hold=20, xsig=None, days=None):
    T = T[T.m_in >= 0].sort_values(['t', 'm_sig', 'score'], ascending=[True, True, False]); T = add_costs(T, K, level, mult); f = T.f.values; co, _, cs, _ = W.cost_mats(D, level, 5e4 / K, mult); xs = D['c'] < D['_e9'] if xsig is None else xsig; d = D['dates']; g = lambda c: T[c].values.astype(float)
    eq, ex, TR = _hold(T.t.values.astype('int64'), T.j.values.astype('int64'), g('p_in') / f, g('stop') / f, T.why.values.astype('int64'), g('p_out') / f, g('c_in'), g('c_out'), D['o'], D['l'], D['c'], xs, co, cs, D['lastidx'].astype('int64'), D['haircut'], K, hold, days[0], days[-1] + 1, 5e4)
    G = pd.DataFrame(TR, columns=['t', 't_out', 'j', 'p_in', 'p_out', 'net']); G['gross'] = G.p_out / G.p_in - 1; r = pd.Series(eq, days).pct_change(); r.iloc[0] = eq[0] / 5e4 - 1; return dict(r=r, G=G, ex=ex)
def hold_stats(T, D, K, level, mult, days, **kw):
    a = hold_book(T, D, K, level, mult, days=days, **kw); b = hold_book(T, D, K, level, 0., days=days, **kw); s = I.stats(a['r'], b['r'], a['G'], K); s['t_stat'] = tstat(a['G'].gross.values, a['G'].t.values); s['deployment'] = a['ex'].mean(); return dict(r=a['r'], G=a['G'], s=s)
def row(sid, params, mode, level, b, D, days):
    y = D['dates'][days].year; o = dict(id=sid, params=params, mode=mode, level=level); o.update({k: b['s'][k] for k in ['day_net', 'day_gross', 'CAGR', 'DD', 'sharpe', 'trades', 'per_day', 'win', 'gross_bp', 'net_bp', 't_stat', 'breakeven_bp_side', 'deployment']}); r = b['r'].values
    for q in YRS: o[f'y{q}'] = 100 * (np.exp(np.log1p(r[y == q]).mean()) - 1)                      # % of the account per trading day in that year
    return o
START, END = '2015-01-01', '2020-12-31'
def alldays(D): return np.where((D['dates'] >= START) & (D['dates'] <= END))[0]
LV = [('base', 'base', 1.), ('opt', 'opt', 1.), ('base_x2', 'base', 2.)]
def run_cell(sid, params, cand, K, D, days, modes=('cash', 'recycle'), hold=None):
    out = []
    for nm, lv, mult in LV:
        T = cand[lv]
        if hold is None: out += [row(sid, params, md, nm, book(T, K, md, lv, mult, days), D, days) for md in modes]
        else: out.append(row(sid, params, 'cash', nm, hold_stats(T, D, K, lv, mult, days, **hold), D, days))
    return out
KS = dict(S3=5, S4=5, S5=10)
_ = lambda tag, cap=1 / 3, **p: (tag, cap, p)
DELAY = [_(f'DELAY passive Z=3 exit=120 trend=on orders live from bar {b}', .1, Z=3, tr=True, b0=b) for b in (2, 5, 15)] + [_(f'DELAY market Z=3 exit=120 trend=on buy at bar {b}', .1, Z=3, tr=True, k=0., b0=b) for b in (2, 5, 15)]
R1 = [_(f"R1 {sig} gap Z={Z} trend={'on' if tr else 'off'} k=.25 exit=120 cap=1/3", Z=Z, tr=tr, sig=sig) for sig in ('raw', 'adj') for Z in (2, 3) for tr in (False, True)] + [_(f"R1 raw Z=2 market gap<=-0.75% trend={'on' if tr else 'off'} k=.25 exit=120 cap=1/3", Z=2, tr=tr, mk=-.0075) for tr in (False, True)] \
   + [_(f'R1 raw Z={Z} trend=off k={k} exit=120 cap=1/3', Z=Z, k=k) for k in (.5, 1.) for Z in (2, 3)] + [_(f'R1 raw Z={Z} trend=off k=.25 exit=120 cap=1/3 universe=ADV50M', Z=Z, uni='all') for Z in (2, 3)]
B = dict(Z=2, k=1.)
R2 = [_('R2 raw Z=1 k=1.0 exit=120 cap=1/3', Z=1, k=1.), _('R2 raw Z=1 k=1.0 exit=120 cap=1/3 K=5', Z=1, k=1., K=5), _('R2 raw Z=2 k=1.5 exit=120 cap=1/3', Z=2, k=1.5), _('R2 raw Z=1 k=1.5 exit=120 cap=1/3', Z=1, k=1.5),
      _('R2 raw Z=2 k=1.0 live to 119 exit=240 cap=1/3', **B, live=119, H=240), _('R2 raw Z=2 k=1.0 live to 119 exit=close cap=1/3', **B, live=119, H=390), _('R2 raw Z=2 k=1.0 exit=60 cap=1/3', **B, H=60), _('R2 raw Z=2 k=1.0 exit=240 cap=1/3', **B, H=240),
      _('R2 raw Z=2 k=1.0 exit=120 target=.5ATR cap=1/3', **B, tgtk=.5), _('R2 raw Z=2 k=1.0 exit=120 target=1ATR cap=1/3', **B, tgtk=1.), _('R2 raw Z=2 k=1.0 exit=120 stop=1ATR cap=1/3', **B, stopk=1.),
      _('R2 raw Z=2 k=1.0 market gap<=-0.5% exit=120 cap=1/3', **B, mk=-.005), _('R2 raw Z=1 k=.5 market gap<=-0.75% exit=120 cap=1/3', Z=1, k=.5, mk=-.0075), _('R2 raw Z=1 k=1.0 live to 119 exit=240 cap=1/3', Z=1, k=1., live=119, H=240)]
BEST = dict(Z=2, k=1., live=119, H=240)
R3 = [_('R3 best, fill never better than the limit', **BEST, fm=1), _('R3 best, market buy one bar after the trade-through', **BEST, fm=2)]
if __name__ == '__main__':
    D = lib.load(design=True); days = alldays(D); C = grid_cells(); act = sys.argv[1]
    if act == 'cand':
        acc = {(i, l): [] for i in range(len(C)) for l in ('base', 'opt')}; fe = []
        for y in YRS:
            X, F = prep(y, D); fe.append(pd.DataFrame({k: v for k, v in F.items()})); print(y, X.shape, 'leaders', F['lead'].sum(), 'highvol', ((F['adv'] >= 5e7) & (F['rv30'] >= 2)).sum(), 'z<-2', len(S5sel(F, 2, False)), 'bars dropped', F['nbad'].sum(), 'in', (F['nbad'] > 0).sum(), flush=True)
            for i, (sid, nm, p) in enumerate(C):
                b = one(X, F, sid, p, 'base'); acc[i, 'base'].append(b); acc[i, 'opt'].append(one(X, F, sid, p, 'opt') if p.get('passive') or p.get('k') or p.get('R') else b)
            del X
        pd.concat([pd.concat(v).assign(cell=i, lvl=l) for (i, l), v in acc.items()]).to_parquet(WK + 'cand.parquet'); pd.concat(fe).to_parquet(WK + 'feat.parquet')
    if act in ('extra', 'extra2', 'extra3'):
        L = {'extra': DELAY + R1, 'extra2': R2, 'extra3': R3}[act]; acc = {(i, l): [] for i in range(len(L)) for l in ('base', 'opt')}
        for y in YRS:
            X, F = prep(y, D); [acc[i, l].append(x5(X, F, p, l)) for i, (nm, cap, p) in enumerate(L) for l in ('base', 'opt')]; del X
        c = {k: pd.concat(v) for k, v in acc.items()}; pd.to_pickle((L, c), WK + act + '.pkl'); R = pd.DataFrame([row('S5_ABNORMAL_GAP_DOWN', nm, 'cash', n, book_w(c[i, lv], p.get('K', 10), cap, lv, m, days), D, days) for i, (nm, cap, p) in enumerate(L) for n, lv, m in LV]).round(5)
        o = pd.read_csv(OUT); o = o[~o.params.isin(R.params)]; pd.concat([o, R]).to_csv(OUT, index=False); pd.set_option('display.width', 280, 'display.max_rows', 500, 'display.max_colwidth', 90); print(R[R.level != 'base_x2'].drop(columns=['id', 'mode', 'per_day', 'CAGR', 'breakeven_bp_side']).round(3).to_string())
    if act == 'sens':
        L, c = pd.read_pickle(WK + 'extra2.pkl'); i = [k for k, x in enumerate(L) if x[2] == BEST][0]; R = pd.DataFrame([row('S5_ABNORMAL_GAP_DOWN', f'SENS best cell cap={cap:.2f} max {bv:.0%} of entry-bar $ volume' if bv else f'SENS best cell cap={cap:.2f}', 'cash', n, book_w(c[i, lv], 10, cap, lv, m, days, bvcap=bv), D, days) for cap, bv in ((.1, 0), (.2, 0), (.5, 0), (1., 0), (1 / 3, .01), (1 / 3, .05)) for n, lv, m in LV]).round(5)
        o = pd.read_csv(OUT); o = o[~o.params.isin(R.params)]; pd.concat([o, R]).to_csv(OUT, index=False); print(R[['params', 'level', 'day_net', 'DD', 'deployment']].to_string())
    if act == 'book':
        D['_e9'] = pd.DataFrame(D['c']).ffill(limit=5).ewm(span=9, adjust=False, min_periods=9).mean().values; A = pd.read_parquet(WK + 'cand.parquet'); R = []
        for i, (sid, nm, p) in enumerate(C):
            q = A[A.cell == i]; c = {l: q[q.lvl == l] for l in ('base', 'opt')}; K = KS[sid[:2]]; tag = f'{nm} K={K}'
            if sid[:2] == 'S3': R += run_cell(sid, tag + ' exit=sameday', c, K, D, days); R += run_cell(sid, tag + ' exit=EMA9', c, K, D, days, hold=dict(hold=20))
            else: R += run_cell(sid, tag, c, K, D, days)
        R = pd.DataFrame(R); os.makedirs(os.path.dirname(OUT), exist_ok=True); R.round(5).to_csv(OUT, index=False); pd.set_option('display.width', 250, 'display.max_rows', 500, 'display.max_colwidth', 80); print(R[(R['mode'] == 'cash') & (R.level != 'base_x2')][['id', 'params', 'level', 'day_net', 'day_gross', 'DD', 'trades', 'win', 'gross_bp', 'net_bp', 't_stat', 'deployment']].assign(id=lambda d: d.id.str[:2]).round(3).to_string())
