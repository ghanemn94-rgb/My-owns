"""Timing test: 15 random coin-days per column recomputed from the raw files with own code; at which source day does the value end? Also prints where the recomputation with the documented day fails. SEED=... for other draws"""
from raw import *
d = pd.read_parquet(S + '/fundamentals.parquet').set_index(['ent', 'date']).sort_index(); m = pd.read_csv(B + '/map.csv').fillna('').set_index('ent'); rng = np.random.default_rng(int(os.environ.get('SEED', 7)))
STN = {'REI': ['Reinetwork'], 'EDU Chain': ['EDU Chain', 'Edu_chain'], 'Oasis Sapphire': [], 'OntologyEVM': []}; OWN = {'ANY': 'MULTI', 'MULTI': 'ANY', '1INCH': 'ST1INCH', 'BOT': 'AUCTION', 'BNT': 'VBNT', 'CETUS': 'XCETUS', 'ILV': 'SILV SILV2', 'JOE': 'SJOE VEJOE', 'KAITO': 'SKAITO', 'KNC': 'KNCL', 'MAV': 'VEMAV', 'QUICK': 'DQUICK', 'RENDER': 'RNDR', 'RNDR': 'RENDER', 'SRM': 'MSRM', 'STG': 'VESTG', 'SUSHI': 'XSUSHI', 'THE': 'VETHE', 'TNSR': 'TENSOR', 'VELODROME': 'VELO', 'WNXM': 'NXM'}
SKIP = {'6942'}; memo = {}
def g(k, f):
    if k not in memo: memo[k] = f()
    return memo[k]
def src(e):
    P, Q = [], []
    for x in m.loc[e, 'defillama'].split('; '): (Q if x.startswith('chain:') else P).append(x[6:] if x.startswith('chain:') else x.split(':')[0]) if x else None
    a = re.search(r'activity=(\S+)', m.loc[e, 'coinmetrics']); c = re.search(r'mcap=(\S+)', m.loc[e, 'coinmetrics']); return P, Q, a and a[1], c and c[1]
def tvlp(i, what, tok):
    z = g('raw_tvl' + i, lambda: rd('tvl_p' + i))
    if not z or not z.get('tvl'): return None
    t = S_([(x['date'], x['totalLiquidityUSD']) for x in z['tvl']])
    if what == 'tvl': return t
    if what == 'st': y = z['chainTvls'].get('staking', {}).get('tvl'); return S_([(x['date'], x['totalLiquidityUSD']) for x in y]) if y else None
    own = {tok, *OWN.get(tok, '').split()}; ti = z.get('tokensInUsd') or []; return (t - S_([(x['date'], sum(float(v or 0) for k, v in x['tokens'].items() if k.upper() in own)) for x in ti]).reindex(t.index)).clip(lower=0).fillna(t) if ti else t
def scrub(v, eq, carry):
    out = {}; same = zeros = 0; prev = None; big = []
    for t, x in v.items():
        same = same + 1 if x == prev else 0; prev = x; med = np.median(np.abs(big[-30:])) if big else 0; miss = same >= eq and abs(x) >= 1000
        if med >= 10000 and abs(x) < med / (10 if carry else 1000): zeros += 1; miss = miss or zeros <= 3
        else: zeros = 0
        if not miss: out[t] = x
        if abs(x) >= 1: big.append(x)
    s = pd.Series(out, dtype=float); return s.reindex(pd.date_range(s.index[0], v.index[-1])).ffill(limit=3).dropna() if carry and len(s) else s
FL = {'fees': 'fees', 'rev': 'rev', 'holders': 'hold', 'dexvol': 'dex', 'ecofees': 'ecofees', 'ecorev': 'ecorev'}
def series(col, e):
    P, Q, a, c = src(e); b = col.split('_')[0]; tok = e.split('#')[0]
    if b in FL: r = [g(n, lambda n=n: (lambda z: None if z is None else S_(z))(ch(n))) for n in ([f'{FL[b]}_p{i}' for i in P] if b in ('fees', 'rev', 'holders') or not Q else []) + [f'{FL[b]}_c{x}' for x in Q]]
    elif col == 'tvl' and Q: r = [g('tc' + x, lambda x=x: (lambda z: None if not z else S_([(y['date'], y['tvl']) for y in z]))(rd('tvl_c' + x))) for x in Q]
    elif col.startswith('tvl'): r = [g(col + tok + i, lambda i=i: tvlp(i, {'tvl': 'tvl', 'tvl_staking': 'st', 'tvl_exown': 'ex'}[col], tok)) for i in P if i not in SKIP]
    elif col == 'stables_chain': r = [g('s' + s, lambda s=s: (lambda z: None if not z else S_([(y['date'], (y.get('totalCirculating') or {}).get('peggedUSD')) for y in z]))(rd('stab_c' + s))) for x in Q for s in STN.get(x, [x])]
    else:
        x = g('cm_' + str(a), lambda: cm(a)) if a else None; y = g('cm_' + str(c), lambda: cm(c)) if c else None
        r = [{'adr_act': lambda: x.AdrActCnt, 'tx_cnt': lambda: x.TxCnt, 'cm_fees': lambda: x.FeeTotNtv * x.PriceUSD, 'mvrv': lambda: x.CapMVRVCur, 'mcap_cm': lambda: x.CapMrktCurUSD, 'supply_cm': lambda: x.SplyCur, 'mcap_est': lambda: y.CapMrktEstUSD, 'supply_est': lambda: y.CapMrktEstUSD / y.PriceUSD,
              'mcap': lambda: x.CapMrktCurUSD if tok in LED and a else y.CapMrktEstUSD}[re.sub(r'_\d+d$', '', col)]()]
    return [scrub(v.dropna(), 30 if col == 'stables_chain' else 1, col[:3] in ('tvl', 'sta')) if b in FL or col[:3] in ('tvl', 'sta') else v.dropna() for v in r if v is not None and v.notna().any()]
LED = set('BTC BCC BCH BCHABC BCHSV LTC DASH ETH ETC ZEC XVG BTG XEM DCR DGB ADA OMG GNT'.split())
cols = [c for c in d.columns if not c.endswith(('_seen_days', '_live_share')) and c != 'kind']; D1 = pd.Timedelta(days=1); fail = {}
print('column: hits when the window ends at source day t+1 | t | t-1 | t-2; documented day = t-1 (t-2 for DefiLlama flows of rows 2024-07-25..2025-03-10)')
for col in cols:
    v = d[col].dropna(); v = v[v != 0]; pick = v.iloc[rng.choice(len(v), 15, replace=False)]; w = re.search(r'_(\d+)d$', col); w = int(w[1]) if w else 1; avg = col.startswith(('adr', 'tx')); hit = {-1: 0, 0: 0, 1: 0, 2: 0}; good = 0; bad = []
    for (e, t), val in pick.items():
        R = series(col, e); doc = 2 if col.split('_')[0] in FL and pd.Timestamp('2024-07-25') <= t <= pd.Timestamp('2025-03-10') else 1; res = {}
        for sh in hit:
            end = t - sh * D1; idx = pd.date_range(end - (w - 1) * D1, end); tot = 0.
            for x in R:
                f = x.index[x.values != 0]
                if not len(f) or f[0] > end: continue
                y = x.reindex(idx); y = y[y.index >= (f[0] if len(R) > 1 else idx[0])]
                if y.notna().any(): tot += y.mean() * (1 if avg else len(y))
            res[sh] = tot; hit[sh] += bool(np.isclose(tot, val, rtol=1e-6))
        ok = bool(np.isclose(res[doc], val, rtol=1e-6)); good += ok
        if not ok: bad.append((e, str(t.date()), '%.5g' % val, '%.5g' % res[doc]))
    print(f'{col:16s} {hit[-1]:3d} {hit[0]:3d} {hit[1]:3d} {hit[2]:3d}  documented day: {good}/15', bad[:4], flush=True)
