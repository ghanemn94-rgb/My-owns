"""Family small_reversal: short-term losers / dip buying in halal names, mostly $1M-$20M a day. Design data only (<= 2020-12-31).
usage: python3 halal_quant/deep/small_reversal.py best   prints every number of the three final rules and saves their daily returns; all portfolio cells tried are in results/deep/small_reversal.csv"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('NUMBA_NUM_THREADS', '1')
import kit as K, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
OUT = f'{os.path.dirname(HERE)}/results/deep'; os.makedirs(OUT, exist_ok=True); WK = f'{K.S}/work/deep_small_reversal'; os.makedirs(WK, exist_ok=True)
B = [(1e6, 3e6), (3e6, 1e7), (1e7, 2e7), (2e7, 1e8), (1e8, 1e15)]; BN = ['1-3M', '3-10M', '10-20M', '20-100M', '>100M']
f4 = lambda a: np.asarray(a, 'float32')
def lag(a, n=1): o = np.full(a.shape, np.nan, 'float32'); o[n:] = a[:-n]; return o
def feats(D):
    """causal features, row t = known after the close of t"""
    F = {}; c = f4(D['c']); el = np.asarray(D['elig']); T, N = c.shape; F['el'] = el
    ff = pd.DataFrame(c).ffill(limit=5).values.astype('float32'); F['ff'] = ff; adv = f4(D['adv']); F['adv'] = adv
    F['bk'] = np.where(el, np.select([(adv >= a) & (adv < b) for a, b in B], range(5), -1), -1).astype('int8')
    for n in (1, 2, 3, 5, 10, 21, 63, 126): x = np.full_like(c, np.nan); x[n:] = ff[n:] / ff[:-n] - 1; F[f'r{n}'] = x
    v = f4(D['v']); mv = pd.DataFrame(v).rolling(20, min_periods=10).mean().shift(1).values; F['rv'] = (v / mv).astype('float32')
    F['vol'] = pd.DataFrame(np.log(ff)).diff().rolling(20, min_periods=15).std().values.astype('float32')
    F['vol0'] = lag(F['vol'], 1); F['gap'] = (f4(D['o']) / f4(D['pc']) - 1).astype('float32')
    h, l = f4(D['h']), f4(D['l']); F['clv'] = ((c - l) / np.maximum(h - l, 1e-9)).astype('float32')
    sic = D['meta'].sic.fillna(0).values.astype(int) // 100; F['sic2'] = sic
    # market- and industry-adjusted returns: minus equal-weight mean of eligible names, minus sic2 mean when >= 5 names
    for n in (1, 3, 5, 21):
        x = np.where(el, F[f'r{n}'], np.nan); x = np.clip(x, -.5, .5); mk = np.nanmean(x, 1, keepdims=True); a = F[f'r{n}'] - mk; g = np.zeros_like(x)
        for s in np.unique(sic):
            k = sic == s; q = x[:, k]; cnt = np.isfinite(q).sum(1); m = np.where(cnt >= 5, np.nansum(q, 1) / np.maximum(cnt, 1), mk[:, 0]); g[:, k] = m[:, None]
        F[f'm{n}'] = a.astype('float32'); F[f'i{n}'] = (F[f'r{n}'] - g).astype('float32')
    s = D['SPY'].values; F['spyvol'] = pd.Series(np.log(s)).diff().rolling(20).std().values * 252 ** .5; F['spyr'] = pd.Series(s).pct_change().values; F['spy5'] = pd.Series(s).pct_change(5).values; F['up'] = (s > pd.Series(s).rolling(200).mean().values)
    # filing (10-K/10-Q) accepted on day t or t-1
    f = pd.read_parquet(f'{K.PANEL}/filings.parquet', columns=['cik', 'accepted']); f = f[f.accepted <= K.END]; a = pd.to_datetime(f.accepted); eff = a.where(a.dt.hour < 16, a + pd.Timedelta('1D')).dt.normalize(); t = D['dates'].searchsorted(eff); m = np.zeros((T, N), bool); cols = {}
    for j, k in enumerate(D['meta'].cik.values): cols.setdefault(int(k), []).append(j)
    for ti, k in zip(t, f.cik.values):
        if ti < T:
            for j in cols.get(int(k), ()): m[ti, j] = True
    F['fil3'] = m | np.vstack([np.zeros((1, N), bool), m[:-1]]) | np.vstack([np.zeros((2, N), bool), m[:-2]]); return F
def fwd(D):
    """price paths used for exits: close filled forward after the last print with the delisting haircut"""
    c = f4(D['c']); ff = pd.DataFrame(c).ffill().values.astype('float32'); last = D['lastidx']; T = len(c); r = np.arange(T)[:, None] > last[None]; return np.where(r, ff * (1 - D['haircut'][None]).astype('float32'), ff).astype('float32')
def lead(a, n): o = np.full(a.shape, np.nan, 'float32'); o[:-n] = a[n:]; return o
def cl_t(x, d, block=1):
    """mean and t-stat clustered by day (or by block of days when windows overlap)"""
    b = d // block; g = pd.DataFrame(dict(b=b, x=x)).groupby('b').x.agg(['sum', 'size']); m = x.mean(); e = g['sum'] - g['size'] * m; return m, m / (np.sqrt((e ** 2).sum()) / len(x) + 1e-12)
# ------------------------------------------------ dip-limit candidates and portfolio cells
class Ctx:
    """everything lagged: row t of the l_* arrays is what was known at the close of t-1; o/pc of day t is known at 09:30"""
    def __init__(s, D=None):
        s.D = D = D or K.load(); s.F = F = feats(D); s.P = fwd(D); s.o, s.l, s.h, s.c, s.pc = [f4(D[k]) for k in ('o', 'l', 'h', 'c', 'pc')]; s.T, s.N = s.o.shape; s.yr = D['dates'].year.values
        s.e1 = np.vstack([np.zeros((1, s.N), bool), F['el'][:-1]]) & np.isfinite(s.o); s.bk1 = np.vstack([np.full((1, s.N), -1, 'int8'), F['bk'][:-1]]); s.L = {k: lag(F[k].astype('float32')) for k in ('r1', 'r2', 'r3', 'r5', 'r10', 'r21', 'r63', 'r126', 'vol', 'rv', 'adv', 'fil3', 'clv')}
        s.gap = s.o / s.pc - 1; s.sv = np.r_[np.nan, F['spyvol'][:-1]]; s.up = np.r_[False, F['up'][:-1]]; s.pen = f4(K.cost_mats(D, 'base', 1e4)['pen']); s.px1 = lag(f4(D['raw_c']))
    def cost(s, level, notional): m = K.cost_mats(s.D, level, notional); return m['open'], m['limit'], m['close']
    def dip(s, cond, x, hold, Ks, level='base', mode='strict', rank=None, lo=0, hi=4, exit='close', seed=0, start='2015-01-01', end='2020-12-31', mult=1.0, ntop=20, day=None, mingap=-1., w=None, ref='pc', atr=None, tgt=None, stop=None):
        """buy limit x below the prior close (ref='pc') or the open (ref='o'), placed just after 09:30 on names that opened above the limit; sold `hold` sessions later (0 = same day) at the closing print.
        strict: the top names by `rank` get resting orders, each reserves a slot and cash whether or not it fills. touch: the order is sent only when the price reaches the limit; which touches come first is unknown, so names that opened closest to their limit go first ('touch', conservative) or random ('rand')"""
        B0 = s.pc if ref == 'pc' else s.o; lim = B0 * (1 - x) if atr is None else B0 - atr * lag(f4(s.D['atr'])); m = cond & s.e1 & (s.bk1 >= lo) & (s.bk1 <= hi) & (s.o > lim) & (s.gap > mingap) & np.isfinite(lim)
        if day is not None: m &= day[:, None]
        f = m & (s.l <= lim - s.pen); rk = s.L['vol'] if rank is None else rank
        if mode != 'strict': m = f
        t, j = np.where(m); fill = f[t, j]
        sc = rk[t, j] if mode == 'strict' else (-(s.o[t, j] / lim[t, j]) if mode == 'touch' else np.random.default_rng(seed).random(len(t))); sc = np.nan_to_num(sc, nan=-1e9)
        X = pd.DataFrame(dict(t_in=t, j=j, fill=fill, score=sc, px_in=lim[t, j].astype(float)))
        if mode == 'strict': X = X.sort_values(['t_in', 'score'], ascending=[True, False]); X = X[X.groupby('t_in').cumcount() < ntop]
        if exit == 'close': X['t_out'] = np.minimum(X.t_in + hold, s.T - 1); X['px_out'] = s.P[X.t_out, X.j].astype(float); X['ph_out'] = 1
        else: X['t_out'] = np.minimum(X.t_in + hold, s.T - 1); oo = s.o[X.t_out, X.j]; X['px_out'] = np.where(np.isfinite(oo), oo, s.P[X.t_out, X.j]).astype(float); X['ph_out'] = 0
        co, cl, cc = s.cost(level, 5e4 / Ks); X['c_in'] = cl[X.t_in, X.j]; X['c_out'] = (cc if exit == 'close' else co)[X.t_out, X.j]; X['ph_in'] = 0
        if tgt or stop: to, po, ph, cx, w_ = path_exit(s, X.t_in.values, X.j.values, X.px_in.values, hold, tgt, stop, level, 5e4 / Ks); X['t_out'] = to; X['px_out'] = po; X['ph_out'] = ph; X['c_out'] = cx; X['why'] = w_
        if w: X['w'] = w
        r = K.port(s.D, X, K=Ks, start=start, end=end, mult=mult); r['X'] = X; return r
LOG = f'{OUT}/small_reversal.csv'
def logcells(rows):
    x = pd.DataFrame(rows); old = pd.read_csv(LOG) if os.path.exists(LOG) else pd.DataFrame(); pd.concat([old, x], ignore_index=True).to_csv(LOG, index=False)
def row(tag, r, **kw): s = r['s']; return dict(tag=tag, **kw, **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items() if k != 'by_year'}, **{f'y{y}': v for y, v in s['by_year'].items()})
def conds(s): L = s.L; return {'r63<-.3': L['r63'] < -.3, 'r63<-.4': L['r63'] < -.4, 'r21<-.25': L['r21'] < -.25, 'r5<-.15': L['r5'] < -.15, 'r3<-.1': L['r3'] < -.1, 'r1<-.08': L['r1'] < -.08, 'r63<-.3|r3<-.1': (L['r63'] < -.3) | (L['r3'] < -.1), 'any': np.ones_like(s.e1)}
def breadth(s, n='r63', th=-.3): return np.r_[np.nan, np.nanmean(np.where(s.F['el'], s.F[n] < th, np.nan), 1)[:-1]]                     # share of eligible names down > 30% in 63 days, known at the prior close
def mkt(s, cond, rank, hold, Ks, level='base', lo=0, hi=4, day=None, start='2015-01-01', end='2020-12-31', mult=1.0, ntop=20, exit='close', xday=None, minpx=0.):
    """buy at the open of day t the top names by `rank` (known at the close of t-1); sell `hold` sessions later at the closing print, or, with xday (bool per day, known at that open), at the first open with xday true if earlier"""
    m = cond & s.e1 & (s.bk1 >= lo) & (s.bk1 <= hi) & (s.px1 >= minpx)
    if day is not None: m &= day[:, None]
    t, j = np.where(m); sc = np.nan_to_num(rank[t, j], nan=-1e9); X = pd.DataFrame(dict(t_in=t, j=j, score=sc, px_in=s.o[t, j].astype(float))).sort_values(['t_in', 'score'], ascending=[True, False]); X = X[X.groupby('t_in').cumcount() < ntop]
    X['t_out'] = np.minimum(X.t_in + hold, s.T - 1); X['ph_out'] = 1; X['px_out'] = s.P[X.t_out, X.j].astype(float); co, cl, cc = s.cost(level, 5e4 / Ks); X['c_in'] = co[X.t_in, X.j]; X['c_out'] = cc[X.t_out, X.j]
    if xday is not None:
        nx = np.full(s.T, s.T - 1); q = s.T - 1
        for i in range(s.T - 1, -1, -1): nx[i] = q; q = i if xday[i] else q                                                                  # first later day with xday true
        e = nx[X.t_in]; k = (e < X.t_out.values) & np.isfinite(s.o[e, X.j]); X.loc[k, 't_out'] = e[k]; X.loc[k, 'ph_out'] = 0; X.loc[k, 'px_out'] = s.o[e[k], X.j[k]].astype(float); X.loc[k, 'c_out'] = co[e[k], X.j[k]]
    r = K.port(s.D, X, K=Ks, start=start, end=end, mult=mult); r['X'] = X; return r
def path_exit(s, t, j, px, hold, tgt=None, stop=None, level='base', notional=1.5e4, day0stop=False):
    """exit of long trades entered on row t at px: sell limit at px*(1+tgt) from the NEXT session on (needs a trade-through), stop at px*(1-stop) from the next session (checked first, filled at min(open, stop)), else the closing print of t+hold.
    returns t_out, px_out, ph_out, c_out, why (0 time, 1 stop, 2 target)"""
    co, cl, cc = s.cost(level, notional); st = K.cost_mats(s.D, level, notional)['stop']; n = len(t); T = s.T; to = np.minimum(t + hold, T - 1); po = s.P[to, j].astype(float); ph = np.ones(n, int); cx = cc[to, j].astype(float); why = np.zeros(n, int); live = np.ones(n, bool)
    for q in range(1, hold + 1):
        u = np.minimum(t + q, T - 1); ok = live & (t + q <= T - 1) & np.isfinite(s.o[u, j])
        if stop is not None:
            k = ok & (s.l[u, j] <= px * (1 - stop)); to[k] = u[k]; po[k] = np.minimum(s.o[u, j], px * (1 - stop))[k]; ph[k] = 0; cx[k] = st[u, j][k]; why[k] = 1; live &= ~k; ok &= ~k
        if tgt is not None:
            g = px * (1 + tgt); k = ok & (s.h[u, j] >= g + s.pen[u, j]); to[k] = u[k]; po[k] = np.maximum(s.o[u, j], g)[k]; ph[k] = 0; cx[k] = np.where(s.o[u, j] >= g, co[u, j], cl[u, j])[k]; why[k] = 2; live &= ~k
    return to, po, ph, np.nan_to_num(cx, nan=.01), why
def seen5(s):
    """causal version of the panel's own entry rule (04_build_panel.py keeps a company only if its 20-day median dollar volume reached $5M at ANY time up to the end of the panel, which peeks ahead for names that are still small): true once it has happened by the prior close"""
    m = pd.DataFrame(f4(s.D['dv'])).rolling(20, min_periods=10).median().values; return lag(np.fmax.accumulate(np.nan_to_num(m), 0).astype('float32')) >= 5e6
def close_buy(s, cond, x, hold, Ks, rank=None, level='base', lo=0, hi=4, tgt=None, stop=None, start='2015-01-01', end='2020-12-31', mult=1.0, w=None, px='p1550'):
    """at 15:50 of day t, names whose 15:50 price is x or more below the prior close: buy at the close (filled at the 15:50 price, or at the closing print with px='c'), ranked by `rank` (default: highest 20-day volatility), sell limit +tgt from the next session, else the closing print `hold` sessions later"""
    p = f4(s.D['p1550']); m = cond & s.e1 & (s.bk1 >= lo) & (s.bk1 <= hi) & np.isfinite(p) & (p / s.pc - 1 < -x); t, j = np.where(m); rk = s.L['vol'] if rank is None else rank; X = pd.DataFrame(dict(t_in=t, j=j, score=np.nan_to_num(rk[t, j], nan=-1e9), px_in=(p if px == 'p1550' else s.P)[t, j].astype(float)))
    X = X[X.t_in < s.T - 1]; t, j = X.t_in.values, X.j.values; co, cl, cc = s.cost(level, 5e4 / Ks); to, po, ph, cx, w_ = path_exit(s, t, j, X.px_in.values, hold, tgt, stop, level, 5e4 / Ks)
    X['t_out'], X['px_out'], X['ph_out'], X['c_in'], X['c_out'], X['ph_in'], X['why'] = to, po, ph, cc[t, j], cx, 1, w_
    if w: X['w'] = w
    r = K.port(s.D, X, K=Ks, start=start, end=end, mult=mult); r['X'] = X; return r
def ddn(s, n): return s.pc / lag(pd.DataFrame(s.F['ff']).rolling(n, min_periods=min(n, 40)).max().values.astype('float32')) - 1       # prior close versus the highest close of the last n sessions
WRONG = ('TYG', 'NORD', 'MONT')                                                                                                           # tickers linked to a different company in the panel (TYG is a leveraged closed-end fund)
def good(s): return ~s.D['meta'].ticker.isin(WRONG).values[None]
def setA(s, v=.05, a=-.3, b=-.2): return (s.L['vol'] > v) & ((s.L['r63'] < a) | (s.L['r10'] < b)) & seen5(s) & good(s)               # crashed and volatile
# ------------------------------------------------ final rules: python3 deep/small_reversal.py best
def r_touch(s, C=None, **k): return s.dip(setA(s) if C is None else C, .10, k.pop('hold', 21), k.pop('Ks', 3), **{**dict(mode='touch', tgt=.2), **k})
def r_close(s, C=None, **k): return close_buy(s, setA(s) if C is None else C, k.pop('x', .08), k.pop('hold', 21), k.pop('Ks', 3), **{**dict(tgt=.2), **k})
def r_strict(s, C=None, **k): return s.dip(setA(s, b=-9.) if C is None else C, .10, k.pop('hold', 10), k.pop('Ks', 2), **{**dict(mode='strict', tgt=.2), **k})
def battery(s, nm, f, C):
    g = lambda r: 1e2 * ((1 + r).prod() ** (1 / len(r)) - 1); b = f(s, C); r, q, S = b['r'], b['tr'], b['s']; r.name = 'r'; p = f'{WK}/r_{nm}.parquet'; r.to_frame().to_parquet(p); d = s.D['dates']; spy = s.D['SPY'].reindex(r.index).pct_change().fillna(0).values; beta = np.cov(r, spy)[0, 1] / spy.var(); o = {}
    o['base'], o['opt'], o['x2'] = S['day_net'], f(s, C, level='opt')['s']['day_net'], f(s, C, mult=2.)['s']['day_net']; o['DD'], o['trades'], o['gross'], o['net'], o['win'], o['expo'] = S['DD'], S['trades'], S['gross_bp'], S['net_bp'], S['win'], S['expo']; print(f'\n=== {nm}', {k: round(float(v), 4) for k, v in o.items()}); print('by year', S['by_year'], '| 2014 alone', round(f(s, C, start='2014-02-01', end='2014-12-31')['s']['day_net'], 3))
    z = r.copy(); z[z.nlargest(5).index] = 0; pn = q.groupby('ticker').pnl.sum().sort_values(ascending=False); C2 = C & ~s.D['meta'].ticker.isin(pn.index[:5]).values[None]; x5 = f(s, C2)['s']; print('without the best 5 days', round(g(z), 4), '| without the best 5 stocks (re-run)', round(x5['day_net'], 4), list(pn.index[:5]))
    m = (d >= '2020-02-20') & (d <= '2020-05-31'); print('no entries 2020-02-20..05-31', round(f(s, C & ~m[:, None])['s']['day_net'], 4), '| 2015-2019 only', round(g(r[:'2019-12-31']), 4), '| beta to SPY', round(beta, 2), 'daily alpha %', round(1e2 * (r.mean() - beta * spy.mean()), 4), 'SPY %/day', round(1e2 * spy.mean(), 4))
    p0 = s.pen; s.pen = p0 * 4; print('needs a 4x deeper trade-through on entry and target', round(f(s, C)['s']['day_net'], 4), end=' | '); s.pen = p0; print('raw price >= $5', round(f(s, C & (s.px1 >= 5))['s']['day_net'], 4), '>= $20M a day', round(f(s, C & (s.bk1 >= 3))['s']['day_net'], 4), '< $20M', round(f(s, C & (s.bk1 <= 2))['s']['day_net'], 4))
    rng = np.random.default_rng(0); a = r.values; n = len(a); bs = np.array([1e2 * np.log1p(a[((rng.integers(0, n, n // 21 + 1)[:, None] + np.arange(21)) % n).ravel()[:n]]).mean() for _ in range(2000)]); print('21-day block bootstrap of the daily mean: 5% / 50% / 95%', np.percentile(bs, [5, 50, 95]).round(3), 'share < 0', (bs < 0).mean())
    q = q.assign(d_in=d[q.t_in.astype(int)], d_out=d[q.t_out.astype(int)], name=s.D['meta'].name.values[q.j.astype(int)]); print('distinct stocks', q.ticker.nunique(), 'entry days', q.t_in.nunique(), 'median holding', (q.t_out - q.t_in).median(), 'median size $', round((q.q * 0 + 1).size and (q.pnl / q.net).median())); print('largest winners by $', '; '.join(f'{a.ticker} {str(a.d_in)[:10]} {1e2 * a.gross:+.0f}%' for a in q.nlargest(10, 'pnl').itertuples())); print('largest losers', '; '.join(f'{a.ticker} {str(a.d_in)[:10]} {1e2 * a.gross:+.0f}%' for a in q.nsmallest(8, 'pnl').itertuples())); q.to_csv(f'{WK}/trades_{nm}.csv', index=False); return o
def stage_best():
    s = Ctx(); A = setA(s); A1 = setA(s, b=-9.); battery(s, 'crash_dip_touch', r_touch, A); battery(s, 'crash_dip_1550', r_close, A); battery(s, 'crash_dip_rest', r_strict, A1)
    v = [r_touch(s, A, mode='rand', seed=i)['s'] for i in range(40)]; a = np.array([x['day_net'] for x in v]); print('\ncrash_dip_touch, 40 random orders among the names touched: mean %.4f min %.4f max %.4f, mean DD %.1f' % (a.mean(), a.min(), a.max(), np.mean([x['DD'] for x in v])))
    rows = []
    for x in (.05, .06, .07, .08, .09, .10, .12, .15):
        for px in ('p1550', 'c'): rows.append(row('best_close_nb', r_close(s, A, x=x, px=px), mode='close_' + px, cond='A', x=x, hold=21, tgt=.2, K=3))
    print(pd.DataFrame(rows)[['mode', 'x', 'day_net', 'DD', 'trades', 'gross_bp', 'net_bp', 'expo'] + [f'y{y}' for y in range(2015, 2021)]].round(3).to_string()); return rows
if __name__ == '__main__' and sys.argv[1:2] == ['best']: stage_best()
