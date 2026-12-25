"""Family ml_all: machine learning over the whole halal universe incl. names from $1M a day (design years only).
Rebuild everything (one process at a time, ~2 h on one core; caches live in work/deep_ml_all):
  python3 -W ignore deep/ml_all.py feat ; feat2                        62 base features + 10 same-day ones (X.npy), 19 extra XBRL features (XF.npy); 'ranks' are cached by the first ridge fit
  for t in A20 A10 A40, m in hgb hgbn hgbc hgbx hgbnx hgbcx:           python3 -W ignore deep/ml_all.py fit $t $m 2          (seeds 0,1 of the committee)
                                                                       python3 -W ignore deep/ml_all.py fit $t $m 1 0.4 2 @2 (fresh seed 2)
                                                     ML_YEARS=2015     python3 -W ignore deep/ml_all.py fit $t $m 2 0.6 0 @15 (2015 holdout year, short training history)
  python3 -W ignore deep/ml_all.py best                                prints every number of the reported rules and saves r_<name>.parquet
  python3 -W ignore deep/ml_all.py neigh | gates | hold15 | rep | variants | sw <specs> | grid2 <specs> | ports <targets> <models> | study <targets> <models>
Row t = known after the close of t; target A_h = buy the open t+1, sell the open t+1+h. E1000_* / E1550_* / N* / M* use day t+1 information known before 10:00 / 15:50 and fill at p1000 / p1550 / the closing print.
Models: hgb = boosted trees on the clipped return minus the day's average stock; hgbn = minus same-day stocks of the same volatility decile; hgbc = big winner / big loser score; ...x = with the extra fundamentals; hgbv = volatility-scaled; hgbs = trained from $5M a day; hgbp = no fundamentals or insiders; ridge = linear on daily ranks."""
import os, sys, json, gc, time; os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('NUMBA_NUM_THREADS', '1')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import numpy as np, pandas as pd, kit as K
W = f'{K.S}/work/deep_ml_all'; os.makedirs(W, exist_ok=True); df = pd.DataFrame; f4 = 'float32'
YEARS = tuple(map(int, os.environ.get('ML_YEARS', '2016,2017,2018,2019,2020').split(','))); T0 = 45
def roll(x, n, how='mean', mp=None): r = df(x).rolling(n, min_periods=mp or max(2, int(n * .6))); return getattr(r, how)().values
def lag(x, n=1): o = np.full_like(x, np.nan); o[n:] = x[:-n]; return o
def feat():
    D = K.load(); d = D['dates']; T, N = D['c'].shape; A = lambda k: np.asarray(D[k], 'float64'); el = np.array(D['elig']); el[:T0] = False; el[T - 1] = False
    ti, ji = np.where(el); n = len(ti); print('rows', n); X = np.lib.format.open_memmap(f'{W}/X.npy', 'w+', f4, (n, 73)); nm = []  # 73 columns
    def put(k, a):
        X[:, len(nm)] = (a[ti, ji] if getattr(a, 'ndim', 0) == 2 else np.asarray(a)[ti]).astype(f4); nm.append(k)
    c, o, h, l, v, pc = (A(k) for k in 'o h l c v pc'.replace('o h l c', 'c o h l').split()); cf = df(c).ffill(limit=5).values; R = lambda k: cf / lag(cf, k) - 1
    r1 = c / pc - 1; put('r1', r1); r5 = R(5); r21 = R(21)
    for k in (2, 3, 5, 10, 21, 63, 126): put(f'r{k}', R(k))
    x = np.full_like(cf, np.nan); x[252:] = cf[231:-21] / cf[:-252] - 1; put('m12_1', x)
    on = np.log(o / pc); idd = np.log(c / o); put('on1', on); put('id1', idd); put('on21', roll(on, 21, 'sum')); put('id21', roll(idd, 21, 'sum'))
    lr = np.log1p(r1); v20 = roll(lr, 20, 'std', 10); put('vol20', v20); put('volr', roll(lr, 5, 'std', 3) / v20); vol60 = roll(lr, 60, 'std', 30); put('vol60', vol60)
    put('clv', (c - l) / np.where(h > l, h - l, np.nan)); put('rng', (h - l) / A('atr')); mv = roll(v, 20); m60 = roll(v, 60, 'mean', 20); put('rv1', v / lag(mv)); put('rv5', roll(v, 5) / m60); del mv
    adv = A('adv'); mc = A('mc'); put('ladv', np.log(np.maximum(adv, 1e5))); put('lmc', np.log(np.maximum(mc, 1e6))); put('lpx', np.log(A('raw_c'))); put('turn', np.log(np.maximum(adv, 1e5) / np.maximum(mc, 1e6)))
    b = np.log(h / l) ** 2; g = np.log(np.fmax(h, lag(h)) / np.fmin(l, lag(l))) ** 2; s2 = 3 - 2 * 2 ** .5; al = ((2 ** .5 - 1) * np.sqrt(b + lag(b))) / s2 - np.sqrt(g / s2); put('cs20', roll(np.clip(2 * (np.exp(al) - 1) / (1 + np.exp(al)), 0, None), 20)); del b, g, al
    put('hi20', cf / roll(h, 20, 'max') - 1); put('hi252', cf / roll(h, 252, 'max', 60) - 1); put('lo252', cf / roll(l, 252, 'min', 60) - 1); put('max21', roll(r1, 21, 'max')); put('min21', roll(r1, 21, 'min'))
    put('post', np.nan_to_num(A('post_c') / c - 1))
    ev = (np.abs(on) > .04) & (v > 1.8 * lag(m60)); t_ = np.arange(T)[:, None]; le = df(np.where(ev, t_, np.nan)).ffill(limit=70).values; put('ev_age', t_ - le); er = df(np.where(ev, r1, np.nan)).ffill(limit=70).values; put('ev_ret', er); put('ev_drift', cf / df(np.where(ev, c, np.nan)).ffill(limit=70).values - 1); del le, er
    sic = pd.to_numeric(D['meta'].sic, errors='coerce').fillna(0).values.astype(int) // 100; grp = pd.factorize(sic)[0]; M = np.zeros((N, grp.max() + 1)); M[np.arange(N), grp] = 1
    def ind(a): q = np.where(el & np.isfinite(a), np.clip(a, -.5, .5), 0.); k = (el & np.isfinite(a)).astype(float) @ M; m = (q @ M) / np.where(k >= 4, k, np.nan); return m[:, grp]
    for k, a in (('r1', r1), ('r5', r5), ('r21', r21)): m = ind(a); put('ind_' + k, m); put('rel_' + k, a - m)
    # insiders (row t_known = first close on/after the filing date)
    q = K.insider(); q = q[(q.t_known > 0) & (q.val > 0) & (q.val < 1e9)]; z = lambda a: np.zeros((T, N)); B = z(0); np.add.at(B, (q.t_known[q.code == 'P'].values, q.j[q.code == 'P'].values), q.val[q.code == 'P'].values); S = z(0); np.add.at(S, (q.t_known[q.code == 'S'].values, q.j[q.code == 'S'].values), q.val[q.code == 'S'].values)
    p = q[(q.code == 'P') & (q.val >= 5000)].drop_duplicates(['t_known', 'j', 'insider_cik']); C = z(0); np.add.at(C, (p.t_known.values, p.j.values), 1); smc = np.maximum(mc, 1e6)
    put('ins_buy', np.log1p(roll(B, 30, 'sum', 1) / smc * 1e4)); put('ins_sell', np.log1p(roll(S, 30, 'sum', 1) / smc * 1e4)); put('ins_n', roll(C, 30, 'sum', 1)); lb = df(np.where(C > 0, t_, np.nan)).ffill(limit=120).values; put('ins_age', t_ - lb); del B, S, C, lb
    # fundamentals by acceptance row
    f = pd.read_parquet(f'{K.S}/panel_design/fund.parquet'); f = f[f.t < T].sort_values('accepted'); uc = pd.Index(sorted(f.cik.unique())); col = uc.get_indexer(D['meta'].cik)
    def fu(val, lim=130): m = np.full((T, len(uc)), np.nan); m[f.t.values, uc.get_indexer(f.cik)] = val; m = df(m).ffill(limit=lim).values; q_ = np.full((T, N), np.nan); q_[:, col >= 0] = m[:, col[col >= 0]]; return q_
    put('fil_age', t_ - fu(f.t.values)); put('cash_a', fu((f.cash / f.assets).values)); put('debt_a', fu((f.debt / f.assets).values)); put('sp', np.log(np.maximum(fu(f.rev_a.values), 1e4) / smc)); put('am', np.log(np.maximum(fu(f.assets.values), 1e4) / smc))
    f['sh1'] = f.groupby('cik')['sh'].shift(4); put('issue', fu(np.clip(np.log(f.sh / f.sh1), -2, 2).values)); G = K.lib.growth(D)
    for k in ('g', 'acc_g', 'dm', 'prof'): put('f_' + k, G[k])
    del G; D.pop('_g', None)
    sp = D['SPY'].values.astype(float); sr = sp / lag(sp) - 1
    for k in (1, 5, 21): put(f'spy{k}', sp / lag(sp, k) - 1)
    put('spyvol', roll(np.log1p(sr)[:, None], 20, 'std')[:, 0]); e50 = np.where(el, cf > roll(cf, 50), np.nan); put('b50', np.array([np.nanmean(e50[t]) if el[t].any() else np.nan for t in range(T)]))
    ew = np.array([np.mean(np.clip(r1[t][el[t] & np.isfinite(r1[t])], -.5, .5)) if el[t].any() else np.nan for t in range(T)]); put('ew1', ew); put('ew5', roll(ew[:, None], 5, 'sum')[:, 0]); put('dow', d.dayofweek.values.astype(float))
    nb_ = len(nm)
    # information of day t+1 known before 10:00 / 15:50 (only used by the E1000 / E1550 targets)
    F = lambda a: np.vstack([a[1:], np.full((1, N), np.nan)]); o1 = F(o); p9 = F(A('p0935')); p10 = F(A('p1000')); p15 = F(A('p1550')); put('gap', o1 / c - 1); put('pregap', F(A('pre_c')) / c - 1); put('prev', np.nan_to_num(F(A('pre_v')) / roll(v, 20))); put('m0935', p9 / o1 - 1)
    a = np.where(el, np.clip(o1 / c - 1, -.3, .3), np.nan); put('mgap', np.array([np.nanmean(x) if np.isfinite(x).any() else np.nan for x in a])); a = np.where(el, np.clip(p9 / c - 1, -.3, .3), np.nan); put('m0935m', np.array([np.nanmean(x) if np.isfinite(x).any() else np.nan for x in a]))
    ne = len(nm); put('d1550', p15 / o1 - 1); put('c1550', p15 / c - 1); put('d1000', p10 / p9 - 1); a = np.where(el, np.clip(p15 / c - 1, -.3, .3), np.nan); put('mc1550', np.array([np.nanmean(x) if np.isfinite(x).any() else np.nan for x in a]))
    X.flush(); np.savez(f'{W}/rows.npz', t=ti.astype('int32'), j=ji.astype('int32')); json.dump(dict(names=nm, base=nb_, e1000=ne, e1550=len(nm)), open(f'{W}/names.json', 'w')); print(len(nm), nb_, ne); print(df(X[::50, :len(nm)], columns=nm).describe(percentiles=[.01, .5, .99]).T.round(4).to_string())
def feat2():
    """extra point-in-time fundamentals from the design XBRL facts (first acceptance only; after 16:00 counts from the next session): writes XF.npy, one column per name in XF_NAMES"""
    D = K.load(); d = D['dates']; T, N = D['c'].shape; t, j = rows(); GR = {'NetIncomeLoss': 'ni', 'OperatingIncomeLoss': 'oi', 'EarningsPerShareDiluted': 'eps', 'EarningsPerShareBasicAndDiluted': 'eps', 'GrossProfit': 'gp', 'NetCashProvidedByUsedInOperatingActivities': 'cfo', 'Assets': 'at', 'StockholdersEquity': 'eq', 'CashAndCashEquivalentsAtCarryingValue': 'ca', 'ShortTermInvestments': 'sti', 'MarketableSecuritiesCurrent': 'sti', 'AvailableForSaleSecuritiesCurrent': 'sti', 'AvailableForSaleSecuritiesDebtSecuritiesCurrent': 'sti', 'WeightedAverageNumberOfDilutedSharesOutstanding': 'wsh', 'WeightedAverageNumberOfSharesOutstandingBasic': 'wsh', 'AssetsCurrent': 'ac', 'Liabilities': 'li', **{k: 'rev' for k in ('Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'RevenueFromContractWithCustomerIncludingAssessedTax', 'SalesRevenueNet', 'SalesRevenueGoodsNet', 'SalesRevenueServicesNet')}}
    f = pd.read_parquet(f'{K.S}/panel_design/facts.parquet', columns=['tag', 'qtrs', 'value', 'cik', 'accepted', 'ddate', 'period'], filters=[('tag', 'in', list(GR)), ('qtrs', 'in', [0, 1, 2, 3, 4])]); f = f[f.cik.isin(set(D['meta'].cik)) & (f.ddate == f.period)]; f['k'] = f.tag.map(GR); print('facts', len(f))
    f = f.sort_values('accepted').drop_duplicates(['cik', 'tag', 'qtrs', 'ddate'], keep='first'); f = f[f.accepted <= f.groupby(['cik', 'ddate']).accepted.transform('min') + pd.Timedelta('1D')]; g = f.groupby(['cik', 'ddate', 'k', 'qtrs']).agg(v=('value', 'max'), acc=('accepted', 'min')).reset_index(); acc = f.groupby(['cik', 'ddate']).accepted.max(); pv = lambda k, q: g[(g.k == k) & (g.qtrs == q)].set_index(['cik', 'ddate']).v
    b = pd.DataFrame(index=acc.index); b['acc'] = acc
    for k in ('at', 'eq', 'ca', 'sti', 'ac', 'li'): b[k] = pv(k, 0)
    for k in ('ni', 'oi', 'eps', 'gp', 'rev', 'wsh', 'cfo'):                                 # single-quarter value; the fourth quarter = year minus nine months
        one, y4, n3, h2 = pv(k, 1), pv(k, 4), pv(k, 3), pv(k, 2); b[k] = one; b[k + '4'] = y4; b[k + '3'] = n3; b[k + '2'] = h2
    b = b.reset_index().sort_values(['cik', 'ddate']); b['acc'] = pd.to_datetime(b.acc); G = b.groupby('cik'); gap = lambda n: (b.ddate - G.ddate.shift(n)).dt.days
    for k in ('ni', 'oi', 'eps', 'gp', 'rev', 'cfo'):
        p1, p2 = G[k + '3'].shift(), G[k + '2'].shift(); near = gap(1).between(75, 105); q4 = b[k + '4'] - p1; q3 = b[k + '3'] - p2; q2 = b[k + '2'] - G[k].shift(); b['q_' + k] = b[k].fillna(q4.where(near)).fillna(q3.where(near)).fillna(q2.where(near))
    b['q_wsh'] = b.wsh.fillna(b.wsh3).fillna(b.wsh4).fillna(b.wsh2); G = b.groupby('cik'); ya = gap(4).between(340, 390); L = lambda k: G[k].shift(4).where(ya); ttm = lambda k: sum(G[k].shift(n) for n in range(4)).where(gap(3).between(255, 290)); e = {}
    e['gm'] = (b.q_gp / b.q_rev).where(b.q_rev > 1e5).clip(-3, 1); e['gpa'] = 4 * b.q_gp / b['at']; e['oia'] = (4 * b.q_oi / b['at']).clip(-5, 5); e['cfoa'] = (4 * b.q_cfo / b['at']).clip(-5, 5); e['accr'] = (4 * (b.q_ni - b.q_cfo) / b['at']).clip(-5, 5); e['ag'] = np.log(b['at'] / L('at')).clip(-3, 3); e['shg'] = np.log(b.q_wsh / L('q_wsh')).clip(-3, 3); e['doi'] = ((b.q_oi - L('q_oi')) / b['at']).clip(-2, 2); e['dgp'] = ((b.q_gp - L('q_gp')) / b['at']).clip(-2, 2); de = b.q_eps - L('q_eps'); e['sue'] = (de / G.q_eps.transform(lambda x: x.diff(4).rolling(8, min_periods=4).std()).replace(0, np.nan)).clip(-10, 10); e['revq'] = (b.q_rev / G.q_rev.shift(1) - 1).where(b.q_rev > 1e5).clip(-1, 5); e['liab'] = (b.li / b['at']).clip(0, 5); e['cur'] = (b.ac / b['at']).clip(0, 1)
    lev = dict(m_ni=ttm('q_ni').fillna(4 * b.q_ni), m_cfo=ttm('q_cfo').fillna(4 * b.q_cfo), m_gp=ttm('q_gp').fillna(4 * b.q_gp), m_eq=b['eq'], m_liq=b.ca.fillna(0) + b.sti.fillna(0), m_rev=ttm('q_rev').fillna(4 * b.q_rev)); a = b.acc; eff = a.where(a.dt.hour < 16, a + pd.Timedelta('1D')).dt.normalize(); b['t'] = d.searchsorted(eff); o = b.assign(**e, **lev); o = o[o.t < T].sort_values('acc'); nm = list(e) + list(lev); uc = pd.Index(sorted(o.cik.unique())); col = uc.get_indexer(D['meta'].cik); mc = np.maximum(np.asarray(D['mc']), 1e6); X = np.lib.format.open_memmap(f'{W}/XF.npy', 'w+', f4, (len(t), len(nm))); ci = uc.get_indexer(o.cik)
    for z, k in enumerate(nm):
        m = np.full((T, len(uc)), np.nan); v = o[k].values.astype(float); ok = np.isfinite(v); m[o.t.values[ok], ci[ok]] = v[ok]; m = df(m).ffill(limit=130).values; q = np.full((T, N), np.nan); q[:, col >= 0] = m[:, col[col >= 0]]; X[:, z] = (q / mc if k[:2] == 'm_' else q)[t, j]
    X.flush(); json.dump(nm, open(f'{W}/names2.json', 'w')); print(df(X[::50], columns=nm).describe(percentiles=[.01, .5, .99]).T.round(3).to_string())
# ---------------------------------------------------------------- targets
def parse(tg):
    """A5 = buy open t+1, sell open t+1+5. E1000_c = buy p1000 t+1 (knows open, 09:35 price, pre-market), sell the closing print t+1. E1000_5 = sell the open of t+1+5. E1550_1 = buy p1550 t+1, sell the open t+2; E1550_5 the open t+6"""
    if tg[0] == 'A': return 'o', 0, int(tg[1:]), 'o', 0, 'base'
    if tg[0] == 'M': return 'c', 1, int(tg[1:]), 'c', 1, 'e1550'                            # M5: decide 15:50 of t+1, buy the closing print t+1, sell the closing print t+6
    if tg[0] == 'N': return 'c', 1, int(tg[1:]), 'o', 0, 'e1550'                            # N1: decide 15:50, buy the closing print t+1, sell the open t+2
    e, x = tg.split('_'); k = dict(E1000='p1000', E1550='p1550')[e]; return (k, 1 if e == 'E1550' else 0, 0 if x == 'c' else int(x), 'c' if x == 'c' else 'o', 1 if x == 'c' else 0, 'e1000' if e == 'E1000' else 'e1550')
def legs(D, tg, t, j):
    """entry/exit rows and prices for signals (t, j): exit at the scheduled row or the next open that trades within 10 sessions; a stock that stops trading is written off at its last close less the kit haircut"""
    kin, phi, h, kout, pho, _ = parse(tg); T = len(D['dates']); ein = t + 1; xs = ein + h; pin = np.asarray(D[kin])[ein, j]; ok = xs < T; xc = np.minimum(xs, T - 1); P = np.array(D[kout]); c = pd.DataFrame(np.array(D['c'])).ffill()
    if h == 0: P = np.where(np.isfinite(P), P, c.values)
    b = np.isfinite(P); nx = pd.DataFrame(np.where(b, np.arange(T)[:, None], np.nan)).bfill(limit=10).values; r = nx[xc, j]; last = D['lastidx'][j]; dead = ~np.isfinite(r) & (last < T); r2 = np.where(np.isfinite(r), r, 0).astype(int); pout = np.where(np.isfinite(r), P[r2, j], np.nan); lc = c.values[xc, j]; pout = np.where(dead, lc * (1 - D['haircut'][j]), pout); tout = np.where(np.isfinite(r), r2, xc); bad = ~ok | (last < ein); pout[bad] = np.nan; return pin, pout, ein, tout, phi, pho
def rows(): z = np.load(f'{W}/rows.npz'); return z['t'].astype(np.int64), z['j'].astype(np.int64)
def names(): return json.load(open(f'{W}/names.json'))
def gross(D, tg):
    p = f'{W}/y_{tg}.npy'
    if os.path.exists(p): return np.load(p)
    t, j = rows(); a, b, *_ = legs(D, tg, t, j); y = (b / a - 1).astype(f4); np.save(p, y); return y
def daymean(t, y, T): ok = np.isfinite(y); s = np.bincount(t[ok], np.clip(y[ok], -.5, .5), T); n = np.bincount(t[ok], minlength=T); return s / np.maximum(n, 1)
def clipv(h): return min(.10 + .04 * h, .30)
def fit(tg, model='hgb', seeds=3, sub=.4, s0=0, tag=''):
    from sklearn.ensemble import HistGradientBoostingRegressor as GB
    seeds = int(seeds); s0 = int(s0); sub = float(sub); D = K.load(); d = D['dates']; T = len(d); t, j = rows(); nm = names(); h = parse(tg)[2]; q = nm[parse(tg)[5]]; X = np.load(f'{W}/X.npy', mmap_mode='r'); y = gross(D, tg); rel = y - daymean(t, y, T)[t].astype(f4); C = clipv(h); vol = np.maximum(X[:, nm['names'].index('vol20')], .008) * max(h, .7) ** .5
    ext = model.endswith('x'); XF = np.load(f'{W}/XF.npy', mmap_mode='r') if ext else None; model = model[:-1] if ext else model; get = lambda i: np.c_[X[i][:, cols], XF[i]] if ext else X[i][:, cols]
    if model in ('hgbv',): tgt = np.clip(np.nan_to_num(rel / vol, nan=np.nan), -3, 3)
    else: tgt = np.clip(rel, -C, C)
    if model == 'hgbn':                                                                     # target relative to same-day stocks of the same 60-day volatility decile
        v6 = X[:, nm['names'].index('vol60')]; g_ = pd.DataFrame(dict(t=t, v=v6)); vb = (g_.groupby('t').v.rank(pct=True) * 10).clip(upper=9.99).fillna(0).astype(int).values; k_ = t * 10 + vb; okk = np.isfinite(y); ms = np.bincount(k_[okk], np.clip(y[okk], -.5, .5), T * 10) / np.maximum(np.bincount(k_[okk], minlength=T * 10), 1); tgt = np.clip(y - ms[k_], -C, C).astype(f4)
    if model == 'hgbc': tgt = np.where(np.isfinite(rel), (rel > .15 * (h / 20) ** .5).astype(f4) - (rel < -.15 * (h / 20) ** .5), np.nan).astype(f4) * .15 * (h / 20) ** .5      # three-class score: +1 big relative winner, -1 big loser
    FU = {'ins_buy', 'ins_sell', 'ins_n', 'ins_age', 'fil_age', 'cash_a', 'debt_a', 'sp', 'am', 'issue', 'f_g', 'f_acc_g', 'f_dm', 'f_prof'}
    cols = np.arange(q)
    if model == 'hgbp': cols = np.array([k for k in range(q) if nm['names'][k] not in FU])   # price / volume / size / market only
    seg = np.ones(len(t), bool)
    if model == 'hgbs': seg = np.asarray(D['adv'])[t, j] >= 5e6                               # trained on (and predicting) names from $5M a day only
    fin = np.isfinite(y); P = np.full((seeds, len(t)), np.nan, f4); 
    if model == "ridge": Z = ranks(t, q)[:, :q]
    for Y in YEARS:
        a, b = d.searchsorted(pd.Timestamp(f'{Y}-01-01')), d.searchsorted(pd.Timestamp(f'{Y}-12-31'), side='right'); tr = np.where(fin & seg & (t + 2 * h + 3 < a))[0]; te = np.where((t + 1 >= a) & (t + 1 < b) & seg)[0]; t0 = time.time()
        for s in range(seeds):
            g = np.random.default_rng(1000 * (s + s0) + Y); i = np.sort(g.choice(tr, int(sub * len(tr)), replace=False)) if model != 'ridge' else tr
            if model == 'ridge':
                if s: P[s, te] = P[0, te]; continue
                A = np.zeros((q + 1, q + 1)); B = np.zeros(q + 1)
                for k in range(0, len(i), 100000): u = np.c_[Z[i[k:k + 100000]], np.ones(len(i[k:k + 100000]))].astype(float); A += u.T @ u; B += u.T @ tgt[i[k:k + 100000]]
                w = np.linalg.solve(A + np.diag([.01 * len(i) * .083] * q + [0]), B); P[s, te] = Z[te] @ w[:-1] + w[-1]; continue
            m = GB(max_iter=250, learning_rate=.04, max_leaf_nodes=31, min_samples_leaf=1000, l2_regularization=20, max_features=.4, early_stopping=False, random_state=s + s0).fit(get(i), tgt[i])
            for k in range(0, len(te), 100000): P[s, te[k:k + 100000]] = m.predict(get(te[k:k + 100000]))
            del m; gc.collect()
        print(tg, model, Y, 'train', len(tr), 'test', len(te), 'ic', np.round([np.corrcoef(P[s, te][fin[te]], np.clip(rel[te][fin[te]], -C, C))[0, 1] for s in range(seeds)], 4), f'{time.time() - t0:.0f}s', flush=True)
    if model == 'hgbv': P *= vol.astype(f4)
    np.save(f"{W}/pred_{tg}_{model + ('x' if ext else '')}{tag}.npy", P)
def ranks(t, q):
    p = f'{W}/Z.npy'; X = np.load(f'{W}/X.npy', mmap_mode='r')
    if not os.path.exists(p):
        Z = np.lib.format.open_memmap(p, 'w+', f4, X.shape); mk = [k for k, n in enumerate(names()['names']) if n in ('spy1', 'spy5', 'spy21', 'spyvol', 'b50', 'ew1', 'ew5', 'dow', 'mgap', 'm0935m', 'mc1550')]
        for k in range(names()['e1550']): Z[:, k] = 0 if k in mk else np.nan_to_num(pd.Series(X[:, k]).groupby(t).rank(pct=True).values - .5)
        Z.flush()
    return np.load(p, mmap_mode='r')
# ---------------------------------------------------------------- event study
BK = [0, 2e6, 5e6, 10e6, 20e6, 100e6, 1e15]; BN = ['1-2M', '2-5M', '5-10M', '10-20M', '20-100M', '>100M']
def cost_rt(D, tg, t, j, notional=1e4, level='base'):
    """expected round-trip cost known at the close of t (row t cost matrices)"""
    m = K.cost_mats(D, level, notional); kin, phi, h, kout, pho, _ = parse(tg); a = m['open' if kin == 'o' else 'close'][t, j]; b = m['open' if kout == 'o' else 'close'][t, j]
    if kin == 'p1000': a = .5 * (m['open'][t, j] + m['close'][t, j])                       # 10:00 market order: spread between the open and the rest of the day
    return a + b
def tstat(t, x): m = pd.Series(x).groupby(t).mean(); return m.mean() * 1e4, m.mean() / m.std() * len(m) ** .5 if len(m) > 2 else np.nan
def table(tg, model, ks=(1, 3, 10), D=None, P=None):
    D = D or K.load(); d = D['dates']; t, j = rows(); p = (np.load(f'{W}/pred_{tg}_{model}.npy') if P is None else P).mean(0); y = gross(D, tg); rel = y - daymean(t, y, len(d))[t]; ok = np.isfinite(p) & np.isfinite(y); t, j, p, y, rel = (a[ok] for a in (t, j, p, y, rel)); yr = d.year.values[np.minimum(t + 1, len(d) - 1)]; c = cost_rt(D, tg, t, j); adv = D['adv'][t, j]; b = np.digitize(adv, BK[1:-1]); out = []
    q = pd.DataFrame(dict(t=t, j=j, p=p, y=y, rel=rel, c=c, b=b, yr=yr)); ric = q.groupby('t').apply(lambda g: g.p.corr(g.rel, method='spearman')); print(f'== {tg} {model}: rank IC {ric.mean():.4f} (t {ric.mean() / ric.std() * len(ric) ** .5:.1f}); all-stock gross {tstat(q.t, q.y)[0]:.1f} bp')
    def line(lab, g): a, ta = tstat(g.t, g.y); r, tr = tstat(g.t, g.rel); n = tstat(g.t, g.y - g.c)[0]; print(f'{lab:28s} n/day {len(g) / q.t.nunique():6.1f} gross {a:7.1f} (t {ta:4.1f}) rel {r:7.1f} (t {tr:4.1f}) cost {1e4 * g.c.mean():5.0f} net {n:7.1f} med {1e4 * g.y.median():6.0f} | rel by yr', ' '.join(f'{tstat(z.t, z.rel)[0]:6.0f}' for _, z in g.groupby('yr'))); out.append(dict(target=tg, model=model, sel=lab, n=len(g), gross=a, t=ta, rel=r, t_rel=tr, cost=1e4 * g.c.mean(), net=n))
    q['rk'] = q.groupby('t').p.rank(ascending=False); q['rn'] = (q.p - q.c).groupby(q.t).rank(ascending=False); q['rb'] = q.groupby(['t', 'b']).p.rank(ascending=False)
    for k in ks: line(f'top{k} by pred', q[q.rk <= k])
    for k in ks: line(f'top{k} by pred-cost', q[q.rn <= k])
    for i in range(6): line(f'top3 in {BN[i]}', q[(q.b == i) & (q.rb <= 3)])
    line('bottom 10', q[q.groupby('t').p.rank() <= 10]); return out
def study(tgs, models): 
    D = K.load(); o = []
    for tg in tgs.split(','):
        for m in models.split(','):
            if os.path.exists(f'{W}/pred_{tg}_{m}.npy'): o += table(tg, m, D=D)
    p = f'{W}/study.csv'; a = pd.DataFrame(o); a = pd.concat([pd.read_csv(p), a]).drop_duplicates(['target', 'model', 'sel'], keep='last') if os.path.exists(p) else a; a.to_csv(p, index=False)
# ---------------------------------------------------------------- portfolios
def dense(D, p, t, j): m = np.full(D['c'].shape, np.nan, f4); m[t, j] = p; return m
def tcost(D, tg, x, notional, level):
    """actual cost of each fill from the cost matrices of the day BEFORE the fill for the liquidity part (known), as charged by the kit on that day's row"""
    m = K.cost_mats(D, level, notional); kin, *_ = parse(tg); kout = parse(tg)[3]; a = m['open'][x.t_in, x.j]; e = m['open' if kout == 'o' else 'close'][np.minimum(x.t_out.values, len(D['dates']) - 1), x.j]
    if kin in ('p1550', 'c'): a = m['close'][x.t_in, x.j]
    if kin == 'p1000': a = .5 * (m['open'][x.t_in, x.j] + m['close'][x.t_in, x.j])
    return a, e
def fixed(D, tg, p, KK, thr=0., cap=None, minadv=1e6, minpx=2., top=None, mask=None, gate=None, ban=None):
    """candidates = every row whose predicted gross edge minus round-trip cost exceeds thr (cost at the slot size), best predicted net first, held for the target's fixed horizon"""
    t, j = rows(); c = cost_rt(D, tg, t, j, 5e4 / KK); s = p - c; ok = np.isfinite(s) & (s > thr) & (D['adv'][t, j] >= minadv) & (D['raw_c'][t, j] >= minpx)
    if mask is not None: ok &= mask
    if gate is not None: ok &= gate[t]
    if ban is not None: ok &= ~np.isin(j, ban)
    t, j, s = t[ok], j[ok], s[ok]; o = np.lexsort((-s, t)); t, j, s = t[o], j[o], s[o]; first = np.r_[True, t[1:] != t[:-1]]; st = np.maximum.accumulate(np.where(first, np.arange(len(t)), 0)); k = np.arange(len(t)) - st < (top or KK * 3 + 3); t, j, s = t[k], j[k], s[k]
    a, b, ein, tout, phi, pho = legs(D, tg, t, j); return pd.DataFrame(dict(t_in=ein, j=j, t_out=tout, px_in=a, px_out=b, ph_in=phi, ph_out=pho, score=s))
def switching(D, p, KK, enter=0., stay=0., maxhold=60, minhold=1, minadv=1e6, minpx=2., start='2016-01-01', ex='o', gate=None, ban=None):
    """open-to-open rule with turnover control: buy the best predicted net edge > enter when a slot (and its settled cash) is free; keep a stock while its fresh prediction stays above `stay`, at most maxhold sessions. returns trades for K.port"""
    t, j = rows(); M = dense(D, p, t, j); c = dense(D, cost_rt(D, 'A5', t, j, 5e4 / KK), t, j); ok = (np.asarray(D['adv']) >= minadv) & (np.asarray(D['raw_c']) >= minpx); O = np.asarray(D[ex]); T = len(D['dates']); C = pd.DataFrame(np.array(D['c'])).ffill().values; last = D['lastidx']; hc = D['haircut']; pos = [None] * KK; free = [0] * KK; tr = []; t0 = D['dates'].searchsorted(pd.Timestamp(start)) - 1
    if gate is not None: ok = ok & gate[:, None]
    if ban is not None: ok[:, ban] = False
    for x in range(max(t0, 1), T - 1):
        for k in range(KK):
            if pos[k] is None: continue
            e, i, s = pos[k]
            if x + 1 > last[i]: tr.append((e, i, x + 1, O[e, i], C[last[i], i] * (1 - hc[i]), s)); pos[k] = None; free[k] = x + 2; continue
            if e > x or not np.isfinite(O[x + 1, i]): continue
            v = M[x, i]
            if x + 1 - e >= minhold and (not np.isfinite(v) or v < stay or x + 1 - e >= maxhold): tr.append((e, i, x + 1, O[e, i], O[x + 1, i], s)); pos[k] = None; free[k] = x + 2
        slots = [k for k in range(KK) if pos[k] is None and free[k] <= x + 1]
        if slots:
            v = np.where(ok[x], M[x] - c[x], np.nan); held = {q[1] for q in pos if q}; cand = np.where(v > enter)[0]; cand = [i for i in cand[np.argsort(-v[cand])][:KK * 3] if i not in held and np.isfinite(O[x + 1, i])]
            for k, i in zip(slots, cand): pos[k] = (x + 1, i, v[i])
    for q in pos:
        if q and q[0] < T - 1: i = q[1]; tr.append((q[0], i, T - 1, O[q[0], i], C[T - 1, i], q[2]))
    q = pd.DataFrame(tr, columns=['t_in', 'j', 't_out', 'px_in', 'px_out', 'score'])
    return q.assign(ph_in=1, ph_out=1) if ex == 'c' else q
def run(D, tr, tg, KK, level='base', mult=1., start='2016-01-01', part=.01, end='2020-12-31', size=None):
    a, e = tcost(D, 'M20' if 'ph_in' in tr and tg == 'A20' and (tr.ph_in == 1).all() else tg, tr, size or 5e4 / KK, level); return K.port(D, tr.assign(c_in=a, c_out=e), K=KK, start=start, end=end, mult=mult, part=part)
def fmt(s): return f"net {s['day_net']:6.3f} DD {s['DD']:6.1f} sh {s['sharpe']:5.2f} n {s['trades']:5.0f} win {s['win']:4.1f} gross {s['gross_bp']:6.1f} net {s['net_bp']:6.1f} expo {s['expo']:.2f} {[float(z) for z in s['by_year'].values()]}"
def log(rows_):
    p = f'{os.path.dirname(HERE)}/results/deep/ml_all.csv'; a = pd.DataFrame(rows_); a = pd.concat([pd.read_csv(p), a]) if os.path.exists(p) else a; a = a.drop_duplicates('cell', keep='last'); a.to_csv(p, index=False); return len(a)
def cell(D, name, tr, tg, KK, **k): r = run(D, tr, tg, KK, **k); s = r['s']; print(f'{name:52s}', fmt(s), flush=True); return r, dict(cell=name, target=tg, K=KK, **{q: v for q, v in s.items() if q != 'by_year'}, **{f'y{a}': b for a, b in s['by_year'].items()})
def ports(tgs, models, ks='1,2,3,5,8'):
    D = K.load(); o = []
    for tg in tgs.split(','):
        for m in models.split(','):
            f = f'{W}/pred_{tg}_{m}.npy'
            if not os.path.exists(f): continue
            p = np.load(f).mean(0)
            for k in map(int, ks.split(',')): o.append(cell(D, f'fixed|{tg}|{m}|K{k}|thr0', fixed(D, tg, p, k), tg, k)[1])
    print('cells so far', log(o))
# ---------------------------------------------------------------- averaging over start dates (removes rebalance-day luck of long holds)
def offsets(D, tr, tg, KK, n=5, step=None, keep=False, **kw):
    """same rule started on n different sessions; the reported number is the MEAN over the n starts"""
    h = max(parse(tg)[2], 1) if tg else 5; step = step or max(1, h // n); d = D['dates']; t0 = d.searchsorted(pd.Timestamp('2016-01-01')); R = [run(D, tr[tr.t_in >= t0 + k * step], tg, KK, **kw) for k in range(n)]; S = [r['s'] for r in R]
    m = {k: float(np.mean([s[k] for s in S])) for k in S[0] if k != 'by_year'}; m['by_year'] = {y: round(float(np.mean([s['by_year'][y] for s in S])), 3) for y in S[0]['by_year']}; m['sd'] = float(np.std([s['day_net'] for s in S])); m['lo'] = min(s['day_net'] for s in S); m['hi'] = max(s['day_net'] for s in S); return (m, R) if keep else m
def ocell(D, name, tr, tg, KK, **k): s = offsets(D, tr, tg, KK, **k); print(f'{name:50s}', fmt(s), f"starts {s['lo']:.3f}..{s['hi']:.3f}", flush=True); return dict(cell=name, target=tg, K=KK, **{q: v for q, v in s.items() if q != 'by_year'}, **{f'y{a}': b for a, b in s['by_year'].items()})
def score(D, spec):
    """'A20:hgb+A20:hgbv+A10:hgb' = average of the predicted 20-session-equivalent edges (each prediction is multiplied by 20/h), mean over all seeds of each"""
    o = 0.; B = [f'{a}:{m}' for a in ('A10', 'A20', 'A40') for m in ('hgb', 'hgbn', 'hgbc')]; Xs = [b + 'x' for b in B]; q = {'COMB': B, 'COMX': Xs, 'COMA': B + Xs, 'COMR': [b + '@2' for b in B + Xs], 'COM15': [b + '@15' for b in B + Xs], 'COMZ': B + Xs + [b + '@2' for b in B + Xs] }.get(spec) or spec.split('+')      # COMB / COMX / COMA = fixed committees of all tree models (base features / plus extended fundamentals / both); COMR = the same 18 models re-trained once with fresh seeds; COMZ = COMA + COMR
    for k in q: tg, m = k.split(':'); o = o + np.load(f'{W}/pred_{tg}_{m}.npy').mean(0) * (20 / max(parse(tg)[2], 1)) ** (1. if len(q) > 1 else 0.)
    return o / len(q)
def grid2(specs, ks='1,2,3,5,8', **k):
    """specs 'TARGET=score spec,...': fixed hold of TARGET, ranked by the score (ensemble), mean of 5 start dates"""
    D = K.load(); o = []
    for q in specs.split(','):
        tg, sp = q.split('='); p = score(D, sp)
        if '+' in sp or sp[:3] == 'COM': p = p * max(parse(tg)[2], 1) / 20
        for kk in map(int, ks.split(',')): o.append(ocell(D, f'off5|{tg}|{sp}|K{kk}', fixed(D, tg, p, kk), tg, kk))
    print('cells so far', log(o))
def soffsets(D, p, KK, n=5, step=4, name='', **k):
    """switching rule averaged over n start sessions (positions depend on the start, so the policy is re-run)"""
    d = D['dates']; t0 = d.searchsorted(pd.Timestamp('2016-01-01')); kw = {q: k.pop(q) for q in list(k) if q in ('level', 'mult', 'part')}; R = []
    for a in range(n): tr = switching(D, p, KK, start=str(d[t0 + a * step].date()), **k); R.append(run(D, tr, 'A20', KK, **kw))
    S = [r['s'] for r in R]; m = {q: float(np.mean([s[q] for s in S])) for q in S[0] if q != 'by_year'}; m['by_year'] = {y: round(float(np.mean([s['by_year'][y] for s in S])), 3) for y in S[0]['by_year']}; m['sd'] = float(np.std([s['day_net'] for s in S])); m['lo'] = min(s['day_net'] for s in S); m['hi'] = max(s['day_net'] for s in S); m['hold'] = float(np.mean([(r['tr'].t_out - r['tr'].t_in).mean() for r in R]))
    print(f'{name:50s}', fmt(m), f"hold {m['hold']:.0f} starts {m['lo']:.3f}..{m['hi']:.3f}", flush=True); return m, R
def flat(name, tg, KK, s): return dict(cell=name, target=tg, K=KK, **{q: v for q, v in s.items() if q != 'by_year'}, **{f'y{a}': b for a, b in s['by_year'].items()})
def sw(specs, ks='1,2,3,5,8', stays='0,0.01,0.02', maxhold=250):
    D = K.load(); o = []
    for sp in specs.split(','):
        p = score(D, sp)
        for st in map(float, stays.split(',')):
            for kk in map(int, ks.split(',')): nm = f'sw|{sp}|stay{st}|max{maxhold}|K{kk}'; o.append(flat(nm, 'A20', kk, soffsets(D, p, kk, name=nm, stay=st, maxhold=int(maxhold))[0]))
    print('cells so far', log(o))
def variants(sp='COMA', ks='2,3,5'):
    D = K.load(); p = score(D, sp); o = []; spy = D['SPY']; g200 = (spy > spy.rolling(200).mean()).values
    V = {'base': {}, 'adv5M': dict(minadv=5e6), 'adv20M': dict(minadv=20e6), 'px5': dict(minpx=5.), 'spy200': dict(gate=g200), 'close': dict(ex='c')}
    for v, k in V.items():
        for kk in map(int, ks.split(',')):
            if v == 'close': tg = 'M20'; kf = {}
            else: tg = 'A20'; kf = k
            if v != 'base': nm = f'off5|{tg}|{sp}|{v}|K{kk}'; o.append(ocell(D, nm, fixed(D, tg, p, kk, **kf), tg, kk))
            if v != 'base': nm = f'sw|{sp}|stay0.01|{v}|K{kk}'; o.append(flat(nm, 'A20', kk, soffsets(D, p, kk, name=nm, stay=.01, maxhold=250, **k)[0]))
    for st in (.005, .015):
        for kk in map(int, ks.split(',')): nm = f'sw|{sp}|stay{st}|max250|K{kk}'; o.append(flat(nm, 'A20', kk, soffsets(D, p, kk, name=nm, stay=st, maxhold=250)[0]))
    print('cells so far', log(o))
def rep():
    """seed replication: the same rules on the first committee (COMA), on the fresh-seed committee (COMR) and on both together (COMZ)"""
    D = K.load(); o = []
    for sp in ('COMR', 'COMZ'):
        p = score(D, sp)
        for kk in (2, 3, 5, 8):
            for ma in (1e6, 5e6):
                nm = f'off5|A20|{sp}|adv{int(ma / 1e6)}M|K{kk}'; o.append(ocell(D, nm, fixed(D, 'A20', p, kk, minadv=ma), 'A20', kk)); nm = f'sw|{sp}|stay0.01|adv{int(ma / 1e6)}M|K{kk}'; o.append(flat(nm, 'A20', kk, soffsets(D, p, kk, name=nm, stay=.01, maxhold=250, minadv=ma)[0]))
    print('cells so far', log(o))
def hold15():
    """2015 was never looked at while the rules were chosen: the committee trained on 2013-12..2014 only (short history), same rules"""
    D = K.load(); p = score(D, 'COM15'); t, j = rows(); y = gross(D, 'A20'); o = []; c = cost_rt(D, 'A20', t, j, 5e4 / 3); q = pd.DataFrame(dict(t=t, s=p - c, y=y)).dropna(); q['rk'] = q.groupby('t').s.rank(ascending=False); print('2015 top3/top5/top10/all gross 20d bp', [round(1e4 * q[q.rk <= k].y.mean()) for k in (3, 5, 10, 9999)])
    for kk in (2, 3, 5, 8):
        for ma in (1e6, 5e6): tr = switching(D, p, kk, stay=.01, maxhold=250, minadv=ma, start='2015-01-01'); tr = tr[tr.t_in < D['dates'].searchsorted(pd.Timestamp('2016-01-01'))]; r = run(D, tr, 'A20', kk, start='2015-01-01', end='2015-12-31'); print(f'holdout 2015 sw K{kk} adv{int(ma / 1e6)}M', fmt(r['s'])); o.append(flat(f'holdout2015|sw|COM15|stay0.01|adv{int(ma / 1e6)}M|K{kk}', 'A20', kk, r['s']))
    print('cells so far', log(o))
def full(D):
    """committee score for 2015 (short-history models) and 2016-2020 (all 36 members) in one vector"""
    a, b = score(D, 'COM15'), score(D, 'COMZ'); return np.where(np.isfinite(b), b, a)
def gates(ks='3,5', ma=1e6):
    D = K.load(); p = full(D); t, j = rows(); T = len(D['dates']); y1 = np.asarray(D['c'])[t, j] / np.asarray(D['pc'])[t, j] - 1; X = np.load(f'{W}/X.npy', mmap_mode='r'); v = X[:, names()['names'].index('vol60')]; hv = pd.Series(v).groupby(t).rank(pct=True).values > .7; o = []
    ix = lambda m: pd.Series(np.cumprod(1 + daymean(t[m], y1[m], T))); e, h = ix(np.isfinite(y1)), ix(np.isfinite(y1) & hv); spy = D['SPY'].reset_index(drop=True); up = lambda s, n: (s > s.rolling(n).mean()).values
    for gn, g in dict(none=np.ones(T, bool), spy200=up(spy, 200), ew200=up(e, 200), hv100=up(h, 100), hv200=up(h, 200)).items():
        for mode in ('entry', 'exit'):
            if gn == 'none' and mode == 'exit': continue
            q = np.where(g[t], p, -1.) if mode == 'exit' else p
            for kk in map(int, ks.split(',')): tr = switching(D, q, kk, stay=.01, maxhold=250, minadv=ma, start='2015-01-01', gate=g); r = run(D, tr, 'A20', kk, start='2015-01-01'); nm = f'full15|sw|COMZ|stay0.01|{gn}-{mode}|K{kk}'; print(f'{nm:48s}', fmt(r['s'])); o.append(flat(nm, 'A20', kk, r['s']))
    print('cells so far', log(o))
def best():
    """final report of the chosen rules on 2015-2020 (2015 = holdout year with short-history models) -> prints every number and saves r_<name>.parquet"""
    D = K.load(); d = D['dates']; p = full(D); tk = D['meta'].ticker.values; nm_ = D['meta'].name.values; o = []; gm = lambda r: 100 * np.expm1(np.log1p(r).mean()); S0 = '2015-01-01'
    R = {'ml_sw_K3': (3, 1e6, 'sw'), 'ml_sw_K5_adv5M': (5, 5e6, 'sw'), 'ml_fix20_K5': (5, 1e6, 'fix')}; t, j = rows(); q0 = np.where(t + 1 >= d.searchsorted(pd.Timestamp(S0)), p, np.nan)
    for n, (kk, ma, kind) in R.items():
        mk = lambda ban=None: switching(D, p, kk, stay=.01, maxhold=250, minadv=ma, start=S0, ban=ban) if kind == 'sw' else fixed(D, 'A20', q0, kk, minadv=ma, ban=ban)
        tr = mk(); r = run(D, tr, 'A20', kk, start=S0); s = r['s']; print(f'##### {n}\nbase ', fmt(s)); b = r['tr']; b['hold'] = b.t_out - b.t_in
        for lab, k in dict(opt=dict(level='opt'), x2=dict(mult=2.), size250k=dict(size=2.5e5)).items(): z = run(D, tr, 'A20', kk, start=S0, **k); print(f'{lab:9s}', fmt(z['s'])); s[lab] = z['s']['day_net']
        x = r['r'].copy(); x[x.nlargest(5).index] = 0; s['ex5d'] = gm(x); pn = b.groupby('j').pnl.sum().sort_values(ascending=False); top = pn.index[:5].values.astype(int); s['ex5s'] = run(D, tr[~tr.j.isin(top)], 'A20', kk, start=S0)['s']['day_net']; zz = run(D, mk(ban=top), 'A20', kk, start=S0)['s']['day_net']
        print(f"ex best 5 days {s['ex5d']:.3f} | ex best 5 stocks (slots idle) {s['ex5s']:.3f}, (banned, re-picked) {zz:.3f} | best days", {str(a.date()): round(100 * v, 1) for a, v in r['r'].nlargest(5).items()}, '| names', b.j.nunique(), 'median hold', b.hold.median(), 'med adv at entry $M', round(float(np.median(D['adv'][b.t_in - 1, b.j])) / 1e6, 1)); print('top stocks by pnl', {f'{tk[a]} ({nm_[a][:22]})': int(v) for a, v in pn.head(8).items()}); print('worst', {tk[a]: int(v) for a, v in pn.tail(6).items()})
        g = b.assign(d_in=d[b.t_in], d_out=d[np.minimum(b.t_exit, len(d) - 1)], raw_in=D['raw_c'][b.t_in - 1, b.j]).sort_values('gross', ascending=False)[['ticker', 'd_in', 'd_out', 'raw_in', 'px_in', 'px_out', 'gross', 'pnl']]; print(g.head(8).round(3).to_string()); print(g.tail(4).round(3).to_string())
        f = pd.DataFrame(dict(r=r['r'], spy=D['SPY'].pct_change(fill_method=None), qqq=D['QQQ'].pct_change(fill_method=None))); y1 = np.asarray(D['c'])[t, j] / np.asarray(D['pc'])[t, j] - 1; X = np.load(f'{W}/X.npy', mmap_mode='r'); hv = pd.Series(np.array(X[:, names()['names'].index('vol60')])).groupby(t).rank(pct=True).values > .7; f['hv'] = pd.Series(daymean(t[hv], y1[hv], len(d)), d); f['ew'] = pd.Series(daymean(t, y1, len(d)), d); f = f.dropna()
        for c in ('spy', 'qqq', 'hv'): be = np.cov(f.r, f[c])[0, 1] / f[c].var(); al = f.r - be * f[c]; print(f'beta to {c} {be:.2f}, alpha {100 * al.mean():.3f}%/day (t {al.mean() / al.std() * len(al) ** .5:.2f})', end=' | ')
        h = r['r'].groupby([r['r'].index.year, (r['r'].index.month - 1) // 6 + 1]).apply(gm).round(2); print('\nhalf-years', h.tolist(), 'worst month %.1f%%' % (100 * ((1 + r['r']).groupby([r['r'].index.year, r['r'].index.month]).prod() - 1).min())); r['r'].rename('r').to_frame().to_parquet(f'{W}/r_{n}.parquet'); s['day_net_2016_20'] = gm(r['r']['2016-01-01':]); print('2016-2020 only', round(s['day_net_2016_20'], 3)); o.append(flat(f'BEST|{n}', 'A20', kk, s))
    print('cells so far', log(o))
def neigh():
    D = K.load(); p = full(D); o = []
    for kk, st, ma, pen in [(1, .01, 1e6, 0), (2, .01, 1e6, 0), (4, .01, 1e6, 0), (5, .01, 1e6, 0), (8, .01, 1e6, 0), (3, 0., 1e6, 0), (3, .005, 1e6, 0), (3, .015, 1e6, 0), (3, .02, 1e6, 0), (5, .005, 1e6, 0), (5, .015, 1e6, 0), (3, .01, 5e6, 0), (3, .01, 20e6, 0), (5, .01, 20e6, 0)]:
        r = run(D, switching(D, p, kk, stay=st, maxhold=250, minadv=ma, start='2015-01-01'), 'A20', kk, start='2015-01-01'); nm = f'full15|sw|COMZ|stay{st}|adv{int(ma / 1e6)}M|K{kk}'; print(f'{nm:42s}', fmt(r['s'])); o.append(flat(nm, 'A20', kk, r['s']))
    print('cells so far', log(o)); a = pd.read_csv(f'{os.path.dirname(HERE)}/results/deep/ml_all.csv'); a = a[a.y2016.notna() & ~a.cell.str.contains('BEST|holdout|full15')]; h1, h2 = a[['y2016', 'y2017', 'y2018']].mean(axis=1), a[['y2019', 'y2020']].mean(axis=1)
    print('all cells', len(a), 'mean day_net', a.day_net.mean().round(3), '| rank corr 2016-18 vs 2019-20 across cells', round(h1.corr(h2, method='spearman'), 2)); k = h1.nlargest(10).index; print('10 best on 2016-18:', h1[k].mean().round(3), '-> 2019-20', h2[k].mean().round(3), 'vs all-cell mean 2019-20', h2.mean().round(3)); print(a.loc[k, 'cell'].tolist())
if __name__ == '__main__': globals()[sys.argv[1]](*sys.argv[2:])
