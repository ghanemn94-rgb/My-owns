"""Sceptic's independent re-code of group swing_reversion (W1, W4, X_DEPLOY stack and the 3-slot runner-up). Written from the exact_rule text, not from swing_reversion.py.
usage: check_swing_reversion.py build | main | stress | placebo"""
import os, sys, time; sys.path.insert(0, '/home/user/My-owns/halal_quant')
import numpy as np, pandas as pd, numba as nb, lib, intra as I
W = '/tmp/claude-0/s/634671056335/scratchpad/work/chksr_'; YRS = range(2015, 2021)      # locked.py overrides both
# ---------------------------------------------------------------- minute -> clean daily bars
@nb.njit(cache=True)
def agg(X, pc, jump, wick, cut):
    """per stock-day: o,h,l,c, then high/low/last of bars before `cut`, open of the first bar >= cut, its minute, traded volume of the low bar. A bar whose close is > jump away from the last good close and not confirmed by the next bar (within jump/2 of it) is skipped. wick>0 trims h/l to that distance outside the bar body."""
    n = X.shape[0]; R = np.full((n, 10), np.nan)
    for r in range(n):
        last = pc[r]; o = h = l = c = np.nan; hb = lb = cb = np.nan; o50 = np.nan; m50 = np.nan; vl = np.nan; ml = np.nan
        for m in range(390):
            a, b, d, e, v = X[r, m, 0], X[r, m, 1], X[r, m, 2], X[r, m, 3], X[r, m, 4]
            if np.isnan(a): continue
            if jump > 0 and not np.isnan(last) and abs(e / last - 1) > jump:
                ok = False
                for q in range(m + 1, 390):
                    if np.isnan(X[r, q, 0]): continue
                    ok = abs(X[r, q, 3] / e - 1) < jump / 2; break
                if not ok: continue
            if wick > 0: b = min(b, max(a, e) * (1 + wick)); d = max(d, min(a, e) * (1 - wick))
            if jump > 0 and wick == 0:                                      # loose version: only drop extreme isolated wicks
                b = min(b, max(a, e) * (1 + jump)); d = max(d, min(a, e) * (1 - jump))
            if np.isnan(o): o = a; h = b; l = d; vl = v; ml = m
            else:
                if b > h: h = b
                if d < l: l = d; vl = v; ml = m
            c = e; last = e
            if m < cut: hb = h; lb = l; cb = c
            elif np.isnan(o50): o50 = a; m50 = m
        R[r] = (o, h, l, c, hb, lb, o50, m50, vl, ml)
    return R
MODES = dict(raw=(0., 0.), loose=(.20, 0.), tight=(.05, .01))
def build():
    D = lib.load(design=True)
    for y in YRS:
        t0 = time.time(); Y = I.year(y, D); X = np.asarray(Y.X); out = {k: agg(X, Y.pc.astype('float64'), *v, 380) for k, v in MODES.items()}
        np.savez(f'{W}{y}.npz', t=Y.t, j=Y.j, **out); del X, Y; print(y, round(time.time() - t0, 1), flush=True)
def bars(D, mode):
    """dict of [T,N] split-adjusted arrays; days without a cube row fall back to the daily panel"""
    B = {k: D[k].copy() for k in 'ohlc'}; T, N = D['c'].shape; B['hb'] = D['h'].copy(); B['lb'] = D['l'].copy(); B['x50'] = np.full((T, N), np.nan); B['cube'] = np.zeros((T, N), bool); B['vl'] = np.full((T, N), np.nan); f = D['c'] / D['raw_c']; ndiff = 0
    for y in YRS:
        Z = np.load(f'{W}{y}.npz'); t, j, R = Z['t'], Z['j'], Z[mode]; ok = (t > 0) & (j >= 0) & np.isfinite(R[:, 0]); t, j, R = t[ok], j[ok], R[ok]; g = f[t, j]; ok = np.isfinite(g); t, j, R, g = t[ok], j[ok], R[ok], g[ok]
        for i, k in enumerate(['o', 'h', 'l']): B[k][t, j] = R[:, i] * g
        B['hb'][t, j] = np.where(np.isfinite(R[:, 4]), R[:, 4] * g, np.nan); B['lb'][t, j] = np.where(np.isfinite(R[:, 5]), R[:, 5] * g, np.nan); B['x50'][t, j] = R[:, 6] * g; B['cube'][t, j] = True; B['vl'][t, j] = R[:, 8]
    return B                                                                # close stays the official panel close
# ---------------------------------------------------------------- features (own code)
@nb.njit(cache=True)
def wilder(c, n):
    T, N = c.shape; o = np.full((T, N), np.nan)
    for j in range(N):
        u = d = 0.; k = 0; p = np.nan
        for t in range(T):
            x = c[t, j]
            if np.isnan(x): continue
            if not np.isnan(p):
                q = x - p; k += 1
                if k <= n: u += max(q, 0.) / n; d += max(-q, 0.) / n
                else: u += (max(q, 0.) - u) / n; d += (max(-q, 0.) - d) / n
                if k >= n: o[t, j] = 100. if d == 0 else 100 - 100 / (1 + u / d)
            p = x
    return o
def pct(x, m): return pd.DataFrame(np.where(m & np.isfinite(x), x, np.nan)).rank(axis=1, pct=True).values
def feats(D, B):
    """everything at row t uses data up to the close of t"""
    c = D['c']; pc = pd.DataFrame(c).ffill().shift(1).values; F = {}; el = D['elig']; T, N = c.shape
    tr = np.fmax(B['h'], pc) - np.fmin(B['l'], pc); F['atr'] = pd.DataFrame(tr).rolling(63, min_periods=45).mean().values / c; F['atr_rk'] = pct(F['atr'], el); F['rsi3'] = wilder(c, 3)
    f5 = pd.DataFrame(c).ffill(limit=5).values; lr = np.vstack([np.full(N, np.nan), np.log(f5[1:] / f5[:-1])]); F['v63'] = pct(pd.DataFrame(lr).rolling(63, min_periods=50).std().values, el)
    r5 = np.full((T, N), np.nan); r5[5:] = f5[5:] / f5[:-5] - 1; sic = pd.to_numeric(D['meta'].sic, errors='coerce').fillna(-1).values // 100; s = np.full((T, N), np.nan)
    for t in range(5, T):
        k = np.where(el[t] & np.isfinite(r5[t]))[0]
        if len(k) == 0: continue
        um = np.median(r5[t, k]); s[t, k] = r5[t, k] - um
        for g in np.unique(sic[k]):
            q = k[sic[k] == g]
            if len(q) >= 5 and g >= 0: s[t, q] = r5[t, q] - np.median(r5[t, q])
    F['rel5'] = s; v50 = pd.DataFrame(D['v']).rolling(50, min_periods=35).mean().shift(1).values; ev = (np.abs(B['o'] / pc - 1) >= .04) & (D['v'] >= 2.5 * v50); F['event'] = pd.DataFrame(ev.astype(float)).rolling(5, min_periods=1).max().values > 0
    r1 = c / pc - 1; ela = np.vstack([np.zeros(N, bool), el[:-1]]); u = np.array([np.nanmean(r1[t, ela[t] & np.isfinite(r1[t])]) if (ela[t] & np.isfinite(r1[t])).any() else np.nan for t in range(T)]); F['u'] = u
    sd = pd.Series(u).rolling(20).std(); F['gate'] = (sd > sd.rolling(252, min_periods=150).quantile(.6)).values; F['pc'] = pc; return F
# ---------------------------------------------------------------- one account, resting book + optional late market book
@nb.njit(cache=True)
def sim(O, H, L, C, Hb, Lb, X50, s1, lim, tgt, s2, entry2, co, cl, cm, pn, adv, lastd, hc, K, hold1, hold2, cap2, part, t0, t1, eq0, cancel, trig, capbug):
    """s1/lim: resting orders decided at t-1 for t. s2: market book, entry2 = 0 at the open (then s1 must be nan), 1 at the 15:50 bar. tgt = multiple of previous close for book 1. cancel: orders of book 1 only count before 15:50. returns equity, invested share, trades"""
    N = O.shape[1]; jj = np.full(K, -1); sh = np.zeros(K); pe = np.zeros(K); cb = np.zeros(K); te = np.zeros(K, np.int64); bk = np.zeros(K, np.int64); lp = np.zeros(K); sell = np.zeros(K, np.bool_)
    cash = eq0; eqp = eq0; eq = np.zeros(t1 - t0); inv = np.zeros(t1 - t0); TR = []; held = np.zeros(N, np.bool_); nord = 0; nfil = 0; nref = 0; mx = 0.
    for t in range(t0, t1):
        free = 0; n2 = 0; new = 0.
        for k in range(K):
            if jj[k] < 0: free += 1
            elif bk[k] == 2: n2 += 1
        blocked = held.copy(); empty = [k for k in range(K) if jj[k] < 0]; spent = 0.
        # sales at the open
        for k in range(K):
            j = jj[k]
            if j < 0: continue
            if t > lastd[j]: p = lp[k] * (1 - hc[j]); w = 9
            elif sell[k] and not np.isnan(O[t, j]): p = O[t, j]; w = 4
            else: continue
            g = sh[k] * p * (1 - co[t, j]); new += g; TR.append((te[k], t, j, pe[k], p, g / cb[k] - 1, cb[k] / eqp, w, bk[k])); jj[k] = -1; held[j] = False; sell[k] = False; n2 -= bk[k] == 2              # the cap counts positions still open after the morning sales
        used = 0; e = 0
        # resting orders (or market at the open when entry2==0)
        for book in (1, 2):
            S = s1 if book == 1 else s2; row = S[t - 1]; idx = np.where(~np.isnan(row))[0]
            if book == 1: nb1 = len(idx)
            if len(idx) == 0: continue
            idx = idx[np.argsort(-row[idx], kind='mergesort')]; room = free - (used if book == 1 else e)
            if book == 2 and not (capbug and nb1 == 0): room = min(room, cap2 - n2)      # capbug reproduces the author's code: the cap was skipped on days without a W1 signal
            q = 0
            for j in idx:
                if blocked[j] or t > lastd[j]: continue
                if q >= room: nref += 1; continue
                q += 1
                if book == 1 and trig:                                      # market order after a touch: score already holds the time order
                    p = X50[t, j]; c = cm[t, j]
                elif book == 1:
                    nord += 1; x = lim[t - 1, j]; lo = Lb[t, j] if cancel else L[t, j]
                    if np.isnan(O[t, j]) or np.isnan(x) or np.isnan(lo) or lo > x - pn[t, j]: continue
                    p = min(O[t, j], x); c = cl[t, j] if O[t, j] > x else co[t, j]
                elif entry2 == 0:
                    if np.isnan(O[t, j]): continue
                    p = O[t, j]; c = co[t, j]
                else:
                    if np.isnan(X50[t, j]): q -= 1; continue
                    p = X50[t, j]; c = cm[t, j]
                a = min(eqp / K, cash / (1 + c), part * adv[t - 1, j])
                if a < .25 * eqp / K: continue
                k = empty[e]; e += 1; jj[k] = j; held[j] = True; blocked[j] = True; sh[k] = a / p; pe[k] = p; cb[k] = a * (1 + c); cash -= cb[k]; spent += cb[k]; te[k] = t; bk[k] = book; lp[k] = p; sell[k] = False; nfil += book == 1
            used = e
        mx = max(mx, spent / eqp)
        # targets, marks, time exits
        v = 0.
        for k in range(K):
            j = jj[k]
            if j < 0: continue
            if not np.isnan(C[t, j]):
                if te[k] < t and bk[k] == 1 and tgt > 0:
                    g = lp[k] * tgt
                    if not np.isnan(H[t, j]) and H[t, j] >= g + pn[t, j]:
                        p = max(O[t, j], g); c = co[t, j] if O[t, j] >= g else cl[t, j]; g = sh[k] * p * (1 - c); new += g; TR.append((te[k], t, j, pe[k], p, g / cb[k] - 1, cb[k] / eqp, 2, bk[k])); jj[k] = -1; held[j] = False; continue
                lp[k] = C[t, j]
            v += sh[k] * lp[k]; hd = hold1 if bk[k] == 1 else hold2
            if hd > 0 and t - te[k] + 1 >= hd: sell[k] = True
        cash += new; eqp = cash + v; eq[t - t0] = eqp; inv[t - t0] = v / eqp
    for k in range(K):
        if jj[k] >= 0: TR.append((te[k], t1 - 1, jj[k], pe[k], lp[k], sh[k] * lp[k] / cb[k] - 1, cb[k] / eqp, 8, bk[k]))
    return eq, inv, TR, nord, nfil, nref, mx
class Lab:
    def __init__(s, mode='tight', D=None):
        s.D = lib.load(design=True) if D is None else D; s.B = bars(s.D, mode); s.F = feats(s.D, s.B); d = s.D['dates']; s.t0 = d.searchsorted(pd.Timestamp('2015-01-01')); s.t1 = len(d); s.days = d[s.t0:s.t1]; s.cm = {}
    def cost(s, level, K, mult=1.):
        k = (level, K)
        if k not in s.cm:
            D = s.D; a = (D['raw_c'], D['adv'], D['mc']); n = 5e4 / K; f = D['c'] / D['raw_c']; g = lambda **q: np.nan_to_num(I.side_cost(*a, 380, level=level, notional=n, **q), nan=.004)
            s.cm[k] = (g(order='open'), g(order='limit'), g(order='market'), np.nan_to_num(I.pen(*a, level) * f, nan=.05))
        o, l, m, p = s.cm[k]; return o * mult, l * mult, m * mult, p
    def w1(s, R=20, q=.02, minadv=100e6, atr=.5): F, D = s.F, s.D; ok = D['elig'] & (D['adv'] >= minadv) & (F['atr_rk'] > atr) & (F['rsi3'] < R); return np.where(ok, -F['rsi3'] + .001 * F['atr_rk'], np.nan), s.B['l'] * (1 - q)
    def w4(s, vol=.8, gate=True): F = s.F; ok = s.D['elig'] & (F['v63'] > vol) & ~F['event'] & (F['gate'][:, None] | (not gate)); return np.where(ok, -F['rel5'], np.nan)
    def run(s, s1=None, lim=None, s2=None, K=5, tgt=1.0175, hold1=0, hold2=10, cap2=99, entry2=1, level='base', mult=1., cancel=False, penx=1., B=None, zero=False, trig=False, capbug=False, x50=None, cmx=None):
        B = s.B if B is None else B; D = s.D; z = np.full(D['c'].shape, np.nan); co, cl, cm, pn = s.cost(level, K, 0. if zero else mult)
        a = sim(B['o'], B['h'], B['l'], D['c'], B['hb'], B['lb'], B['x50'] if x50 is None else x50, z if s1 is None else s1, z if lim is None else lim, tgt, z if s2 is None else s2, entry2, co, cl, cm if cmx is None else cmx, pn * penx, D['adv'], D['lastidx'], D['haircut'], K, hold1, hold2, min(cap2, K), .01, s.t0, s.t1, 5e4, cancel, trig, capbug)
        eq = pd.Series(a[0], s.days); r = eq / eq.shift(1).fillna(5e4) - 1; T = pd.DataFrame(a[2], columns=['t_in', 't_out', 'j', 'p_in', 'p_out', 'net', 'w', 'why', 'bk']); T['ticker'] = D['meta'].ticker.values[T.j.values.astype(int)]; T['d_in'] = D['dates'][T.t_in.values.astype(int)]; T['d_out'] = D['dates'][T.t_out.values.astype(int)]; T['gross'] = T.p_out / T.p_in - 1
        return dict(r=r, T=T, inv=a[1].mean(), fill=a[4] / max(a[3], 1), ref=a[5] / len(r), maxturn=a[6])
def geo(r): return 100 * (np.exp(np.log1p(r).mean()) - 1)
def summ(o, u=None):
    r, T = o['r'], o['T']; e = (1 + r).cumprod(); x = T.groupby('t_in').gross.agg(['sum', 'count']); mu = T.gross.mean(); se = np.sqrt(((x['sum'] - mu * x['count']) ** 2).sum()) / len(T); m = ~((r.index >= '2020-02-01') & (r.index < '2020-05-01'))
    q = dict(day=geo(r), CAGR=100 * (e.iloc[-1] ** (252 / len(r)) - 1), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), sh=r.mean() / r.std() * 252 ** .5, n=len(T), win=100 * (T.net > 0).mean(), g_bp=1e4 * mu, n_bp=1e4 * T.net.mean(), t=mu / se, inv=o['inv'], hold=(T.t_out - T.t_in).mean(), fill=o['fill'], excov=geo(r[m]), exd5=geo(r.drop(r.nlargest(5).index)))
    q.update({f'y{y}': geo(v) for y, v in r.groupby(r.index.year)}); q['mxturn'] = o['maxturn']; return q
RULES = {
    'W1': lambda s: dict(zip(('s1', 'lim'), s.w1()), K=5),
    'W1_K3_T3': lambda s: dict(zip(('s1', 'lim'), s.w1()), K=3, tgt=1.03, hold1=10),
    'W4': lambda s: dict(s2=s.w4(), K=8, entry2=0, cap2=99),
    'STACK': lambda s: dict(zip(('s1', 'lim'), s.w1()), s2=s.w4(), K=5, tgt=1.03, hold1=10, hold2=10, cap2=3, entry2=1, cancel=True)}
# ---------------------------------------------------------------- attacks
@nb.njit(cache=True)
def ffc(X):
    n = X.shape[0]; o = np.full((n, 390), np.nan)
    for r in range(n):
        q = np.nan
        for m in range(390):
            if np.isnan(q) and not np.isnan(X[r, m, 0]): q = X[r, m, 0]
            if not np.isnan(X[r, m, 3]): q = X[r, m, 3]
            o[r, m] = q
    return o
def minutes_of(S, T, lim, tgt, control):
    """raw-minute check of every fill plus the average return of all control names bought in the same minute and sold in the same minute. T from run(); control = [T,N] mask known at t-1 (row t-1)."""
    D = S.D; T = T.copy(); f = D['raw_c'] / D['c']; n = len(T); mi = np.full(n, -1); mo = np.full(n, -1); vol = np.full(n, np.nan); nb_ = np.zeros(n); pin = {}; pout = {}; pn = np.nan_to_num(I.pen(D['raw_c'], D['adv'], D['mc'], 'base'), nan=.05)
    ti, to, j = (T[k].values.astype(int) for k in ('t_in', 't_out', 'j')); yr = D['dates'].year.values
    for y in YRS:
        Y = I.year(y, D); order = pd.DataFrame(dict(t=Y.t, j=Y.j, r=np.arange(len(Y.t)))); order = order[(order.t > 0) & (order.j >= 0)]; days = {t: (g.r.values, g.j.values) for t, g in order.groupby('t')}
        for t in sorted(set(ti[yr[ti] == y]) | set(to[yr[to] == y])):
            if t not in days: continue
            r, js = days[t]; X = np.asarray(Y.X[r[0]:r[-1] + 1])[r - r[0]]; P = ffc(X); a = dict(zip(js, range(len(js)))); fj = f[t, js]
            for i in np.where(ti == t)[0]:
                if j[i] not in a: continue
                x = X[a[j[i]]]
                if T.bk.values[i] == 1:
                    q = lim[t - 1, j[i]] * f[t, j[i]] - pn[t, j[i]] + 1e-6; b = np.where(x[:, 2] <= q)[0]
                    if len(b): mi[i] = b[0]; nb_[i] = len(b); vol[i] = np.nansum(x[b, 4] * x[b, 3])
                else: mi[i] = 0 if S.entry2 == 0 else 380
                if mi[i] >= 0: v = np.full(D['c'].shape[1], np.nan); v[js] = (np.where(np.isnan(X[:, 0, 0]), P[:, 0], X[:, 0, 0]) if mi[i] == 0 else P[:, mi[i]]) / fj; pin[i] = v
            for i in np.where(to == t)[0]:
                if T.why.values[i] == 2 and j[i] in a:
                    b = np.where(X[a[j[i]]][:, 1] >= tgt[t - 1, j[i]] * f[t, j[i]] + pn[t, j[i]] - 1e-6)[0]; mo[i] = b[0] if len(b) else -1
                elif T.why.values[i] in (4,): mo[i] = 0
                elif T.why.values[i] == 8: mo[i] = 389
                if mo[i] >= 0: v = np.full(D['c'].shape[1], np.nan); v[js] = (np.where(np.isnan(X[:, 0, 0]), P[:, 0], X[:, 0, 0]) if mo[i] == 0 else P[:, mo[i]]) / fj; pout[i] = v
        del Y
    ctl = np.full(n, np.nan)
    for i in pin:
        if i in pout: k = control[ti[i] - 1].copy(); k[j[i]] = False; q = (pout[i] / pin[i] - 1)[k]; ctl[i] = np.nanmean(q) if np.isfinite(q).sum() > 5 else np.nan
    T['m_in'] = mi; T['m_out'] = mo; T['bars_through'] = nb_; T['usd_through'] = vol; T['ctl'] = ctl; return T
def clus(x, day): x = pd.Series(np.asarray(x)); ok = x.notna(); x = x[ok]; d = np.asarray(day)[ok.values]; mu = x.mean(); e = (x - mu).groupby(d).sum(); return 1e4 * mu, mu / (np.sqrt((e ** 2).sum()) / len(x))
def alpha(r, u): x = np.column_stack([np.ones(len(r)), u]); b = np.linalg.lstsq(x, r.values, rcond=None)[0]; e = r.values - x @ b; h = np.linalg.inv(x.T @ x); V = h @ (x.T @ (x * (e ** 2)[:, None])) @ h; return 100 * b[0], b[0] / V[0, 0] ** .5, b[1]
def boot(r, n=4000, L=21, seed=0):
    g = np.random.default_rng(seed); x = np.log1p(r.values); k = len(x) // L + 1; s = np.array([x[(g.integers(0, len(x), k)[:, None] + np.arange(L)).ravel() % len(x)][:len(x)].mean() for _ in range(n)]); return 100 * np.expm1(np.percentile(s, [5, 50, 95])), (s <= 0).mean()
def stress():
    S = Lab('tight'); D, F = S.D, S.F; u = np.nan_to_num(F['u'][S.t0:S.t1]); spy = D['SPY'].pct_change().fillna(0).values[S.t0:S.t1]; print('SPY geo', geo(pd.Series(spy)), 'EW universe geo', geo(pd.Series(u)))
    # scramble: every row after T0 becomes noise, all features rebuilt
    T0 = D['dates'].searchsorted(pd.Timestamp('2018-06-29')); g = np.random.default_rng(7); D2 = dict(D); mk = (np.arange(len(D['c'])) > T0)[:, None]
    for k in ('o', 'h', 'l', 'c', 'v', 'adv', 'mc', 'raw_c'): D2[k] = np.where(mk, D[k] * g.uniform(.6, 1.6, D[k].shape), D[k])
    D2['elig'] = np.where(mk, g.random(D['elig'].shape) < .4, D['elig']); Q = object.__new__(Lab); Q.D = D2; Q.B = {k: (np.where(mk, v * g.uniform(.6, 1.6, v.shape), v) if v.dtype != bool else v) for k, v in S.B.items()}; Q.F = feats(D2, Q.B); Q.t0, Q.t1, Q.days, Q.cm = S.t0, S.t1, S.days, {}
    n0 = T0 - S.t0 + 1; res = {}
    for n, f in RULES.items():
        kw = f(S); S.entry2 = kw.get('entry2', 1); o = S.run(**kw); r, T = o['r'], o['T']; o2 = Q.run(**f(Q)); print(f'{n}: scramble future -> past unchanged', np.allclose(r.values[:n0], o2['r'].values[:n0], atol=1e-12), '| future differs', not np.allclose(r.values[n0:], o2['r'].values[n0:]), '| max share of equity bought in one day %.3f' % o['maxturn'])
        base = dict(day=geo(r)); K = kw['K']; lg = lambda a: np.vstack([np.full(a.shape[1], np.nan), a[:-1]])
        k2 = dict(kw); k2.update({k: lg(kw[k]) for k in ('s1', 'lim', 's2') if k in kw}); base['lag+1 all'] = geo(S.run(**k2)['r'])
        if 'lim' in kw: k3 = dict(kw, s1=lg(kw['s1'])); k3.update({'s2': lg(kw['s2'])} if 's2' in kw else {}); base['lag+1 score'] = geo(S.run(**k3)['r'])
        base.update({'pen x3': geo(S.run(penx=3, **kw)['r']), 'cost x2': geo(S.run(mult=2, **kw)['r']), 'cost x3': geo(S.run(mult=3, **kw)['r'])})
        for lab, B in (('exit wick .2%', {**S.B, 'h': np.fmin(S.B['h'], np.fmax(S.B['h'] * .998, np.fmax(S.B['o'], D['c'])))}),): base[lab] = geo(S.run(B=B, **kw)['r'])
        T['pnlw'] = T.net * T.w; tk = T.groupby('ticker').pnlw.sum().sort_values(ascending=False); bad = np.isin(D['meta'].ticker.values, tk.index[:5]); k4 = {k: (np.where(bad[None], np.nan, v) if k in ('s1', 's2') else v) for k, v in kw.items()}; base['ex top5 stocks'] = geo(S.run(**k4)['r'])
        yy = r.index.year; base.update({'ex Feb-Apr20': geo(r[~((r.index >= '2020-02-01') & (r.index < '2020-05-01'))]), 'ex 2020': geo(r[yy < 2020]), 'ex top5 days': geo(r.drop(r.nlargest(5).index)), 'ex top10 days': geo(r.drop(r.nlargest(10).index)), '2015-17': geo(r[yy <= 2017]), '2018-20': geo(r[yy >= 2018])})
        al, ta, be = alpha(r, u); base.update(alpha=al, t_alpha=ta, beta=be); ci, p0 = boot(r); base.update(ci5=ci[0], ci95=ci[2], p_le0=p0, worst=100 * r.min()); res[n] = base
        print('   top5 stocks', dict(tk.head(5).round(3)), 'sum all', round(tk.sum(), 3), '| exits', T.why.value_counts().to_dict(), '| book', T.bk.value_counts().to_dict(), flush=True)
    show(res)
def placebo():
    """same minute in, same minute out, average of all names of the same class (liquid + volatile, no signal needed); then the same order mechanics on random names"""
    S = Lab('tight'); D, F = S.D, S.F; el = D['elig'] & (D['adv'] >= 100e6) & (F['atr_rk'] > .5); hv = D['elig'] & (F['v63'] > .8)
    for n, f in RULES.items():
        kw = f(S); S.entry2 = kw.get('entry2', 1); T = S.run(**kw)['T']; T = minutes_of(S, T, kw.get('lim'), D['c'] * kw.get('tgt', 1.0175), el if n[:2] == 'W1' else hv); T.to_parquet(f'{W}P_{n}.parquet')
        for b, q in T.groupby('bk'):
            ex = q.gross - q.ctl; m = ex.notna(); a, ta = clus(q.gross, q.t_in); c, tc = clus(q.ctl, q.t_in); e, te = clus(ex, q.t_in)
            print(f'{n} book{b}: n {len(q)} matched {m.sum()} | gross {a:.0f}bp t{ta:.2f} | control same minutes {c:.0f}bp t{tc:.2f} | excess {e:.0f}bp t{te:.2f} | excess per account day {100 * (ex.fillna(0) * q.w).sum() / len(S.days):.4f}% of gross {100 * (q.gross * q.w).sum() / len(S.days):.4f}%')
            if b == 1:
                gp = q.m_in == 0; print(f'    fills in bar 0: {gp.mean():.2f} of trades, gross {1e4 * q.gross[gp].mean():.0f}bp vs later {1e4 * q.gross[~gp].mean():.0f}bp | no raw bar trades through: {(q.m_in < 0).sum()} | only one bar through: {(q.bars_through == 1).mean():.3f} | median $ traded in through-bars {q.usd_through.median():.3g}, 1% quantile {q.usd_through.quantile(.01):.3g} | exit fills not seen in raw bars {((q.why == 2) & (q.m_out < 0)).sum()}', flush=True)
    for n, K, tg, h in (('W1', 5, 1.0175, 0), ('W1_K3_T3', 3, 1.03, 10)):
        s1, lim = S.w1(); cnt = np.isfinite(s1).sum(1)
        for lab, mask in (('names with RSI3>=20, same number of signals per day', el & ~(F['rsi3'] < 20)), ('RSI3<20 names, random order', np.isfinite(s1))):
            v = []; dp = []
            for sd in range(25):
                z = np.where(mask, np.random.default_rng(sd).random(mask.shape), np.nan); rk = pd.DataFrame(z).rank(axis=1, ascending=False).values; z = np.where(rk <= cnt[:, None], z, np.nan); o = S.run(s1=z, lim=lim, K=K, tgt=tg, hold1=h); v.append(geo(o['r'])); dp.append(o['inv'])
            print(f'placebo {n} {lab}: mean {np.mean(v):.4f} sd {np.std(v):.4f} max {np.max(v):.4f} invested {np.mean(dp):.2f}', flush=True)
    v = {k: [] for k in ('W4', 'STACK')}; w4 = S.w4(); pool = np.where(np.isfinite(w4).any(1)[:, None] & hv & ~F['event'], 1., np.nan)
    for sd in range(25):
        z = pool * np.random.default_rng(sd).random(pool.shape); v['W4'].append(geo(S.run(**{**RULES['W4'](S), 's2': z})['r'])); v['STACK'].append(geo(S.run(**{**RULES['STACK'](S), 's2': z})['r']))
    for k, x in v.items(): print(f'placebo {k} book-2 names picked at random from the same volatile, gated, event-free pool: mean {np.mean(x):.4f} sd {np.std(x):.4f} max {np.max(x):.4f}')
@nb.njit(cache=True)
def ext(X, LV):
    """typical price of the first bar, open of the first bar >= 381, and for each level the bar after the first touch (minute, open)"""
    n, Q = LV.shape; R = np.full((n, 2 + 2 * Q), np.nan)
    for r in range(n):
        for m in range(390):
            if not np.isnan(X[r, m, 0]): R[r, 0] = (X[r, m, 1] + X[r, m, 2] + X[r, m, 3]) / 3; break
        for m in range(381, 390):
            if not np.isnan(X[r, m, 0]): R[r, 1] = X[r, m, 0]; break
        for q in range(Q):
            hit = False
            for m in range(390):
                if np.isnan(X[r, m, 0]): continue
                if hit: R[r, 2 + 2 * q] = m; R[r, 3 + 2 * q] = X[r, m, 0]; break
                hit = X[r, m, 2] <= LV[r, q]
    return R
def build2():
    D = lib.load(design=True); T, N = D['c'].shape; f = D['raw_c'] / D['c']; out = np.full((8, T, N), np.nan, 'f4')
    for y in YRS:
        Y = I.year(y, D); ok = np.where((Y.t > 0) & (Y.j >= 0))[0]; t, j = Y.t[ok], Y.j[ok]; LV = np.stack([D['l'][t - 1, j] * f[t, j] * (1 - q) for q in (.01, .02, .03)], 1); R = ext(np.asarray(Y.X)[ok], LV)
        for i in range(8): out[i][t, j] = R[:, i] if i in (2, 4, 6) else R[:, i] / f[t, j]
        del Y; print(y, flush=True)
    np.save(f'{W}ext.npy', out)
def extra():
    S = Lab('tight'); D, F = S.D, S.F; E = np.load(f'{W}ext.npy').astype('float64'); raw = D['l'] * .98; res = {}; tk = D['meta'].ticker.values
    def add(n, **kw):
        q = {lv: summ(S.run(level=lv, **kw)) for lv in ('base', 'opt')}; r = q['base']; res[n] = dict(base=r['day'], opt=q['opt']['day'], CAGR=r['CAGR'], DD=r['DD'], n=r['n'], net_bp=r['n_bp'], t=r['t'], inv=r['inv'], exd5=r['exd5'], **{k: r[k] for k in r if k[0] == 'y'})
    for n, f in RULES.items():
        kw = f(S); kw.update(lim=raw) if 'lim' in kw else None; add(n + ' as written', **kw)
        if n == 'STACK': add('STACK with the cap bug', capbug=True, **kw)
        nf = {k: (np.where((tk == 'DWTI')[None], np.nan, v) if k in ('s1', 's2') else v) for k, v in kw.items()}; add(n + ' no DWTI', **nf)
        if 'lim' in kw:
            B0 = S.B; O2 = B0['o'].copy(); prev = np.vstack([np.full(raw.shape[1], np.nan), raw[:-1]]); g = B0['o'] <= prev; O2[g] = np.fmin(prev, np.fmax(B0['o'], np.fmin(B0['h'], E[0])))[g]; B1 = {**B0, 'x50': E[1]}      # entry at the first-minute average price, never better than the open; only entry days matter
            hold = np.zeros_like(g); add(n + ' gap fill at 1st-minute average + 15:51 entry', B={**B1, 'o': O2}, **nf)
            B2 = {**B0, 'lb': np.where(g, np.nan, B0['lb']), 'l': np.where(g, np.inf, B0['l'])}; add(n + ' without any gap-down-open fill', B=B2, **nf)
        if n == 'W4':
            add('W4 bought at 15:51 same day', **{**nf, 'entry2': 1}, B={**S.B, 'x50': E[1]})
    # market order after the touch (deployment cells); minute costs with lagged inputs
    lg = lambda a: np.vstack([np.full(a.shape[1], np.nan), a[:-1]]); play = np.abs(D['o'] / F['pc'] - 1) >= .04; a = tuple(lg(D[k]) for k in ('raw_c', 'adv', 'mc'))
    def trig(tab, K, tg, lab):
        mi = np.full(D['c'].shape, np.nan); px = mi.copy(); base = np.full(mi.shape, np.nan)
        for (lo, hi, amin, amax, i) in tab: q = lg(D['elig'] & (F['atr_rk'] > .5) & (F['rsi3'] >= lo) & (F['rsi3'] < hi) & (D['adv'] >= amin) & (D['adv'] < amax)) == 1; mi[q] = E[2 * i][q]; px[q] = E[2 * i + 1][q]
        sc = np.full(mi.shape, np.nan); r = -(mi * 1000 + np.nan_to_num(lg(F['rsi3']), nan=99)); sc[:-1] = r[1:]; o = {}
        for lv, mu in (('base', 1), ('opt', 1), ('base', 2)): cm = np.nan_to_num(I.side_cost(*a, np.nan_to_num(mi, nan=200.), order='market', level=lv, notional=5e4 / K, play=play), nan=.004) * mu; o[f'{lv}{mu}'] = summ(S.run(s1=sc, lim=sc, K=K, tgt=tg, hold1=10, level=lv, mult=mu, trig=True, x50=px, cmx=cm))
        r = o['base1']; res['trig ' + lab] = dict(base=r['day'], opt=o['opt1']['day'], CAGR=r['CAGR'], DD=r['DD'], n=r['n'], net_bp=r['n_bp'], t=r['t'], inv=r['inv'], exd5=r['exd5'], **{k: r[k] for k in r if k[0] == 'y'})
    for K in (2, 5): trig([(-1, 20, 1e8, 1e99, 2)], K, 1.0175, f'L2 R=20 U=B K={K}')
    trig([(-1, 20, 1e8, 1e99, 1), (20, 50, 1e8, 1e99, 3), (-1, 10, 0, 1e8, 2), (10, 20, 0, 1e8, 3)], 3, 1.0175, 'UNION K=3')
    show(res)
def luck():
    """how much of each number is the path: drop 10% / 30% of the signals at random, start the account 0-9 days later; then selection bias from the author's own CSV"""
    from scipy.stats import norm
    S = Lab('tight'); D, F = S.D, S.F; tk = D['meta'].ticker.values; t00 = S.t0; u = np.nan_to_num(F['u'][S.t0:S.t1]); res = {}
    for n, f in RULES.items():
        kw = f(S); kw.update(lim=D['l'] * .98) if 'lim' in kw else None; kw = {k: (np.where((tk == 'DWTI')[None], np.nan, v) if k in ('s1', 's2') else v) for k, v in kw.items()}; q = {}
        q['full'] = geo(S.run(**kw)['r'])
        for p in (.1, .3):
            v = []; vo = []; al = []
            for sd in range(30):
                g = np.random.default_rng(sd).random(D['c'].shape) < p; k2 = {k: (np.where(g, np.nan, v_) if k in ('s1', 's2') else v_) for k, v_ in kw.items()}; r = S.run(**k2)['r']; v.append(geo(r)); al.append(alpha(r, u)[0]); vo.append(geo(S.run(level='opt', **k2)['r'])) if sd < 10 else None
            q.update({f'drop{int(100 * p)}% mean': np.mean(v), f'drop{int(100 * p)}% sd': np.std(v), f'drop{int(100 * p)}% min': np.min(v), f'drop{int(100 * p)}% max': np.max(v), f'drop{int(100 * p)}% opt': np.mean(vo), f'drop{int(100 * p)}% alpha': np.mean(al)})
        v = []
        for sh in range(10): S.t0 = t00 + sh; S.days = D['dates'][S.t0:S.t1]; v.append(geo(S.run(**kw)['r']))
        S.t0 = t00; S.days = D['dates'][S.t0:S.t1]; q.update({'start+0..9 mean': np.mean(v), 'start min': np.min(v), 'start max': np.max(v)}); res[n] = q
    show(res)
    d = pd.read_csv('/home/user/My-owns/halal_quant/results/scalp/swing_reversion.csv'); d = d[d.level == 'base'].reset_index(drop=True); ys = [f'y{y}' for y in range(2015, 2021)]; Y = d[ys].values
    print('leave one year out: best of 160 on 5 years, scored on the 6th', [round(Y[np.argmax(np.delete(Y, i, 1).mean(1)), i], 3) for i in range(6)], 'mean', np.mean([Y[np.argmax(np.delete(Y, i, 1).mean(1)), i] for i in range(6)]).round(4))
    print('expanding window: pick on all past years, score next', [(ys[i], d.params[np.argmax(Y[:, :i].mean(1))][:45], round(Y[np.argmax(Y[:, :i].mean(1)), i], 3)) for i in range(1, 6)], 'mean', np.mean([Y[np.argmax(Y[:, :i].mean(1)), i] for i in range(1, 6)]).round(4))
    a, b = Y[:, :3].mean(1), Y[:, 3:].mean(1); print('rank correlation of the 160 cells 2015-17 vs 2018-20: %.2f; top 10 cells on 2015-17 (%.3f) earn %.3f in 2018-20, all cells %.3f; top 10 on 2018-20 (%.3f) earned %.3f in 2015-17' % (pd.Series(a).corr(pd.Series(b), method='spearman'), np.sort(a)[-10:].mean(), b[np.argsort(-a)[:10]].mean(), b.mean(), np.sort(b)[-10:].mean(), a[np.argsort(-b)[:10]].mean()))
    n = 1511; sr = d.sharpe.values / 252 ** .5; sv = sr.std()
    for lab, N in (('160 cells', 160), ('about 30 independent', 30)): e = sv * ((1 - .5772) * norm.ppf(1 - 1 / N) + .5772 * norm.ppf(1 - 1 / (N * np.e))); print('expected best Sharpe from luck alone', lab, round(e * 252 ** .5, 2), {k: round(norm.cdf((x / 252 ** .5 - e) * (n - 1) ** .5), 3) for k, x in (('W1', 1.33), ('W1_K3_T3', 1.28), ('W4', .91), ('STACK', 1.24))})
def show(d): pd.set_option('display.width', 330, 'display.max_columns', 60); print(pd.DataFrame(d).T.round(4).to_string(), flush=True)
if __name__ == '__main__':
    a = sys.argv[1]
    if a == 'build': build()
    if a == 'stress': stress()
    if a == 'luck': luck()
    if a == 'build2': build2()
    if a == 'extra': extra()
    if a == 'placebo': placebo()
    if a == 'main':
        D = lib.load(design=True); out = {}
        for mode in ['tight', 'loose', 'raw']:
            S = Lab(mode, D)
            for n, f in RULES.items():
                kw = f(S)
                for lv, mu in [('base', 1.), ('opt', 1.)] + ([('base', 2.)] if mode == 'tight' else []): o = S.run(level=lv, mult=mu, **kw); out[f'{n} {mode} {lv} x{mu:g}'] = summ(o); (o['T'].to_parquet(f'{W}T_{n}_{lv}.parquet'), o['r'].to_frame('r').to_parquet(f'{W}r_{n}_{lv}.parquet')) if mode == 'tight' and mu == 1 else None
                o = S.run(zero=True, **kw); out[f'{n} {mode} gross'] = summ(o)
        show(out)
