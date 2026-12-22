"""Data loading (with a hard out-of-sample lock), causal features and strategy definitions."""
import os, json, numpy as np, pandas as pd
DESIGN_END = '2020-12-31'
ROOT = os.environ.get('HQ_ROOT', '/tmp/claude-0/s/634671056335/scratchpad')

def load(design=True, min_adv=20e6, min_px=5.0, universe='halal'):
    """design=True truncates every array at 2020-12-31 before anything is computed. design=False requires the freeze file to exist."""
    if not design and not os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'FROZEN.json')): raise RuntimeError('OOS is locked until FROZEN.json is committed')
    P = f'{ROOT}/panel_design' if design else f'{ROOT}/panel'; S = np.load(f'{P}/screen.npz'); dates = pd.DatetimeIndex(pd.read_parquet(f'{P}/dates.parquet').d); meta = pd.read_parquet(f'{P}/meta.parquet'); fl = pd.read_parquet(f'{P}/filings.parquet', columns=['cik', 'sic', 'accepted']).sort_values('accepted').drop_duplicates('cik', keep='last'); meta['sic'] = pd.to_numeric(meta.cik.map(fl.set_index('cik').sic), errors='coerce')
    T = dates.searchsorted(pd.Timestamp(DESIGN_END), side='right') if design else len(dates); D = {k: np.load(f'{P}/px_{k}.npy', mmap_mode='r')[:T].astype('float64') for k in ['o', 'h', 'l', 'c', 'v', 'dv', 'raw_c', 'pre_c', 'pre_v', 'post_c', 'p0935', 'p1000', 'p1550', 'orh5', 'orl5', 'orv5', 'orh30', 'orl30', 'orv30', 'orb5_e', 'orb5_x', 'orb30_e', 'orb30_x']}
    D.update(dates=dates[:T], meta=meta, halal=S['halal'][:T], biz=S['biz'], mc=S['mc'][:T].astype('float64'), adv=np.nan_to_num(S['adv'][:T].astype('float64')))
    c = D['c']; has = ~np.isnan(c); last = T - 1 - np.argmax(has[::-1], axis=0); last[~has.any(0)] = -1
    D['lastidx'] = np.where(last >= T - 8, T + 1, last)
    ff = pd.DataFrame(c).ffill().values; lc = ff[-1]; p60 = ff[np.maximum(last - 60, 0), np.arange(c.shape[1])]
    D['haircut'] = np.where((D['lastidx'] <= T) & (lc / p60 < 0.6), 0.30, 0.0)                                                 # Shumway-style -30% for performance-related disappearances
    big = (D['mc'] >= 10e9) & (D['adv'] >= 100e6); D['cost'] = np.where(big, .0005, np.where(D['adv'] >= 20e6, .0010, .0020))
    liq = (D['adv'] >= min_adv) & (D['raw_c'] >= min_px) & has; D['liq'] = liq & D['biz'][None, :]
    D['elig'] = {'halal': liq & D['halal'], 'all': liq}[universe]
    pc = np.vstack([np.full(c.shape[1], np.nan), ff[:-1]]); tr = np.fmax(D['h'], pc) - np.fmin(D['l'], pc); D['pc'] = pc; D['atr'] = pd.DataFrame(tr).rolling(20, min_periods=10).mean().values
    use = (D['liq'] | D['elig']).any(0); n = len(use)                                                                      # drop columns that never qualify
    for k, a in list(D.items()):
        if isinstance(a, np.ndarray) and a.shape[-1] == n: D[k] = a[..., use]
    D['meta'] = meta[use].reset_index(drop=True); y = pd.read_parquet(f'{ROOT}/yh/yahoo_px.parquet', filters=[('ticker', 'in', ['SPY', 'SPSK', 'QQQ', 'SPUS'])])
    for k in ['SPY', 'SPSK', 'QQQ', 'SPUS']: D[k] = y[y.ticker == k].drop_duplicates('d').set_index('d').adj.reindex(D['dates']).ffill(limit=3)
    D['spsk'] = D['SPSK'].pct_change(fill_method=None).values; return D

# ---------- causal features (value at row t uses data up to the close of t) ----------
df = pd.DataFrame
def ret(c, n, skip=0): f = df(c).ffill(limit=5).values; o = np.full_like(f, np.nan); o[n:] = f[n - skip:len(f) - skip] / f[:-n] - 1; return o
def sma(x, n): return df(x).ffill(limit=5).rolling(n, min_periods=int(n * .8)).mean().values
def rmax(x, n): return df(x).rolling(n, min_periods=int(n * .7)).max().values
def rmin(x, n): return df(x).rolling(n, min_periods=int(n * .7)).min().values
def lag(x, n=1): o = np.full_like(np.asarray(x, 'float64'), np.nan); o[n:] = x[:-n]; return o
def vol(c, n): return df(np.log(df(c).ffill(limit=5).values)).diff().rolling(n, min_periods=int(n * .8)).std().values
def rank(x, mask): return df(np.where(mask, x, np.nan)).rank(axis=1, pct=True).values
def rsi(c, n):
    d = df(c).ffill(limit=5).diff(); u = d.clip(lower=0).ewm(alpha=1 / n, min_periods=n).mean(); w = (-d).clip(lower=0).ewm(alpha=1 / n, min_periods=n).mean(); return (100 - 100 / (1 + u / w.replace(0, 1e-12))).values
def every(D, n, off=0): m = np.zeros(len(D['dates']), bool); m[off::n] = True; return m
def weekly(D): w = D['dates'].isocalendar().week.values; m = np.ones(len(w), bool); m[:-1] = w[1:] != w[:-1]; m[-1] = False; return m      # last session of each week
def regime(D, kind='spy200'):
    s = D['SPY']; a = (s > s.rolling(200).mean()).values
    if kind == 'none': return np.ones(len(s))
    if kind == 'spy200': return a.astype(float)
    m = D['liq']; b50 = df(np.where(m, D['c'] > sma(D['c'], 50), np.nan)).mean(axis=1).values; b200 = df(np.where(m, D['c'] > sma(D['c'], 200), np.nan)).mean(axis=1).values
    if kind == 'breadth': return (b50 > .4).astype(float)
    if kind == 'either': return (a | (b50 > .6)).astype(float)
    if kind == 'both': return (a & (b50 > .35)).astype(float)
    if kind == 'fast': return ((s > s.rolling(200).mean()) | (s > s.rolling(50).mean())).values.astype(float)
    if kind == 'thrust':                                                                    # SPY trend OR 60 sessions after a breadth thrust (share of stocks above their 50-day average goes from <25% to >55% within 30 sessions)
        q = pd.Series(b50); th = (q > .55) & (q.rolling(30).min() < .25); return (a | (th.rolling(60, min_periods=1).max() > 0).values).astype(float)
    if kind == 'b200': return (b200 > .45).astype(float)

def growth(D, design=True):
    """Point-in-time quarterly fundamentals from XBRL (known only after SEC acceptance): revenue YoY growth, its acceleration, and change in net margin."""
    if '_g' in D: return D['_g']
    P = f'{ROOT}/panel_design' if design else f'{ROOT}/panel'; REV = ['Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'RevenueFromContractWithCustomerIncludingAssessedTax', 'SalesRevenueNet', 'SalesRevenueGoodsNet', 'SalesRevenueServicesNet']
    f = pd.read_parquet(f'{P}/facts.parquet', filters=[('tag', 'in', REV + ['NetIncomeLoss']), ('qtrs', 'in', [1, 3, 4])]); f = f[f.cik.isin(set(D['meta'].cik)) & (f.uom == 'USD')]; f['k'] = np.where(f.tag == 'NetIncomeLoss', 'ni', 'rev')
    f = f.sort_values('accepted').drop_duplicates(['cik', 'tag', 'qtrs', 'period'], keep='first'); g = f.groupby(['cik', 'k', 'qtrs', 'period']).agg(value=('value', 'max'), acc=('accepted', 'min')).reset_index()
    q1 = g[g.qtrs == 1]; q4 = g[g.qtrs == 4]; q3 = g[g.qtrs == 3].rename(columns={'value': 'v3', 'period': 'p3'})[['cik', 'k', 'p3', 'v3']]
    q4 = q4.sort_values('period').assign(period=lambda d: d.period.astype('datetime64[ns]')); q3 = q3.sort_values('p3').assign(p3=lambda d: d.p3.astype('datetime64[ns]'))
    x = pd.merge_asof(q4, q3, left_on='period', right_on='p3', by=['cik', 'k'], tolerance=pd.Timedelta('110D')).dropna(subset=['v3']); x['value'] = x.value - x.v3
    q = pd.concat([q1, x[q1.columns]]).sort_values('acc').drop_duplicates(['cik', 'k', 'period'], keep='first'); q = q.pivot(index=['cik', 'period'], columns='k', values='value').join(q.groupby(['cik', 'period']).acc.max()).reset_index(); q['period'] = q.period.astype('datetime64[ns]')
    q = q.sort_values('period'); py = q[['cik', 'period', 'rev', 'ni']].rename(columns={'period': 'pp', 'rev': 'rev0', 'ni': 'ni0'}); q['tgt'] = q.period - pd.Timedelta('365D')
    q = pd.merge_asof(q.sort_values('tgt'), py, left_on='tgt', right_on='pp', by='cik', direction='nearest', tolerance=pd.Timedelta('25D')); q['g'] = np.where(q.rev0 > 1e6, q.rev / q.rev0 - 1, np.nan); q['dm'] = np.where((q.rev0 > 1e6) & (q.rev > 1e6), q.ni / q.rev - q.ni0 / q.rev0, np.nan)
    q = q.sort_values(['cik', 'period']); q['acc_g'] = q.g - q.groupby('cik').g.shift(); q['prof'] = (q.ni > 0).astype(float)
    a = pd.to_datetime(q.acc); eff = a.where(a.dt.hour < 16, a + pd.Timedelta('1D')).dt.normalize(); T = len(D['dates']); q['t'] = D['dates'].searchsorted(eff); q = q[q.t < T].sort_values('acc'); uc = pd.Index(sorted(q.cik.unique())); col = uc.get_indexer(D['meta'].cik); D['_g'] = {}
    for k in ['g', 'acc_g', 'dm', 'prof']:
        m = np.full((T, len(uc)), np.nan); m[q.t.values, uc.get_indexer(q.cik)] = q[k].values; m = df(m).ffill(limit=100).values; o = np.full((T, len(col)), np.nan); o[:, col >= 0] = m[:, col[col >= 0]]; D['_g'][k] = o
    return D['_g']
