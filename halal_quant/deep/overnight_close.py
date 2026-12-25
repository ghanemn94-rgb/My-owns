"""Overnight and closing-auction trades (family 'overnight_close').
feats(): flat table, one row per halal-eligible (row t-1) stock-day, with everything known at the pre-market bell ('pm' features) or at 15:50 ('cl' features) of day t and the forward returns.
Nothing dated after 2020-12-31 is read (kit design panel)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, kit as K, lib, warnings; warnings.filterwarnings('ignore')
W = '/tmp/claude-0/s/634671056335/scratchpad/work/deep_overnight_close'; RES = '/home/user/My-owns/halal_quant/results/deep/overnight_close.csv'
f4 = lambda x: np.asarray(x, 'float32')
def lag(x, n=1): o = np.full(x.shape, np.nan, 'float32'); o[n:] = x[:-n]; return o
def nxt(x, n): return pd.DataFrame(np.asarray(x)).bfill(limit=10).shift(-n).values                     # first price at or after row t+n (at most 10 rows later)
def rm(x, n, m=None): return pd.DataFrame(x).rolling(n, min_periods=m or int(n * .7)).mean().values
def next_earn(D):
    """days (calendar) to the ESTIMATED next 10-Q/10-K filing date: last year's filing of the same quarter + 364 days, only filings accepted before day t are used. Also days since the last filing."""
    f = pd.read_parquet(f'{K.S}/panel_design/filings.parquet', columns=['cik', 'form', 'accepted']); f = f[f.form.isin(['10-K', '10-Q', '10-KT', '10-QT'])]; f['a'] = pd.to_datetime(f.accepted).dt.normalize(); f = f[f.a <= '2020-12-31']; g = {k: np.sort(v.values.astype('datetime64[D]')) for k, v in f.groupby('cik').a}
    d = D['dates'].values.astype('datetime64[D]'); T, N = D['c'].shape; nx = np.full((T, N), np.nan, 'float32'); ls = np.full((T, N), np.nan, 'float32')
    for j, c in enumerate(D['meta'].cik):
        a = g.get(c)
        if a is None: continue
        i = np.searchsorted(a, d, side='left')                                                       # filings strictly before day t
        ok = i > 0; ls[ok, j] = (d[ok] - a[i[ok] - 1]).astype(int)
        e = a + np.timedelta64(364, 'D'); k = np.searchsorted(e, d, side='left'); ok = (k < len(a)); kk = np.minimum(k, len(a) - 1); ok &= a[kk] < d; nx[ok, j] = (e[kk[ok]] - d[ok]).astype(int)
    return nx, ls
WRONG = ['NORD', 'TYG']                                                                           # price series of an ETF / closed-end fund linked to an unrelated company
def data():
    D = K.load(); bad = D['meta'].ticker.isin(WRONG).values; e = np.array(D['elig']); e[:, bad] = False; D['elig'] = e; o, q, pc = np.array(D['o']), D['p0935'], D['pc']
    m = q / o - 1; g = o / pc - 1; x = (np.abs(m) > .15) & (np.abs(g) > .1) & (np.sign(m) != np.sign(g)); o[x] = q[x]; D['o'] = o; D['nfix'] = int((x & e).sum()); return D  # single off-market opening prints (TECD 2015-03-16, ON 2015-04-06 ...) replaced by the 09:35 price
def build():
    D = data(); print('opens repaired', D['nfix']); c, o, p = [np.array(D[k]) for k in ('c', 'o', 'p1550')]; T, N = c.shape; pc = np.array(D['pc']); d = D['dates']
    E = np.vstack([np.zeros((1, N), bool), np.array(D['elig'])[:-1]]) & np.isfinite(o) & np.isfinite(pc); E[:d.searchsorted(pd.Timestamp('2014-03-01'))] = False; t, j = np.where(E); X = {'t': t.astype('int32'), 'j': j.astype('int32')}
    def put(k, a): X[k] = f4(a[t, j])
    f = pd.DataFrame(c).ffill(limit=5).values; ff = f
    put('adv', lag(D['adv'])); put('mc', lag(D['mc'])); put('px', lag(D['raw_c'])); put('gap', o / pc - 1); put('pre', D['pre_c'] / pc - 1); v20 = lag(pd.DataFrame(np.array(D['v'])).rolling(20, min_periods=10).mean().values); put('prev', D['pre_v'] / v20); del v20
    put('rd', p / pc - 1); put('id', p / o - 1); put('m5', D['p0935'] / o - 1); put('m30', D['p1000'] / o - 1); put('late', p / D['p1000'] - 1)
    for n in (1, 5, 20, 60, 120, 250): x = np.full((T, N), np.nan); x[n:] = ff[n:] / ff[:-n] - 1; put(f'r{n}', lag(x))
    on = f4(o / pc - 1); idr = f4(c / o - 1); put('on1', lag(on)); put('id1', lag(idr))
    for n in (5, 20, 60, 250): put(f'onm{n}', lag(rm(on, n))); put(f'idm{n}', lag(rm(idr, n)))
    put('onhit20', lag(rm(np.where(np.isfinite(on), on > 0, np.nan), 20)))
    lw = np.stack([lag(on, 5 * k) for k in range(1, 5)]); put('onw', np.nanmean(lw, 0)); lw = np.stack([lag(idr, 5 * k) for k in range(1, 5)]); put('idw', np.nanmean(lw, 0)); del lw                # same weekday, last 4 weeks
    dv = np.array(D['dv']); put('vs1', lag(dv) / lag(D['adv'], 2)); put('vs5', lag(rm(dv, 5)) / lag(rm(dv, 60))); del dv
    lr = np.log(c / pc); put('vol20', lag(pd.DataFrame(lr).rolling(20, min_periods=10).std().values)); put('vol60', lag(pd.DataFrame(lr).rolling(60, min_periods=40).std().values)); put('max20', lag(pd.DataFrame(lr).rolling(20, min_periods=10).max().values)); put('onv20', lag(pd.DataFrame(on).rolling(20, min_periods=10).std().values)); del lr
    h, l = np.array(D['h']), np.array(D['l']); hh = lag(pd.DataFrame(h).rolling(250, min_periods=120).max().values); put('hi250', p / hh - 1); put('phi250', pc / hh - 1); ll = lag(pd.DataFrame(l).rolling(250, min_periods=120).min().values); put('lo250', p / ll - 1); h20 = lag(pd.DataFrame(h).rolling(20, min_periods=15).max().values); put('hi20', p / h20 - 1); put('phi20', pc / h20 - 1); del hh, ll, h20
    put('clv1', lag((c - l) / np.maximum(h - l, 1e-9))); put('rng1', lag((h - l) / c)); del h, l
    put('post1', lag(D['post_c'] / c - 1)); nx, ls = next_earn(D); put('dte', nx); put('dsf', ls); del nx, ls
    dd = pd.Series(d); X['dow'] = d.dayofweek.values[t].astype('int8'); X['yr'] = d.year.values[t].astype('int16')
    m = d.to_period('M'); fst = np.zeros(T, int); q = 0
    for i in range(T): q = 0 if i == 0 or m[i] != m[i - 1] else q + 1; fst[i] = q
    nd = pd.Series(1, d).groupby(m).transform('size').values; lft = nd - fst - 1; X['tdm'] = np.where(lft < 5, -(lft + 1), fst)[t].astype('int8')                                # -1 = last session of the month, 0 = first (exchange calendar is known in advance)
    gapd = np.r_[(d[1:] - d[:-1]).days.values, 1]; X['ngap'] = gapd[t].astype('int8')                                                             # calendar days to the next session (3 = weekend, 4 = long weekend; known in advance)
    sp = D['SPY'].values; s1 = np.r_[np.nan, sp[1:] / sp[:-1] - 1]; X['spy1'] = f4(np.r_[np.nan, s1[:-1]])[t]; X['spy5'] = f4(np.r_[[np.nan] * 6, sp[5:-1] / sp[:-6] - 1])[t]
    # forward returns, day t is the entry day
    no1 = nxt(o, 1); X['T_on'] = f4((no1 / c - 1)[t, j]); X['T_on50'] = f4((no1 / p - 1)[t, j]); X['T_oo'] = f4((no1 / o - 1)[t, j])
    for n in (1, 2, 3, 5, 10): x = nxt(c, n); X[f'T_cc{n}'] = f4((x / c - 1)[t, j]); X[f'T_oc{n}'] = f4((x / o - 1)[t, j])
    x = nxt(p, 1); X['T_c50'] = f4((x / c - 1)[t, j]); X['T_co2'] = f4((nxt(o, 2) / c - 1)[t, j]); X['T_c935'] = f4((nxt(D['p0935'], 1) / c - 1)[t, j]); X['T_c10'] = f4((nxt(D['p1000'], 1) / c - 1)[t, j])
    X['T_oc'] = f4((c / o - 1)[t, j]); X['T_o50'] = f4((p / o - 1)[t, j]); X['T_935c'] = f4((c / D['p0935'] - 1)[t, j]); X['T_1000c'] = f4((c / D['p1000'] - 1)[t, j]); X['T_o10'] = f4((D['p1000'] / o - 1)[t, j]); X['lc'] = f4((c / p - 1)[t, j])
    m = K.cost_mats(D, 'base', 1e4); m2 = K.cost_mats(D, 'opt', 1e4)
    for a, q in (('b', m), ('x', m2)): X[f'C_c{a}'] = f4(q['close'][t, j]); X[f'C_o{a}'] = f4(q['open'][t, j]); X[f'C_no{a}'] = f4(nxt(q['open'], 1)[t, j]); X[f'C_nc{a}'] = f4(nxt(q['close'], 1)[t, j])
    os.makedirs(f'{W}/f', exist_ok=True); [np.save(f'{W}/f/{k}.npy', v) for k, v in X.items()]; print(len(t), len(X), 'arrays')
def F(*ks): return {k: np.load(f'{W}/f/{k}.npy', mmap_mode='r') for k in ks}

# ------------------------------------------------ portfolios
_S = {}
def ctx():
    """panel + flat features + forward price tables (first available price at or after a row, at most 10 rows later)"""
    if not _S: _S.update(D=data()); D = _S['D']; _S['c'] = np.array(D['c']); _S['o'] = np.array(D['o']); X = F('t', 'j', 'yr', 'adv', 'mc', 'px', 'vol20', 'pre', 'gap', 'rd', 'id', 'r1', 'r5', 'r250', 'prev', 'post1'); _S.update({k: np.array(v) for k, v in X.items()}); _S['PR'] = pd.Series(np.where(_S['adv'] >= 1e8, np.clip(_S['pre'], -.3, .3), np.nan)).groupby(_S['t']).transform('mean').values; _S['x'] = _S['pre'] - _S['PR']
    return _S
def first(P, t, j, n):
    """row of the first valid price of matrix P at or after row t (n rows ahead at most); -1 if none"""
    T = P.shape[0]; r = np.full(len(t), -1); 
    for k in range(n + 1):
        q = (r < 0) & (t + k < T); r[q] = np.where(np.isfinite(P[t[q] + k, j[q]]), t[q] + k, -1)
    return r
def trades(m, score, h, entry='open', exit='close', level='base', K_=5, w=None):
    """m: boolean over the flat table (signal on row t, entry on row t). entry: open | close | p1550 of day t. exit: close / open of the h-th later session (h=0: the close of the same day)."""
    S = ctx(); D = S['D']; i = np.where(m & np.isfinite(score))[0]; t, j = S['t'][i].astype('int64'), S['j'][i].astype('int64'); C = K.cost_mats(D, level, 5e4 / K_); P = S['c'] if exit == 'close' else S['o']; te = np.minimum(t + h, P.shape[0] - 1); r = first(P, te, j, 60); last = D['lastidx'][j]
    gone = r < 0; r = np.where(gone, np.minimum(last + 1, P.shape[0] - 1), r); E = {'open': S['o'], 'close': S['c'], 'p1550': D['p1550']}[entry]; ko, kc = C['open'], C['close']
    d = pd.DataFrame(dict(t_in=t, j=j, t_out=r, px_in=E[t, j], px_out=np.where(gone, 1e-9, P[r, j]), c_in=(ko if entry == 'open' else kc)[t, j], c_out=np.nan_to_num((kc if exit == 'close' else ko)[r, j], nan=.02), score=score[i], ph_in=0 if entry == 'open' else 1, ph_out=1 if exit == 'close' else 0, fi=i))
    if w is not None: d['w'] = w
    d = d[np.isfinite(d.px_in)]; g = d.px_out < 1e-8; d.loc[g, 't_out'] = np.minimum(d.t_out[g] + 1, P.shape[0] - 1); return d                                                            # delisted while held: the simulator liquidates at the last price less the haircut
LOG = []
def run(name, m, score, h, K_=5, entry='open', exit='close', level='base', mult=1., log=True, **kw):
    S = ctx(); a = trades(m, score, h, entry, exit, level, K_); r = K.port(S['D'], a, K=K_, mult=mult, **kw)
    if log: LOG.append(dict(rule=name, h=h, K=K_, entry=entry, exit=exit, level=level, mult=mult, **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r['s'].items()}))
    return r
def save():
    if not LOG: return
    os.makedirs(os.path.dirname(RES), exist_ok=True); x = pd.DataFrame(LOG); o = pd.read_csv(RES) if os.path.exists(RES) else None; x = x if o is None else pd.concat([o, x]); x.to_csv(RES, index=False); LOG.clear(); print('cells so far', len(x))
def line(s): return f"net {s['day_net']:+.3f} DD {s['DD']:.0f} n {s['trades']} gr {s['gross_bp']:.0f} net {s['net_bp']:.0f} ex {s['expo']:.2f} sh {s['sharpe']:.2f} {list(s['by_year'].values())}"

# ------------------------------------------------ final rules: no-news pre-market dip, bought at the opening print
def dipmask(vt=.03, xt=-.03, xf=-.10, pvm=.01, advm=2e7, x=None):
    S = ctx(); x = S['x'] if x is None else x; return (S['adv'] >= advm) & (S['vol20'] >= vt) & (x <= xt) & (x > xf) & (S['prev'] < pvm)
def dyn(m, K_, wmax):
    """share of equity per trade: 1 / (number of signals that morning), at least 1/K, at most wmax"""
    t = ctx()['t']; c = pd.Series(t[m]).value_counts(); w = np.full(len(t), 1. / K_); w[m] = np.maximum(1. / K_, np.minimum(wmax, 1. / c.reindex(t[m]).values)); return w
def dip(h=1, K_=3, wmax=.5, level='base', mult=1., m=None, score=None, fast=None, drop=None, notional=None, exit='close', tag='', log=True, **kw):
    """fast: matrix of alternative entry prices (e.g. the 09:35 price). drop: tickers left out. notional: order size used in the impact formula."""
    S = ctx(); D = S['D']; m = dipmask() if m is None else m; score = -S['x'] if score is None else score; a = trades(m, score, h, 'open', exit, level, K_ if notional is None else 5e4 / notional); a['w'] = dyn(m, K_, wmax)[a.fi.values]
    fast = np.array(D[fast]) if isinstance(fast, str) else fast
    if fast is not None: a['px_in'] = fast[a.t_in.values, a.j.values]; a = a[np.isfinite(a.px_in)]
    if drop is not None: a = a[~pd.Series(D['meta'].ticker.values[a.j.values], index=a.index).isin(drop)]
    r = K.port(D, a, K=K_, mult=mult, **kw)
    if log: LOG.append(dict(rule=f'FINAL dip {tag}', h=h, K=K_, entry='open' if fast is None else 'alt', exit=f'{exit} wmax{wmax}', level=level, mult=mult, **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r['s'].items()}))
    return r
RULES = {'dip1': dict(h=1, K_=3, wmax=.5), 'dip1_k5': dict(h=1, K_=5, wmax=.2), 'dip3_k5': dict(h=3, K_=5, wmax=.2), 'dip1_0935': dict(h=1, K_=3, wmax=.5, fast='p0935')}  # dip1_0935: same signal, bought at the first print at or after 09:35 (no market-on-open cut-off problem)
def geo(r): return 100 * np.expm1(np.log1p(r).mean())
def final(name):
    a = RULES[name]; b = dip(**a, tag=name); r, q = b['r'], b['tr']; s = b['s']; r.rename('r').to_frame().to_parquet(f'{W}/r_{name}.parquet'); print('\n==', name, a); print('base', line(s), f"CAGR {s['CAGR']:.1f} win {s['win']:.0f}")
    for l, k in (('opt', 1.), ('base', 2.)): print(l, 'x', k, line(dip(**a, level=l, mult=k, tag=name)['s']))
    print('without best 5 days', round(geo(r.drop(r.nlargest(5).index)), 4), ' without best 5 stocks (re-run)', end=' '); top = q.groupby('ticker').pnl.sum().nlargest(5).index.tolist(); print(line(dip(**a, drop=top, tag=name + ' ex5stocks')['s']), top)
    lt = q.assign(d=b['r'].index[0]).groupby('ticker').net.agg(['sum', 'size']).nlargest(8, 'sum').round(3); print('largest tickers by summed net return', lt['sum'].to_dict()); return b
if __name__ == '__main__' and sys.argv[1] == 'build': build()
if __name__ == '__main__' and sys.argv[1] == 'final':
    [final(k) for k in (sys.argv[2:] or RULES)]
    if 'save' in os.environ.get('OC', ''): save()
