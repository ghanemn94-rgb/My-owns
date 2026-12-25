"""Family 'calendar' (fourth search): time structure. Same-calendar-window / weekday / clock-segment return persistence, turn of month and quarter, holidays, expiry week, overnight versus intraday winners, industry lead-lag, market shocks.
Everything is built from D only (plus, for multi-year seasonality, the panel of the era that ended before D starts: hist()).  row t = known after the close of t.
python3 deep/two_calendar.py es tug            event study -> scratch/two_calendar/es_tug.csv
python3 deep/two_calendar.py check year yearend slow       the three rules: costs x 2, best names / days removed, neighbours
portfolios: rule functions below, run through two.run (log results/deep/two_calendar.csv)"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import two as X, numpy as np, pandas as pd, numba as nb, pickle, warnings; warnings.filterwarnings('ignore'); X.FAMILY = 'calendar'; K = X.K
W = f'{K.S}/work/two_calendar'; os.makedirs(W, exist_ok=True); f4 = lambda x: np.asarray(x, 'f4')
BK = [('1-5M', 1e6, 5e6), ('5-20M', 5e6, 2e7), ('20-100M', 2e7, 1e8), ('100M+', 1e8, 1e15)]
def lag(x, n=1): o = np.full(x.shape, np.nan, 'f4'); o[n:] = x[:-n] if n else x; return o
@nb.njit(cache=True)
def _roll(x, n, m, kind):
    T, N = x.shape; o = np.full((T, N), np.nan, np.float32); s = np.zeros(N); q = np.zeros(N); c = np.zeros(N)
    for t in range(T):
        for j in range(N):
            v = x[t, j]
            if v == v: s[j] += v; q[j] += v * v; c[j] += 1
            if t >= n:
                v = x[t - n, j]
                if v == v: s[j] -= v; q[j] -= v * v; c[j] -= 1
            if c[j] >= m: o[t, j] = s[j] if kind == 0 else s[j] / c[j] if kind == 1 else np.sqrt(max(q[j] / c[j] - (s[j] / c[j]) ** 2, 0.))
    return o
def rsum(x, n, m=None): return _roll(f4(x), n, m or int(n * .7), 0)
def rmean(x, n, m=None): return _roll(f4(x), n, m or int(n * .7), 1)
def rstd(x, n, m=None): return _roll(f4(x), n, m or int(n * .7), 2)
@nb.njit(cache=True)
def _es(x, G, F, qs, t0, t1, floor):
    """per day: mean forward returns of the top / bottom share of x inside G, and of all of G"""
    H, T, N = F.shape; Q = len(qs); o = np.full((Q, 2, H, T), np.nan); cnt = np.zeros((Q, 2, T)); M = np.full((H, T), np.nan)
    for t in range(t0, t1):
        ix = np.flatnonzero(G[t] & (x[t] == x[t])); n = len(ix)
        for h in range(H):
            s = 0.; c = 0
            for j in range(N):
                if G[t, j] and F[h, t, j] == F[h, t, j]: s += F[h, t, j]; c += 1
            if c: M[h, t] = s / c
        if n < 20: continue
        ix = ix[np.argsort(x[t][ix])]
        for q in range(Q):
            k = max(1, int(np.ceil(qs[q] * n)))
            for side in range(2):
                sel = ix[-k:] if side == 0 else ix[:k]; cnt[q, side, t] = k
                for h in range(H):
                    s = 0.; c = 0
                    for j in sel:
                        v = F[h, t, j]
                        if v == v: s += v; c += 1
                    if c: o[q, side, h, t] = s / c
    return o, cnt, M
@nb.njit(cache=True)
def _ff(x):
    o = x.copy()
    for t in range(1, x.shape[0]):
        for j in range(x.shape[1]):
            if o[t, j] != o[t, j]: o[t, j] = o[t - 1, j]
    return o
def base(D):
    """E: elig and the 20-day dollar volume has already reached $5M once (the design panel only holds names that reached it some day: look-ahead below $5M otherwise); ff: last close carried forward; on / id: overnight and intraday log returns (moves beyond +-60% blanked: bad prints and missed splits must not steer a ranking)"""
    if '_cal' in D: return D['_cal']
    c = np.asarray(D['c']); o = np.asarray(D['o']); pc = np.asarray(D['pc']); B = {}
    B['E'] = np.asarray(D['elig']) & (np.maximum.accumulate(np.nan_to_num(np.asarray(D['adv'])), axis=0) >= 5e6); B['ff'] = _ff(c)
    cut = lambda x: np.where(np.abs(x) > .9, np.nan, x).astype('f4'); B['on'] = cut(np.log(o / pc)); B['id'] = cut(np.log(c / o)); B['r'] = cut(np.log(c / pc)); dv = f4(D['dv']); fake = (np.abs(B['on']) > .25) & (dv < 3 * lag(rmean(dv, 20)))
    for k in ('on', 'id', 'r'): B[k][fake] = np.nan                            # a gap beyond 25% on ordinary dollar volume is a 3:2 split, a spin-off, a special dividend or a bad opening print the panel did not repair, not news (16 of 193 old-era picks of the low-overnight rule came from such rows: SPLS 2005, AAP 2005, ARO 2010 ...)
    D['_cal'] = B; return B
def fill_open(D, t, j):
    """open of row t, or for a vanished name the last price less the haircut, or the last known close if the name did not trade that day"""
    B = base(D); T = len(D['dates']); t = np.minimum(t, T - 1); L = np.asarray(D['lastidx'])[j]; x = np.asarray(D['o'])[t, j]; f = B['ff'][np.minimum(t, L), j]; return np.where(t > L, f * (1 - np.asarray(D['haircut'])[j]), np.where(np.isfinite(x), x, f))
def fill_close(D, t, j):
    B = base(D); T = len(D['dates']); t = np.minimum(t, T - 1); L = np.asarray(D['lastidx'])[j]; f = B['ff'][np.minimum(t, L), j]; return np.where(t > L, f * (1 - np.asarray(D['haircut'])[j]), f)
def fwd(D, hs=(1, 5, 20)):
    """forward simple returns of row t: on = close t -> open t+1, id = open t+1 -> close t+1, oN = open t+1 -> open t+1+N, clipped at +-60% for the averages"""
    if '_fwd' in D: return D['_fwd']
    B = base(D); T, N = B['ff'].shape; o = np.asarray(D['o']); L = np.asarray(D['lastidx'])[None]; hc = np.asarray(D['haircut'])[None]; F = {}; i = np.arange(T)
    def at(k, op):
        ii = np.minimum(i + k, T - 1); p = np.where(np.isfinite(o[ii]), o[ii], B['ff'][ii]) if op else B['ff'][ii]; p = np.where(ii[:, None] > L, p * (1 - hc), p); p[i + k >= T] = np.nan; return p
    o1 = at(1, True); F['on'] = o1 / np.asarray(D['c']) - 1; F['id'] = at(1, False) / o1 - 1
    for h in hs: F[f'o{h}'] = at(1 + h, True) / o1 - 1
    F = {k: np.clip(v, -.6, .6).astype('f4') for k, v in F.items()}; D['_fwd'] = F; return F
def fwd_seg(D):
    """clock returns of the next day for a signal of row t: from the 15:50 price or close of row t to 09:30, 09:35, 10:00 of t+1 and inside day t+1"""
    if '_fseg' in D: return D['_fseg']
    n = lambda k: np.vstack([np.asarray(D[k])[1:], np.full((1, D['c'].shape[1]), np.nan)]); c = np.asarray(D['c']); q = np.asarray(D['p1550']); p5, p10, p15, o, c1 = n('p0935'), n('p1000'), n('p1550'), n('o'), n('c')
    F = {'c_o': o / c, 'c_5': p5 / c, 'c_10': p10 / c, 'q_5': p5 / q, 'q_10': p10 / q, 'q_c': c / q, '5_10': p10 / p5, '10_15': p15 / p10, '15_c': c1 / p15, 'c_c': c1 / c}; D['_fseg'] = {k: np.clip(v - 1, -.6, .6).astype('f4') for k, v in F.items()}; return D['_fseg']
def fwd_day(D, clk='p1000'):
    """signal and fill at a clock price of the SAME row t (eligibility from row t-1): returns from that price to the close, next open, next 15:50 close, 2, 5, 10 closes"""
    q = '_fd' + clk
    if q in D: return D[q]
    B = base(D); T, N = B['ff'].shape; p = np.asarray(D[clk]); i = np.arange(T); L = np.asarray(D['lastidx'])[None]; hc = np.asarray(D['haircut'])[None]; F = {'cl': np.asarray(D['c']) / p}
    def at(k): ii = np.minimum(i + k, T - 1); x = B['ff'][ii]; x = np.where(ii[:, None] > L, x * (1 - hc), x); x[i + k >= T] = np.nan; return x
    o = np.asarray(D['o']); F['no'] = np.vstack([np.where(np.isfinite(o[1:]), o[1:], B['ff'][1:]), np.full((1, N), np.nan)]) / p
    for k in (1, 2, 5, 10): F[f'c{k}'] = at(k) / p
    D[q] = {k: np.clip(v - 1, -.6, .6).astype('f4') for k, v in F.items()}; return D[q]
def bucket(D):
    if '_bk' in D: return D['_bk']
    a = np.asarray(D['adv']); b = np.full(a.shape, -1, 'i1')
    for i, (_, lo, hi) in enumerate(BK): b[(a >= lo) & (a < hi)] = i
    b[~base(D)['E']] = -1; D['_bk'] = b; return b
def es(D, S, qs=(.01, .05), hs=('on', 'id', 'o1', 'o5', 'o20'), mask=None, groups=((0, 1), (2, 3), (3,)), tag='', fw=None, same=False):
    """S: dict name -> signal. Top and bottom share q inside each liquidity group and day: mean forward return in bp (g) and in excess of the group (x), t from daily means (overlap-corrected by sqrt(h))"""
    F = (fw or fwd)(D); b = np.vstack([bucket(D)[:1] * 0 - 1, bucket(D)[:-1]]) if same else bucket(D); a, z = X.WIN[D['era']]; d = D['dates']; t0, t1 = d.searchsorted(pd.Timestamp(a)), d.searchsorted(pd.Timestamp(z), side='right'); out = []; ov = {**{h: 1 for h in hs}, 'o5': 5, 'o20': 20, 'c2': 2, 'c5': 5, 'c10': 10}
    for g in groups:
        G = np.isin(b, g); G[:t0] = False; G[t1:] = False
        if mask is not None: G &= mask[:, None] if mask.ndim == 1 else mask
        nm = '+'.join(BK[i][0] for i in g); FF = np.stack([F[h] for h in hs])
        for s, x in S.items():
            o, cnt, M = _es(f4(x), G, FF, np.array(qs, float), t0, t1, 0)
            for iq, q in enumerate(qs):
                for iside, side in enumerate(('top', 'bot')):
                    row = dict(era=D['era'], tag=tag, sig=s, liq=nm, q=q, side=side, n=int(cnt[iq, iside].sum()), perday=round(cnt[iq, iside].sum() / max(1, (cnt[iq, iside] > 0).sum()), 1))
                    for ih, h in enumerate(hs):
                        y = o[iq, iside, ih]; e = y - M[ih]; ok = np.isfinite(e); e = e[ok]; y = y[ok]
                        if len(e) > 5: row[f'{h}_g'] = round(1e4 * y.mean(), 1); row[f'{h}_x'] = round(1e4 * e.mean(), 1); row[f'{h}_t'] = round(e.mean() / e.std() * np.sqrt(len(e) / ov[h]), 1)
                    out.append(row)
    return out
def both(fn, name, eras=('old', 'design'), **k):
    """fn(D) -> dict of signals; writes and returns the table with the eras side by side"""
    r = []
    for e in eras: D = X.load(e); r += es(D, fn(D), tag=name, **k); [D.pop(q, None) for q in [k for k in D if (k[0] == '_' or k[0] == '_s') and k != '_vol']]
    t = pd.DataFrame(r); t.to_csv(f'{W}/es_{name}.csv', index=False); return t
def show(t, hs=None, side=None, q=None, mode='x'):
    hs = hs or [k[:-2] for k in t.columns if k.endswith('_g')]
    if side: t = t[t.side == side]
    if q: t = t[t.q == q]
    p = t.pivot_table(index=['liq', 'sig', 'q', 'side'], columns='era', values=[f'{h}_{mode}' for h in hs], sort=False); p = p[[(f'{h}_{mode}', e) for h in hs for e in ('old', 'design') if (f'{h}_{mode}', e) in p.columns]]; print(p.to_string())
def full(D):
    """daily close-to-close log returns (cross-sectional mean of the day removed) with every earlier panel put in front of D (same security id; only panels that end before D starts). Returns R [T0 + T, N], dates, T0"""
    if '_full' in D: return D['_full']
    dm = lambda B: f4(B['r'] - np.nanmean(np.where(B['E'], B['r'], np.nan), axis=1, keepdims=True)); R = [dm(base(D))]; dt = [D['dates'].values.astype('M8[ns]')]; sid = D['meta'].sid.astype('int64').values
    for e in ('design', 'old'):                                                # newest first
        if not os.path.exists(f'{K.S}/small_{e}/small.pkl') or pd.Timestamp(X.WIN[e][1]) >= pd.Timestamp(dt[0][0]) or e == D['era']: continue
        A = X.load(e); m = {s: i for i, s in enumerate(A['meta'].sid.astype('int64').values)}; ix = np.array([m.get(s, -1) for s in sid]); r = dm(base(A)); r = np.where(ix[None] >= 0, r[:, ix], np.nan).astype('f4'); k = A['dates'].values.astype('M8[ns]') < dt[0][0]; R.insert(0, r[k]); dt.insert(0, A['dates'].values.astype('M8[ns]')[k]); A.pop('_cal')
    D['_full'] = np.vstack(R), pd.DatetimeIndex(np.concatenate(dt)), sum(len(x) for x in dt[:-1]); return D['_full']
def season(D, h, years, mp=1, back=0):
    """mean over the given past years k of the stock's market-relative return in the SAME calendar window (the h sessions after today's date, k years ago); back: move the window start by that many sessions"""
    R, d, T0 = full(D); C = np.vstack([np.zeros((1, R.shape[1])), np.nancumsum(R, axis=0)]); n = np.vstack([np.zeros((1, R.shape[1])), np.cumsum(np.isfinite(R), axis=0)]); T = len(D['dates']); s = np.zeros((T, R.shape[1])); q = np.zeros_like(s); td = D['dates']
    for k in years:
        i = d.searchsorted(td - pd.DateOffset(years=k), side='right') + back; e = i + h; ok = (i > 0) & (td - pd.DateOffset(years=k) >= d[0]) & (e <= T0 + np.arange(T) + 1); i = np.where(ok, i, 0); e = np.where(ok, e, 0); w = C[e] - C[i]; c = n[e] - n[i]; g = ok[:, None] & (c >= .8 * h); s += np.where(g, w, 0); q += g
    return f4(np.where(q >= mp, s / np.maximum(q, 1), np.nan))
def lagmean(D, lags, mp=None, x=None):
    """mean of the market-relative return of the days t+1-L for L in lags (all L >= 1)"""
    R, d, T0 = full(D); T = len(D['dates']); s = np.zeros((T, R.shape[1]), 'f4'); q = np.zeros_like(s)
    for L in lags:
        i = T0 + np.arange(T) + 1 - L; ok = i >= 0; v = R[np.where(ok, i, 0)]; g = ok[:, None] & np.isfinite(v); s += np.where(g, v, 0); q += g
    return np.where(q >= (mp or .7 * len(lags)), s / np.maximum(q, 1), np.nan).astype('f4')
def clock(D):
    """calendar facts of every session, all known in advance from the exchange calendar: dom = sessions since the month started (1 = first), dte = sessions left to the month's last session (0 = last), pre_h / post_h = the next / previous weekday is an exchange holiday, opex = week of the third Friday, wd = weekday, m = month"""
    d = D['dates']; f = pd.Series(np.arange(len(d)), d); g = f.groupby([d.year, d.month]); dom = g.cumcount().values + 1; n = g.transform('size').values; bd = pd.bdate_range(d[0], d[-1] + pd.Timedelta('10D'))
    nx = np.append(d[1:], bd[bd > d[-1]][0]); pv = np.append(d[0] - pd.offsets.BDay(1), d[:-1]); nb_ = bd[np.searchsorted(bd, d, side='right')]; pb = np.array([x - pd.offsets.BDay(1) for x in d], 'M8[ns]')
    fr = d.day - d.weekday + 4; opex = (fr >= 15) & (fr <= 21); dte = n - dom                             # dte needs a panel that ends on a month's last session (or ignore the last month)
    return pd.DataFrame(dict(dom=dom, dte=dte, pre_h=np.asarray(nx, 'M8[ns]') > np.asarray(nb_, 'M8[ns]'), post_h=np.asarray(pv, 'M8[ns]') < pb, opex=opex, wd=d.weekday, m=d.month, y=d.year), index=d)
@nb.njit(cache=True)
def _lead(x, a, g, ng, m, frac, mn):
    """industry leaders: for every day and industry the mean of x over the top `frac` of members by dollar volume a (leaders only, at least mn); returns [T, ng] and the leader flag"""
    T, N = x.shape; o = np.full((T, ng), np.nan, np.float32); ld = np.zeros((T, N), np.bool_); idx = np.argsort(g)
    for t in range(T):
        i = 0
        while i < N:
            k = i
            while k < N and g[idx[k]] == g[idx[i]]: k += 1
            G = g[idx[i]]
            if G >= 0:
                mem = [j for j in idx[i:k] if m[t, j] and x[t, j] == x[t, j]]
                if len(mem) >= 2 * mn:
                    aa = np.array([a[t, j] for j in mem]); od = np.argsort(-aa); n = max(mn, int(frac * len(mem))); s = 0.
                    for q in od[:n]: s += x[t, mem[q]]; ld[t, mem[q]] = True
                    o[t, G] = s / n
            i = k
    return o, ld
def groups_sic(D, digits=3):
    s = pd.to_numeric(D['meta'].sic, errors='coerce').fillna(-1).values; k = np.where(s > 0, s // 10 ** (4 - digits), -1).astype('int64'); u = np.unique(k[k >= 0]); return np.where(k >= 0, np.searchsorted(u, k), -1), len(u)
def lead(D, x, digits=3, frac=.2, mn=3, L=1):
    """x [T, N]: a return known at the time of the decision. Returns (leaders' mean of the stock's industry [T, N], leader flag); dollar volume and eligibility of row t-L"""
    g, ng = groups_sic(D, digits); a = lag(np.asarray(D['adv']), L) if L else np.asarray(D['adv']); m = np.vstack([np.zeros((L, a.shape[1]), bool), base(D)['E'][:len(a) - L]]) if L else base(D)['E']; o, ld = _lead(f4(x), np.nan_to_num(a), g, ng, m, frac, mn); y = np.full(a.shape, np.nan, 'f4'); ok = g >= 0; y[:, ok] = o[:, g[ok]]; return y, ld
# ------------------------------------------------------------- signals
def sig_tug(D):
    """tug of war: past overnight and intraday components"""
    B = base(D); S = {}
    for n in (20, 60, 120, 250): S[f'on{n}'] = rsum(B['on'], n); S[f'id{n}'] = rsum(B['id'], n); S[f'tug{n}'] = S[f'on{n}'] - S[f'id{n}']
    v = rstd(B['on'], 60); S['onT60'] = S['on60'] / v; return S
# ------------------------------------------------------------- trades
def liqmask(D, lo, hi=1e15, L=0):
    """eligible on row t and lo <= 20-day dollar volume < hi"""
    a = np.asarray(D['adv']); return base(D)['E'] & (a >= lo) & (a < hi)
def trades(D, score, mask, H, K_, n=10, entry='o', exit='o', level='base', days=None):
    """score of row t (higher = better), the best n names of mask per day. entry 'o' = open of t+1, 'c' = 15:50 / closing print of row t is NOT allowed for a close-based score, so 'c' = close of t+1. Sold H sessions after the entry row, at the open ('o') or the close ('c'). days: boolean per row t, when a purchase may be decided"""
    T, N = mask.shape; x = np.where(mask & np.isfinite(score), score, -np.inf); a, z = X.WIN[D['era']]; d = D['dates']; dd = np.arange(max(0, d.searchsorted(pd.Timestamp(a)) - 1), T - 1); dd = dd[days[dd]] if days is not None else dd
    p = np.argpartition(-x[dd], n, axis=1)[:, :n]; t = np.repeat(dd, n); j = p.ravel(); sc = x[t, j]; ok = np.isfinite(sc); t, j, sc = t[ok], j[ok], sc[ok]; return book(D, t + 1, j, sc, H, K_, entry, exit, level)
def book(D, ti, j, sc, H, K_, entry='o', exit='o', level='base'):
    T = len(D['dates']); L = np.asarray(D['lastidx'])[j]; ok = (ti <= L) & (np.isfinite(np.asarray(D['o'])[np.minimum(ti, T - 1), j])); ti, j, sc = ti[ok], j[ok], sc[ok]; L = L[ok]; H = H[ok] if isinstance(H, np.ndarray) else H; to = np.minimum(ti + H, T - 1); end = ti + H > T - 1; pin = fill_open(D, ti, j) if entry == 'o' else np.asarray(D['c'])[ti, j]; cl = end | (exit == 'c')
    out = np.where(cl, fill_close(D, to, j), fill_open(D, to, j)); tc = np.minimum(to, L); no = 5e4 / K_; ci = X.costs(D, np.maximum(ti - 1, 0), j, 'open' if entry == 'o' else 'close', no, level); co = np.where(cl, X.costs(D, tc, j, 'close', no, level), X.costs(D, tc, j, 'open', no, level)); co = np.where(to > L, 0., co)
    return pd.DataFrame(dict(t_in=ti, j=j, t_out=to, px_in=pin, px_out=out, c_in=ci, c_out=co, score=sc, ph_in=int(entry == 'c'), ph_out=cl.astype(int)))
def r_slow(D, era=None, level='base', sig='-on250', lo=2e7, hi=1e15, H=60, K_=5, n=5, gate=None):
    """buy the names with the lowest (highest) slow component, hold H sessions, K_ slots"""
    B = base(D); k = ('_s', sig)
    if k not in D: D[k] = SLOW[sig](B)
    return trades(D, D[k], liqmask(D, lo, hi), H, K_, n, level=level)
SLOW = {'-on250': lambda B: -rsum(B['on'], 250), '-on120': lambda B: -rsum(B['on'], 120), 'id-on250': lambda B: rsum(B['id'], 250) - rsum(B['on'], 250), 'id250': lambda B: rsum(B['id'], 250), '-onT250': lambda B: -rsum(B['on'], 250) / rstd(B['on'], 250), 'id-on120': lambda B: rsum(B['id'], 120) - rsum(B['on'], 120), 'mix250': lambda B: rsum(B['id'], 250) - 2 * rsum(B['on'], 250), 'mix180': lambda B: rsum(B['id'], 180) - 2 * rsum(B['on'], 180), 'mix320': lambda B: rsum(B['id'], 320) - 2 * rsum(B['on'], 320), '-on180': lambda B: -rsum(B['on'], 180), '-on320': lambda B: -rsum(B['on'], 320), 'id-on60': lambda B: rsum(B['id'], 60) - rsum(B['on'], 60), 'id-on180': lambda B: rsum(B['id'], 180) - rsum(B['on'], 180), 'id-on320': lambda B: rsum(B['id'], 320) - rsum(B['on'], 320), 'id-on400': lambda B: rsum(B['id'], 400) - rsum(B['on'], 400), 'id120': lambda B: rsum(B['id'], 120), '-on60': lambda B: -rsum(B['on'], 60), 'mom250': lambda B: rsum(B['r'], 250)}
def market(D):
    """M: mean log return of the eligible names from $5M a day (row t known after its close); on200: SPY above its 200-session mean"""
    if '_mk' in D: return D['_mk']
    B = base(D); m = B['E'] & (np.asarray(D['adv']) >= 5e6); M = pd.Series(np.nanmean(np.where(m, B['r'], np.nan), axis=1), D['dates']); s = pd.Series(np.asarray(D['SPY'].reindex(D['dates']).ffill()), D['dates']); ma = s.rolling(200, min_periods=150).mean(); z = (s / ma - 1).values; band = np.zeros(len(z), bool); st = True
    for i in range(len(z)): st = (st and not z[i] < -.03) or z[i] > .01; band[i] = st                                     # hysteresis: off 3% below the mean, on again 1% above it
    c = clock(D); w = (c.m.isin([11, 12, 1, 2, 3, 4]) & ~((c.m == 4) & (c.dte == 0)) | (c.m == 10) & (c.dte == 0)).values   # a purchase decided on the last session of October fills in November; the last April decision sells
    D['_mk'] = dict(M=M, spy=s, on200=(s > ma).values, band=band, winter=w, bandwinter=band | w, always=np.ones(len(z), bool)); return D['_mk']
def cutoff(D, ti, H, gate):
    """holding time shortened to the first open after a close with gate off"""
    off = np.where(~gate)[0]; k = np.searchsorted(off, ti); nx = np.append(off, 10 ** 9)[k] + 1; return np.minimum(H, np.maximum(nx - ti, 1))
XS = {'los5': lambda B: -rsum(B['r'], 5), 'los20': lambda B: -rsum(B['r'], 20), 'los60': lambda B: -rsum(B['r'], 60), 'los120': lambda B: -rsum(B['r'], 120), 'los250': lambda B: -rsum(B['r'], 250, 150), 'los200': lambda B: -rsum(B['r'], 200, 140), 'los300': lambda B: -rsum(B['r'], 300, 180), 'win250': lambda B: rsum(B['r'], 250), 'vol': lambda B: rstd(B['r'], 60), **SLOW}
def sg(D, k):
    q = ('_s', k)
    if q not in D: D[q] = np.random.default_rng(int(k[3:])).random(D['c'].shape).astype('f4') if k[:3] == 'rnd' else XS[k](base(D))    # rnd<seed>: random picks, the yardstick of every rule here
    return D[q]
def r_gated(D, era=None, level='base', sig='-on250', lo=2e7, hi=1e15, H=60, K_=5, n=5, gate='on200', exit='o'):
    """as r_slow, bought only while SPY closed above its 200-day mean, sold at the first open after it closes below"""
    g = market(D)[gate]; B = base(D); t = trades(D, sg(D, sig), liqmask(D, lo, hi), H, K_, n, level=level, days=g); return book(D, t.t_in.values, t.j.values, t.score.values, cutoff(D, t.t_in.values, H, g), K_, exit=exit, level=level)
def r_shock(D, era=None, level='base', sig='los20', lo=2e7, hi=1e15, H=20, K_=5, n=5, w=5, th=.06, entry='o', exit='o'):
    """after the average stock has lost more than th in w sessions buy the names with the highest score, hold H sessions"""
    M = market(D)['M']; g = (M.rolling(w).sum() < np.log(1 - th)).values; return trades(D, sg(D, sig), liqmask(D, lo, hi), H, K_, n, entry, exit, level, days=g)
def r_yearend(D, era=None, level='base', sig='los250', lo=2e7, hi=1e15, H=10, K_=5, n=5, off=5, months=(12,)):
    """decide `off` sessions before the month's last one (December: tax-loss selling), hold H sessions"""
    c = clock(D); g = (c.m.isin(months) & (c.dte == off)).values; return trades(D, sg(D, sig), liqmask(D, lo, hi), H, K_, n, level=level, days=g)
def r_year(D, era=None, level='base', sig='-on250', lo=2e7, hi=1e15, H=250, K_=10, n=10, gate='band', off=5, H1=20, sig1='los250', lo1=2e7, base_on=True):
    """one account, two jobs. Late December: sell everything, `off` sessions before the year's last one decide to buy the K_ biggest one-year losers (dollar volume >= lo1) at the next open, hold them H1 sessions (tax-loss selling ends, the money comes back in January).
    Rest of the year: the K_ names with the best slow tug-of-war score, held at most H sessions, only while the gate is on (band: SPY not 3% below its 200-day mean; back on 1% above it). Sales at the open, money usable from the next session (recycle=False)."""
    T = len(D['dates']); c = clock(D); a = np.where((c.m == 12) & (c.dte == off))[0]; g = market(D)[gate].copy(); y = trades(D, sg(D, sig1), liqmask(D, lo1), H1, K_, n, level=level, days=(c.m.isin([12]) & (c.dte == off)).values); y['score'] += 1e3
    if not base_on: return y
    busy = np.zeros(T, bool)
    for q in a: busy[q - 1:q + H1 + 1] = True                                 # decisions of these rows would fill while the losers are held
    b = trades(D, sg(D, sig), liqmask(D, lo, hi), H, K_, n, level=level, days=g & ~busy); return pd.concat([y, book(D, b.t_in.values, b.j.values, b.score.values, cutoff(D, b.t_in.values, H, g & ~busy), K_, level=level)], ignore_index=True)
# ------------------------------------------------------------- the three rules kept for the report, and their checks
BEST = {'year': (r_year, 10, dict(sig='-on250', H=120, lo=2e7, gate='band', off=5, H1=20, sig1='los250')),            # trend gate + December losers + low overnight return
        'yearend': (r_yearend, 10, dict(sig='los250', off=1, H=5, n=10, lo=2e7)),                                       # December losers alone (2% of the time invested)
        'slow': (r_slow, 20, dict(sig='-on250', H=250, n=5, lo=2e7))}                                                   # low overnight return, always invested, yearly turnover
NEAR = {'year': [dict(sig='-on180'), dict(sig='-on320'), dict(H=90), dict(H=160), dict(K_=8), dict(K_=13), dict(lo=1e7), dict(lo=4e7), dict(gate='on200'), dict(off=3), dict(off=7), dict(H1=15), dict(H1=25), dict(sig1='los200'), dict(sig1='los300')],
        'yearend': [dict(off=0), dict(off=2), dict(H=4), dict(H=7), dict(K_=8, n=8), dict(K_=13, n=13), dict(lo=1e7), dict(lo=4e7), dict(sig='los200'), dict(sig='los300')],
        'slow': [dict(sig='-on180'), dict(sig='-on320'), dict(H=180), dict(K_=15), dict(lo=1e7), dict(lo=4e7)]}
def one(k, mult=1., drop=None, quiet=False, **chg):
    fn, K_, par = BEST[k]; par = {**par, **{a: b for a, b in chg.items() if a != 'K_'}}; K_ = chg.get('K_', K_)
    def rule(D, e, level='base'): t = fn(D, e, level, K_=K_, **par); return t if not drop else t[~t.j.isin(np.where(D['meta'].ticker.isin(drop[e]))[0])]
    return X.run(f"{k} {chg or 'BASE'} x{mult:.0f}{' without 5 best names' if drop else ''}", rule, K_, mult=mult, par=dict(fn=fn.__name__, **par), quiet=quiet)
def check(k):
    R = one(k); worst = []; top = {}
    for e in ('old', 'design'):
        q = R[e]['tr']; r = R[e]['r']; top[e] = list(q.groupby('ticker').pnl.sum().nlargest(5).index); d5 = r.nlargest(5).index; x = r.copy(); x[d5] = 0.; big = q[(q.gross.abs() > .6)]
        print(e, 'by year', R[e]['s']['by_year'], '| without 5 best days %.3f' % X.geo(x), '| best names', top[e], '| win %.0f net bp %.0f' % (R[e]['s']['win'], R[e]['s']['net_bp']), '| trades beyond +-60%:', len(big), '| biggest day %.1f%%' % (100 * r.max()))
        D = X.load(e); c = np.asarray(D['c'])[:, :]; j = q.j.values.astype(int); m = [np.nanmax(np.abs(np.diff(np.log(np.where(np.isfinite(y := base(D)['ff'][a - 1:b + 1, i]), y, np.nan))))) for a, b, i in zip(q.t_in, q.t_exit, j)]; print('   held names with a one-day move beyond 60%:', q.ticker[np.array(m) > .47].tolist())
    one(k, mult=2.); one(k, drop=top)
    for c in NEAR[k]: worst.append(one(k, quiet=True, **c)['row'])
    w = pd.DataFrame(worst); w['chg'] = [str(c) for c in NEAR[k]]; print(w[['chg', 'old_day_net', 'design_day_net', 'worst']].to_string()); print(k, 'neighbours: median worst %.4f, min %.4f, max %.4f' % (w.worst.median(), w.worst.min(), w.worst.max()))
if __name__ == '__main__':
    pd.set_option('display.width', 250); a = sys.argv[1:]
    if a[:1] == ['check']: [check(k) for k in a[1:]]
    if a[:1] == ['es']: t = both(globals()[f'sig_{a[1]}'], a[1]); show(t, mode='g'); show(t, mode='x')
