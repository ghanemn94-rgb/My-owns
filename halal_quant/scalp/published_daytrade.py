"""Published day-trading systems replicated long-only, unlevered, on halal US stocks, 2015-2020 minute bars (design years only).
D1 opening-range breakout on 'stocks in play', D2 noise-area momentum, D3 VWAP trend, D4 ATR-band pullback, D6 buy-on-gap. Rules and grids: work/specs.json.
Steps:  pre (per-year causal history for D2 and the equal-weight market proxy) -> trades (every candidate trade of every cell, one year cube at a time) -> evaluate (cash book, researched costs, one CSV row per cell x mode x cost level) -> ext (post-hoc split of D1 by size and liquidity, labelled D1X).
Bar 0 = 09:30. A signal at the close of bar m fills at the open of the next bar that exists. Stops are checked before anything else inside a bar, also on the entry bar.
usage: python3 published_daytrade.py pre|trades|eval|ext|all"""
import sys, os, numpy as np, pandas as pd, numba as nb
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import lib, intra as I
W = f'{lib.ROOT}/work'; OUT = f'{I.HERE}/results/scalp/published_daytrade.csv'; YEARS = range(2015, 2021); CHK = np.arange(29, 360, 30); N = np.nan; MKT, STP, LIM, CLS = 0, 1, 2, 3; EQ = 5e4

# ---------------------------------------------------------------- minute kernels
@nb.njit(parallel=True, cache=True)
def clean(X, pc):
    """causal bad-print rule: a bar whose close is >20% away from the last accepted close is ignored unless the next bar confirms it (within 10% of it); then trading resumes from the confirming bar. A high/low >20% beyond the bar's own open/close range is clipped. bar 0 is always accepted."""
    n = X.shape[0]; bad = np.zeros(n, nb.int64)
    for r in nb.prange(n):
        ref = np.nan; pend = np.nan
        for m in range(390):
            c = X[r, m, 3]
            if np.isnan(c): continue
            if not np.isnan(ref) and abs(c / ref - 1) > .2 and not (not np.isnan(pend) and abs(c / pend - 1) < .1): pend = c; X[r, m, :] = np.nan; bad[r] += 1; continue
            pend = np.nan; ref = c; a, b = max(X[r, m, 0], c), min(X[r, m, 0], c)
            if X[r, m, 1] > 1.2 * a: X[r, m, 1] = a; bad[r] += 1
            if X[r, m, 2] < .8 * b: X[r, m, 2] = b; bad[r] += 1
    return bad
@nb.njit(parallel=True, cache=True)
def prep(X):
    """CF last close seen so far, VW session VWAP so far (typical price x volume), cumulative volume to bars 4 and 29, first bar."""
    n = X.shape[0]; CF = np.full((n, 390), np.nan, np.float32); VW = np.full((n, 390), np.nan, np.float32); v5 = np.zeros(n); v30 = np.zeros(n); fb = np.full(n, 390)
    for r in nb.prange(n):
        pv = v = 0.; last = w = np.nan
        for m in range(390):
            if not np.isnan(X[r, m, 0]):
                if fb[r] == 390: fb[r] = m
                last = X[r, m, 3]; q = X[r, m, 4]; pv += q * (X[r, m, 1] + X[r, m, 2] + X[r, m, 3]) / 3.; v += q; w = pv / v if v > 0 else last
            CF[r, m] = last; VW[r, m] = w
            if m == 4: v5[r] = v
            if m == 29: v30[r] = v
    return CF, VW, v5, v30, fb
@nb.njit(cache=True)
def nxt(X, r, m):
    for k in range(m, 390):
        if not np.isnan(X[r, k, 0]): return k
    return -1
@nb.njit(cache=True)
def hold(X, r, m0, p0, stop, same):
    """hold to the closing print with a fixed protective stop. same=1: the stop is live on the entry bar (stop first); 0: only from the next bar. returns exit bar, price, reason (1 stop, 3 close), entry-bar low touched the stop, entry-bar close at/below the stop"""
    lm = m0; last = p0; amb = 0.; prov = 0.
    for m in range(m0, 390):
        o = X[r, m, 0]
        if np.isnan(o): continue
        l, c = X[r, m, 2], X[r, m, 3]
        if m == m0:
            if not np.isnan(stop) and l <= stop:
                amb = 1.; prov = 1. if c <= stop else 0.
                if same: return m, min(p0, stop), 1, amb, prov
        elif not np.isnan(stop) and l <= stop: return m, min(o, stop), 1, amb, prov
        lm = m; last = c
    return lm, last, 3, amb, prov
@nb.njit(parallel=True, cache=True)
def orb(X, rows, atr, sm, same):
    """D1. sm: stop distance in ATR14; 0 = none; -1 = low of bars 0-4"""
    out = np.full((len(rows), 7), np.nan)
    for i in nb.prange(len(rows)):
        r = rows[i]; hi = -1e9; lo = 1e9
        for m in range(5):
            if not np.isnan(X[r, m, 0]): hi = max(hi, X[r, m, 1]); lo = min(lo, X[r, m, 2])
        for m in range(5, 390):
            if not np.isnan(X[r, m, 0]) and X[r, m, 1] >= hi:
                p = max(hi, X[r, m, 0]); s = np.nan if sm == 0 else (lo if sm < 0 else p - sm * atr[i]); e, q, w, a, b = hold(X, r, m, p, s, same); out[i] = np.array([m, e, p, q, w, a, b]); break
    return out
@nb.njit(cache=True)
def noise(X, CF, VW, rows, op, pc, atr, sig, mult, gate, CHK, maxn):
    """D2. gate[i, a]: filters known at check a. up to maxn trades per stock-day"""
    out = []
    for i in range(len(rows)):
        r = rows[i]; a = 0; k = 0; base = max(op[i], pc[i])
        while a < len(CHK) and k < maxn:
            m = CHK[a]; u = base * (1 + mult * sig[i, a]); c = CF[r, m]
            if not (gate[i, a] and c > u): a += 1; continue
            e = nxt(X, r, m + 1)
            if e < 0: break
            sc = (c / u - 1) * pc[i] / atr[i]; x = -1; b = a + 1
            while b < len(CHK):
                q = CHK[b]
                if q >= e and CF[r, q] < max(base * (1 + mult * sig[i, b]), VW[r, q]): x = nxt(X, r, q + 1); break
                b += 1
            if x < 0: z, pz, w, _, _ = hold(X, r, e, X[r, e, 0], np.nan, 0); out.append((float(i), float(e), float(z), float(X[r, e, 0]), float(pz), 3., sc)); break
            out.append((float(i), float(e), float(x), float(X[r, e, 0]), float(X[r, x, 0]), 2., sc)); k += 1; a = b + 1
    return out
@nb.njit(cache=True)
def vtrend(X, VW, rows, band, m0, maxn, only0):
    """D3. band = b*ATR20 in $. first check at bar m0 needs close > VWAP, later entries close > VWAP + band; exit after a close < VWAP - band"""
    out = []
    for i in range(len(rows)):
        r = rows[i]; k = 0; e = -1; first = True; m = m0
        while m < 389:
            if np.isnan(X[r, m, 0]): m += 1; continue
            c = X[r, m, 3]; w = VW[r, m]
            if e < 0:
                if c > w + (0. if first else band[i]):
                    e = nxt(X, r, m + 1)
                    if e < 0: break
                    m = e; first = False; continue
                if only0: break
                first = False
            elif m >= e and c < w - band[i]:
                x = nxt(X, r, m + 1)
                if x < 0: break
                out.append((float(i), float(e), float(x), float(X[r, e, 0]), float(X[r, x, 0]), 2.)); e = -1; k += 1
                if k >= maxn: break
                m = x; continue                                                                        # flat from the open of bar x; its close may re-enter
            m += 1
        if e >= 0 and k < maxn: z, pz, _, _, _ = hold(X, r, e, X[r, e, 0], np.nan, 0); out.append((float(i), float(e), float(z), float(X[r, e, 0]), float(pz), 3.))
    return out
@nb.njit(parallel=True, cache=True)
def pull(X, CF, rows, op, atr, B, mkt, tick, passive):
    """D4. mkt[i, m] = filter at bar m. returns order bar, fill bar, exit bar, p_in, p_out, reason; unfilled passive orders: fill bar -1, exit bar = cancel bar"""
    out = np.full((len(rows), 6), np.nan)
    for i in nb.prange(len(rows)):
        r = rows[i]; u = op[i] + B * atr[i]; arm = -1
        for m in range(14, 330, 15):
            if mkt[i, m] and CF[r, m] > u: arm = m; break
        if arm < 0: continue
        if passive:
            e = -1; m1 = min(arm + 60, 389)
            for m in range(arm + 1, m1 + 1):
                if not np.isnan(X[r, m, 0]) and X[r, m, 2] <= u - tick[i]: e = m; break
            if e < 0: out[i] = np.array([arm + 1., -1., m1, np.nan, np.nan, 0.]); continue
            p = min(u, X[r, e, 0]); z, q, w, _, _ = hold(X, r, e, p, op[i], 1); out[i] = np.array([arm + 1., e, z, p, q, w]); continue
        m = arm + 1; dead = False
        while m + 4 < 389 and not dead:
            o5 = c5 = np.nan
            for k in range(m, m + 5):
                if np.isnan(X[r, k, 0]): continue
                if np.isnan(o5): o5 = X[r, k, 0]
                c5 = X[r, k, 3]
                if X[r, k, 2] <= op[i]: dead = True
            if not dead and c5 < o5:
                e = nxt(X, r, m + 5)
                if e >= 0 and X[r, e, 0] > op[i]: z, q, w, _, _ = hold(X, r, e, X[r, e, 0], op[i], 1); out[i] = np.array([float(e), e, z, X[r, e, 0], q, w])
                break
            m += 5
    return out

# ---------------------------------------------------------------- features
class cube:
    """one cleaned year with the lagged daily fields the published rules need (raw price units of the day)"""
    def __init__(s, y, D):
        Y = I.year(y, D); s.Y = Y; s.X = np.array(Y.X); s.bad = clean(s.X, Y.pc).sum(); s.CF, s.VW, s.v5, s.v30, s.fb = prep(s.X); s.op = s.X[:, 0, 0].astype('float64')                   # 09:30 bar must exist for rules that use the open
        t, j = np.where(Y.t > 0, Y.t, 1), np.where(Y.j >= 0, Y.j, 0); f = D['raw_c'][t, j] / D['c'][t, j]; g = lambda a: a[t - 1, j]
        if '_atr14' not in D:
            tr = np.fmax(D['h'], D['pc']) - np.fmin(D['l'], D['pc']); D['_atr14'] = pd.DataFrame(tr).rolling(14, min_periods=10).mean().values; D['_v14'] = lib.sma(D['v'], 14)
            D['_s90'] = pd.DataFrame(D['c']).pct_change(fill_method=None).rolling(90, min_periods=60).std().values
        s.atr14 = g(D['_atr14']) * f; s.v14 = g(D['_v14']) / f; s.s90 = g(D['_s90']); s.plo = g(D['l']) * f; s.rv5 = s.v5 / Y.or5; s.rv30 = s.v30 / Y.or30; s.gap = s.op / Y.pc - 1; s.play = (np.abs(s.gap) >= .04) | (s.rv5 >= 2)
        s.A = Y.adv >= 1e9; s.AB = s.A | Y.big; s.ABC = Y.adv >= 1e8; s.ok = Y.el & np.isfinite(s.op) & np.isfinite(Y.pc) & np.isfinite(Y.atr); s.t, s.j = t, j
def pre():
    """|close[m]/open - 1| at the 12 half-hour checks for every stock-day and the equal-weight market path (only stocks already printed, only bars up to m)"""
    D = lib.load(design=True); T, J = D['c'].shape; M = np.full((T, J, 12), N, np.float32); EW = np.full((T, 390), N); EG = np.full(T, N)
    for y in YEARS:
        C = cube(y, D); k = C.ok; M[C.t[k], C.j[k]] = np.abs(C.CF[k][:, CHK] / C.op[k][:, None] - 1); P = pd.DataFrame(C.CF[k] / C.op[k][:, None] - 1).groupby(C.t[k]).mean(); EW[P.index] = P.values; q = pd.Series(C.gap[k]).groupby(C.t[k]).mean(); EG[q.index] = q.values; print(y, 'bad prints dropped', C.bad, flush=True); del C
    np.savez(f'{W}/pub_pre.npz', M=M, EW=EW, EG=EG)
def rollmean(A, n, mn):
    """mean of the n rows BEFORE each row (row t excluded), at least mn valid"""
    v = np.isfinite(A); s = np.cumsum(np.where(v, A, 0.), 0, dtype='float64'); c = np.cumsum(v, 0); z = lambda q: np.concatenate([np.zeros_like(q[:1]), q[:-1]]); lagn = lambda q: np.concatenate([np.zeros_like(q[:n + 1]), q[:-n - 1]])[:len(q)]; a, b = z(s) - lagn(s), z(c) - lagn(c); return np.where(b >= mn, a / np.maximum(b, 1), N).astype('float32')
def topk(t, score, mask, k):
    d = pd.DataFrame(dict(t=t, s=np.where(mask, score, N))); return (d.groupby('t').s.rank(ascending=False, method='first') <= k).values

# ---------------------------------------------------------------- every candidate trade of every cell
def trades():
    D = lib.load(design=True); Z = np.load(f'{W}/pub_pre.npz'); M, EW, EG = Z['M'], Z['EW'], Z['EG']; SG = {14: rollmean(M, 14, 10), 90: rollmean(M, 90, 60)}; del M; PO = 1 + EG; PX = PO[:, None] * (1 + EW[:, CHK]); PM = np.abs(EW[:, CHK]); PS = {14: rollmean(PM, 14, 10), 90: rollmean(PM, 90, 60)}
    for y in YEARS:
        C = cube(y, D); Y, X = C.Y, C.X; L = []; t, px = C.t, C.op
        def add(id, params, K, rows, a, oi, sc, xo, mord=None, fill='any', **kw):
            """a: m_in, m_out, p_in, p_out, reason"""
            q = pd.DataFrame(dict(m_in=a[:, 0], m_out=a[:, 1], p_in=a[:, 2], p_out=a[:, 3], why=a[:, 4])); q['m_ord'] = a[:, 0] if mord is None else mord; q['oi'] = oi; q['oo'] = np.where(q.why == 1, STP, np.where(q.why == 2, MKT, CLS)); q['score'] = sc
            for k, v in dict(t=t, j=C.j, adv=Y.adv, mc=Y.mc, play=C.play, gap=C.gap, rv5=C.rv5, atr=C.atr14).items(): q[k] = v[rows]
            for k, v in kw.items(): q[k] = v
            m = np.where(q.m_in >= 0, q.m_in, 0).astype(int); q['bv'] = X[rows, m, 4]; L.append(q.assign(id=id, params=params, K=K, fill=fill, xo=xo))
        # D1 ------------------------------------------------------------------------------------------------
        U1 = C.ok & (px > 5) & (C.v14 >= 1e6) & (C.atr14 > .5) & np.isfinite(C.rv5) & np.isfinite(C.CF[:, 4]); green = C.CF[:, 4] > px
        for fl in (1, 5, 30):
            for K in (20, 5):
                for sel in ('paper', 'greenfirst'):
                    m = U1 & (C.rv5 >= fl) & (green if sel == 'greenfirst' else True); rows = np.where(topk(t, C.rv5, m, K) & green)[0]
                    for sn, sm in (('atr10', .1), ('atr50', .5), ('orlow', -1.), ('none', 0.)):
                        for same in (1, 0):
                            if same == 0 and sn == 'none': continue
                            a = orb(X, rows, C.atr14[rows], sm, same); ok = np.isfinite(a[:, 0]); add('D1_ORB5_STOCKS_IN_PLAY', f'stop={sn},relvol>={fl},K={K}' + ('' if sel == 'paper' else ',sel=greenfirst') + ('' if same else ',entrybar_stop=ignored'), K, rows[ok], a[ok], STP, C.rv5[rows[ok]], not (sel == 'paper' and same), amb=a[ok, 5], prov=a[ok, 6])
        # D2 ------------------------------------------------------------------------------------------------
        U2 = C.ok & C.AB
        for lb in (14, 90):
            for mu in (1., 1.5):
                pu = np.maximum(PO, 1)[:, None] * (1 + mu * PS[lb]) < PX
                for flt in ('none', 'market'):
                    for rv in (0, 2):
                        sig = SG[lb][t, C.j]; rows = np.where(U2 & np.isfinite(sig[:, 0]) & (np.nan_to_num(C.rv30) >= rv))[0]; gate = np.ones((len(rows), 12), bool) if flt == 'none' else pu[t[rows]]
                        for re, mx in (('one', 1), ('reentry', 99)):
                            a = np.array(noise(X, C.CF, C.VW, rows, px[rows], Y.pc[rows], Y.atr[rows], sig[rows].astype('float64'), mu, gate, CHK, mx)); r = rows[a[:, 0].astype(int)]; add('D2_NOISE_AREA', f'lookback={lb},mult={mu},filter={flt},relvol30>={rv},K=10' + ('' if mx == 1 else ',reentry'), 10, r, a[:, 1:6], MKT, a[:, 6], mx > 1)
        # D3 ------------------------------------------------------------------------------------------------
        for un in ('most_traded10', 'in_play20'):
            if un == 'most_traded10': K, m0 = 10, 0; rows = np.where(topk(t, Y.adv, C.ok, K))[0]
            else: K, m0 = 20, 4; rows = np.where(topk(t, C.rv5, U1 & (C.rv5 >= 1), K))[0]
            for b in (0., .05, .15):
                for md, mx, o0 in (('oneturn', 1, False), ('reentry', 999, False), ('oneturn_firstbar_only', 1, True)): a = np.array(vtrend(X, C.VW, rows, b * Y.atr[rows], m0, mx, o0)); r = rows[a[:, 0].astype(int)]; add('D3_VWAP_TREND', f'b={b},universe={un},{md},K={K}', K, r, a[:, 1:6], MKT, C.rv5[r] if m0 else Y.adv[r], md != 'oneturn')
        # D4 ------------------------------------------------------------------------------------------------
        U4 = np.where(C.ok & C.ABC & (px >= 20))[0]; up = np.nan_to_num(EW, nan=-1.) > 0; pen = {k: I.pen(px[U4], Y.adv[U4], Y.mc[U4], k) for k in ('base', 'opt')}
        for B in (.5, .75, 1.):
            for flt in ('none', 'market'):
                mk = np.ones((len(U4), 390), bool) if flt == 'none' else up[t[U4]]
                for en, fl in (('pullback', 'any'), ('passive', 'base'), ('passive', 'opt')):
                    a = pull(X, C.CF, U4, px[U4], C.atr14[U4], B, mk, pen[fl if fl != 'any' else 'base'], en == 'passive'); ok = np.isfinite(a[:, 0]); r = U4[ok]; a = a[ok]; sc = np.where(a[:, 0] >= 30, C.rv30[r], C.rv5[r]); add('D4_ATR_BAND_PULLBACK', f'B={B},entry={en},filter={flt},K=10', 10, r, a[:, 1:6], LIM if en == 'passive' else MKT, np.nan_to_num(sc), False, mord=a[:, 0], fill=fl)
        # D6 ------------------------------------------------------------------------------------------------
        dl = px / C.plo - 1
        for th in (1., 1.5):
            for tf in ('sma20', 'sma20+200'):
                m = C.ok & C.ABC & (px >= 10) & (dl < -th * C.s90) & (px > Y.s20) & ((px > Y.s200) if tf != 'sma20' else True); rows = np.where(topk(t, -dl, m, 10))[0]
                for en, fl in (('0931', 'any'), ('1000', 'any'), ('passive', 'base'), ('passive', 'opt')):
                    a = np.full((len(rows), 5), N); tick = I.pen(px[rows], Y.adv[rows], Y.mc[rows], fl if fl != 'any' else 'base')
                    for i, r in enumerate(rows):
                        e, p = (I.fill_limit(X, r, 1, 60, px[r], tick[i])) if en == 'passive' else (nxt(X, r, 1 if en == '0931' else 30), N)
                        if e < 0: continue
                        p = float(X[r, e, 0]) if en != 'passive' else p; z, q, w, _, _ = hold(X, r, e, p, N, 0); a[i] = e, z, p, q, w
                    ok = np.isfinite(a[:, 0]); add('D6_BUY_ON_GAP', f'thr={th},trend={tf},entry={en},K=10', 10, rows[ok], a[ok], LIM if en == 'passive' else MKT, -dl[rows[ok]], False, fill=fl)
        Q = pd.concat(L, ignore_index=True)
        for k in ('id', 'params', 'fill'): Q[k] = Q[k].astype('category')
        Q.to_parquet(f'{W}/pub_trades_{y}.parquet'); np.save(f'{W}/pub_days_{y}.npy', np.unique(t[Y.el])); print(y, len(Q), 'candidate trades,', 'bad prints', C.bad, flush=True); del C, X, Q, L, Y

# ---------------------------------------------------------------- account book and statistics
@nb.njit(cache=True)
def take(t, mo, mi, mx, K, cash):
    """slots in order-time order. cash: a filled slot is spent for the day, an unfilled resting order frees its cash only after the cancel bar. recycle: a slot is free again after the exit bar."""
    n = len(t); out = np.zeros(n, nb.boolean); cur = -1; end = np.zeros(K, nb.int64)
    for i in range(n):
        if t[i] != cur: cur = t[i]; end[:] = -1
        for k in range(K):
            if end[k] < mo[i]: out[i] = True; end[k] = 9999 if (cash and mi[i] >= 0) else mx[i]; break
    return out
def cost(G, K, level):
    lv = 'opt' if level == 'opt' else 'base'; n = EQ / K; sc = lambda px, m, o: np.select([o == MKT, o == STP, o == LIM], [I.side_cost(px, G.adv, G.mc, m, k, lv, n, G.play) for k in ('market', 'stop', 'limit')], I.side_cost(px, G.adv, G.mc, m, 'close', lv, n)); mult = {'opt': 1, 'base': 1, 'basex2': 2}[level]; return mult * sc(G.p_in, G.m_in.values, G.oi.values), mult * sc(G.p_out, G.m_out.values, G.oo.values)
gm = lambda r: 100 * (np.exp(np.log1p(np.maximum(r, -.99)).mean()) - 1)
def book(T, K, mode, level, days, yr):
    G = T.sort_values(['t', 'm_ord', 'score'], ascending=[True, True, False]); k = take(G.t.values.astype('int64'), G.m_ord.values.astype('int64'), G.m_in.values.astype('int64'), G.m_out.values.astype('int64'), K, mode == 'cash') if mode != 'all_signals_ew' else np.ones(len(G), bool); G = G[k & (G.m_in.values >= 0)].copy()
    ci, co = cost(G, K, level); G['gross'] = G.p_out / G.p_in - 1; G['net'] = G.p_out * (1 - co) / (G.p_in * (1 + ci)) - 1; b = G.groupby('t'); agg = (lambda c: b[c].mean()) if mode == 'all_signals_ew' else (lambda c: b[c].sum() / K); r, rg = agg('net').reindex(days, fill_value=0.), agg('gross').reindex(days, fill_value=0.); return r, rg, G, stat(r, rg, G, K, yr)
def stat(r, rg, G, K, yr):
    e = (1 + r).cumprod(); x = G.gross.values; n = len(x); dev = pd.Series(x - x.mean()).groupby(G.t.values).sum().values if n else np.zeros(1); ts = x.mean() / (np.sqrt((dev ** 2).sum()) / n) if n > 2 else N; d = pd.Series(yr, index=r.index); g = gm(r) / 100; cv = (d.index.values >= COVID[0]) & (d.index.values <= COVID[1]); top = r.sort_values(ascending=False).index[:5]; s = G.groupby('j').net.sum().sort_values(ascending=False).index[:5]; r5 = r - (G[G.j.isin(s)].groupby('t').net.sum() / K).reindex(r.index, fill_value=0.)
    return dict(day_net=gm(r), day_gross=gm(rg), CAGR=100 * ((1 + g) ** 252 - 1), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), sharpe=r.mean() / r.std() * 252 ** .5 if r.std() > 0 else 0., trades=n, per_day=n / len(r), win=100 * (G.net > 0).mean() if n else N, gross_bp=1e4 * x.mean() if n else N, net_bp=1e4 * G.net.mean() if n else N, t_stat=ts, breakeven_bp_side=5e3 * x.mean() if n else N, deployment=n / K / len(r), over_1pct_bar=100 * (EQ / K > .01 * G.bv * G.p_in).mean() if n else N, ex_covid=gm(r[~cv]), ex_top5days=gm(r.drop(top)), ex_top5stocks=gm(r5), **{f'y{q}': gm(r[d == q]) for q in YEARS})
def load(ids=None):
    global COVID; D = lib.load(design=True); COVID = D['dates'].searchsorted(pd.Timestamp('2020-02-01')), D['dates'].searchsorted(pd.Timestamp('2020-04-30')); days = np.concatenate([np.load(f'{W}/pub_days_{y}.npy') for y in YEARS]); yr = D['dates'].year.values[days]; Q = pd.concat([pd.read_parquet(f'{W}/pub_trades_{y}.parquet', filters=None if ids is None else [('id', 'in', ids)]) for y in YEARS], ignore_index=True); return D, days, yr, Q
def evaluate():
    """one rule at a time (memory), every finished cell appended to the CSV at once"""
    if os.path.exists(OUT): os.remove(OUT)
    n = 0
    def put(R):
        nonlocal n; R = pd.DataFrame(R); R['vs_030'] = R.day_net - .30; R['vs_016'] = R.day_net - .16; R.to_csv(OUT, mode='a', header=n == 0, index=False, float_format='%.5g'); n += len(R)
    for one in ('D1_ORB5_STOCKS_IN_PLAY', 'D2_NOISE_AREA', 'D3_VWAP_TREND', 'D4_ATR_BAND_PULLBACK', 'D6_BUY_ON_GAP'):
        D, days, yr, Q = load([one]); Q['params'] = Q.params.astype(str); Q['fill'] = Q.fill.astype(str)
        for (p, K, xo), T in Q.groupby(['params', 'K', 'xo'], sort=False):
            re = 'reentry' in p; modes = ['recycle'] if re else ['cash'] + (['recycle'] if one[:2] == 'D4' else []) + (['all_signals_ew'] if one[:2] in ('D2', 'D4') and 'passive' not in p else [])
            for mode in modes:
                for lv in ('base', 'opt', 'basex2'):
                    t = T[T.fill.isin(['any', 'opt' if lv == 'opt' else 'base'])]; r, rg, G, s = book(t, K, mode, lv, days, yr)
                    if mode == 'all_signals_ew': s['deployment'] = G.t.nunique() / len(days)                                   # the whole account is spread over all signals of the day
                    put([dict(id=one, params=p, mode=mode, level=lv, grid=not xo or (re and one[:2] == 'D3'), **s)])
        if one[:2] == 'D1': put(paper(Q, days, yr))
        print(one, n, 'rows', flush=True); del Q
def paper(Q, days, yr):
    """D1 under the paper's own assumptions, long side only: each of 20 sleeves risks 1% of its capital on a 10%-ATR stop with leverage capped at 4x, $0.0035/share commission, no spread, no slippage. The rows between show where the profit comes from."""
    R = []; K = 20
    for fl in (1, 5, 30):
        for nm, sfx in (('entry-bar stop first', ''), ('entry-bar stop ignored', ',entrybar_stop=ignored')):
            T = Q[Q.params == f'stop=atr10,relvol>={fl},K=20{sfx}'].copy(); T['gross'] = T.p_out / T.p_in - 1; lev = np.minimum(.01 * T.p_in / (.1 * T.atr), 4.); cb, co = cost(T, K, 'base'); ob, oo = cost(T, K, 'opt'); q = .0035 / T.p_in
            for lab, w, c in (('1x no cost', 1., 0.), ('1x commission only', 1., 2 * q), ('4x cap no cost', lev, 0.), ('4x cap commission only (PAPER MODE)', lev, 2 * q), ('4x cap opt cost', lev, ob + oo), ('4x cap base cost', lev, cb + co)):
                G = T.assign(net=(T.gross - c) * w, gross=T.gross * w); r = (G.groupby('t').net.sum() / K).reindex(days, fill_value=0.); rg = (G.groupby('t').gross.sum() / K).reindex(days, fill_value=0.); s = stat(r, rg, G, K, yr); s['deployment'] = float(np.sum(w * np.ones(len(G)))) / K / len(days); R.append(dict(id='D1_ORB5_STOCKS_IN_PLAY', params=f'PAPER stop=atr10,relvol>={fl},K=20,{nm}', mode='paper: ' + lab, level='paper', grid=False, **s))
    return pd.DataFrame(R)
# ---------------------------------------------------------------- post-hoc extension of D1 (NOT part of the published grid)
@nb.njit(parallel=True, cache=True)
def orbx(X, rows, sm, kind):
    """kind 0: buy stop at the high of bars 0-4; 1: market order at the next open after a 1-minute CLOSE above it; 2: placebo, buy the first open from bar 5, no breakout needed. sm as in orb (0 none, -1 low of bars 0-4)"""
    out = np.full((len(rows), 5), np.nan)
    for i in nb.prange(len(rows)):
        r = rows[i]; hi = -1e9; lo = 1e9
        for m in range(5):
            if not np.isnan(X[r, m, 0]): hi = max(hi, X[r, m, 1]); lo = min(lo, X[r, m, 2])
        e = -1; p = np.nan
        for m in range(5, 389):
            if np.isnan(X[r, m, 0]): continue
            if kind == 2: e = m; p = X[r, m, 0]; break
            if kind == 0 and X[r, m, 1] >= hi: e = m; p = max(hi, X[r, m, 0]); break
            if kind == 1 and X[r, m, 3] > hi:
                e = nxt(X, r, m + 1)
                if e >= 0: p = X[r, e, 0]
                break
        if e < 0: continue
        s = np.nan if sm == 0 else lo
        if p <= lo and sm != 0: continue                                                                # already below the stop: the order would not be sent
        x, q, w, _, _ = hold(X, r, e, p, s, 1); out[i] = np.array([float(e), x, p, q, w])
    return out
EXT = 'D1X_ORB5_LIQUID_MIDCAP_POSTHOC'
def ext():
    """bucket C only (ADV20 >= $100M, market cap < $10B), found by splitting D1 by cost bucket, so its t-statistic is selected. top K green opening candles by RelVol."""
    D = lib.load(design=True); L = []
    for y in YEARS:
        C = cube(y, D); Y, X = C.Y, C.X; px, t = C.op, C.t; U = C.ok & (px > 5) & (C.v14 >= 1e6) & (C.atr14 > .5) & np.isfinite(C.rv5) & np.isfinite(C.CF[:, 4]) & (C.CF[:, 4] > px)
        for un, um in (('adv>=100M,mc<10B', C.ABC & (Y.mc < 1e10)), ('adv>=100M,mc>=10B', C.ABC & (Y.mc >= 1e10)), ('adv 50-100M,mc<10B', (Y.adv >= 5e7) & (Y.adv < 1e8) & (Y.mc < 1e10))):
            for fl in (1, 2):
                for K in (5, 10):
                    rows = np.where(topk(t, C.rv5, U & um & (C.rv5 >= fl), K))[0]
                    for en, kd in (('buystop', 0), ('confirm', 1), ('placebo_bar5', 2)):
                        for sn, sm in (('orlow', -1.), ('none', 0.)):
                            a = orbx(X, rows, sm, kd); ok = np.isfinite(a[:, 0]); a = a[ok]; r = rows[ok]; q = pd.DataFrame(dict(m_in=a[:, 0], m_out=a[:, 1], p_in=a[:, 2], p_out=a[:, 3], why=a[:, 4], m_ord=5., oi=STP if kd == 0 else MKT, oo=np.where(a[:, 4] == 1, STP, CLS), score=C.rv5[r], bv=X[r, a[:, 0].astype(int), 4]))
                            for k, v in dict(t=t, j=C.j, adv=Y.adv, mc=Y.mc, play=C.play, gap=C.gap, rv5=C.rv5, atr=C.atr14).items(): q[k] = v[r]
                            L.append(q.assign(K=K, params=f'{un},entry={en},stop={sn},relvol>={fl},K={K}'))
        del C, X, Y
    Q = pd.concat(L, ignore_index=True); Q.to_parquet(f'{W}/pub_ext.parquet'); extbook()
def extbook():
    D, days, yr, _ = load(['none']); Q = pd.read_parquet(f'{W}/pub_ext.parquet'); R = []
    for (p, K), T in Q.groupby(['params', 'K'], sort=False):
        for lv in ('base', 'opt', 'basex2'): r, rg, G, s = book(T, K, 'cash', lv, days, yr); R.append(dict(id=EXT, params=p, mode='cash', level=lv, grid=False, **s))
    R = pd.DataFrame(R); R['vs_030'] = R.day_net - .30; R['vs_016'] = R.day_net - .16; A = pd.read_csv(OUT); A = A[A.id != EXT]; pd.concat([A, R[A.columns]], ignore_index=True).to_csv(OUT, index=False, float_format='%.5g'); print(len(R), 'extension rows')
if __name__ == '__main__':
    a = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if a in ('pre', 'all'): pre()
    if a in ('trades', 'all'): trades()
    if a in ('eval', 'all'): evaluate()
    if a in ('ext', 'all'): ext()
