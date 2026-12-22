"""Group swing_reversion: W1..W5 of specs.json plus deployment cells, 2015-2020 only.
events()  one pass over the minute cubes: bad-print-free daily high/low and, for every dip level, the first bar that touches it, the next bar's open (market entry after a touch), and the high after that entry
sim()     swing simulator, same accounting as swing.py (T+1 settled cash, 1/K slots, target never on the entry day unless sameday=True) with three entry modes:
          open  = market at the open | rest = the best `free slots` names rest a buy limit (each reserves cash) | trig = no resting order: watch every signal, send a MARKET order at the open of the bar after the level is touched, first come first served until settled cash is used
Bad prints: a minute bar whose close is >5% from the previous accepted close and is not confirmed by the next bar (less than half of the jump left at its open) is ignored; a wick reaching >1% beyond the bar's body is cut there. Both only remove fills."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd, numba as nb, lib, intra as I, swing as S
WK = f'{lib.ROOT}/work/swrev_'; OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'results/scalp/swing_reversion.csv'); f8 = 'float64'

def levels(D):
    """buy levels known at the close of row t, valid on t+1 (split-adjusted units)"""
    L, C, A = D['l'], D['c'], D['atr']; o = {f'L{q}': L * (1 - q / 100) for q in (0, .5, 1, 2, 3)}; o.update({f'C{q}': C * (1 - q / 100) for q in (1, 2, 3, 5)}); o.update({f'A{float(k)}': C - k * A for k in (.5, 1., 1.5)}); return o
@nb.njit(parallel=True, cache=True)
def _ev(X, LV, PN):
    n, _, _ = X.shape; Q = LV.shape[1]; HL = np.full((n, 5), np.nan, np.float32); EV = np.full((n, Q + 1, 5), np.nan, np.float32)      # EV: touch bar, entry bar, entry price, high after the entry bar, bar of the passive fill (base penetration)
    for i in nb.prange(n):
        ok = np.zeros(390, np.bool_); lo = np.full(390, np.nan); hi = np.full(390, np.nan); pc = np.nan
        for m in range(390):
            o, c = X[i, m, 0], X[i, m, 3]
            if np.isnan(o): continue
            if np.isnan(pc): pc = o
            if abs(c / pc - 1) > .05 or abs(o / pc - 1) > .05:
                z = np.nan
                for b in range(m + 1, 390):
                    if not np.isnan(X[i, b, 0]): z = X[i, b, 0]; break
                d = c if abs(c / pc - 1) > .05 else o
                if not np.isnan(z) and abs(z / pc - 1) < .5 * abs(d / pc - 1): continue
            ok[m] = True; lo[m] = max(X[i, m, 2], min(o, c) * .99); hi[m] = min(X[i, m, 1], max(o, c) * 1.01); pc = c
        nx = np.full(391, -1); sm = np.full(391, np.nan)                                                                            # next good bar at/after m, suffix high
        for m in range(389, -1, -1): nx[m] = m if ok[m] else nx[m + 1]; sm[m] = np.fmax(hi[m], sm[m + 1])
        h = np.nanmax(hi) if ok.any() else np.nan; l = np.nanmin(lo) if ok.any() else np.nan; HL[i, 0] = h; HL[i, 1] = l
        if nx[0] >= 0: HL[i, 2] = X[i, nx[0], 0]
        if nx[380] >= 0: HL[i, 3] = X[i, nx[380], 0]                                                                                # open of the 15:50 bar
        for q in range(Q):
            for m in range(389):
                if ok[m] and lo[m] <= LV[i, q]:
                    e = nx[m + 1]
                    if e >= 0: EV[i, q, 0] = m; EV[i, q, 1] = e; EV[i, q, 2] = X[i, e, 0]; EV[i, q, 3] = sm[e + 1]
                    break
            for m in range(390):
                if ok[m] and lo[m] <= LV[i, q] - PN[i]: EV[i, q, 4] = m; break
        pv = v = 0.
        for m in range(181):                                                                                                       # W5 entry B: first bar 5..180 that closes above session VWAP
            if not ok[m]: continue
            pv += X[i, m, 4] * (X[i, m, 1] + X[i, m, 2] + X[i, m, 3]) / 3; v += X[i, m, 4]
            if m >= 5 and v > 0 and X[i, m, 3] > pv / v:
                e = nx[m + 1]
                if e >= 0: EV[i, Q, 0] = m; EV[i, Q, 1] = e; EV[i, Q, 2] = X[i, e, 0]; EV[i, Q, 3] = sm[e + 1]
                break
    return HL, EV
def events(D):
    """adds D['EV'](level, k) -> [day, stock] matrix (k: 0 touch bar, 1 entry bar, 2 entry price, 3 high after the entry bar, 4 bar of the passive fill) and replaces D['h'], D['l'] by bad-print-free values"""
    p = WK + 'ev.npz'; lv = levels(D); D['LV'] = lv; nm = list(lv) + ['VW']; T, N = D['c'].shape
    if not os.path.exists(p):
        R = []
        for y in range(2015, 2021):
            Y = I.year(y, D); ok = np.where((Y.t > 0) & (Y.j >= 0))[0]; t, j = Y.t[ok], Y.j[ok]; f = D['raw_c'][t, j] / D['c'][t, j]; LV = np.stack([lv[k][t - 1, j] * f for k in lv], 1); pn = np.nan_to_num(I.pen(D['raw_c'][t - 1, j], Y.adv[ok], Y.mc[ok], 'base'), nan=.05)
            for a in range(0, len(ok), 15000): s = slice(a, a + 15000); h, e = _ev(np.array(Y.X[ok[s]]), LV[s], pn[s]); h /= f[s][:, None]; e[:, :, 2:4] /= f[s][:, None, None]; R.append((t[s], j[s], h.astype('f4'), e.astype('f4')))
            print(y, len(ok), flush=True)
        np.savez(p, **{k: np.concatenate([r[i] for r in R]) for i, k in enumerate(('t', 'j', 'hl', 'ev'))}); del R
    z = np.load(p); t, j, hl, ev = z['t'], z['j'], z['hl'], z['ev']
    def mat(v): m = np.full((T, N), np.nan); m[t, j] = v; return m
    D['EV'] = lambda k, q: mat(ev[:, nm.index(k), q]); hc, lc, D['p380'] = mat(hl[:, 0]), mat(hl[:, 1]), mat(hl[:, 3]); D['cube'] = np.isfinite(hc)
    D['h0'], D['l0'] = D['h'], D['l']; D['h'] = np.where(D['cube'], np.fmax(np.fmin(D['h'], hc), np.fmax(D['o'], D['c'])), D['h']); D['l'] = np.where(D['cube'], np.fmin(np.fmax(D['l'], lc), np.fmin(D['o'], D['c'])), D['l']); D['open_bad'] = D['cube'] & (abs(mat(hl[:, 2]) / D['o'] - 1) > .01); return D
@nb.njit(cache=True)
def _sim(O, H, L, C, score, trig, PF, MF, CE, SUF, stop, target, tge, mid, sm, xsig, co, cl, cs, pn, adv, last, hc, K, hold, same, score2, PF2, CE2, t0, t1, cash0, part, moc, P380, cm, cap2, hold2, xsig2):
    T, N = O.shape; ty = np.zeros(K, np.int64); pos = np.full(K, -1); sh = np.zeros(K); ep = np.zeros(K); st = np.zeros(K); et = np.zeros(K, np.int64); pend = np.zeros(K, np.int64); lp = np.zeros(K); ec = np.zeros(K); cash = cash0; eqp = cash0; eq = np.full(T, np.nan); ex = np.zeros(T); held = np.zeros(N, np.bool_); TR = []; nsig = 0; nord = 0; nfill = 0; nref = 0
    for t in range(t0, t1):
        new = 0.; settled = cash; slots = 0
        for k in range(K): slots += pos[k] < 0
        for k in range(K):                                                                       # sales at the open; proceeds settle tomorrow
            j = pos[k]
            if j < 0: continue
            px = 0.; w = 0
            if t > last[j]: px = lp[k] * (1 - hc[j]); w = 9
            elif pend[k] > 0 and not np.isnan(O[t, j]): px = O[t, j]; w = pend[k]
            if px > 0: g = sh[k] * px * (1 - co[t, j]); new += g; TR.append((et[k], t, j, ep[k], px, g - ec[k], g / ec[k] - 1, w)); pos[k] = -1; held[j] = False; pend[k] = 0
        for tier in range(2):
            row = score[t - 1] if tier == 0 else score2[t - 1]; P = PF if tier == 0 else PF2; Q = CE if tier == 0 else CE2; idx = np.where(~np.isnan(row))[0]
            if slots <= 0 or len(idx) == 0: continue
            idx = idx[np.argsort(-row[idx])]
            if tier == 0: nsig += len(idx)
            if trig and tier == 0:
                m = MF[t][idx]; idx = idx[~np.isnan(m)]; m = m[~np.isnan(m)]; idx = idx[np.argsort(m, kind='mergesort')]      # time order, ties by score
            q = 0
            for j in idx:
                if q >= slots:
                    if tier == 0: nref += 1
                    continue
                if held[j] or np.isnan(O[t, j]) or t > last[j]: continue
                q += 1; nord += 1; px = P[t, j]
                if np.isnan(px): continue                                                        # a resting order that did not fill has reserved its cash
                s = stop[t - 1, j]
                if not np.isnan(s) and px <= s: continue
                c = Q[t, j]; tg = min(eqp / K, settled / (1 + c), part * adv[t - 1, j])
                if tg < .25 * eqp / K: continue
                for k in range(K):
                    if pos[k] < 0: break
                pos[k] = j; held[j] = True; sh[k] = tg / px; ep[k] = px; ec[k] = tg * (1 + c); settled -= ec[k]; et[k] = t; st[k] = -1. if np.isnan(s) else s; lp[k] = px; pend[k] = 0; nfill += 1; ty[k] = tier
            f = 0
            for k in range(K): f += pos[k] >= 0 and et[k] == t
            slots = slots - f if tier == 0 else 0
            if tier == 0:                                                                        # second book: at most cap2 positions in total
                n2 = 0
                for k in range(K): n2 += pos[k] >= 0 and ty[k] == 1
                slots = min(slots, cap2 - n2)
        cash = settled; v = 0.
        for k in range(K):
            j = pos[k]
            if j < 0: continue
            if np.isnan(C[t, j]): v += sh[k] * lp[k]; continue
            px = 0.; w = 0; c = 0.; o = O[t, j] if t > et[k] else ep[k]
            tg = ep[k] * (1 + tge) if tge > 0 else ((ep[k] + sm[t - 1, j]) / 2 if mid else target[t - 1, j])
            if ty[k] == 1:                                                                       # second book: own exit (time or signal), no target
                lp[k] = C[t, j]; v += sh[k] * lp[k]
                if xsig2[t, j]: pend[k] = 3
                elif hold2 > 0 and t - et[k] + 1 >= hold2: pend[k] = 4
                continue
            if st[k] > 0 and L[t, j] <= st[k]: px = min(o, st[k]); w = 1; c = cs[t, j]
            elif t > et[k] and not np.isnan(tg) and H[t, j] >= tg + pn[t, j]: px = max(o, tg); w = 2; c = cl[t, j] if o < tg else co[t, j]
            elif t == et[k] and same > 0 and SUF[t, j] >= ep[k] * (1 + same) + pn[t, j]: px = ep[k] * (1 + same); w = 5; c = cl[t, j]
            elif not np.isnan(moc) and P380[t, j] > ep[k] * (1 + moc): px = C[t, j]; w = 6; c = cm[t, j]           # market-on-close, decided on the 15:50 price; cash is usable tomorrow morning
            if px > 0: g = sh[k] * px * (1 - c); new += g; TR.append((et[k], t, j, ep[k], px, g - ec[k], g / ec[k] - 1, w)); pos[k] = -1; held[j] = False; continue
            lp[k] = C[t, j]; v += sh[k] * lp[k]
            if xsig[t, j]: pend[k] = 3
            elif hold > 0 and t - et[k] + 1 >= hold: pend[k] = 4
        cash += new; eqp = cash + v; eq[t] = eqp; ex[t] = v / eqp
    for k in range(K):
        if pos[k] >= 0: g = sh[k] * lp[k]; TR.append((et[k], t1 - 1, pos[k], ep[k], lp[k], g - ec[k], g / ec[k] - 1, 8))
    return eq, ex, TR, nsig, nord, nfill, nref
def mk(D, level, notional, m=None, minute=None, order='market'):
    """market cost at a given minute (matrix of entry bars): lagged raw price/ADV/mcap, wider spread before 10:00 after a gap of 4% or more"""
    lag = lib.lag; px, a, mc = (lag(D[k]) for k in ('raw_c', 'adv', 'mc')); M = np.nan_to_num(m, nan=200.) if minute is None else np.full(px.shape, float(minute)); return np.nan_to_num(I.side_cost(px, a, mc, M, order, level, notional, play=np.abs(D['o'] / D['pc'] - 1) >= .04), nan=.003)
def run(D, score, K=5, entry='open', lim=None, ev=None, stop=None, target=None, tge=0., mid=None, xsig=None, hold=0, same=0., level='base', mult=1., score2=None, filler=None, armed=False, part=.01, start='2015-01-01', end='2020-12-31', cash0=5e4, moc=np.nan, cap2=0, hold2=0, xsig2=None, late=None):
    """entry 'rest' needs lim (matrix, row t-1 decides); entry 'trig' needs ev (level name in events). filler: price matrix + minute for a second round that uses the settled cash still unused, ranked by score2. armed=True: trig order of events but filled passively at the limit (sensitivity only)."""
    T, N = D['c'].shape; z = np.full((T, N), np.nan) if '_z' not in D else D['_z']; D['_z'] = z; g = lambda a: z if a is None else np.asarray(a, float); s = np.where(D['elig'], np.asarray(score, float), np.nan); co, cl, cs, pn = S.cost_mats(D, level, 5e4 / K, 1.); d = D['dates']; MF = SUF = z; O = D['o']
    if entry == 'open': PF, CE = O, co
    elif entry == 'rest' or armed: x = lib.lag(lim); PF = np.where(D['l'] <= x - pn, np.fmin(O, x), np.nan); CE = np.where(O > x, cl, co); PF = PF if late is None else np.where(D['EV'](late, 4) < 380, PF, np.nan)      # orders are cancelled at 15:50 when a second book uses the idle cash
    if entry == 'trig':
        MF, PFx, SUF = [D['EV'](ev, q) for q in (1, 2, 3)] if isinstance(ev, str) else ev
        if armed: MF = np.where(np.isnan(PF), np.nan, np.fmin(D['EV'](ev, 4), 389.))
        else: PF = PFx; CE = mk(D, level, 5e4 / K, MF)
    s2 = z if score2 is None else np.where(D['elig'], np.asarray(score2, float), np.nan); PF2, CE2 = (z, z) if filler is None else (filler[0], mk(D, level, 5e4 / K, minute=filler[1]) if filler[1] is not None else co)
    t0 = max(1, d.searchsorted(pd.Timestamp(start))); t1 = d.searchsorted(pd.Timestamp(end), side='right')
    eq, ex, TR, ns, no, nf, nr = _sim(O, D['h'], D['l'], D['c'], s, entry == 'trig', PF, MF, CE * mult, SUF, g(stop), g(target), tge, mid is not None, g(mid), np.zeros((T, N), bool) if xsig is None else np.asarray(xsig, bool), co * mult, cl * mult, cs * mult, pn, D['adv'], D['lastidx'], D['haircut'], K, hold, same, s2, PF2, CE2 * mult, t0, t1, cash0, part, moc, D['p380'], (z if np.isnan(moc) else mk(D, level, 5e4 / K, minute=389, order='close')) * mult, cap2, hold2, np.zeros((T, N), bool) if xsig2 is None else xsig2)
    tr = pd.DataFrame(TR, columns=['t_in', 't_out', 'j', 'p_in', 'p_out', 'pnl', 'net', 'why']); r = pd.Series(eq[t0:t1], d[t0:t1]).pct_change(); r.iloc[0] = eq[t0] / cash0 - 1; tr['gross'] = tr.p_out / tr.p_in - 1; return dict(r=r, tr=tr, ex=ex[t0:t1], nsig=ns, nord=no, nfill=nf, nref=nr)
geo = lambda r: 100 * (np.exp(np.log1p(r).mean()) - 1)
def row(id, params, D, level, q, qg, mode='cash'):
    """one CSV row from the run q (with costs) and qg (same rule, zero cost, same fill penalty)"""
    r, tr = q['r'], q['tr']; e = (1 + r).cumprod(); x = tr.gross; n = len(tr); c = tr.assign(e=x - x.mean()).groupby('t_in').e.sum(); se = np.sqrt((c ** 2).sum()) / n if n else np.nan; cv = (r.index >= '2020-02-01') & (r.index <= '2020-04-30'); by = {f'y{y}': geo(v) for y, v in r.groupby(r.index.year)}
    return dict(id=id, params=params, mode=mode, level=level, day_net=geo(r), day_gross=geo(qg['r']), CAGR=100 * (e.iloc[-1] ** (252 / len(r)) - 1), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), sharpe=r.mean() / r.std() * 252 ** .5 if r.std() > 0 else 0, trades=n, per_day=n / len(r), win=100 * (tr.net > 0).mean(), gross_bp=1e4 * x.mean(), net_bp=1e4 * tr.net.mean(), t_stat=x.mean() / se if n > 2 else np.nan, breakeven_bp_side=5e3 * x.mean(), deployment=q['ex'].mean(), **by, ex_covid=geo(r[~cv]), ex_top5=geo(r.sort_values().iloc[:-5]), hold=(tr.t_out - tr.t_in).mean(), fill_rate=q['nfill'] / max(1, q['nord']), refused_per_day=q['nref'] / len(r))
def cell(id, params, D, score, mode='cash', **kw):
    out = []
    for lv in ('base', 'opt'):
        g = run(D, score, level=lv, mult=0., **kw)
        for m in ((1., 2.) if lv == 'base' else (1.,)): out.append(row(id, params, D, lv if m == 1 else 'base_x2', run(D, score, level=lv, mult=m, **kw), g, mode))
    return out

# ---------- signals ----------
def prep(D):
    C, H, L, V, e = D['c'], D['h'], D['l'], D['v'], D['elig']; F = D['F'] = {}; pc = D['pc']; r = lib.rank
    tr = np.fmax(D['h'], pc) - np.fmin(D['l'], pc); F['atrp'] = pd.DataFrame(tr).rolling(63, min_periods=45).mean().values / C; F['atr_rk'] = r(F['atrp'], e); F['rsi3'] = lib.rsi(C, 3); F['rsi2'] = lib.rsi(C, 2)
    F['mcr'] = pd.DataFrame(np.where(e, D['mc'], np.nan)).rank(axis=1, ascending=False).values; F['U'] = dict(A=F['mcr'] <= 100, A300=F['mcr'] <= 300, B=e & (D['adv'] >= 1e8), C=e)
    u = pd.DataFrame(np.where(lib.lag(e) == 1, C / pc - 1, np.nan)).mean(axis=1); rv = u.rolling(20).std(); F['ew'] = u.values; F['g_med'] = (rv > rv.rolling(252, min_periods=120).median()).values; F['g_60'] = (rv > rv.rolling(252, min_periods=120).quantile(.6)).values
    F['b200'] = pd.DataFrame(np.where(D['liq'], np.where(np.isnan(lib.sma(C, 200)), np.nan, (C > lib.sma(C, 200)) * 1.), np.nan)).mean(axis=1).values; return D
def s_w1(D, R, U): F = D['F']; ok = F['U'][U] & (F['atr_rk'] > .5) & (F['rsi3'] < R); return np.where(ok, -F['rsi3'] + 1e-3 * F['atr_rk'], np.nan)
def s_w2(D, ma, R=10, mp=10): F = D['F']; C = D['c']; ok = (D['raw_c'] >= mp) & (C > lib.sma(C, ma)) & (F['rsi2'] < R); return np.where(ok, lib.vol(C, 100), np.nan)
def pct_in(x, m):
    """percentile of every stock's x inside the distribution of the masked universe"""
    o = np.full(x.shape, np.nan)
    for t in range(len(x)):
        a = np.sort(x[t][m[t] & ~np.isnan(x[t])]); k = ~np.isnan(x[t])
        if len(a) > 20: o[t, k] = np.searchsorted(a, x[t, k], side='right') / len(a)
    return o
def s_w4(D, vq):
    F = D['F']; C = D['c']; e = D['elig']; r5 = lib.ret(C, 5); x = pd.DataFrame(np.where(e, r5, np.nan)); s2 = (D['meta'].sic // 100).values; um = x.median(axis=1).values; med = np.repeat(um[:, None], C.shape[1], 1)
    for g in np.unique(s2[~np.isnan(s2)]):
        c = np.where(s2 == g)[0]; q = x.iloc[:, c]; n = q.notna().sum(axis=1).values; m = q.median(axis=1).values; med[:, c] = np.where((n >= 5)[:, None], m[:, None], um[:, None])
    ev = (np.abs(D['o'] / D['pc'] - 1) >= .04) & (D['v'] >= 2.5 * lib.lag(lib.sma(D['v'], 50))); ev5 = pd.DataFrame(ev.astype(float)).rolling(5, min_periods=1).max().values > 0; v = lib.rank(lib.vol(C, 63), e); return np.where((v > vq) & ~ev5, -(r5 - med), np.nan)
def s_w5(D, X, br): C = D['c']; dv = C / lib.sma(C, 25) - 1; ok = (dv <= -X) & (D['v'] >= 2 * lib.lag(lib.sma(D['v'], 20))); ok &= (D['F']['b200'] < .4)[:, None] if br else True; return np.where(ok, -dv, np.nan)
gate = lambda s, g: s if g is None else np.where(g[:, None], s, np.nan)
def grid(D, only=None):
    """yields (id, params, kwargs incl. score) lazily"""
    F, LV = D['F'], D['LV']; C, H = D['c'], D['h']; T175 = C * 1.0175
    for U in 'ABC':
        for R in (10, 20):
            s = s_w1(D, R, U)
            for q in (1, 2, 3):
                for K in (5, 10):
                    for h in (0, 10): yield 'W1_RSI3_LIMIT_DIP', f'R={R} q={q}% U={U} K={K} hold={h or "none"}', dict(score=s, K=K, entry='rest', lim=LV[f'L{q}'], target=T175, hold=h)
    for ma in (100, 200):
        s = s_w2(D, ma)
        for k in ('C3', 'C5', 'A1.0', 'A1.5'):
            for x in ('rsi50', 'prior_high'): yield 'W2_RSI2_DEEP_LIMIT', f'depth={k} exit={x} sma={ma} K=10', dict(score=s, K=10, entry='rest', lim=LV[k], hold=10, **(dict(xsig=F['rsi2'] > 50) if x == 'rsi50' else dict(target=H)))
    r5 = lib.ret(C, 6, 1)
    for U, u in (('A', 100), ('A300', 300)):
        p = pct_in(r5, F['U'][U]); s = np.where(F['U'][U] & (p <= .2), -p, np.nan)
        for ex in (50, 70):
            for g in ('none', 'med'): yield 'W3_SMART_WEEKLY_LOSER', f'U={u} exit={ex} gate={g} K=10', dict(score=gate(s, F['g_med'] if g == 'med' else None), K=10, entry='open', xsig=p > ex / 100)
    for vq in (.5, .8):
        s = s_w4(D, vq)
        for h in (5, 10):
            for g in ('off', 'on'):
                for en in ('open', 'passive'): yield 'W4_CLEAN_VOLATILE_LOSER', f'H={h} vol>{vq} gate={g} entry={en} K=8', dict(score=gate(s, F['g_60'] if g == 'on' else None), K=8, hold=h, **(dict(entry='open') if en == 'open' else dict(entry='rest', lim=LV['A0.5'])))
    m25 = lib.sma(C, 25)
    for X in (.20, .25, .30):
        for br in (0, 1):
            s = s_w5(D, X, br)
            for en in 'ABC': yield 'W5_DEEP_OVERSOLD_25D', f'X={int(X * 100)}% entry={en} cond={"b200<40" if br else "any"} K=4', dict(score=s, K=4, hold=6, mid=m25, **dict(A=dict(entry='open'), B=dict(entry='trig', ev='VW'), C=dict(entry='rest', lim=LV['A0.5']))[en])
def go(D, G):
    done = set(); 
    if os.path.exists(OUT): d = pd.read_csv(OUT); done = set(zip(d.id, d.params))
    for i, p, kw in G:
        if (i, p) in done: continue
        s = kw.pop('score'); md = kw.pop('mode', 'cash'); o = pd.DataFrame(cell(i, p, D, s, mode=md, **kw)); o.to_csv(OUT, mode='a', header=not os.path.exists(OUT), index=False); b = o.iloc[0]
        print(f"{i[:2]} {p:52s} base {b.day_net:+.4f} opt {o.iloc[2].day_net:+.4f} gross {b.day_gross:+.4f} | n {b.trades:5.0f} g {b.gross_bp:6.1f} net {b.net_bp:6.1f} t {b.t_stat:5.2f} dep {b.deployment:.2f} DD {b.DD:6.1f} xcov {b.ex_covid:+.4f} hold {b.hold:.1f} fill {b.fill_rate:.2f}", flush=True)
def data():
    D = lib.load(design=True); D = events(D); return prep(D)
# ---------- dynamic resting orders: at most `free slots` buy limits rest at any time, moved every minute to the names whose last closed bar is nearest to their limit ----------
@nb.njit(parallel=True, cache=True)
def _clean(X):
    n = X.shape[0]; LO = np.full((n, 390), np.nan, np.float32); CL = np.full((n, 390), np.nan, np.float32)
    for i in nb.prange(n):
        pc = np.nan
        for m in range(390):
            o, c = X[i, m, 0], X[i, m, 3]
            if np.isnan(o): continue
            if np.isnan(pc): pc = o
            if abs(c / pc - 1) > .05 or abs(o / pc - 1) > .05:
                z = np.nan
                for b in range(m + 1, 390):
                    if not np.isnan(X[i, b, 0]): z = X[i, b, 0]; break
                d = c if abs(c / pc - 1) > .05 else o
                if not np.isnan(z) and abs(z / pc - 1) < .5 * abs(d / pc - 1): continue
            LO[i, m] = max(X[i, m, 2], min(o, c) * .99); CL[i, m] = c; pc = c
    return LO, CL
def minutes(D):
    """clean minute lows and closes of every day-t row whose name was eligible, in the volatile half and RSI(3) < 50 at t-1; D['mi'] = row index matrix [day, stock] (-1 = none)"""
    p = WK + 'mi'; F = D['F']; w = lib.lag(np.where(D['elig'] & (F['atr_rk'] > .5) & (F['rsi3'] < 50), 1., np.nan)) == 1
    if not os.path.exists(p + '_ix.npz'):
        R = []; A = []; B = []
        for y in range(2015, 2021):
            Y = I.year(y, D); ok = np.where((Y.t > 0) & (Y.j >= 0))[0]; ok = ok[w[Y.t[ok], Y.j[ok]]]; t, j = Y.t[ok], Y.j[ok]; f = (D['raw_c'][t, j] / D['c'][t, j]).astype('f4')[:, None]
            for a in range(0, len(ok), 15000): q = slice(a, a + 15000); l, c = _clean(np.array(Y.X[ok[q]])); A.append(l / f[q]); B.append(c / f[q])
            R.append(np.stack([t, j], 1)); print('minutes', y, len(ok), flush=True)
        np.save(p + '_lo.npy', np.concatenate(A)); np.save(p + '_cl.npy', np.concatenate(B)); np.savez(p + '_ix.npz', ix=np.concatenate(R)); del A, B
    ix = np.load(p + '_ix.npz')['ix']; D['mi'] = np.full(D['c'].shape, -1, np.int64); D['mi'][ix[:, 0], ix[:, 1]] = np.arange(len(ix)); D['mlo'], D['mcl'] = np.load(p + '_lo.npy'), np.load(p + '_cl.npy'); return D
@nb.njit(cache=True)
def _dyn(O, H, L, C, score, lim, mi, mlo, mcl, target, xsig, co, cl, cm, pn, P380, adv, last, hc, K, hold, moc, same, delay, mlast, t0, t1, cash0, part):
    T, N = O.shape; pos = np.full(K, -1); sh = np.zeros(K); ep = np.zeros(K); et = np.zeros(K, np.int64); em = np.zeros(K, np.int64); pend = np.zeros(K, np.int64); lp = np.zeros(K); ec = np.zeros(K); cash = cash0; eqp = cash0; eq = np.full(T, np.nan); ex = np.zeros(T); held = np.zeros(N, np.bool_); TR = []; nsig = 0; nmiss = 0; nfill = 0
    for t in range(t0, t1):
        new = 0.; settled = cash; slots = 0
        for k in range(K): slots += pos[k] < 0
        for k in range(K):
            j = pos[k]
            if j < 0: continue
            px = 0.; w = 0
            if t > last[j]: px = lp[k] * (1 - hc[j]); w = 9
            elif pend[k] > 0 and not np.isnan(O[t, j]): px = O[t, j]; w = pend[k]
            if px > 0: g = sh[k] * px * (1 - co[t, j]); new += g; TR.append((et[k], t, j, ep[k], px, g - ec[k], g / ec[k] - 1, w, em[k])); pos[k] = -1; held[j] = False; pend[k] = 0
        idx = np.where(~np.isnan(score[t - 1]))[0]; idx = idx[np.argsort(-score[t - 1][idx])]; n = 0; J = np.empty(len(idx), np.int64)
        for j in idx:
            if not (held[j] or np.isnan(O[t, j]) or t > last[j] or np.isnan(lim[t - 1, j]) or mi[t, j] < 0): J[n] = j; n += 1
        nsig += n
        if slots > 0 and n > 0:
            alive = np.ones(n, np.bool_); rest = np.zeros(n, np.bool_); rest[:slots] = True; ds = np.full((delay + 1, n), np.inf); lc = np.full(n, np.nan)      # before the open the orders rest on the most oversold names
            for m in range(mlast + 1):
                if slots == 0: break
                for i in range(n):
                    if not alive[i]: continue
                    j = J[i]; r = mi[t, j]; lo = mlo[r, m]; x = lim[t - 1, j]; opn = m == 0 and O[t, j] <= x - pn[t, j]
                    if np.isnan(lo) and not opn: continue
                    if rest[i] and (opn or lo <= x - pn[t, j]) and slots > 0:
                        px = O[t, j] if opn else x; c = co[t, j] if opn else cl[t, j]; tg = min(eqp / K, settled / (1 + c), part * adv[t - 1, j]); alive[i] = False; rest[i] = False
                        if tg < .25 * eqp / K: continue
                        for k in range(K):
                            if pos[k] < 0: break
                        pos[k] = j; held[j] = True; sh[k] = tg / px; ep[k] = px; ec[k] = tg * (1 + c); settled -= ec[k]; et[k] = t; em[k] = m; lp[k] = px; pend[k] = 0; nfill += 1; slots -= 1
                    elif not rest[i] and lo <= x: alive[i] = False; nmiss += 1                              # went through while no order was there: not chased today
                    if not np.isnan(mcl[r, m]): lc[i] = mcl[r, m]
                for d in range(delay, 0, -1): ds[d] = ds[d - 1]
                for i in range(n): ds[0, i] = lc[i] / lim[t - 1, J[i]] - 1 if alive[i] and not np.isnan(lc[i]) else np.inf
                if m >= delay:
                    o_ = np.argsort(ds[delay]); q = 0; rest[:] = False
                    for i in o_:
                        if q >= slots: break
                        if alive[i] and ds[delay, i] < np.inf: rest[i] = True; q += 1
        cash = settled; v = 0.
        for k in range(K):
            j = pos[k]
            if j < 0: continue
            if np.isnan(C[t, j]): v += sh[k] * lp[k]; continue
            px = 0.; w = 0; c = 0.; tg = target[t - 1, j]
            if t > et[k] and not np.isnan(tg) and H[t, j] >= tg + pn[t, j]: px = max(O[t, j], tg); w = 2; c = cl[t, j] if O[t, j] < tg else co[t, j]
            elif t == et[k] and same > 0 and em[k] < 389:
                x = ep[k] * (1 + same); r = mi[t, j]
                for m in range(em[k] + 1, 390):
                    if mcl[r, m] >= x + pn[t, j]: px = x; w = 5; c = cl[t, j]; break                            # needs a minute CLOSE through the target: conservative
            if px == 0. and not np.isnan(moc) and P380[t, j] > ep[k] * (1 + moc) and em[k] < 380: px = C[t, j]; w = 6; c = cm[t, j]
            if px > 0: g = sh[k] * px * (1 - c); new += g; TR.append((et[k], t, j, ep[k], px, g - ec[k], g / ec[k] - 1, w, em[k])); pos[k] = -1; held[j] = False; continue
            lp[k] = C[t, j]; v += sh[k] * lp[k]
            if xsig[t, j]: pend[k] = 3
            elif hold > 0 and t - et[k] + 1 >= hold: pend[k] = 4
        cash += new; eqp = cash + v; eq[t] = eqp; ex[t] = v / eqp
    for k in range(K):
        if pos[k] >= 0: g = sh[k] * lp[k]; TR.append((et[k], t1 - 1, pos[k], ep[k], lp[k], g - ec[k], g / ec[k] - 1, 8, em[k]))
    return eq, ex, TR, nsig, nsig, nfill, nmiss
def run_dyn(D, score, lim, K=5, target=None, hold=10, moc=np.nan, same=0., delay=0, mlast=379, xsig=None, level='base', mult=1., part=.01, start='2015-01-01', end='2020-12-31', cash0=5e4):
    if 'mi' not in D: minutes(D)
    T, N = D['c'].shape; z = np.full((T, N), np.nan); co, cl, cs, pn = S.cost_mats(D, level, 5e4 / K, 1.); d = D['dates']; t0 = max(1, d.searchsorted(pd.Timestamp(start))); t1 = d.searchsorted(pd.Timestamp(end), side='right'); s = np.where(D['elig'], np.asarray(score, float), np.nan); cm = z if np.isnan(moc) else mk(D, level, 5e4 / K, minute=389, order='close')
    eq, ex, TR, ns, no, nf, nr = _dyn(D['o'], D['h'], D['l'], D['c'], s, lim, D['mi'], D['mlo'], D['mcl'], z if target is None else target, np.zeros((T, N), bool) if xsig is None else xsig, co * mult, cl * mult, cm * mult, pn, D['p380'], D['adv'], D['lastidx'], D['haircut'], K, hold, moc, same, delay, mlast, t0, t1, cash0, part)
    tr = pd.DataFrame(TR, columns=['t_in', 't_out', 'j', 'p_in', 'p_out', 'pnl', 'net', 'why', 'm']); r = pd.Series(eq[t0:t1], d[t0:t1]).pct_change(); r.iloc[0] = eq[t0] / cash0 - 1; tr['gross'] = tr.p_out / tr.p_in - 1; return dict(r=r, tr=tr, ex=ex[t0:t1], nsig=ns, nord=no, nfill=nf, nref=nr)
def cell(id, params, D, score, mode='cash', dyn=False, **kw):
    f = run_dyn if dyn else run; out = []
    for lv in ('base', 'opt'):
        g = f(D, score, level=lv, mult=0., **kw)
        for m in ((1., 2.) if lv == 'base' else (1.,)): out.append(row(id, params, D, lv if m == 1 else 'base_x2', f(D, score, level=lv, mult=m, **kw), g, mode))
    return out
def u_lim(D, tab, U='C', rmax=50):
    """limit price matrix and score for a depth table (see s_union)"""
    F = D['F']; ok = F['U'][U] & (F['atr_rk'] > .5); big = D['adv'] >= 1e8; sc = np.full(D['c'].shape, np.nan); lm = sc.copy()
    for (b, lo, hi), k in tab.items(): q = ok & (big == (b == 'B')) & (F['rsi3'] >= lo) & (F['rsi3'] < hi); sc[q] = (-F['rsi3'] + 1e-3 * F['atr_rk'])[q]; lm[q] = D['LV'][k][q]
    return sc, lm
def deploy2(D):
    T175 = D['c'] * 1.0175; LV = D['LV']; I_ = 'X_DEPLOY'
    for lv, U, K in (('L2', 'B', 5), ('L2', 'B', 3), ('L2', 'C', 5), ('L3', 'C', 5), ('L3', 'C', 3)): yield I_, f'dynrest {lv} R=20 U={U} K={K} exit=T1.75', dict(score=s_w1(D, 20, U), lim=LV[lv], K=K, dyn=True, target=T175)
    s, l = u_lim(D, UN)
    for K, x, kw in ((5, 'T1.75', {}), (3, 'T1.75', {}), (3, 'T1.75+MOC if profit', dict(moc=.002))): yield I_, f'dynrest UNION K={K} exit={x}', dict(score=s, lim=l, K=K, dyn=True, target=T175, **kw)
def s_union(D, tab, U='C', gapf=None):
    """depth of the trigger chosen by yesterday's RSI(3) and liquidity: tab = {(bucket, lo, hi): level}; bucket B = ADV >= $100M, D = $20-100M. score = expected order: deepest oversold first. returns score, (entry bar, entry price, high after entry)"""
    F = D['F']; T, N = D['c'].shape; ok = F['U'][U] & (F['atr_rk'] > .5); big = D['adv'] >= 1e8; m, p, h = (np.full((T, N), np.nan) for _ in range(3)); sc = np.full((T, N), np.nan)
    for (b, lo, hi), k in tab.items():
        q = ok & (big == (b == 'B')) & (F['rsi3'] >= lo) & (F['rsi3'] < hi); sc[q] = (-F['rsi3'] + 1e-3 * F['atr_rk'])[q]; g = lib.lag(q) == 1
        for a, i in ((m, 1), (p, 2), (h, 3)): a[g] = D['EV'](k, i)[g]
    if gapf is not None: gp = D['o'] / D['pc'] - 1; eg = np.nanmean(np.where(lib.lag(D['elig']) == 1, gp, np.nan), axis=1); m[(gp - eg[:, None]) < gapf] = np.nan
    return sc, (m, p, h)
UN = {('B', 0, 10): 'L1', ('B', 10, 20): 'L1', ('B', 20, 50): 'L3', ('D', 0, 10): 'L2', ('D', 10, 20): 'L3'}
def deploy1(D):
    T175 = D['c'] * 1.0175; I_ = 'X_DEPLOY'
    for lv, U, K in (('L1', 'B', 5), ('L2', 'B', 5), ('L2', 'B', 3), ('L2', 'B', 2), ('L2', 'C', 5), ('L3', 'C', 5)): yield I_, f'trig {lv} R=20 U={U} K={K} exit=T1.75', dict(score=s_w1(D, 20, U), K=K, entry='trig', ev=lv, target=T175, hold=10)
    s, e = s_union(D, UN)
    for K, x, kw in ((5, 'T1.75', {}), (3, 'T1.75', {}), (3, 'MOC always', dict(moc=-9.)), (3, 'T1.75+MOC if profit', dict(moc=.002)), (3, 'T1.75+same-day +1.5%', dict(same=.015)), (3, 'T1.75+same-day +1.5%+MOC if profit', dict(same=.015, moc=.002))): yield I_, f'trig UNION K={K} exit={x}', dict(score=s, K=K, entry='trig', ev=e, target=T175, hold=10, **kw)
UB = {('B', 0, 10): 'L1', ('B', 10, 20): 'L2', ('B', 20, 50): 'L3'}
def deploy3(D):
    T175 = D['c'] * 1.0175; LV = D['LV']; F = D['F']; I_ = 'X_DEPLOY'; s1 = s_w1(D, 20, 'B')
    for K in (3, 2): yield I_, f'rest L2 R=20 U=B K={K} exit=T1.75', dict(score=s1, K=K, entry='rest', lim=LV['L2'], target=T175, hold=10)
    s, e = s_union(D, UB, 'B')
    for K in (3, 2): yield I_, f'trig UNION-B K={K} exit=T1.75', dict(score=s, K=K, entry='trig', ev=e, target=T175, hold=10)
    w4 = gate(s_w4(D, .8), F['g_60']); fl = (D['p380'], 380); base = dict(score=s1, entry='rest', lim=LV['L2'], late='L2', target=T175, hold=10, filler=fl)
    for K, cap in ((5, 3), (4, 4)): yield I_, f'stack rest L2 R=20 U=B + W4(H=10 vol>.8 gate) at 15:50 cap={cap} K={K}', dict(base, K=K, score2=w4, cap2=cap, hold2=10)
    p = pct_in(lib.ret(D['c'], 6, 1), F['U']['A300']); w3 = np.where(F['U']['A300'] & (p <= .2), -p, np.nan); yield I_, 'stack rest L2 R=20 U=B + W3(U=300 exit=50) at 15:50 cap=3 K=5', dict(base, K=5, score2=w3, cap2=3, xsig2=p > .5)
def deploy4(D):
    T3 = D['c'] * 1.03; LV = D['LV']; F = D['F']; I_ = 'X_DEPLOY'; s1 = s_w1(D, 20, 'B'); w4 = gate(s_w4(D, .8), F['g_60']); fl = (D['p380'], 380)
    yield I_, 'rest L2 R=20 U=B K=3 exit=T3.0', dict(score=s1, K=3, entry='rest', lim=LV['L2'], target=T3, hold=10)
    for K, cap in ((5, 3), (3, 2)): yield I_, f'stack rest L2 R=20 U=B T3.0 + W4(H=10 vol>.8 gate) at 15:50 cap={cap} K={K}', dict(score=s1, entry='rest', lim=LV['L2'], late='L2', target=T3, hold=10, filler=fl, K=K, score2=w4, cap2=cap, hold2=10)
def audit1(D):
    """benchmarks, market-adjusted alpha, without the best 5 stocks, without delisted names, 20 best trades, overlap"""
    Z = sys.modules[__name__]
    pd.set_option('display.width',230); geo=Z.geo
    g=dict(((i,p),k) for i,p,k in Z.grid(D))
    for f in (Z.deploy1,Z.deploy3,Z.deploy4):
        for i,p,k in f(D): g[(i,p)]=k
    i0=D['dates'].searchsorted(pd.Timestamp('2015-01-01')); spy=D['SPY'].pct_change().values[i0:]; ew=D['F']['ew'][i0:]; print('SPY geo %.4f  EW halal universe close-to-close geo %.4f'%(geo(pd.Series(spy)),geo(pd.Series(ew))))
    P=[('W1_RSI3_LIMIT_DIP','R=20 q=2% U=B K=5 hold=none'),('W2_RSI2_DEEP_LIMIT','depth=C3 exit=prior_high sma=200 K=10'),('W3_SMART_WEEKLY_LOSER','U=300 exit=50 gate=med K=10'),('W4_CLEAN_VOLATILE_LOSER','H=10 vol>0.8 gate=on entry=open K=8'),('W5_DEEP_OVERSOLD_25D','X=25% entry=C cond=any K=4'),('X_DEPLOY','trig L2 R=20 U=B K=2 exit=T1.75'),('X_DEPLOY','trig UNION K=3 exit=T1.75')]+[k for k in g if 'stack' in k[1] and 'W4' in k[1]]+[('X_DEPLOY','rest L2 R=20 U=B K=3 exit=T3.0')]
    out=[]; TR={}
    for key in P:
        kw=dict(g[key]); s=kw.pop('score'); kw.pop('mode',None); q=Z.run(D,s,level='base',**kw); r,t=q['r'],q['tr'].copy(); t['tk']=D['meta'].ticker.values[t.j]; t['d']=D['dates'][t.t_in]; TR[key]=(q,t); K=kw['K']
        b=np.polyfit(ew,r.values,1); res=r.values-b[0]*ew; tv=b[1]/(res.std()/len(r)**.5)
        pn=t.groupby('tk').pnl.sum().sort_values(ascending=False); top=set(pn.index[:5]); s2=s.copy(); s2[:,np.isin(D['meta'].ticker.values,list(top))]=np.nan; q2=Z.run(D,s2,level='base',**{**kw,**({} if kw.get('score2') is None else dict(score2=np.where(np.isin(D['meta'].ticker.values,list(top))[None],np.nan,kw['score2'])))})
        dl=D['lastidx']<=len(D['dates']); s3=np.where(dl[None],np.nan,s); q3=Z.run(D,s3,level='base',**{**kw,**({} if kw.get('score2') is None else dict(score2=np.where(dl[None],np.nan,kw['score2'])))})
        m=r.groupby([r.index.year,r.index.month]).apply(geo); out.append(dict(rule=key[0][:2]+' '+key[1][:58],base=geo(r),beta=b[0],alpha=100*b[1],t_alpha=tv,sharpe=r.mean()/r.std()*252**.5,ex_top5stk=geo(q2['r']),ex_delisted=geo(q3['r']),n_delisted=int(dl[t.j].sum()),big15=(t.gross>.15).sum(),best=t.gross.max(),worst=t.gross.min(),n9=(t.why==9).sum(),worst_day=100*r.min(),pos_months=(m>0).mean(),days_in=(q['ex']>0).mean()))
    print(pd.DataFrame(out).round(3).to_string())
    for key in P[:1]+P[3:4]+P[5:6]:
        t=TR[key][1]; print(key); print(t.sort_values('gross',ascending=False).head(20)[['tk','d','t_in','t_out','p_in','p_out','gross','net','why']].assign(raw=lambda x:[D['raw_c'][a,b] for a,b in zip(x.t_in,t.loc[x.index].j)],o=lambda x:[D['o'][a,b] for a,b in zip(x.t_in,t.loc[x.index].j)],lo=lambda x:[D['l'][a,b] for a,b in zip(x.t_in,t.loc[x.index].j)],hx=lambda x:[D['h0'][a,b] for a,b in zip(x.t_out,t.loc[x.index].j)],cx=lambda x:[D['c'][a,b] for a,b in zip(x.t_out,t.loc[x.index].j)]).round(3).to_string())
    a=TR[P[0]][1]; b=TR[P[1]][1]; print('W1/W2 same stock-day',len(set(zip(a.t_in,a.j))&set(zip(b.t_in,b.j))),len(a),len(b)); w=TR[P[3]][1]; print('W4 entry days',w.t_in.nunique()); print(w.groupby(w.d.dt.to_period('Q')).agg(n=('net','size'),net=('net','mean'),pnl=('pnl','sum')).round(3).to_string())
    rr=pd.DataFrame({k[0][:2]+k[1][:20]:v[0]['r'] for k,v in TR.items()}); print(rr.corr().round(2).to_string())
def audit2(D):
    """scrambled-future test, hand check of fills on raw minute bars, random-ranking placebos, fill-penetration stress, neighbour sweeps (diagnostics, not used to pick a rule)"""
    Z = sys.modules[__name__]
    geo=Z.geo; g=dict(((i,p),k) for i,p,k in Z.grid(D))
    for f in (Z.deploy1,Z.deploy3,Z.deploy4):
        for i,p,k in f(D): g[(i,p)]=k
    W=('W1_RSI3_LIMIT_DIP','R=20 q=2% U=B K=5 hold=none'); TG=('X_DEPLOY','trig L2 R=20 U=B K=2 exit=T1.75'); R3=('X_DEPLOY','rest L2 R=20 U=B K=3 exit=T3.0'); ST=[k for k in g if 'T3.0 + W4' in k[1] and 'K=5' in k[1]][0]
    def go(key,DD=D,kk=None,**ov): kw=dict((kk or g)[key]); kw.update(ov); s=kw.pop('score'); return Z.run(DD,s,level='base',**kw)
    # 1 scramble the future: rows after T0 replaced by noise, all signals rebuilt; equity to T0 must not move
    T0=D['dates'].searchsorted(pd.Timestamp('2018-06-29')); rng=np.random.default_rng(1); E=dict(D); nz=lambda a: np.where(np.arange(len(a))[:,None]>T0, a*rng.uniform(.5,1.5,a.shape), a)
    for k in ('o','h','l','c','v','adv','mc','raw_c','pc','atr'): E[k]=nz(D[k])
    E['LV']={k:nz(v) for k,v in D['LV'].items()}; E['elig']=np.where(np.arange(len(D['elig']))[:,None]>T0,rng.random(D['elig'].shape)<.5,D['elig'])
    for k in [k for k in E if isinstance(k,tuple)]: del E[k]
    Z.prep(E); g2=dict(((i,p),k) for i,p,k in Z.grid(E))
    for f in (Z.deploy1,Z.deploy3,Z.deploy4):
        for i,p,k in f(E): g2[(i,p)]=k
    i0=D['dates'].searchsorted(pd.Timestamp('2015-01-01'))
    for key in (W,TG,R3,ST,('W3_SMART_WEEKLY_LOSER','U=300 exit=50 gate=med K=10'),('W4_CLEAN_VOLATILE_LOSER','H=10 vol>0.8 gate=on entry=open K=8'),('W5_DEEP_OVERSOLD_25D','X=25% entry=C cond=any K=4'),('W2_RSI2_DEEP_LIMIT','depth=C3 exit=prior_high sma=200 K=10')):
        a,b=go(key),go(key,E,g2); n=T0-i0+1; print('no look-ahead',key[0][:2],key[1][:40],np.allclose(a['r'].values[:n],b['r'].values[:n],atol=1e-12), 'later differs',not np.allclose(a['r'].values[n:],b['r'].values[n:]),'max exposure %.3f'%a['ex'].max())
    # 2 hand check of fills against raw minute bars
    Y=I.year(2019,D); ix={(t,j):r for r,(t,j) in enumerate(zip(Y.t,Y.j))}
    for key in (TG,W):
        t=go(key)['tr']; t=t[(D['dates'].year.values[t.t_in]==2019)].sample(4,random_state=3)
        for q in t.itertuples():
            r=ix.get((q.t_in,q.j)); f=D['raw_c'][q.t_in,q.j]/D['c'][q.t_in,q.j]; x=np.array(Y.X[r]); lim=D['LV']['L2'][q.t_in-1,q.j]*f; m=np.where(x[:,2]<=lim)[0]; r2=ix.get((q.t_out,q.j)); x2=np.array(Y.X[r2]) if r2 is not None else None; tg=D['c'][q.t_out-1,q.j]*1.0175*f
            print(key[1][:10],D['meta'].ticker[q.j],D['dates'][q.t_in].date(),'limit %.2f'%lim,'first touch bar',m[0] if len(m) else None,'low %.2f next open %.2f'%(x[m[0],2],x[m[0]+1,0]) if len(m) else '','| our entry %.2f'%(q.p_in*f),'| exit day high %.2f open %.2f target %.2f our exit %.2f why %d'%(np.nanmax(x2[:,1]) if x2 is not None else np.nan,D['o'][q.t_out,q.j]*f,tg,q.p_out*f,q.why))
    # 3 placebos: same order mechanics, random ranking, RSI band shifted
    F=D['F']; e=F['U']['B']&(F['atr_rk']>.5)
    for nm,key in (('W1 K5 T1.75',W),('K3 T3.0',R3)):
        for lab,mask in (('RSI<20 random order',e&(F['rsi3']<20)),('any RSI random order',e),('RSI 40-60 random',e&(F['rsi3']>40)&(F['rsi3']<60)),('RSI>80 random',e&(F['rsi3']>80))):
            v=[];dep=[]
            for sd in range(20): z=go(key,score=np.where(mask,np.random.default_rng(sd).random(mask.shape),np.nan)); v.append(geo(z['r'])); dep.append(z['ex'].mean())
            print('placebo',nm,lab,'mean %.4f sd %.4f max %.4f dep %.2f'%(np.mean(v),np.std(v),np.max(v),np.mean(dep)))
    # 4 fill stress: penetration needed x0 (touch), x1, x3
    for key in (W,R3,ST):
        cm=S.cost_mats; o=[]
        for f in (0,1,3,6): S.cost_mats=lambda *a,_f=f,**k:(lambda c:(c[0],c[1],c[2],c[3]*_f))(cm(*a,**k)); q=go(key); o.append('pen x%d %.4f n%d'%(f,geo(q['r']),len(q['tr'])))
        S.cost_mats=cm; print('fill stress',key[1][:50],o)
    # 5 neighbours of the stack: is it a plateau (diagnostic, not used to pick)
    w=D['c']
    for key in (R3,): print('target sweep',[(x,round(geo(go(key,target=w*(1+x/100))['r']),4)) for x in (1,1.75,2.5,3,4,5)])
    for key in (ST,): print('stack target sweep',[(x,round(geo(go(key,target=w*(1+x/100))['r']),4)) for x in (1,1.75,2.5,3,4,5)]); r4=Z.gate(Z.s_w4(D,.8),F['g_60']); print('stack second-book hold sweep',[(h,round(geo(go(key,hold2=h)['r']),4)) for h in (5,8,10,12,15)])
    q=go(ST); t=q['tr']; t['yr']=D['dates'].year.values[t.t_in]; b2=t.why.isin([4,8,9])&((t.t_out-t.t_in)>=1)
    d=pd.read_csv(Z.OUT); ys=[f'y{y}' for y in range(2015,2021)]; print(d[(d.id=='X_DEPLOY')&d.params.str.contains('T3.0')][['params','level','day_net','CAGR','DD','sharpe','trades','win','t_stat','deployment','ex_covid','ex_top5']+ys].round(3).to_string())
if __name__ == '__main__':
    D = data()
    if 'deploy1' in sys.argv: go(D, deploy1(D))
    if 'check' in sys.argv:
        z = np.load(WK + 'ev.npz'); print('cube rows per year', pd.Series(D['dates'].year.values[z['t']]).value_counts().sort_index().to_dict()); e = D['elig']; le = lib.lag(e) == 1; has = le & ~np.isnan(D['o']); i0 = D['dates'].searchsorted(pd.Timestamp('2015-01-01')); print('elig-prev-close days', has[i0:].sum(), 'with cube', (has & D['cube'])[i0:].sum(), 'per day', has[i0:].sum(1).mean(), 'open mismatch >1%', (D['open_bad'] & has).sum())
        s = s_w1(D, 20, 'C'); kw = dict(K=5, level='base'); D2 = lib.load(design=True); D2['F'] = D['F']; D2['EV'] = None; D2['p380'] = D['p380']
        for n, a, b in (('limit', dict(entry='limit', lim=D2['l'] * .98, target=D2['c'] * 1.0175), dict(entry='rest', lim=D2['l'] * .98, target=D2['c'] * 1.0175)), ('open', dict(hold=5), dict(hold=5))): p = S.run(D2, s, **a, **kw); q = run(D2, s, **b, **kw); print('same as swing.py:', n, np.allclose(p['r'], q['r'], atol=1e-12), len(p['tr']), len(q['tr'])); print(p['s'])
    if 'grid' in sys.argv: go(D, grid(D))
    if 'deploy2' in sys.argv: go(D, deploy2(D))
    if 'deploy3' in sys.argv: go(D, deploy3(D))
    if 'deploy4' in sys.argv: go(D, deploy4(D))
    if 'audit1' in sys.argv: audit1(D)
    if 'audit2' in sys.argv: audit2(D)
