"""Sceptic's independent re-code of four claimed rules (earn_night_ml, earn_night_simple, crash_dip_touch, two_clock_k2). Written from the rule text. Design data only (<= 2020-12-31).
Own pieces: data preparation, events, features, model, trade lists and a plain-Python cash simulator (sim). From the kit only K.load and the cost formula pieces (K.hs, K.I.commission).
usage: python3 deep/check_0.py earn | simple | dip | mom"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
for _k in ('OMP_NUM_THREADS', 'NUMBA_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(_k, '1')
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); import kit as K, lib
W = f'{lib.ROOT}/work/deep_check_0'; os.makedirs(W, exist_ok=True); EA = f'{lib.ROOT}/work/deep_filings_earnings'
shift = lambda a, n=1: np.vstack([np.full((n,) + a.shape[1:], np.nan), a[:-n]])

# ---------------------------------------------------------------- costs and simulator
def vol20(D):
    if '_v20' not in D: c = np.asarray(D['c']); D['_v20'] = pd.DataFrame(np.log(c / np.asarray(D['pc']))).rolling(20, min_periods=10).std().values.astype('f4')
    return D['_v20']
def cost(D, t, j, usd, kind, level='base'):
    """per-side cost fraction at order size usd (scalar inputs)"""
    b = level == 'base'; adv = max(float(np.nan_to_num(D['adv'][t, j])), 1e5); px = float(D['raw_c'][t, j]); mc = float(D['mc'][t, j]); v = float(vol20(D)[t, j]); v = v if np.isfinite(v) else .03
    if not np.isfinite(px): return .01
    usd = max(usd, 500.); h = float(K.hs(px, adv, mc, level)); im = (.5 if b else .25) * v * (usd / adv) ** .5; q = usd / px; cm = max(.015 * q, 1.89) * 1.15 / usd if b else max(.005 * q, 1.) / usd
    return dict(open=h * (2 if b else 1.5) + im + cm, close=h * (1 if b else .7) + im + cm, limit=cm, stop=h * (3 if b else 1.5) + im + cm)[kind]
def sim(D, X, slots, level='base', mult=1., start='2015-01-01', end='2020-12-31', cash0=5e4, part=.01, minfrac=.25):
    """X rows: t_in, ph_in (0 morning/intraday, 1 = 15:50), j, px_in, kin (cost kind), t_out, ph_out, px_out, kout, w, prio. Money from a sale is free from the next session. Costs at the true order size."""
    d = D['dates']; t0, t1 = d.searchsorted(pd.Timestamp(start)), d.searchsorted(pd.Timestamp(end), side='right'); X = X[(X.t_in >= t0) & (X.t_in < t1) & np.isfinite(X.px_in) & np.isfinite(X.px_out)].sort_values(['t_in', 'ph_in', 'prio'], ascending=[True, True, False], kind='stable'); by = {k: g for k, g in X.groupby(['t_in', 'ph_in'])}
    C = D['c']; adv = D['adv']; cash = eq = cash0; pend = 0.; pos = []; E = []; TR = []; ex = []; last = D['lastidx']; hc = D['haircut']
    for t in range(t0, t1):
        cash += pend; pend = 0.
        for ph in (0, 1):
            for p in [p for p in pos if p['t_out'] == t and p['ph_out'] == ph]:
                g = p['sh'] * p['px_out']; g *= 1 - mult * cost(D, min(t, int(last[p['j']]), len(d) - 1), p['j'], g, p['kout'], level); pend += g; p['pnl'] = g - p['cost']; p['net'] = g / p['cost'] - 1; TR.append(p); pos.remove(p)
            if (t, ph) in by:
                for r in by[(t, ph)].to_dict('records'):
                    if len(pos) >= slots or any(p['j'] == r['j'] for p in pos): continue
                    want = r['w'] * eq; usd = min(want, part * adv[t - 1, r['j']]); ci = mult * cost(D, t, r['j'], usd, r['kin'], level); usd = min(usd, cash / (1 + ci))
                    if usd < minfrac * want: continue
                    p = dict(r, sh=usd / r['px_in'], cost=usd * (1 + ci), usd=usd, mk=r['px_in']); cash -= p['cost']; pos.append(p)
                    if p['t_out'] == t and p['ph_out'] == ph: raise ValueError('same-phase round trip')
        v = 0.
        for p in list(pos):
            j = p['j']
            if t > last[j]: g = p['sh'] * p['mk'] * (1 - hc[j]); pend += g; p['pnl'] = g - p['cost']; p['net'] = g / p['cost'] - 1; TR.append(p); pos.remove(p); continue
            if np.isfinite(C[t, j]): p['mk'] = float(C[t, j])
            v += p['sh'] * p['mk']
        eq = cash + pend + v; E.append(eq); ex.append(v / eq)
    r = pd.Series(E, d[t0:t1]).pct_change(); r.iloc[0] = E[0] / cash0 - 1; q = pd.DataFrame(TR); q['gross'] = q.px_out / q.px_in - 1; q['ticker'] = D['meta'].ticker.values[q.j.astype(int)]; s = K.summ(r, q, np.mean(ex)); return dict(r=r, tr=q, s=s)
def show(nm, r): s = r['s']; print(f"{nm:46s} day {s['day_net']:.4f} DD {s['DD']:.1f} n {s['trades']} win {s['win']:.0f} gross {s['gross_bp']:.0f} net {s['net_bp']:.0f} ex {s['expo']:.2f} {s['by_year']}", flush=True); return s['day_net']
gm = lambda r: 100 * np.expm1(np.log1p(r).mean())
def exbest(r, n=5): x = r.copy(); x[x.nlargest(n).index] = 0; return gm(x)

# ---------------------------------------------------------------- earnings nights
def events(D):
    """8-K item 2.02 acceptances -> (j, R). R = first session that can trade on it"""
    a = pd.read_parquet(f'{EA}/ann.parquet', columns=['cik', 'form', 'announced_date_et', 'tm', 'session', 'filed_date']); a = a[a.form == '8-K'].copy(); a['ts'] = pd.to_datetime(a.announced_date_et.astype(str) + ' ' + a.tm.astype(str)); d = D['dates']; a = a[(a.ts >= d[0]) & (a.ts <= '2020-12-31 09:29')]; hm = (a.ts.dt.hour * 60 + a.ts.dt.minute).values; day = a.ts.dt.normalize().values; i = d.searchsorted(day); on = d[np.minimum(i, len(d) - 1)].values == day
    a['kind'] = np.where(~on, 'off', np.where(hm < 570, 'pre', np.where(hm >= 960, 'aft', 'mkt'))); a['R'] = np.where(on & (hm >= 960), i + 1, i); a = a[a.R < len(d)].dropna(subset=['cik']); a['cik'] = a.cik.astype('int64')
    M = D['meta']; mp = M.reset_index().rename(columns={'index': 'j'})[['j', 'cik']]; a = a.merge(mp, on='cik'); a = a[np.isfinite(D['c'][a.R.values, a.j.values])]; a = a.assign(av=np.nan_to_num(D['adv'][np.maximum(a.R.values - 1, 0), a.j.values])).sort_values(['cik', 'R', 'av', 'ts'], ascending=[True, True, False, True]).drop_duplicates(['cik', 'R']); g = a.groupby('cik').R.diff(); return a[~(g <= 20)].reset_index(drop=True)
def fundamentals(D):
    f = f'{W}/fq.parquet'
    if os.path.exists(f): return pd.read_parquet(f)
    REV = ['Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'RevenueFromContractWithCustomerIncludingAssessedTax', 'SalesRevenueNet', 'SalesRevenueGoodsNet', 'SalesRevenueServicesNet']; M = {**{k: 'rev' for k in REV}, 'NetIncomeLoss': 'ni', 'OperatingIncomeLoss': 'oi', 'WeightedAverageNumberOfDilutedSharesOutstanding': 'sh'}
    x = pd.read_parquet(f'{lib.ROOT}/panel_design/facts.parquet', filters=[('tag', 'in', list(M)), ('qtrs', 'in', [1, 3, 4])], columns=['tag', 'qtrs', 'uom', 'value', 'cik', 'accepted', 'ddate', 'period']); x = x[x.cik.isin(set(D['meta'].cik)) & (x.ddate == x.period) & x.uom.isin(['USD', 'shares']) & (x.accepted < '2021-01-01')]; x['k'] = x.tag.map(M); x['period'] = x.period.astype('datetime64[ns]')
    x = x.sort_values('accepted').drop_duplicates(['cik', 'tag', 'qtrs', 'period']); g = x.groupby(['cik', 'k', 'qtrs', 'period']).agg(v=('value', 'max'), acc=('accepted', 'min')).reset_index(); q1 = g[g.qtrs == 1]; y = g[(g.qtrs == 4) & (g.k != 'sh')]; n9 = g[(g.qtrs == 3) & (g.k != 'sh')][['cik', 'k', 'period', 'v']].rename(columns={'period': 'p9', 'v': 'v9'}); z = y.merge(n9, on=['cik', 'k']); dd = (z.period - z.p9).dt.days; z = z[dd.between(80, 103)]; z['v'] = z.v - z.v9
    q = pd.concat([q1, z[q1.columns], g[(g.qtrs == 4) & (g.k == 'sh')]]).drop_duplicates(['cik', 'k', 'period']); p = q.pivot(index=['cik', 'period'], columns='k', values='v').join(q.groupby(['cik', 'period']).acc.max()).reset_index().sort_values(['cik', 'period']).reset_index(drop=True); b = p[['cik', 'period', 'rev', 'ni', 'oi', 'sh']]
    b = b.rename(columns={'period': 'pp', 'rev': 'rev0', 'ni': 'ni0', 'oi': 'oi0', 'sh': 'sh0'}); m = p[['cik', 'period']].merge(b, on='cik'); m = m[(m.period - m.pp).dt.days.between(340, 390)].drop_duplicates(['cik', 'period']); p = p.merge(m, on=['cik', 'period'], how='left'); ok = (p.rev0 > 1e6) & (p.rev > 1e6)
    p['g'] = np.where(p.rev0 > 1e6, p.rev / p.rev0 - 1, np.nan); G = p.groupby('cik'); p['ga'] = p.g - G.g.shift(); p['dm'] = np.where(ok, p.ni / p.rev - p.ni0 / p.rev0, np.nan); p['dom'] = np.where(ok, p.oi / p.rev - p.oi0 / p.rev0, np.nan); p['shg'] = p.sh / p.sh0 - 1; p['dni'] = p.ni - p.ni0; p['dr'] = p.rev - p.rev0; G = p.groupby('cik'); sd = lambda s: s.shift().rolling(8, min_periods=4).std()
    p['sue'] = p.dni / G.dni.transform(sd); p['srev'] = p.dr / G.dr.transform(sd); p['tni'] = G.ni.transform(lambda s: s.rolling(4, min_periods=4).sum()); p['trv'] = G.rev.transform(lambda s: s.rolling(4, min_periods=4).sum()); p = p[['cik', 'period', 'acc', 'g', 'ga', 'dm', 'dom', 'shg', 'sue', 'srev', 'tni', 'trv']]; p.to_parquet(f); return p
FUND = ['sue', 'srev', 'g', 'ga', 'dm', 'dom', 'shg', 'ep', 'sp']; PRICE = ['m21', 'm63', 'm126', 'm252', 'hi', 'vol', 's50', 's200', 'r5', 'ladv', 'lmc', 'lpx']; HIST = ['on1', 'cc1', 'oc1', 'on4', 'cc4', 'oc4', 'on8', 'cc8', 'on_3', 'cc_3', 'abs6']; OTH = ['dshift', 'late', 'spy20']; ALL = PRICE + HIST + FUND + OTH
def nights(D):
    f = f'{W}/nights.parquet'
    if os.path.exists(f): return pd.read_parquet(f)
    e = events(D); e = e[(e.kind != 'mkt') & (e.R > 12)].copy(); c = pd.DataFrame(np.asarray(D['c'])).ffill(limit=5); C = c.values; o = np.asarray(D['o']); pc = shift(C); R, j = e.R.values, e.j.values; q = R - 2; at = lambda M, r=q: np.asarray(M)[r, j]; el = np.asarray(D['elig']); adv = np.asarray(D['adv']); B = np.digitize(adv, [3e6, 10e6, 20e6]).astype('int8')
    for M, k in ((o / pc - 1, 'x_on'), (C / pc - 1, 'x_cc'), (C / o - 1, 'x_oc')):
        mm = np.full((len(M), 4), np.nan)
        for b in range(4): z = np.where(el & (B == b), M, np.nan); mm[:, b] = np.nanmean(z, 1)
        e[k] = M[R, j] - mm[R, B[R - 1, j]]
    for n, k in ((5, 'r5'), (21, 'm21'), (63, 'm63'), (126, 'm126'), (252, 'm252')): e[k] = at(C / np.vstack([np.full((n, C.shape[1]), np.nan), C[:-n]]) - 1)
    e['hi'] = at(C / pd.DataFrame(np.asarray(D['h'])).rolling(252, min_periods=120).max().values); e['vol'] = at(np.log(c).diff().rolling(60, min_periods=30).std().values); e['s50'] = at(C / c.rolling(50, min_periods=30).mean().values); e['s200'] = at(C / c.rolling(200, min_periods=120).mean().values)
    e['adv2'], e['mc2'], e['el2'], e['px2'] = at(adv), at(D['mc']), at(el), at(D['raw_c']); e['ladv'], e['lmc'], e['lpx'] = np.log(np.maximum(e.adv2, 1)), np.log(e.mc2), np.log(e.px2); m20 = pd.DataFrame(np.asarray(D['dv'])).rolling(20, min_periods=10).median().fillna(0).cummax().values; e['seen5'] = at(m20) >= 5e6
    e['p1550'], e['op'], e['p0935'], e['p1000'], e['cl1'], e['cl2'], e['clR'], e['pre_c'], e['post_c1'], e['vR'], e['v1'] = [np.asarray(M)[r, j] for M, r in ((D['p1550'], R - 1), (o, R), (D['p0935'], R), (D['p1000'], R), (D['c'], R - 1), (C, R - 2), (C, R), (D['pre_c'], R), (D['post_c'], R - 1), (D['dv'], R), (D['dv'], R - 1))]
    e = e.sort_values(['cik', 'R']).reset_index(drop=True); G = e.groupby('cik')
    for k in ('on', 'cc', 'oc'): x = G['x_' + k]; e[k + '1'] = x.shift(1); e[k + '4'] = x.transform(lambda s: s.shift().rolling(4, min_periods=2).mean()); e[k + '8'] = x.transform(lambda s: s.shift().rolling(8, min_periods=4).mean()); e[k + '_3'] = x.shift(3)
    e['abs6'] = e.x_cc.abs().groupby(e.cik).transform(lambda s: s.shift().rolling(6, min_periods=2).mean()); D_ = D['dates']; e['day'] = D_[e.R.values]; e['ann'] = e.ts.dt.normalize()
    # date shift versus the same-quarter release a year ago
    dy = e.day.values.astype('datetime64[D]').astype('int64'); ck = e.cik.values; ds = np.full(len(e), np.nan)
    for i in range(len(e)):
        for k in range(i - 1, max(i - 7, -1), -1):
            if ck[k] != ck[i]: break
            if 330 <= dy[i] - dy[k] <= 400: ds[i] = dy[i] - dy[k] - 364; break
    e['dshift'] = ds; fq = fundamentals(D)
    # last quarter whose report was accepted before the entry session, and the quarter end this release is about = latest quarter end known by calendar (previous period end + 91 days)
    e['asof'] = D_[e.R.values - 1]; L = fq.dropna(subset=['acc']).copy(); L['acc'] = L.acc.astype('datetime64[ns]'); L = L.sort_values('acc'); L['per'] = L.period; e['asof'] = e['asof'].astype('datetime64[ns]'); e = pd.merge_asof(e.sort_values('asof'), L.drop(columns='period'), left_on='asof', right_on='acc', by='cik', allow_exact_matches=False, tolerance=pd.Timedelta('200D')); e['ep'], e['sp'] = e.tni / e.mc2, e.trv / e.mc2
    lag = (e.ann - e.per).dt.days; e['late'] = np.where(lag > 0, (lag - 1) % 91.3, np.nan); e['spy20'] = D['SPY'].values[e.R.values - 2] / D['SPY'].values[np.maximum(e.R.values - 22, 0)] - 1; e['y'] = e.op / e.p1550 - 1
    e[ALL] = e[ALL].astype(float).replace([np.inf, -np.inf], np.nan); e = e[(e.adv2 >= 1e6) & (e.px2 >= 2) & np.isfinite(e.y)].sort_values(['R', 'j']).reset_index(drop=True); e.to_parquet(f); return e
def est_cost(D, z, usd=1.25e4): return np.array([cost(D, r, j, usd, 'close') + cost(D, r, j, usd, 'open') for r, j in zip(z.R.values - 2, z.j.values)])
def model(D, z, X=ALL, seeds=5, y='y'):
    """walk-forward half-yearly: ridge on uniform ranks + boosted trees, all releases, and the same on after-close releases, averaged for after-close ones"""
    from sklearn.linear_model import Ridge; from sklearn.ensemble import HistGradientBoostingRegressor as GB
    Y = z[y].clip(-.15, .15).values; R = z.R.values; aft = (z.kind == 'aft').values; out = np.zeros((2, len(z))); d = D['dates']; V = z[X].values.astype(float); done = np.zeros(len(z), bool)
    for yr in range(2015, 2021):
        for h in (1, 7):
            a = d.searchsorted(pd.Timestamp(yr, h, 1)); b = d.searchsorted(pd.Timestamp(yr + (h == 7), 7 if h == 1 else 1, 1)); te = (R >= a) & (R < b); done |= te
            for m, sub in enumerate((np.ones(len(z), bool), aft)):
                tr = sub & (R < a - 5) & np.isfinite(Y); S = [np.sort(V[tr, k][np.isfinite(V[tr, k])]) for k in range(len(X))]; rk = lambda A: np.column_stack([np.where(np.isfinite(A[:, k]), (np.searchsorted(S[k], A[:, k], 'left') + np.searchsorted(S[k], A[:, k], 'right')) / 2 / len(S[k]) - .5, 0.) for k in range(len(X))]); A, T = rk(V[tr]), rk(V[te]); p = Ridge(alpha=.05 * tr.sum()).fit(A, Y[tr]).predict(T); g = np.mean([GB(max_iter=[80, 100, 120, 150, 180][s % 5], learning_rate=.03, max_leaf_nodes=6, min_samples_leaf=300, l2_regularization=10, random_state=100 + s, early_stopping=False).fit(A, Y[tr]).predict(T) for s in range(seeds)], 0); out[m, te] = (p + g) / 2
    p = np.where(aft, out.mean(0), out[0]); return np.where(done, p, np.nan)
def cal(z): return z[(z.dshift.abs() <= 10) | (z.dshift.isna() & z.late.between(20, 75))]
def night_trades(z, th, total=.5, cap=.5, px='op'): k = z[z.el2.astype(bool) & (z.edge > th) & np.isfinite(z[px])].copy(); n = k.groupby('R').j.transform('size'); return pd.DataFrame(dict(t_in=k.R - 1, ph_in=1, j=k.j, px_in=k.p1550, kin='close', t_out=k.R, ph_out=0, px_out=k[px], kout='open', w=np.minimum(cap, total / n), prio=k.edge, i=k.index))
def simple_score(z):
    F = ['on1', 'on4', 'on_3', 'm63', 'm126', 'hi']; R = z.R.values; P = np.full((len(z), 6), np.nan)
    for t in np.unique(R):
        i = np.where(R == t)[0]; h = np.where((R >= t - 252) & (R < t))[0]
        if len(h) < 100: continue
        for k, f in enumerate(F): v = np.sort(z[f].values[h]); v = v[np.isfinite(v)]; x = z[f].values[i]; P[i, k] = np.where(np.isfinite(x), (np.searchsorted(v, x, 'left') + np.searchsorted(v, x, 'right')) / 2 / max(len(v), 1), np.nan)
    return np.where(np.isfinite(P).sum(1) >= 3, np.where(np.isfinite(P), P, .5).mean(1), np.nan)
def simple_pred(D, z):
    S = simple_score(z); p = np.full(len(z), np.nan); Y = z.y.clip(-.15, .15).values; yr = D['dates'].year.values[z.R.values]
    for y in range(2015, 2021): a = D['dates'].searchsorted(pd.Timestamp(y, 1, 1)); tr = (z.R.values < a - 5) & np.isfinite(S); b = np.polyfit(S[tr], Y[tr], 1); k = yr == y; p[k] = np.polyval(b, S[k])
    return p

# ---------------------------------------------------------------- crash_dip_touch
def panel_col(D, k):
    """a raw column of the design panel aligned with D's columns"""
    P = f'{lib.ROOT}/panel_design'; sid = pd.read_parquet(P + '/meta.parquet').sid; ix = pd.Series(range(len(sid)), sid).reindex(D['meta'].sid).values; return np.load(f'{P}/px_{k}.npy', mmap_mode='r')[:len(D['dates']), ix].astype('f8')
def dip_base(D):
    if '_dip' in D: return D['_dip']
    c = pd.DataFrame(np.asarray(D['c'])).ffill(limit=5); C = c.values; lag_ = lambda n: np.vstack([np.full((n, C.shape[1]), np.nan), C[:-n]]); m20 = pd.DataFrame(np.asarray(D['dv'])).rolling(20, min_periods=10).median().fillna(0).cummax().values; adv = np.asarray(D['adv']); px = np.asarray(D['raw_c']); hs = K.hs(px, np.maximum(adv, 1e5), D['mc'], 'base'); pen = np.maximum(.01, hs * px) * np.asarray(D['c']) / px
    S = dict(vol=np.log(c).diff().rolling(20, min_periods=15).std().values, r63=C / lag_(63) - 1, r10=C / lag_(10) - 1, ok=np.asarray(D['elig']) & (m20 >= 5e6)); D['_dip'] = ({k: np.vstack([np.zeros((1, C.shape[1])), v[:-1]]) for k, v in S.items()}, np.nan_to_num(pen, nan=.01), C); return D['_dip']
def exit_path(D, t, j, px, hold, tgt):
    """sell limit at px*(1+tgt) from the next session on (trade-through by pen; an open above it sells at the open), else the closing print of row t+hold; vanished names: last price less the haircut"""
    _, pen, _ = dip_base(D); o, h, c = D['o'], D['h'], D['c']; L = int(D['lastidx'][j]); T = len(c); end = min(t + hold, T - 1); g = px * (1 + tgt) if tgt else np.inf
    for u in range(t + 1, end + 1):
        if u > L: return u, 0, float(lastpx(D, L, j)) * (1 - D['haircut'][j]), 'close', 'gone'
        if not np.isfinite(o[u, j]): continue
        if o[u, j] >= g: return u, 0, float(o[u, j]), 'open', 'target_open'
        if h[u, j] >= g + pen[u, j]: return u, 0, g, 'limit', 'target'
    return end, 1, float(lastpx(D, end, j)), 'close', 'time'
def lastpx(D, u, j):
    c = D['c']
    while not np.isfinite(c[u, j]): u -= 1
    return c[u, j]
def dip_trades(D, dip=.10, hold=21, tgt=.2, vol=.05, r63=-.3, r10=-.2, K_=3, order='near', seed=0, drop=('TYG', 'NORD', 'MONT'), mask=None, penx=1.):
    S, pen, C = dip_base(D); o, l, pc = D['o'], D['l'], np.asarray(D['pc']); lim = pc * (1 - dip); sig = (S['ok'] > 0) & (S['vol'] > vol) & ((S['r63'] < r63) | (S['r10'] < r10)) & ~D['meta'].ticker.isin(drop).values
    if mask is not None: sig = sig & mask
    f = sig & (o > lim) & (l <= lim - penx * pen) & (np.asarray(D['raw_c']) > 0); t, j = np.where(f); keep = t < len(o) - 1; t, j = t[keep], j[keep]; rng = np.random.default_rng(seed); rows = []
    for a, b in zip(t, j): e = exit_path(D, a, b, lim[a, b], hold, tgt); rows.append((a, 0, b, lim[a, b], 'limit', e[0], e[1], e[2], e[3], 1 / K_, -o[a, b] / lim[a, b] if order == 'near' else rng.random(), e[4]))
    return pd.DataFrame(rows, columns=['t_in', 'ph_in', 'j', 'px_in', 'kin', 't_out', 'ph_out', 'px_out', 'kout', 'w', 'prio', 'why'])
def touch_time(D, T, penx=1.):
    """minute of the first trade-through of the entry limit: exact from the minute cubes for names that have them (about $20M a day and up), else the bucket 0-5 / 5-30 / after 30 min from the opening-range lows (bucket middle)"""
    _, pen, _ = dip_base(D); lo5, lo30 = [panel_col(D, k) for k in ('orl5', 'orl30')]; t, j = T.t_in.values, T.j.values; need = T.px_in.values - penx * pen[t, j]; m = np.where(lo5[t, j] <= need, 2., np.where(lo30[t, j] <= need, 15., 180.)); ex = np.zeros(len(T), bool); yr = D['dates'].year.values[t]; F = panel_col(D, 'F')
    for y in range(2015, 2021):
        ix = pd.read_parquet(f'{lib.ROOT}/minute_design/{y}_ix.parquet').reset_index(drop=True); M = np.load(f'{lib.ROOT}/minute_design/{y}.npy', mmap_mode='r'); pos = pd.Series(ix.index.values, pd.MultiIndex.from_arrays([pd.to_datetime(ix.d), ix.sid])); pos = pos[~pos.index.duplicated()]
        for i in np.where(yr == y)[0]:
            k = pos.get((D['dates'][t[i]], D['meta'].sid.values[j[i]]))
            if k is None: continue
            l = np.asarray(M[k, :, 2]) / F[t[i], j[i]]; h = np.where(l <= need[i] * 1.0005)[0]
            if len(h): m[i] = h[0]; ex[i] = True
    return m, ex

# ---------------------------------------------------------------- two_clock_k2
def mom_data(D, repair=True, seen=True):
    """own repaired copies: three missed reverse splits (rows before the date are scaled), single bad opening prints (more than 20% away from 09:35) replaced by the 09:35 price"""
    key = ('_mom', repair, seen)
    if key in D: return D[key]
    A = {k: np.array(D[k], 'f8') for k in ('o', 'h', 'l', 'c', 'pc', 'p0935', 'p1000', 'p1550', 'atr')}; tk = D['meta'].ticker.values; d = D['dates']; A['p1030'] = panel_col(D, 'p1030')
    if repair:
        for t, day, r in (('ARNA', '2017-06-19', 10), ('AYTU', '2020-12-09', 10), ('BIOC', '2020-09-08', 10)):
            i = d.searchsorted(pd.Timestamp(day))
            for j in np.where(tk == t)[0]:
                if np.isfinite(A['c'][i, j]) and A['o'][i, j] / A['c'][i - 1, j] > 4:
                    for k in ('o', 'h', 'l', 'c', 'pc', 'p0935', 'p1000', 'p1030', 'p1550', 'atr'): A[k][:i, j] *= r
                    A['pc'][i, j] *= r; tr = np.fmax(A['h'][:, j], A['pc'][:, j]) - np.fmin(A['l'][:, j], A['pc'][:, j]); A['atr'][i:, j] = pd.Series(tr).rolling(20, min_periods=10).mean().values[i:]
    bad = np.abs(np.log(A['o'] / A['p0935'])) > .2; A['o'] = np.where(bad, A['p0935'], A['o']); adv = np.asarray(D['adv']); el = np.asarray(D['elig']).copy()
    if seen: el &= np.maximum.accumulate(adv >= 5e6, axis=0)
    el[:, np.isin(tk, ['NORD', 'TYG'])] = False; ff = pd.DataFrame(A['c']).ffill(); A['ff'] = ff.values; A['el1'] = np.vstack([np.zeros((1, len(tk)), bool), el[:-1]]); A['adv1'] = shift(adv); A['atrp1'] = shift(A['atr'] / A['c']); A['age1'] = np.cumsum(np.isfinite(A['c']), 0); A['hi1'] = shift(ff.cummax().values); A['w52'] = shift(ff.rolling(252, min_periods=200).max().values); D[key] = A; return A
def mom_trades(D, A, up10=.08, up15=.10, atr=.035, hold=10, lo=5e6, hi=2e8, level='ath', fillA='p1000', fillB='p1550', w=.5, gapmax=.15):
    L = np.where(A['age1'] > 500, A['hi1'], np.inf) if level == 'ath' else A['w52']; base = A['el1'] & (A['adv1'] >= lo) & (A['adv1'] < hi) & (A['atrp1'] >= atr); gap = A['o'] / A['pc'] - 1; T = len(A['c']); rows = []; last = D['lastidx']; hc = D['haircut']
    sa = base & (A['p1000'] > L) & (A['p1000'] / A['pc'] - 1 >= up10) & (gap < gapmax); pin = (gap >= .15) & (np.abs(A['p1550'] / A['p1000'] - 1) < .015); sb = base & (A['p1550'] > L) & (A['p1550'] / A['pc'] - 1 >= up15) & ~pin
    for s, ph, px, kin, pr in ((sa, 0, A[fillA] if isinstance(fillA, str) else fillA, 'open', 10.), (sb, 1, A[fillB] if isinstance(fillB, str) else fillB, 'close', 0.)):
        for t, j in zip(*np.where(s)):
            if not np.isfinite(px[t, j]) or t >= T - 1: continue
            u, n = t, 0                                                     # the 10th traded session, the entry day counting as 1
            while u < T and u <= last[j]:
                n += np.isfinite(A['c'][u, j])
                if n >= hold: break
                u += 1
            if u > last[j] and u < T: rows.append((t, ph, j, px[t, j], kin, u, 0, A['ff'][int(last[j]), j] * (1 - hc[j]), 'close', w, pr + A['atrp1'][t, j]))
            else: u = min(u, T - 1); rows.append((t, ph, j, px[t, j], kin, u, 1, A['ff'][u, j], 'close', w, pr + A['atrp1'][t, j]))
    return pd.DataFrame(rows, columns=['t_in', 'ph_in', 'j', 'px_in', 'kin', 't_out', 'ph_out', 'px_out', 'kout', 'w', 'prio'])

def main(cmd):
    D = K.load(); out = []
    if cmd in ('earn', 'simple'):
        z = nights(D); z['est'] = est_cost(D, z); z['edge'] = (model(D, z) if cmd == 'earn' else simple_pred(D, z)) - z.est; z = cal(z).reset_index(drop=True); z = z if cmd == 'earn' else z[z.kind == 'aft'].reset_index(drop=True); X = night_trades(z, .001 if cmd == 'earn' else 0.); Q = D; n = 30
    if cmd == 'dip': X = dip_trades(D); Q = D; n = 3
    if cmd == 'mom': A = mom_data(D); Q = dict(D); Q['c'] = A['c']; X = mom_trades(Q, A); n = 2
    for lv, mu in (('base', 1.), ('opt', 1.), ('base', 2.)):
        r = sim(Q, X, n, lv, mu); show(f'{cmd} {lv} x{mu:.0f}', r)
        if (lv, mu) == ('base', 1.): print('   without the best 5 days', round(exbest(r['r']), 4))
if __name__ == '__main__': main(sys.argv[1])
