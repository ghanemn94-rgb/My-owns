"""Momentum, breakouts and gap continuation in small and mid halal names. Design data only (<= 2020-12-31).
python3 deep/small_momentum.py events | grid | final      results: results/deep/small_momentum.csv (one row per portfolio cell tried)

Two repairs made here that the shared panel does not have:
 1. 04_build_panel keeps a security only if its 20-day median dollar volume reached $5M at ANY time up to the end of 2020. For names under $5M that is look-ahead (they are in the panel because volume rose later). E = elig AND the $5M level was already reached on or before day t.
 2. missed reverse splits (ARNA 2017, AYTU 2020, BIOC 2020), wrong ticker links (NORD, TYG) and single bad opening prints."""
import os, sys, csv, json; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]
import numpy as np, pandas as pd, numba as nb, kit as K, lib
OUT = f'{os.path.dirname(HERE)}/results/deep/small_momentum.csv'; WORK = f'{lib.ROOT}/work/deep_small_momentum'; os.makedirs(WORK, exist_ok=True); os.makedirs(os.path.dirname(OUT), exist_ok=True)
DROP = ['NORD', 'TYG']; SPLIT = [('ARNA', '2017-06-19', 10), ('AYTU', '2020-12-09', 10), ('BIOC', '2020-09-08', 10)]
PXK = 'o h l c pc pre_c post_c p0935 p1000 p1550'.split()

def data():
    D = K.load(); tk = D['meta'].ticker.values; d = D['dates']; assert K.MODE != 'design' or d[-1] <= pd.Timestamp('2020-12-31'); N = len(tk)
    for k in PXK + ['atr', 'v', 'pre_v']: D[k] = np.array(D[k], 'float64')
    for t, day, r in SPLIT:
        j = np.where(tk == t)[0]; j = j[np.isfinite(D['c'][d.searchsorted(pd.Timestamp(day)), j])][0]; i = d.searchsorted(pd.Timestamp(day))
        for k in PXK + ['atr']: D[k][:i, j] *= r
        D['pc'][i, j] *= r; tr = np.fmax(D['h'][:, j], D['pc'][:, j]) - np.fmin(D['l'][:, j], D['pc'][:, j]); D['atr'][i:, j] = pd.Series(tr).rolling(20, min_periods=10).mean().values[i:]
        for k in ('v', 'pre_v'): D[k][:i, j] /= r
    D['raw_c'] = np.asarray(D['raw_c'])
    p5 = D['p0935']; bad = np.abs(np.log(D['o'] / p5)) > .2; D['o'] = np.where(bad, p5, D['o']); D['h'] = np.where(bad, np.fmin(D['h'], np.fmax(p5, D['c']) * 1.1), D['h']); D['l'] = np.where(bad, np.fmax(D['l'], np.fmin(p5, D['c']) * .9), D['l'])
    seen = np.maximum.accumulate(np.asarray(D['adv']) >= 5e6, axis=0); E = np.asarray(D['elig']) & seen; E[:, np.isin(tk, DROP)] = False; D['E'] = E; D['elig'] = E
    D['ff'] = pd.DataFrame(D['c']).ffill().values; return D

def lag(x, n=1): o = np.full_like(x, np.nan); o[n:] = x[:-n]; return o
def roll(x, n, f, mp=None): return getattr(pd.DataFrame(x).rolling(n, min_periods=mp or int(n * .8)), f)().values
def ret(D, n, skip=0): f = D['ff']; o = np.full_like(f, np.nan); o[n + skip:] = f[n:len(f) - skip] / f[:len(f) - n - skip] - 1; return o
def rk(x, m): return pd.DataFrame(np.where(m, x, np.nan)).rank(axis=1, pct=True).values

def exits(D, h, at='o'):
    """price at which a position entered on row t+1 is sold: open of t+1+h (at='o') or close of t+h (at='c'); vanished names get last price x (1 - haircut)"""
    T, N = D['c'].shape; f = D['ff']; i = np.arange(T) + (1 + h if at == 'o' else h); ok = i < T; x = np.full((T, N), np.nan); p = np.where(np.isfinite(D['o']), D['o'], f) if at == 'o' else f; x[ok] = p[i[ok]]
    dead = i[:, None] > D['lastidx'][None, :]; return np.where(dead, x * (1 - D['haircut'][None, :]), x)

BK = [('1-5M', 1e6, 5e6), ('5-20M', 5e6, 2e7), ('20-50M', 2e7, 5e7), ('50M+', 5e7, 1e15)]
def ctx(D, hs=(1, 2, 3, 5, 10, 20, 40)):
    """forward returns from the next open and the matched mean of the same liquidity bucket on the same day"""
    if '_ctx' in D: return D['_ctx']
    en = np.full_like(D['o'], np.nan); en[:-1] = D['o'][1:]; b = np.full(D['c'].shape, -1, 'int8'); a = np.asarray(D['adv'])
    for i, (_, lo, hi) in enumerate(BK): b[(a >= lo) & (a < hi)] = i
    b[~D['E']] = -1; F, M = {}, {}
    for h in hs:
        f = (exits(D, h) / en - 1).astype('float32'); m = np.full_like(f, np.nan)
        for i in range(4): q = np.where(b == i, f, np.nan); mu = np.nanmean(q, axis=1, keepdims=True); m = np.where(b == i, mu, m)
        F[h], M[h] = f, m.astype('float32')
    D['_ctx'] = F, M, b; return D['_ctx']

def tstat(x, t, h):
    g = pd.Series(x - x.mean()).groupby(t // max(h, 5)).sum(); return x.mean() / (np.sqrt((g ** 2).sum()) / len(x))
def ev(D, sig, name, hs=(1, 3, 5, 10, 20, 40), split=True, years=True, start='2015-01-01'):
    F, M, b = ctx(D); t0 = D['dates'].searchsorted(pd.Timestamp(start)); s = sig & D['E']; s[:t0] = False; yr = D['dates'].year.values; rows = []
    for lab, bs in [('all<50M', (0, 1, 2))] + ([(BK[i][0], (i,)) for i in range(4)] if split else []):
        t, j = np.where(s & np.isin(b, bs)); r = dict(sig=name, liq=lab, n=len(t))
        if len(t) < 20: rows.append(r); continue
        for h in hs:
            f, m = F[h][t, j], M[h][t, j]; k = np.isfinite(f); f, m, tt = f[k].astype(float), m[k], t[k]; x = f - m; r[f'g{h}'] = round(1e4 * f.mean()); r[f'x{h}'] = round(1e4 * x.mean()); r[f't{h}'] = round(tstat(x, tt, h), 1)
        if years: f = F[5][t, j] - M[5][t, j]; r['x5 by year'] = ' '.join(str(round(1e4 * np.nanmean(f[yr[t] == y]))) if (yr[t] == y).any() else '-' for y in range(2015, 2021))
        rows.append(r)
    return pd.DataFrame(rows)

def ev_day(D, sig, name, entry='p1000', hs=('c0', 'o1', 'c1', 'c3', 'c5', 'c10', 'c20'), split=True, start='2015-01-01', E=None):
    """same-day entry at a clock price (signal may use only o/pre/clock prices of day t and row t-1). exits: cN = close of day t+N, oN = open of day t+N"""
    T, N = D['c'].shape; en = D[entry]; Ey = np.vstack([np.zeros((1, N), bool), D['E'][:-1]]); a = lag(np.asarray(D['adv'])); t0 = D['dates'].searchsorted(pd.Timestamp(start)); yr = D['dates'].year.values
    s = sig & Ey & np.isfinite(en); s[:t0] = False; W = {}
    for h in hs:
        n = int(h[1:]); i = np.arange(T) + n; ok = i < T; x = np.full((T, N), np.nan); p = np.where(np.isfinite(D['o']), D['o'], D['ff']) if h[0] == 'o' else D['ff']; x[ok] = p[i[ok]]; dead = i[:, None] > D['lastidx'][None, :]; f = np.where(dead, x * (1 - D['haircut'][None, :]), x) / en - 1; W[h] = f
    rows = []
    for lab, lo, hi in ([('all<50M', 1e6, 5e7)] + (BK if split else [])):
        u = Ey & (a >= lo) & (a < hi); t, j = np.where(s & u); r = dict(sig=name, liq=lab, n=len(t))
        if len(t) < 20: rows.append(r); continue
        for h in hs:
            f = W[h][t, j]; m = np.nanmean(np.where(u, W[h], np.nan), axis=1)[t]; k = np.isfinite(f); f, m = f[k], m[k]; r[f'g_{h}'] = round(1e4 * f.mean()); r[f't_{h}'] = round(tstat(f - m, t[k], int(h[1:])), 1)
        f = W['c5'][t, j] - np.nanmean(np.where(u, W['c5'], np.nan), axis=1)[t]; r['x_c5 by year'] = ' '.join(str(round(1e4 * np.nanmean(f[yr[t] == y]))) if (yr[t] == y).any() else '-' for y in range(2015, 2021)); rows.append(r)
    return pd.DataFrame(rows)

# ------------------------------------------------ signals (value at row t = known after the close of t, except EP10 = known at 10:00 of t)
def feats(D):
    if 'f' in D: return D['f']
    c, o, h, l, v, pc, ff = [D[k] for k in ('c', 'o', 'h', 'l', 'v', 'pc', 'ff')]; f = {}; v50 = lag(roll(v, 50, 'mean')); f['vr'] = v / v50; f['pvr'] = np.nan_to_num(D['pre_v']) / v50; f['gap'] = o / pc - 1; f['r1'] = c / pc - 1; f['hi'] = lag(roll(ff, 252, 'max', 200))
    f['m6'] = ret(D, 126); f['m3'] = ret(D, 63); f['atrp'] = D['atr'] / c; f['age'] = np.cumsum(np.isfinite(c), 0); f['ath'] = lag(np.maximum.accumulate(np.nan_to_num(ff), axis=0)); f['cl'] = (c - l) / np.where(h > l, h - l, np.nan)
    E = D['E']; spy = D['SPY']; s50 = roll(ff, 50, 'mean'); b = np.nansum(E & (ff > s50), 1) / np.maximum(E.sum(1), 1); f['breadth'] = b
    m1 = np.nanmean(np.where(E, ret(D, 21), np.nan), 1); vs = np.log(spy).diff().rolling(20).std().values
    f['gate'] = {'none': np.ones(len(c), bool), 'spy200': (spy > spy.rolling(200).mean()).values, 'spy50': (spy > spy.rolling(50).mean()).values, 'breadth50': b > .5, 'breadth_up': b > pd.Series(b).rolling(20).mean().values, 'lowvol': vs < pd.Series(vs).rolling(252, min_periods=100).median().values, 'small_up': m1 > 0}
    D['f'] = f; return f
def htf(D, up=.9, depth=.25, bmin=10, bmax=25):
    c, ff = D['c'], D['ff']; pk = ff / roll(ff, 40, 'min', 30) - 1; out = np.zeros(c.shape, bool)
    for b in range(bmin, bmax + 1): top = lag(ff, b); out |= (lag(pk, b) >= up) & (lag(roll(ff, b, 'max', b)) <= top * 1.0001) & (lag(roll(ff, b, 'min', b)) >= top * (1 - depth)) & (c > lag(roll(ff, b, 'max', b)))
    return out
def signal(D, name, **p):
    f = feats(D); c, o, l, ff = D['c'], D['o'], D['l'], D['ff']; g = p.get('gap', .08); vx = p.get('vx', 5)
    if name == 'EP': return (f['gap'] >= g) & (f['vr'] >= vx) & (c > f['hi'])
    if name == 'EP10': return (f['gap'] >= g) & (D['p1000'] > o) & (D['p1000'] > f['hi'])
    if name == 'ATH': return (f['age'] > 500) & (c > f['ath']) & (f['vr'] >= vx)
    if name == 'HI': return (c > f['hi']) & (f['vr'] >= vx)
    if name == 'HTF': return htf(D, p.get('up', .9), p.get('depth', .25))
    if name == 'PB': e = lambda n: pd.DataFrame(ff).ewm(span=n, min_periods=n).mean().values; e10, e20 = e(10), e(20); return (roll(((f['r1'] >= p.get('burst', .2)) & (f['vr'] >= 3)).astype(float), 20, 'max', 20) > 0) & (lag((l > e10).astype(float)) > 0) & (l <= e10) & (c > e20)

# ------------------------------------------------ trades with stops / trails, then K.port
@nb.njit(cache=True)
def _walk(ti, j, pe, ph, atr0, O, H, L, C, ma, last, hc, ff, hold, ks, kt, tgt, T, xc):
    """returns t_out, px_out, ph_out, why. xc: the time exit is sold in the closing print of the last day (known in advance) instead of the next open. Stop level known from the previous close; checked against the whole entry-day range (conservative for 10:00 entries). ma: exit at next open after a close below it. why: 1 stop/trail 2 target 3 ma 4 time 5 vanished 6 end of data 7 time exit at the close"""
    n = len(ti); to = np.zeros(n, np.int64); po = np.zeros(n); pho = np.zeros(n, np.int64); wy = np.zeros(n, np.int64)
    for i in range(n):
        q = j[i]; hi = pe[i]; s = pe[i] - ks * atr0[i] if ks > 0 else -1.; pend = 0; t = ti[i]; cnt = 0; done = False
        if kt > 0: s = max(s, hi - kt * atr0[i])
        while t < T:
            if t > last[q]: to[i] = t; po[i] = ff[last[q], q] * (1 - hc[q]); pho[i] = 0; wy[i] = 5; done = True; break
            o = O[t, q]
            if t > ti[i] and pend > 0 and not np.isnan(o): to[i] = t; po[i] = o; pho[i] = 0; wy[i] = pend; done = True; break
            if np.isnan(C[t, q]): t += 1; continue
            if s > 0 and L[t, q] <= s and (t > ti[i] or ph[i] == 0): to[i] = t; po[i] = min(o, s) if t > ti[i] else s; pho[i] = 0; wy[i] = 1; done = True; break
            if tgt > 0 and t > ti[i] and H[t, q] >= pe[i] * (1 + tgt) * 1.003: to[i] = t; po[i] = max(o, pe[i] * (1 + tgt)); pho[i] = 0; wy[i] = 2; done = True; break
            hi = max(hi, C[t, q]); cnt += 1
            if kt > 0: s = max(s, hi - kt * atr0[i])
            if not np.isnan(ma[t, q]) and C[t, q] < ma[t, q] and cnt >= 2: pend = 3
            if cnt >= hold and xc and (t > ti[i] or ph[i] == 0): to[i] = t; po[i] = C[t, q]; pho[i] = 1; wy[i] = 7; done = True; break
            if cnt >= hold: pend = 4
            t += 1
        if not done: to[i] = T - 1; po[i] = ff[T - 1, q]; pho[i] = 1; wy[i] = 6
    return to, po, pho, wy

def cost_at(D, t, j, kind, level, notional):
    """same formula as kit.cost_mats, evaluated only at the trades"""
    if '_vol' not in D: D['_vol'] = pd.DataFrame(np.log(D['c'] / D['pc'])).rolling(20, min_periods=10).std().values
    b = level == 'base'; px, adv, mc = [np.asarray(D[k])[t, j].astype(float) for k in ('raw_c', 'adv', 'mc')]; adv = np.maximum(adv, 1e5); h = K.hs(px, adv, mc, level); c = K.I.commission(px, notional, level); im = (.5 if b else .25) * np.nan_to_num(D['_vol'][t, j], nan=.03) * np.sqrt(notional / adv)
    return np.nan_to_num({'open': h * (2 if b else 1.5) + im + c, 'close': h * (1. if b else .7) + im + c, 'stop': h * (3 if b else 1.5) + im + c, 'limit': c}[kind], nan=.01)

def trades(D, sig, score, entry='open', hold=10, ks=0., kt=0., ma=0, tgt=0., lo=1e6, hi=5e7, xc=False):
    """entry 'open': signal row t, buy the open of t+1. 'p1000'/'p1550'/'p0935': signal and buy on row t (eligibility from t-1)."""
    T, N = D['c'].shape; a = np.asarray(D['adv'])
    if entry == 'open': t, j = np.where(sig & D['E'] & (a >= lo) & (a < hi)); k = t + 1 < T; t, j = t[k], j[k]; ti = t + 1; pe = D['o'][ti, j]; ph = np.zeros(len(t), 'int64'); at = D['atr'][t, j]
    else: t, j = np.where(sig[1:] & D['E'][:-1] & (a[:-1] >= lo) & (a[:-1] < hi)); ti = t + 1; pe = D[entry][ti, j]; ph = np.full(len(t), int(entry == 'p1550'), 'int64'); at = D['atr'][t, j]
    sc = (score[t, j] if entry == 'open' else score[ti, j]).astype(float); k = np.isfinite(pe) & np.isfinite(at) & (pe > 0) & (ti <= D['lastidx'][j]) & np.isfinite(sc); ti, j, pe, ph, at, sc = [z[k] for z in (ti, j, pe, ph, at, sc)]
    if '_ma' not in D: D['_ma'] = {0: np.full((T, N), np.nan)}
    if ma not in D['_ma']: D['_ma'][ma] = pd.DataFrame(D['ff']).ewm(span=ma, min_periods=ma).mean().values
    to, po, pho, wy = _walk(ti, j, pe, ph, at, D['o'], D['h'], D['l'], D['c'], D['_ma'][ma], np.asarray(D['lastidx']).astype('int64'), np.asarray(D['haircut']).astype(float), D['ff'], hold, ks, kt, tgt, T, xc)
    return pd.DataFrame(dict(t_in=ti, j=j, t_out=to, px_in=pe, px_out=po, ph_in=ph, ph_out=pho, why=wy, score=sc, ent=entry))
def price(D, tr, k, level='base'):
    n = 5e4 / k; tr = tr.copy(); e = tr.ent.iloc[0] if len(tr) else 'open'; t, j = tr.t_in.values, tr.j.values; tr['c_in'] = cost_at(D, t, j, 'close' if e == 'p1550' else 'open', level, n); to = np.minimum(tr.t_out.values, np.minimum(np.asarray(D['lastidx'])[j], len(D['dates']) - 1).astype(int)); w = tr.why.values
    tr['c_out'] = np.select([w == 1, w == 2, w == 7, w >= 5], [cost_at(D, to, j, 'stop', level, n), cost_at(D, to, j, 'limit', level, n), cost_at(D, to, j, 'close', level, n), 0.], cost_at(D, to, j, 'open', level, n)); return tr
def run(D, tr, k, level='base', mult=1.0, **kw): return K.port(D, price(D, tr, k, level), K=k, mult=mult, **kw)
def conc(q, r):
    """share of the result owed to the best trades, days and names (trades are re-weighted by their own account contribution)"""
    d5 = r.sort_values(ascending=False).index[:5]; x = r.copy(); x[d5] = 0.; return 100 * np.expm1(np.log1p(x).mean())
def log(name, par, res, **more):
    s = res['s']; row = dict(name=name, par=json.dumps(par, sort_keys=True), day_net=round(s['day_net'], 4), DD=round(s['DD'], 1), sharpe=round(s['sharpe'], 2), trades=s['trades'], win=round(s['win'], 1), gross_bp=round(s['gross_bp'], 1), net_bp=round(s['net_bp'], 1), expo=round(s['expo'], 3), by_year=json.dumps(s['by_year']), **more); new = not os.path.exists(OUT)
    with open(OUT, 'a', newline='') as fh: w = csv.DictWriter(fh, list(row)); (w.writeheader() if new else None); w.writerow(row)
    return row

def brk(D, day=.08, atr=.035, lv='ath', px='p1550', dead=True):
    """the family's main rule: at 15:50 the price is above every close of the stock's history in the panel (at least 500 sessions), up >= `day` on the previous close, and the 20-day ATR of YESTERDAY was >= `atr` of the price. dead: skip takeover-like names (gap >= 15% and 10:00..15:50 drift under 1.5%: price pinned to a bid)"""
    f = feats(D); p = D[px]; L = {'ath': np.where(f['age'] > 500, f['ath'], np.inf), '52w': f['hi']}.get(lv) if isinstance(lv, str) else lv; s = (p > L) & (p / D['pc'] - 1 >= day) & (lag(f['atrp']) >= atr)
    return s & ~((f['gap'] >= .15) & (np.abs(p / D['p1000'] - 1) < .015)) if dead else s

# ------------------------------------------------ candidate rules
def two_clock(D, day10=.08, day15=.10, atr=.035, hold=10, lo=5e6, hi=2e8, gap_max=.15, lv='ath', extra=None):
    """list of (trades, priority): buy at 10:00 if already a new high and up >= day10 with an opening gap < gap_max, else at 15:50 if up >= day15"""
    a1 = lag(feats(D)['atrp']); f = feats(D); s10 = brk(D, day10, atr, lv, 'p1000', dead=False) & (f['gap'] < gap_max); s15 = brk(D, day15, atr, lv); kw = dict(lo=lo, hi=hi, hold=hold, xc=True, **(extra or {}))
    return [(trades(D, s10, a1, entry='p1000', **kw), 1), (trades(D, s15, a1, entry='p1550', **kw), 0)]
def book(D, parts, k=2, w=None, level='base', mult=1.0, drop=None, **kw):
    w = w or 1 / k; x = pd.concat([price(D, t, 1 / w, level).assign(score=t.score.values + 10 * p) for t, p in parts if len(t)], ignore_index=True); x['w'] = w
    if drop is not None: x = x[~x.j.isin(drop)]
    return K.port(D, x, K=k, mult=mult, **kw)

def pyramid(D, parts, k=2, w=.5, up=.05, wait=1, level='base', only_last=3):
    """add a second lot of the SAME stock at the open after the close is >= up above the entry (>= wait sessions held, first `only_last` sessions), sold together with the first lot. Paid from settled cash only (no leverage). Virtual columns j+N hold the added lots."""
    T, N = D['c'].shape; X = {q: np.concatenate([np.asarray(D[q])] * 2, axis=-1) for q in ('c', 'adv', 'lastidx', 'haircut')}; X['dates'] = D['dates']; X['meta'] = pd.concat([D['meta'], D['meta'].assign(ticker=D['meta'].ticker + '+')], ignore_index=True); L = []
    for t, p in parts:
        x = price(D, t, 1 / w, level).assign(score=t.score.values + 10 * p + 5); L.append(x); c = D['c']
        for q in range(only_last, wait - 1, -1):                                       # q = sessions after entry whose close triggers; earliest wins
            i = x.t_in.values + q; ok = (i + 1 < x.t_out.values) & (i + 1 < T); y = x[ok].copy(); i = i[ok]; j = y.j.values; trig = c[i, j] >= y.px_in.values * (1 + up)
            for e in range(wait, q): trig &= ~(c[y.t_in.values + e, j] >= y.px_in.values * (1 + up))
            y = y[trig]; i = i[trig]; j = j[trig]
            if len(y): y['t_in'] = i + 1; y['px_in'] = D['o'][i + 1, j]; y['ph_in'] = 0; y['c_in'] = cost_at(D, i + 1, j, 'open', level, 5e4 * w); y['score'] -= 5; y['j'] = j + N; L.append(y[np.isfinite(y.px_in)])
    x = pd.concat(L, ignore_index=True); x['w'] = w; return K.port(X, x, K=k)

def rules(D):
    """the reported rules -> dict name: (parts, slots K, weight or None, volatility target or None)"""
    f = feats(D); at = f['atrp']; a1 = lag(at); kw = dict(lo=5e6, hi=2e8, xc=True); two = two_clock(D)
    return {'two_clock_k2': (two, 2, .5, None), 'two_clock_k3': (two, 3, 1 / 3, None), 'two_clock_volsize': (two, 3, None, .03), 'close_1550_k2': ([(trades(D, brk(D, .10, .035), a1, entry='p1550', hold=10, **kw), 0)], 2, .5, None), 'ath_vol5_nextopen': ([(trades(D, signal(D, 'ATH', vx=5) & (at >= .04), at, entry='open', hold=20, lo=5e6, hi=5e7, xc=True), 0)], 2, .5, None)}
def play(D, rule, level='base', mult=1.0, drop=None):
    parts, k, w, tv = rule; x = pd.concat([price(D, t, k if w is None else 1 / w, level).assign(score=t.score.values + 10 * p, w=w or np.minimum(1., tv / t.score.values)) for t, p in parts if len(t)], ignore_index=True)
    if drop is not None: x = x[~x.j.isin(drop)]
    return K.port(D, x, K=k, mult=mult)
def final():
    D = data(); d = D['dates']; tk = D['meta'].ticker.values; nm = D['meta'].name.values; rows = []
    for name, ru in rules(D).items():
        b = play(D, ru); o = play(D, ru, 'opt'); x2 = play(D, ru, mult=2.); q = b['tr']; r = b['r']; r.name = 'r'; r.to_frame().to_parquet(f'{WORK}/r_{name}.parquet'); s = b['s']; best = q.groupby('j').pnl.sum().sort_values(ascending=False).index[:5]; xs = play(D, ru, drop=best)['s']['day_net']; xd = conc(q, r)
        for lab, z in (('base', b), ('opt', o), ('x2', x2)): log('FINAL', dict(rule=name, cost=lab), z)
        c = np.log1p(q.w * q.net).sort_values(ascending=False); g = np.random.default_rng(0); lr = np.log1p(r.values); n = len(lr); bl = 20; bs = np.array([lr[(g.integers(0, n - bl, n // bl)[:, None] + np.arange(bl)).ravel()].mean() for _ in range(5000)]); lo, hi = 100 * np.expm1(np.quantile(bs, [.05, .95]))
        per = np.sort(q.net.values)[::-1]; ts = q.net.mean() / q.net.std() * len(q) ** .5
        print(f"\n== {name}: base {s['day_net']:.4f} opt {o['s']['day_net']:.4f} x2 {x2['s']['day_net']:.4f} DD {s['DD']:.1f} CAGR {s['CAGR']:.1f} sharpe {s['sharpe']:.2f} n {s['trades']} win {s['win']:.0f} gross {s['gross_bp']:.0f} net {s['net_bp']:.0f} expo {s['expo']:.3f} | ex best 5 days {xd:.4f} ex best 5 stocks {xs:.4f} | 90% block bootstrap {lo:.3f}..{hi:.3f} | trade t {ts:.2f}, median net {1e4*np.median(per):.0f} bp, top-5 trades = {100*c.iloc[:5].sum()/c.sum():.0f}% of the log growth, top-10 {100*c.iloc[:10].sum()/c.sum():.0f}%\n   years {s['by_year']} first trade {d[int(q.t_in.min())].date()}")
        z = q.assign(day=d[q.t_in.astype(int)].date, out=d[q.t_exit.astype(int)].date, nm=[str(nm[int(j)])[:26] for j in q.j], raw=[float(D['raw_c'][int(t), int(j)]) for t, j in zip(q.t_in, q.j)], adv=[round(float(D['adv'][int(t) - 1, int(j)]) / 1e6, 1) for t, j in zip(q.t_in, q.j)]).sort_values('pnl', ascending=False); cols = ['ticker', 'nm', 'day', 'out', 'ent', 'raw', 'adv', 'gross', 'net', 'why', 'pnl']; print(z[cols].head(10).round(3).to_string()); print(z[cols].tail(4).round(3).to_string())
if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'final': import warnings; warnings.filterwarnings('ignore'); final()
