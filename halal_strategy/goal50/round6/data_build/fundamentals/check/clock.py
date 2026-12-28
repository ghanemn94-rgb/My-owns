"""Clock time behind the labels, by price identity on the same day (no later prices as outcome): ETH, BTC, BNB, SOL prices implied by DefiLlama's token breakdowns and CoinMetrics PriceUSD against panel closes; market-wide file against the raw series"""
from raw import *
z = np.load(S + '/coins.npz'); cal = pd.DatetimeIndex(z['cal']); ent = list(z['ent'].astype(str)); C = np.log(pd.DataFrame(z['c'], cal, ent)); ref = {'WETH': 'ETH#0', 'ETH': 'ETH#0', 'WBTC': 'BTC#0', 'BNB': 'BNB#0', 'WBNB': 'BNB#0', 'SOL': 'SOL#0'}; out = []
for f in sorted(os.listdir(B + '/http')):
    n = urllib.parse.unquote(f[:-8]); d = rd(n) if n.startswith('tvl_p') else None
    if not isinstance(d, dict) or not d.get('tokensInUsd') or not d.get('tokens'): continue
    A = {day(x['date']): x['tokens'] for x in d['tokens']}; V = {day(x['date']): x['tokens'] for x in d['tokensInUsd']}
    for t, e in ref.items():
        p = {k: float(V[k][t]) / float(A[k][t]) for k in V if k in A and V[k].get(t) and A[k].get(t) and float(A[k][t]) > 0 and float(V[k][t]) > 1000}
        if len(p) < 60: continue
        s = np.log(pd.Series(p)); s.index = pd.to_datetime(s.index); s = s.reindex(cal)
        if (s - C[e]).abs().median() > .1: continue
        q = pd.DataFrame({'end of D+1': (s - C[e].shift(-1)).abs(), 'end of D': (s - C[e]).abs(), 'start of D': (s - C[e].shift(1)).abs()}).dropna()
        out += [(n, t, g.median().idxmin()) for _, g in q.groupby(q.index.to_period('Q')) if len(g) >= 30]
o = pd.DataFrame(out, columns='n t best'.split()); print('value locked: price inside label D is that of', o.best.value_counts().to_dict(), 'protocols', o.n.nunique())
for a, e in (('btc', 'BTC#0'), ('eth', 'ETH#0'), ('link', 'LINK#0'), ('apt', 'APT#0')): p = np.log(cm(a).PriceUSD.reindex(cal)); print('CoinMetrics', a, 'median gap of price[D] to close of D+1/D/D-1', [round(float((p - C[e].shift(-k)).abs().median()), 4) for k in (1, 0, -1)])
m = pd.read_parquet(S + '/fundamentals_mkt.parquet').set_index('date'); f = S_([(a['timestamp'], float(a['value'])) for a in rd('mkt_fng')['data']]).reindex(m.index); print('fear_greed row D = label D', float(np.isclose(f, m.fear_greed)[f.notna()].mean()))
rng = np.random.default_rng(3); src = {'stables_total': S_([(a['date'], a['totalCirculating']['peggedUSD']) for a in rd('mkt_stables')]), 'dexvol_total_1d': S_(ch('mkt_dex')), 'fees_total_1d': S_(ch('mkt_fees')), 'rev_total_1d': S_(ch('mkt_rev')), 'tvl_total': S_([(a['date'], a['tvl']) for a in rd('mkt_tvl')]), 'btc_mvrv': cm('btc').CapMVRVCur, 'eth_mvrv': cm('eth').CapMVRVCur}
W = [(c, s, 1, 0) for c, s in src.items()] + [(f'{k}_total_{n}d', src[f'{k}_total_1d'], n, 0) for k in ('dexvol', 'fees', 'rev') for n in (7, 30)] + [(f'{a}_{k}_{n}d', cm(a)[x], n, 1) for a in ('btc', 'eth') for k, x in (('adr_act', 'AdrActCnt'), ('tx_cnt', 'TxCnt')) for n in (7, 30)]
for c, s, n, avg in W:
    v = m[c].dropna(); t = v.index[rng.choice(len(v), 15, replace=False)]; hit = {}
    for lag in (0, 1, 2): hit[lag] = [bool(np.isclose(s.loc[a - pd.Timedelta(days=n - 1 + lag):a - pd.Timedelta(days=lag)].mean() * (1 if avg else n), v[a], rtol=1e-6)) for a in t]
    doc = [hit[2 if c.split('_')[0] in ('dexvol', 'fees', 'rev') and pd.Timestamp('2024-07-25') <= a <= pd.Timestamp('2025-03-10') else 1][i] for i, a in enumerate(t)]; print(f'{c:18s} documented day {sum(doc)}/15, label of the same day t {sum(hit[0])}/15')
