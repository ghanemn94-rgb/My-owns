"""Family: filings_earnings (third search). Earnings releases timed to the second (8-K item 2.02 acceptance, Hugging Face ZipLime/earnings-calendar, rows filed <= 2020-12-31 only), XBRL figures, 8-K events.
events(D): one row per release mapped to the panel: j, R = first session that can act on the release (row), pre = True if the release was public before that session's 09:30, figures = the quarter's own, known at the release (figures come from the 10-Q/10-K tag that restates the press release)
usage: python3 deep/filings_earnings.py build | es | port ..."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); import kit as K, lib
W = f'{lib.ROOT}/work/deep_filings_earnings{K.SFX}'; END = pd.Timestamp(K.END); YEARS = range(2015, END.year + 1); os.makedirs(W, exist_ok=True)
def ff(x, n=5): return pd.DataFrame(x).ffill(limit=n).values
def feats(D):
    """daily causal features, row t = after the close of t"""
    c = ff(D['c']); T, N = c.shape; F = {}; l = lambda n, s=0: np.vstack([np.full((n, N), np.nan), c[n - s:T - s] / c[:T - n] - 1]).astype('f4')
    F['m21'], F['m63'], F['m126'], F['m252'] = l(21), l(63), l(126), l(252); F['hi252'] = (c / pd.DataFrame(D['h']).rolling(252, min_periods=120).max().values).astype('f4'); F['v20'] = pd.DataFrame(D['v']).rolling(20, min_periods=10).mean().values.astype('f4'); F['v50'] = pd.DataFrame(D['v']).rolling(50, min_periods=20).mean().values.astype('f4')
    F['vol'] = pd.DataFrame(np.log(c)).diff().rolling(60, min_periods=30).std().values.astype('f4'); F['sma50'] = (c / pd.DataFrame(c).rolling(50, min_periods=30).mean().values).astype('f4'); F['sma200'] = (c / pd.DataFrame(c).rolling(200, min_periods=120).mean().values).astype('f4'); return F
def quarters(D):
    """point-in-time quarterly table from XBRL: value of each quarter (Q4 = FY - 9M), first filing only, with acceptance time; EPS, revenue, net income, operating income, gross profit, CFO n/a, diluted shares"""
    f = f'{W}/q.parquet'
    if os.path.exists(f): return pd.read_parquet(f)
    REV = ['Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'RevenueFromContractWithCustomerIncludingAssessedTax', 'SalesRevenueNet', 'SalesRevenueGoodsNet', 'SalesRevenueServicesNet']; M = {**{k: 'rev' for k in REV}, 'NetIncomeLoss': 'ni', 'OperatingIncomeLoss': 'oi', 'GrossProfit': 'gp', 'WeightedAverageNumberOfDilutedSharesOutstanding': 'sh', 'EarningsPerShareDiluted': 'eps', 'NetCashProvidedByUsedInOperatingActivities': 'cfo'}
    x = pd.read_parquet(f'{K.PANEL}/facts.parquet', filters=[('tag', 'in', list(M)), ('qtrs', 'in', [1, 2, 3, 4])], columns=['tag', 'qtrs', 'uom', 'value', 'cik', 'accepted', 'ddate', 'period']); x = x[x.accepted <= END + pd.Timedelta('1D')]
    x = x[x.cik.isin(set(D['meta'].cik)) & (x.ddate == x.period) & x.uom.isin(['USD', 'shares', 'USD/shares'])]; x['k'] = x.tag.map(M); x = x.sort_values('accepted').drop_duplicates(['cik', 'tag', 'qtrs', 'period']); g = x.groupby(['cik', 'k', 'qtrs', 'period']).agg(value=('value', 'max'), acc=('accepted', 'min')).reset_index(); g['period'] = g.period.astype('datetime64[ns]')
    q1 = g[g.qtrs == 1]; out = [q1]
    def diff(a, b, tol):                                                    # quarter = longer window minus shorter window ending one quarter earlier, same fiscal year
        u = g[(g.qtrs == a) & (g.k != 'sh')].sort_values('period'); v = g[(g.qtrs == b)].rename(columns={'value': 'vb', 'period': 'pb'})[['cik', 'k', 'pb', 'vb']].sort_values('pb'); z = u.copy(); z['key'] = z.period - pd.Timedelta('91D')
        z = pd.merge_asof(z.sort_values('key'), v, left_on='key', right_on='pb', by=['cik', 'k'], direction='nearest', tolerance=pd.Timedelta(tol)).dropna(subset=['vb']); z['value'] = z.value - z.vb; return z[q1.columns]
    out += [diff(4, 3, '12D'), diff(3, 2, '12D'), diff(2, 1, '12D')]; sh = g[(g.k == 'sh') & (g.qtrs == 4)]; out += [sh]
    q = pd.concat(out).drop_duplicates(['cik', 'k', 'period'], keep='first'); w = q.pivot(index=['cik', 'period'], columns='k', values='value').join(q.groupby(['cik', 'period']).acc.max()).reset_index().sort_values('period')
    bs = pd.read_parquet(f'{K.PANEL}/facts.parquet', filters=[('tag', 'in', ['Assets', 'StockholdersEquity', 'CashAndCashEquivalentsAtCarryingValue']), ('qtrs', '=', 0)], columns=['tag', 'value', 'cik', 'accepted', 'ddate', 'period']); bs = bs[(bs.accepted <= END + pd.Timedelta('1D')) & (bs.ddate == bs.period) & bs.cik.isin(set(D['meta'].cik))].sort_values('accepted').drop_duplicates(['cik', 'tag', 'period']); bs = bs.pivot(index=['cik', 'period'], columns='tag', values='value').reset_index().rename(columns={'Assets': 'at', 'StockholdersEquity': 'be', 'CashAndCashEquivalentsAtCarryingValue': 'csh'}); bs['period'] = bs.period.astype('datetime64[ns]'); w = w.merge(bs, on=['cik', 'period'], how='left')
    base = w.copy(); 
    for lagd, sfx in [(365, '_4'), (91, '_1'), (456, '_5')]:
        p = base[['cik', 'period', 'rev', 'ni', 'oi', 'gp', 'eps', 'sh', 'cfo', 'at']].rename(columns={k: k + sfx for k in ['rev', 'ni', 'oi', 'gp', 'eps', 'sh', 'cfo', 'at']}).rename(columns={'period': 'pp'}).sort_values('pp'); w['tgt'] = w.period - pd.Timedelta(f'{lagd}D'); w = pd.merge_asof(w.sort_values('tgt'), p, left_on='tgt', right_on='pp', by='cik', direction='nearest', tolerance=pd.Timedelta('25D')).drop(columns=['pp', 'tgt'])
    w = w.sort_values(['cik', 'period']).reset_index(drop=True); ok = w.rev_4 > 1e6; w['g'] = np.where(ok, w.rev / w.rev_4 - 1, np.nan); w['g1'] = np.where(w.rev_5 > 1e6, w.rev_1 / w.rev_5 - 1, np.nan); w['ga'] = w.g - w.g1; w['dm'] = np.where(ok & (w.rev > 1e6), w.ni / w.rev - w.ni_4 / w.rev_4, np.nan); w['dom'] = np.where(ok & (w.rev > 1e6), w.oi / w.rev - w.oi_4 / w.rev_4, np.nan); w['dgm'] = np.where(ok & (w.rev > 1e6), w.gp / w.rev - w.gp_4 / w.rev_4, np.nan)
    w['dni'] = w.ni - w.ni_4; w['drev'] = w.rev - w.rev_4; G = w.groupby('cik')
    for a, b in [('dni', 'sue'), ('drev', 'srev')]: s = G[a].transform(lambda v: v.shift().rolling(8, min_periods=4).std()); w[b] = w[a] / s.replace(0, np.nan)
    w['ttm_ni'] = G.ni.transform(lambda v: v.rolling(4, min_periods=4).sum()); w['ttm_rev'] = G.rev.transform(lambda v: v.rolling(4, min_periods=4).sum()); w['ttm_oi'] = G.oi.transform(lambda v: v.rolling(4, min_periods=4).sum()); w['ttm_gp'] = G.gp.transform(lambda v: v.rolling(4, min_periods=4).sum()); w['ttm_cfo'] = G.cfo.transform(lambda v: v.rolling(4, min_periods=4).sum())
    prevpos = G.ni.transform(lambda v: v.shift().rolling(4, min_periods=4).max()); w['firstprof'] = (w.ni > 0) & (prevpos <= 0); w['shg'] = w.sh / w.sh_4 - 1; w.to_parquet(f); return w
def events(D):
    f = f'{W}/events.parquet'
    if os.path.exists(f): return pd.read_parquet(f)
    a = pd.read_parquet(f'{W}/ann.parquet'); a = a[a.form == '8-K']; d = D['dates']; a['fts'] = pd.to_datetime(a.fts); a = a[(a.fts >= d[0]) & (a.fts <= d[-1])]; a['R'] = d.searchsorted(a.fts); a = a[d[a.R.values] == a.fts.values]
    cols = {}; [cols.setdefault(int(k), []).append(j) for j, k in enumerate(D['meta'].cik.values)]; c = D['c']; adv = D['adv']
    J = np.full(len(a), -1)
    for i, (k, t) in enumerate(zip(a.cik.values, a.R.values)):
        b = [(np.nan_to_num(adv[max(t - 1, 0), j]), j) for j in cols.get(int(k) if k == k else -1, ()) if np.isfinite(c[t, j])]
        if b: J[i] = max(b)[1]
    a['j'] = J; a = a[a.j >= 0]; a['pre'] = a.session.isin(['pre_market', 'after_close', 'non_session']); a = a.sort_values(['cik', 'announced_date_et', 'tm'])
    a = a.drop_duplicates(['cik', 'R']); gap = a.groupby('cik').R.diff(); a = a[~(gap <= 20)]                            # a second 2.02 within 20 sessions is a re-filing / preliminary number, keep the first
    e = pd.read_parquet(f'{W}/earn.parquet').drop_duplicates('accession_number')[['accession_number', 'period_end', 'st_acc']]; a = a.merge(e, on='accession_number', how='left'); a['period_end'] = pd.to_datetime(a.period_end)
    # fallback pairing: latest quarter end 10..100 days before the release that is in the XBRL table; then join figures on (cik, period)
    q = quarters(D); a['ann_d'] = pd.to_datetime(a.announced_date_et).astype('datetime64[ns]'); a['key'] = a.period_end.astype('datetime64[ns]').fillna(a.ann_d - pd.Timedelta('30D')); z = q.rename(columns={'period': 'qp'}).sort_values('qp'); a = pd.merge_asof(a.sort_values('key'), z, left_on='key', right_on='qp', by='cik', direction='nearest', tolerance=pd.Timedelta('46D'))
    bad = (a.qp >= a.ann_d) | (a.acc < a.ann_d - pd.Timedelta('3D')); num = [k for k in z.columns if k not in ('cik', 'qp', 'acc')]; a.loc[bad.fillna(False), num] = np.nan; a = a.sort_values(['R', 'j']).reset_index(drop=True); a.to_parquet(f); return a
# ---------------------------------------------------------------- event study
BK = np.array([1e6, 3e6, 10e6, 20e6, 1e13]); BN = ['1-3M', '3-10M', '10-20M', '20M+']
def exits(D):
    """fill price for an exit scheduled at the open of row x: that open, else the next available open/close within the data, else last close with the delisting haircut"""
    o = np.array(D['o'], 'f8'); c = np.array(D['c'], 'f8'); a = np.where(np.isfinite(o), o, np.nan); b = np.array(pd.DataFrame(a).bfill(limit=5).values); L = D['lastidx'].astype(int); last = ff(c, None); T = len(c)
    for j in np.where(L < T)[0]: b[L[j] + 1:, j] = last[L[j], j] * (1 - D['haircut'][j])
    return b
def fwd(X, o, h):
    r = np.full(o.shape, np.nan, 'f4'); T = len(o); r[:T - 1 - h] = X[1 + h:] / o[1:T - h] - 1; return r
def bench(D, r, lag=0):
    """equal-weight mean of eligible names by liquidity bucket and day"""
    e = D['elig']; b = np.digitize(D['adv'], BK) - 1; m = np.full((len(r), 4), np.nan)
    for k in range(4): w = e & (b == k) & np.isfinite(r); s = np.where(w, r, 0).sum(1); n = w.sum(1); m[:, k] = np.where(n > 5, s / np.maximum(n, 1), np.nan)
    return m
def tstat(x, day):
    m = pd.Series(x).groupby(day).agg(['sum', 'size']); mu = m['sum'].sum() / m['size'].sum(); u = m['sum'] - mu * m['size']; return mu * 1e4, mu / (np.sqrt((u ** 2).sum()) / m['size'].sum())
def attach(D, a, F):
    t = a.R.values; j = a.j.values; p = t - 1; a = a[(t > 1)].copy(); t = a.R.values; j = a.j.values; p = t - 1; g = lambda M, r=t: np.asarray(M)[r, j]; a['adv0'] = g(D['adv'], p); a['el'] = g(D['elig'], p); a['mc0'] = g(D['mc'], p); a['pc0'] = g(D['pc']); a['op'] = g(D['o']); a['cl'] = g(D['c']); a['gap'] = a.op / a.pc0 - 1; a['day'] = a.cl / a.pc0 - 1; a['oc'] = a.cl / a.op - 1; a['rv'] = g(D['v']) / g(F['v20'], p); rg = g(D['h']) - g(D['l']); a['loc'] = np.where(rg > 0, (a.cl - g(D['l'])) / np.where(rg > 0, rg, 1), .5)
    for k in ['m21', 'm63', 'm126', 'm252', 'hi252', 'vol', 'sma50', 'sma200']: a[k] = g(F[k], p)
    a['px0'] = g(D['raw_c'], p); a['year'] = D['dates'].year.values[t]; a['bk'] = np.digitize(a.adv0, BK) - 1; lag = (a.acc - a.ann_d).dt.days; num = ['rev', 'ni', 'oi', 'gp', 'g', 'g1', 'ga', 'dm', 'dom', 'dgm', 'sue', 'srev', 'dni', 'drev', 'shg', 'ttm_ni', 'ttm_rev', 'ttm_oi', 'ttm_gp', 'ttm_cfo']; a.loc[lag > 90, num] = np.nan; a.loc[lag > 90, 'firstprof'] = False
    a['esurp'] = a.dni / a.mc0; a['ep'] = a.ttm_ni / a.mc0; a['sp'] = a.ttm_rev / a.mc0; a['firstprof'] = a.firstprof.fillna(False).astype(bool); return a
# ---------------------------------------------------------------- portfolios
CSV = f'{os.path.dirname(HERE)}/results/deep/filings_earnings.csv'
def log(name, r, **k):
    """append one tried cell to the results file (every cell is kept, good or bad)"""
    s = r['s']; row = dict(name=name, **k, **{q: s[q] for q in ['day_net', 'CAGR', 'DD', 'sharpe', 'trades', 'win', 'gross_bp', 'net_bp', 'expo']}, **{f'y{y}': v for y, v in s['by_year'].items()}); x = pd.DataFrame([row]); old = pd.read_csv(CSV) if os.path.exists(CSV) else None; pd.concat([old, x]).drop_duplicates(subset=['name', 'level', 'mult'], keep='last').to_csv(CSV, index=False); return s
def show(name, s): print(f"{name:58s} day {s['day_net']:.4f} CAGR {s['CAGR']:.0f} DD {s['DD']:.0f} Sh {s['sharpe']:.2f} n {s['trades']} win {s['win']:.0f} gross {s['gross_bp']:.0f} net {s['net_bp']:.0f} ex {s['expo']:.2f} {s['by_year']}", flush=True)
def trank(v, R, w=252, lag=1):
    """percentile of each event's value among all events of the previous w sessions (known before this event's trade)"""
    o = np.argsort(R, kind='stable'); v = np.asarray(v, float)[o]; r = np.asarray(R)[o]; out = np.full(len(v), np.nan)
    for t in np.unique(r):
        a, b = np.searchsorted(r, t - w), np.searchsorted(r, t - lag + 1); i0, i1 = np.searchsorted(r, t), np.searchsorted(r, t + 1); p = v[a:b]; p = np.sort(p[np.isfinite(p)])
        if len(p) >= 100: x = v[i0:i1]; out[i0:i1] = np.where(np.isfinite(x), (np.searchsorted(p, x, 'left') + np.searchsorted(p, x, 'right')) / 2 / len(p), np.nan)
    res = np.full(len(v), np.nan); res[o] = out; return res
def night(D, z, score, level='base', w=.25, exit='open', px='p1550', K_=None, mult=1.0, name=None, **kw):
    """buy at 15:50 of the last session before the release (row R-1), sell at the open (or 09:35) of row R"""
    m = K.cost_mats(D, level, 5e4 * w); ti = z.R.values - 1; j = z.j.values; to = z.R.values; po = {'open': 'op', '935': 'p935', '1000': 'p1000'}[exit]; ph = 0
    tr = pd.DataFrame(dict(t_in=ti, j=j, t_out=to, px_in=z[px].values, px_out=z[po].values, c_in=m['close'][ti, j], c_out=m['open'][to, j], score=score, ph_in=1, ph_out=ph, w=w)); r = K.port(D, tr, K=K_ or int(round(1 / w)), mult=mult, **kw)
    if name: show(name, log(name, r, level=level, mult=mult))
    return r
# ---------------------------------------------------------------- earnings-night model (walk-forward, features known at the close of row R-2)
DYN = ['m21', 'm63', 'm126', 'm252', 'hi252', 'vol', 'sma50', 'sma200']
XN = DYN + ['r5', 'ladv', 'lmc', 'lpx', 'p1_on', 'p1_cc', 'p1_oc', 'p4_on', 'p4_cc', 'p4_oc', 'p8_on', 'p8_cc', 'sea_on', 'sea_cc', 'pabs', 'L_sue', 'L_srev', 'L_g', 'L_ga', 'L_dm', 'L_dom', 'L_shg', 'L_ep', 'L_sp', 'shift', 'late', 'spy20']
def nights(D, a=None):
    """event table for the overnight trade: buy 15:50 of row R-1, sell the open of row R. Every feature uses rows <= R-2, earlier releases of the same company, or the (public) release calendar."""
    F = feats(D); a = events(D) if a is None else a; a = a[a.pre & (a.R > 12)].copy(); lagd = (a.acc - a.ann_d).dt.days; a.loc[lagd > 90, ['sue', 'srev', 'g', 'ga', 'dm', 'dom', 'shg', 'ttm_ni', 'ttm_rev']] = np.nan; a.loc[lagd > 90, 'qp'] = pd.NaT; c = ff(D['c'], 5); o = np.array(D['o']); T, N = c.shape; pc = np.vstack([np.full(N, np.nan), c[:-1]]); t = a.R.values; j = a.j.values; q = t - 2; g = lambda M, r: np.asarray(M)[r, j]
    bk = np.clip(np.digitize(g(D['adv'], t - 1), BK) - 1, 0, 3)
    for M, k in [(o / pc - 1, 'x_on'), (c / pc - 1, 'x_cc'), (c / o - 1, 'x_oc')]: M = M.astype('f4'); a[k] = M[t, j] - bench(D, M)[t, bk]                       # reaction minus the same-day mean of eligible names of the same liquidity
    a['p1550'] = g(D['p1550'], t - 1); a['op'] = o[t, j]; a['p935'] = g(D['p0935'], t); a['p1000'] = g(D['p1000'], t); a['cl'] = c[t, j]; a['on15'] = a.op / a.p1550 - 1
    for k in DYN: a[k] = F[k][q, j]
    a['adv2'], a['mc2'], a['el2'], a['px2'] = g(D['adv'], q), g(D['mc'], q), g(D['elig'], q), g(D['raw_c'], q); a['r5'] = c[q, j] / c[np.maximum(q - 5, 0), j] - 1; a['ladv'], a['lmc'], a['lpx'] = np.log(np.maximum(a.adv2, 1)), np.log(a.mc2), np.log(a.px2)
    a = a.sort_values(['cik', 'R']); G = a.groupby('cik')
    for k in ['on', 'cc', 'oc']: v = G['x_' + k]; a[f'p1_{k}'] = v.shift(); a[f'p4_{k}'] = v.transform(lambda s: s.shift().rolling(4, min_periods=2).mean()); a[f'p8_{k}'] = v.transform(lambda s: s.shift().rolling(8, min_periods=4).mean()); a[f'sea_{k}'] = v.shift(3)
    a['pabs'] = a.x_cc.abs().groupby(a.cik).transform(lambda s: s.shift().rolling(6, min_periods=2).mean()); known = (G.acc.shift() < pd.Series(D['dates'][a.R.values - 1], a.index)).values               # last quarter's figures must have been filed before the trade
    for k in ['sue', 'srev', 'g', 'ga', 'dm', 'dom', 'shg', 'ttm_ni', 'ttm_rev']: a['L_' + k] = np.where(known, G[k].shift(), np.nan)
    a['L_ep'], a['L_sp'] = a.L_ttm_ni / a.mc2, a.L_ttm_rev / a.mc2; dd = D['dates'].values[a.R.values].astype('datetime64[D]').astype('int64'); cik = a.cik.values; sh = np.full(len(a), np.nan)
    for i in range(len(a)):
        for k in range(1, 7):
            if i - k < 0 or cik[i - k] != cik[i]: break
            if 330 <= dd[i] - dd[i - k] <= 400: sh[i] = dd[i] - dd[i - k] - 364; break
    a['shift'] = sh; a['late'] = (a.ann_d - a.qp).dt.days; spy = D['SPY'].values; a['spy20'] = spy[a.R.values - 2] / spy[np.maximum(a.R.values - 22, 0)] - 1; a['aft'] = (a.session == 'after_close').astype(float); a['year'] = D['dates'].year.values[a.R.values]; a[XN] = a[XN].astype(float).replace([np.inf, -np.inf], np.nan)
    m = K.cost_mats(D, 'base', 1.25e4); a['est'] = m['close'][a.R.values - 2, a.j.values] + m['open'][a.R.values - 2, a.j.values]                                     # round-trip cost estimated from row R-2
    return a[(a.adv2 >= 1e6) & (a.px2 >= 2) & np.isfinite(a.p1550) & np.isfinite(a.op)].sort_values(['R', 'j']).reset_index(drop=True)
def wf(D, df, X, y='on15', clip=.15, alpha=.05, leaf=300, iters=120, ys=YEARS, seed=0):
    """half-yearly walk-forward: fit on every event that ended > 5 sessions before the half-year (all liquid names, halal or not), predict the half-year. mean of a ridge on uniform quantile ranks and a small boosted-tree model"""
    from sklearn.preprocessing import QuantileTransformer; from sklearn.linear_model import Ridge; from sklearn.ensemble import HistGradientBoostingRegressor as GB
    p = np.full((len(df), 2), np.nan); d = D['dates']; yy = np.clip(df[y].values, -clip, clip); ok = np.isfinite(yy); R = df.R.values
    for yr in ys:
        for h in (0, 1):
            a, b = d.searchsorted(pd.Timestamp(yr, 1 + 6 * h, 1)), d.searchsorted(pd.Timestamp(yr + h, 7 - 6 * h, 1)); tr, te = ok & (R < a - 5), (R >= a) & (R < b)
            if not te.any() or tr.sum() < 1000: continue
            q = QuantileTransformer(n_quantiles=200).fit(df.loc[tr, X]); A, B = [np.nan_to_num(q.transform(df.loc[m, X]) - .5) for m in (tr, te)]; p[te, 0] = Ridge(alpha=alpha * len(A)).fit(A, yy[tr]).predict(B); p[te, 1] = GB(max_iter=iters, learning_rate=.03, max_leaf_nodes=6, min_samples_leaf=leaf, l2_regularization=10, random_state=seed).fit(A, yy[tr]).predict(B)
    return p
def score(D, z, seeds=range(5), **k):
    """pred = expected overnight return: all-event model averaged with an after-close-only model for after-close releases (ridge + trees, trees averaged over 5 sizes). edge = pred - estimated round-trip cost"""
    z = z.copy(); P = []; a = (z.aft == 1).values; za = z[a].reset_index(drop=True)
    for sd in seeds:
        kw = dict(iters=[80, 100, 120, 150, 180][sd % 5], seed=sd); kw.update(k); p = wf(D, z, XN, **kw).mean(1); q = np.full(len(z), np.nan); q[a] = wf(D, za, XN, **kw).mean(1); P.append(np.where(a, (p + q) / 2, p))
    z['pred'] = np.mean(P, 0); z['edge'] = z.pred - z.est; return z
def ntrades(D, z, th=.001, total=.5, cap=.5, level='base', exit='op', eq=None, ph=0):
    """trades of the night rule: every eligible name with edge > th gets min(cap, total / number of names tonight) of equity. eq = equity path (Series) for size-aware market impact, None = $50,000 account"""
    k = z[z.el2 & (z.year >= 2015) & (z.edge > th) & np.isfinite(z[exit])]; n = k.groupby('R').j.transform('size').values; w = np.minimum(cap, total / n); R, j = k.R.values, k.j.values; b = level == 'base'; K.cost_mats(D, level, 1e4); adv = np.maximum(np.asarray(D['adv'])[R - 1, j], 1e5); px = np.asarray(D['raw_c'])[R - 1, j]; mc = np.asarray(D['mc'])[R - 1, j]; e = 5e4 if eq is None else eq.reindex(D['dates']).ffill().shift().fillna(5e4).values[R - 1]
    usd = np.maximum(np.minimum(w * e, .01 * adv), 1e3); h = K.hs(px, adv, mc, level); im = (.5 if b else .25) * np.nan_to_num(D['_vol'][R - 1, j], nan=.03) * np.sqrt(usd / adv); cm = np.array([K.I.commission(np.array([p]), u, level)[0] for p, u in zip(px, usd)])
    return pd.DataFrame(dict(t_in=R - 1, j=j, t_out=R, px_in=k.p1550.values, px_out=k[exit].values, c_in=h * (1. if b else .7) + im + cm, c_out=h * (2. if b else 1.5) + im + cm, score=k.edge.values, ph_in=1, ph_out=ph, w=w))
def nport(D, z, name=None, level='base', mult=1., sized=True, extra=None, Kmax=30, **kw):
    """run the night rule; sized: second pass with market impact computed from the actual (compounded) order size"""
    f = lambda eq: ntrades(D, z, level=level, eq=eq, **kw); g = lambda t: K.port(D, t if extra is None else pd.concat([extra, t]), K=Kmax, mult=mult); r = g(f(None))
    if sized: r = g(f(5e4 * (1 + r['r']).cumprod()))
    if name: show(name, log(name, r, level=level, mult=mult))
    return r
def strict(z):
    """only releases whose date a public calendar would have shown: within 10 calendar days of the same-quarter release a year ago, or (no year-ago release on file) 20..75 days after the quarter end"""
    s = z['shift']; return z[(s.abs() <= 10) | (s.isna() & z.late.between(20, 75))].reset_index(drop=True)
def simple(D, z, F_=('p1_on', 'p4_on', 'sea_on', 'm63', 'm126', 'hi252'), clip=.15):
    """transparent version: S = mean percentile (against all releases of the previous 252 sessions, missing = 0.5, at least 3 known) of last overnight reaction, mean of last 4, same quarter last year, 63- and 126-session return, closeness to the 252-session high; pred = OLS line of overnight return on S, refitted every January on all earlier releases"""
    z = z.copy(); M = pd.DataFrame({f: trank(z[f], z.R) for f in F_}); z['S'] = np.where(M.notna().sum(1) >= 3, M.fillna(.5).mean(1), np.nan); z['pred'] = np.nan
    for y in YEARS: a = D['dates'].searchsorted(pd.Timestamp(y, 1, 1)); tr = (z.R < a - 5) & z.S.notna(); b = np.polyfit(z.S[tr], np.clip(z.on15[tr], -clip, clip), 1); q = z.year == y; z.loc[q, 'pred'] = b[0] * z.S[q] + b[1]
    z['edge'] = z.pred - z.est; return z
def report(D, r, name):
    """by-year, without the best 5 days / best 5 stocks, bootstrap interval"""
    x = r['r']; q = r['tr']; ln = np.log1p(x); s = r['s']; b5 = 100 * np.expm1(ln.drop(ln.nlargest(5).index).sum() / len(ln)); top = q.groupby('ticker').pnl.sum().nlargest(5).index; g = np.random.default_rng(0); n = len(ln); L = 20; bs = [100 * np.expm1(np.concatenate([ln.values[i:i + L] for i in g.integers(0, n - L, n // L)]).mean()) for _ in range(2000)]
    x.rename('r').to_frame().to_parquet(f'{W}/r_{name}.parquet'); pd.Series(x.values, x.index, name='r').to_frame('r').to_parquet(f'{W}/r_{name}.parquet'); print(name, 'day', round(s['day_net'], 4), 'ex5days', round(b5, 4), 'best5 stocks', list(top), '90% CI', np.percentile(bs, [5, 50, 95]).round(3), 'months positive', round((ln.resample('ME').sum() > 0).mean(), 2)); return b5, top
def drift(D, sig='growth', top=.03, H=60, Kk=5, level='base', mult=1., a=None, name=None, drop=()):
    """weekly fundamental-drift rule. Characteristics of the last release become usable the first session after its 10-Q/10-K was accepted by the SEC. Every 5th session rank eligible names; buy the best at the next open (top share `top`, K equal slots), hold H sessions, sell at the open.
    growth = mean rank of standardized revenue surprise, 126-session return, last earnings overnight reaction and LOW trailing sales / market value; srev = revenue surprise only; vmq = mean rank of earnings yield, 126-session return and gross profit / assets"""
    a = nights(D) if a is None else a; T, N = D['c'].shape; d = D['dates']; key = ('_dr',)
    if key not in D:
        acc = pd.to_datetime(a.acc); eff = acc.where(acc.dt.hour < 16, acc + pd.Timedelta('1D')).dt.normalize(); te = np.maximum(a.R.values, np.where(acc.notna(), d.searchsorted(eff), a.R.values)); ok = te < T; C = {}; o_ = np.argsort(te[ok], kind='stable')
        for k, v in dict(srev=a.srev, xon=a.x_on, rev=a.ttm_rev, ni=a.ttm_ni, gpa=a.ttm_gp / a['at']).items(): m = np.full((T, N), np.nan, 'f4'); m[te[ok][o_], a.j.values[ok][o_]] = v.values[ok][o_]; C[k] = pd.DataFrame(m).ffill(limit=80).values
        C['m126'] = feats(D)['m126']; C['sp'] = C['rev'] / D['mc']; C['ep'] = C['ni'] / D['mc']; D[key] = C, exits(D)
    C, X = D[key]; o = np.asarray(D['o']); m = K.cost_mats(D, level, 5e4 / Kk); rows = []; rk = lambda x: pd.Series(x).rank(pct=True).fillna(.5).values
    for t in range(10, T - 2, 5):
        j = np.where(D['elig'][t] & np.isfinite(C['m126'][t]) & ~np.isin(np.arange(N), list(drop)))[0]; g = lambda k: rk(C[k][t, j]); s = {'growth': lambda: g('srev') + g('m126') + g('xon') + 1 - g('sp'), 'srev': lambda: g('srev'), 'vmq': lambda: g('ep') + g('m126') + g('gpa'), 'm126': lambda: g('m126')}[sig](); q = rk(s) > 1 - top; jj = j[q]; to = np.minimum(t + 1 + H, T - 1); L = D['lastidx'][jj]; tx = np.where(L < to, np.minimum(L + 1, T - 1), to); rows.append(pd.DataFrame(dict(t_in=t + 1, j=jj, t_out=tx, px_in=o[t + 1, jj], px_out=X[tx, jj], c_in=m['open'][t + 1, jj], c_out=np.nan_to_num(m['open'][tx, jj], nan=.01), score=s[q], w=1. / Kk)))
    t = pd.concat(rows, ignore_index=True); r = K.port(D, t[t.t_out > t.t_in], K=Kk, mult=mult)
    if name: show(name, log(name, r, level=level, mult=mult))
    return r
def get():
    """download (Hugging Face ZipLime/earnings-calendar, public SEC record); every row filed after 2020-12-31 is dropped inside the read"""
    import duckdb; c = duckdb.connect(); c.execute("set memory_limit='1500MB'; set threads=2"); B = 'https://huggingface.co/datasets/ZipLime/earnings-calendar/resolve/main/data/'; os.makedirs(W, exist_ok=True)
    c.execute(f"copy (select try_cast(cik as bigint) cik, accession_number, form, items, filed_date, period_of_report, announced_date_et, cast(announced_time_et as varchar) tm, session, first_tradeable_session fts, ticker from read_parquet('{B}announcements/part-00000.parquet') where filed_date between date '2012-06-01' and date '{K.END}' and first_tradeable_session <= date '{K.END}') to '{W}/ann.parquet' (format parquet)")
    c.execute(f"copy (select try_cast(cik as bigint) cik, accession_number, form, announced_date_et, session, first_tradeable_session fts, period_end, quarters, eps_diluted, revenue, net_income, sue, revenue_sue, statement_accession, (statement_accepted_at at time zone 'America/New_York') st_acc from read_parquet('{B}earnings/part-00000.parquet') where announced_date_et between date '2012-06-01' and date '{K.END}' and first_tradeable_session <= date '{K.END}' and statement_accepted_at < timestamptz '{END + pd.Timedelta('1D'):%Y-%m-%d} 00:00:00-05') to '{W}/earn.parquet' (format parquet)")
if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'get': get(); raise SystemExit
    D = K.load()
    if cmd == 'build': q = quarters(D); a = events(D); print(q.shape, a.shape)
    if cmd in ('final', 'simple'):                                              # prints the headline numbers: python3 deep/filings_earnings.py final | simple
        z = nights(D); z = strict(score(D, z) if cmd == 'final' else simple(D, z)); z = z if cmd == 'final' else z[z.aft == 1].reset_index(drop=True); kw = dict(th=.001) if cmd == 'final' else dict(th=0.); nm = 'earn_night_ml' if cmd == 'final' else 'earn_night_simple'
        for lv, mu in [('base', 1.), ('opt', 1.), ('base', 2.)]:
            r = nport(D, z, f'{nm} {lv} x{mu:.0f}', level=lv, mult=mu, **kw)
            if lv == 'base' and mu == 1.: b5, top = report(D, r, nm); z.to_parquet(f'{W}/{nm}.parquet'); r['tr'].to_parquet(f'{W}/tr_{nm}.parquet')
        nport(D, z[~z.j.isin(np.where(D['meta'].ticker.isin(top))[0])], f'{nm} without best 5 stocks', **kw)
    if cmd == 'drift':
        a = nights(D)
        for sg in ('growth', 'srev', 'vmq', 'm126'):
            for Kk in (3, 5, 8):
                for H in (20, 40, 60): drift(D, sg, H=H, Kk=Kk, a=a, name=f'drift2 {sg} top3% H{H} K{Kk}')
        r = drift(D, H=60, Kk=5, a=a); b5, top = report(D, r, 'drift_growth'); r['tr'].to_parquet(f'{W}/tr_drift_growth.parquet')
        for lv, mu in [('opt', 1.), ('base', 2.)]: drift(D, H=60, Kk=5, a=a, level=lv, mult=mu, name='drift2 growth top3% H60 K5')
        drift(D, H=60, Kk=5, a=a, drop=np.where(D['meta'].ticker.isin(top))[0], name='drift2 growth H60 K5 without best 5 stocks')
        for tp in (.02, .05): drift(D, top=tp, H=60, Kk=5, a=a, name=f'drift2 growth top{tp} H60 K5')
