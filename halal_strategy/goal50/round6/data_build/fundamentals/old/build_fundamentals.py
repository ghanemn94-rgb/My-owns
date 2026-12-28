"""Step 5: build sealed/fundamentals.parquet, sealed/fundamentals_mkt.parquet, map.csv and coverage tables from ./http.
Rerun order: fetch_fundamentals.py, fetch_cm.py, adapter_dates.py, check_ids.py, build_fundamentals.py (idx/ holds the index files, spec.py the mapping).
Timing: a source value labelled day D covers D (flows) or is a snapshot of D (levels); it is written to row D+1. Fear & greed (published 00:00 UTC of its own day) stays on its day. All windows look back only.
CoinMetrics exchange flows are downloaded but NOT written: their status-time shows the history was recomputed in 2026 with address tags known only then."""
import os, re, gzip, json, csv, sys, datetime as dt, numpy as np, pandas as pd
from fetch_cm import *
import fetch_cm
R6 = os.path.abspath(B + '/../..'); OUTD = R6 + '/sealed'
z = np.load(OUTD + '/coins.npz'); cal = pd.DatetimeIndex(z['cal']).as_unit('ns'); ent = z['ent'].astype(str); C = z['c']; QV = z['qv']
FULL = pd.date_range('2015-01-01', cal[-1]); LAG = pd.Timedelta(days=1)
def load(name):
    p = fn(name)
    if not os.path.exists(p): return None
    d = json.load(gzip.open(p)); return None if isinstance(d, dict) and '_http' in d else d
def ser(ts, v):
    """daily series on the source's own day label; first point of a day wins (the extra last point is the running day)"""
    s = pd.Series(pd.to_numeric(pd.Series(v), errors='coerce').values, index=pd.to_datetime(np.array(ts, 'f8').astype('i8'), unit='s').floor('D').as_unit('ns'))
    s = s[~s.index.duplicated()].sort_index(); return s.reindex(FULL)
def lead(s):
    """no value before the first non-zero one"""
    f = s.index[(s.fillna(0) != 0)]; return s.where(s.index >= f[0]) if len(f) else s * np.nan
def chart(name):
    d = load(name)
    if not d or not d.get('totalDataChart'): return None
    a = d['totalDataChart']; return ser([x[0] for x in a], [x[1] for x in a])
def combine(parts, start_with=None):
    """causal sum of versions: a gap of up to 3 days is carried forward; a longer gap makes the total NaN while the missing part was >5% of the (trailing) total, up to 30 days; after 30 days without data the part counts as ended"""
    parts = [p for p in parts if p is not None and p.notna().any()]
    if not parts: return None
    X = pd.concat(parts, axis=1); X.columns = range(X.shape[1]); F = X.ffill(limit=3); live = F.notna(); seen = X.notna().cummax()
    recent = X.notna().rolling(33, min_periods=1).max() > 0; miss = seen & ~live & recent
    m = X.rolling(30, min_periods=1).mean().ffill(limit=33); tot = F.sum(axis=1, min_count=1); mt = m.where(miss).abs().sum(axis=1); base = m.where(recent).abs().sum(axis=1)
    return tot.mask((mt > .05 * base) & (mt > 0)).where(live.any(axis=1))
def roll(s, n):
    """sum of n days (mean of the available days x n; at least 80% of the days needed)"""
    return s.rolling(n, min_periods=int(np.ceil(.8 * n))).mean() * n
AD = {r['key']: r for r in csv.DictReader(open(B + '/adapter_dates.csv'))}
import adapter_dates as ad
def adate(key):
    """date from which DefiLlama can have published this series live: first commit of the adapter; for versioned names the older common file (uniswap-v3 -> uniswap); for shared factory files the date of the factory file (a lower bound)"""
    r = AD.get(key)
    if not r: return None
    d = r['first_commit']; k = ad.norm(re.sub(r'[ -]?v\d+(\.\d+)?$', '', r['name'].lower())); S = ad.TS if r['kind'] == 'tvl' else ad.DS
    if k in S and k not in ad.GEN and (not d or S[k][0] < d): d = S[k][0]
    if not d: d = ad.DA.get(r['file'].split(' ')[0], '')
    return pd.Timestamp(d) if d else None
def live_share(parts, keys, n=30):
    """share of the trailing n-day value that comes from adapters which already existed on the row's day"""
    num = 0.; den = 0.; any_ = False
    for p, k in zip(parts, keys):
        if p is None: continue
        v = p.abs().rolling(n, min_periods=1).mean().ffill(limit=3).fillna(0); d = adate(k); any_ = True
        den = den + v; num = num + (v if d is None else v.where(v.index + LAG >= d, 0)) * (0 if d is None else 1)
    return (num / den.where(den > 0)) if any_ else None
def tvl_child(i, own):
    d = load(f'tvl_p{i}')
    if not d or not d.get('tvl'): return None, None, None
    t = lead(ser([x['date'] for x in d['tvl']], [x['totalLiquidityUSD'] for x in d['tvl']])); ex = None
    ti = d.get('tokensInUsd') or []
    if ti and not d.get('misrepresentedTokens'):
        ow = ser([x['date'] for x in ti], [sum(float(v or 0) for k, v in (x.get('tokens') or {}).items() if k.upper() in own) for x in ti]); al = ser([x['date'] for x in ti], [sum(float(v or 0) for v in (x.get('tokens') or {}).values()) for x in ti])
        ex = (t - ow).clip(lower=0).where((al - t).abs() <= .1 * t + 1000)                         # breakdown must add up to the total
    st = d['chainTvls'].get('staking', {}).get('tvl') or []; st = lead(ser([x['date'] for x in st], [x['totalLiquidityUSD'] for x in st])) if st else None
    return t, ex, st
def app(tok, a):
    ids = a['ids']; own = {x.upper() for x in a['own']}; o = {}; P = {}
    for k in DT: P[k] = [chart(f'{k}_p{i}') for i in ids]
    F = [None if p is None else lead(p) for p in P['fees']]; o['fees'] = combine(F); o['fees_live_share'] = live_share(F, [f'fees_p{i}' for i in ids])
    for k in ('rev', 'hold'): o[k] = combine([None if (p is None or f is None) else p.where(f.notna().cummax()) for p, f in zip(P[k], F)])
    D = [None if p is None else lead(p) for p in P['dex']]; o['dex'] = combine(D)
    T = [tvl_child(i, own) for i in ids]; o['tvl'] = combine([t[0] for t in T]); o['tvl_live_share'] = live_share([t[0] for t in T], [f'tvl_p{i}' for i in ids]); o['tvl_staking'] = combine([t[2] for t in T])
    if o['tvl'] is not None:
        bad = 0.; good = []
        for t, e, _ in T:
            if t is None: continue
            e2 = e if e is not None else t * np.nan; bad = bad + t.fillna(0).where(e2.isna(), 0); good.append(e2.fillna(t))
        x = combine(good); o['tvl_exown'] = x.where(bad <= .05 * o['tvl']) if x is not None else None
    return o
def chain_tvl(c):
    d = load(f'tvl_c{c}'); return lead(ser([x['date'] for x in d], [x['tvl'] for x in d])) if isinstance(d, list) and d else None
def stab(c, f='totalCirculating'):
    d = load(f'stab_c{c}') if c != '__all' else load('mkt_stables'); return lead(ser([x['date'] for x in d], [(x.get(f) or {}).get('peggedUSD') for x in d])) if isinstance(d, list) and d else None
def chain(tok, c):
    o = {}; ch, ids = c['chains'], c['ids']; keyF = [f'fees_c{x}' for x in ch] + [f'fees_p{i}' for i in ids]; P = {k: [chart(x.replace('fees_', k + '_', 1)) for x in keyF] for k in ('fees', 'rev', 'hold')}
    F = [None if p is None else lead(p) for p in P['fees']]; o['fees'] = combine(F); o['fees_live_share'] = live_share(F, keyF)
    for k in ('rev', 'hold'): o[k] = combine([None if (p is None or f is None) else p.where(f.notna().cummax()) for p, f in zip(P[k], F)])
    for k, n in (('dex', 'dex'), ('ecofees', 'ecofees'), ('ecorev', 'ecorev')): o[k] = combine([None if p is None else lead(p) for p in (chart(f'{n}_c{x}') for x in ch)])
    o['tvl'] = combine([chain_tvl(x) for x in ch]); o['stables_chain'] = combine([stab(s) for x in ch for s in STN.get(x, [x])]); return o
def cm(a):
    d = load('cm_' + a)
    if not d or not d.get('data'): return None
    x = pd.DataFrame(d['data']); x.index = pd.to_datetime(x['time'].str[:10]); x = x.drop(columns=['asset', 'time']).apply(pd.to_numeric, errors='coerce'); return x[~x.index.duplicated()].reindex(FULL)
def confirm(mc, px, up=1.5, days=5):
    """market cap with one-off errors of the supply figure held back: when supply AND market cap jump by more than x1.5 against the last accepted supply, the old supply stays in use until the new one has lasted `days` days (a redenomination moves the supply but not the market cap and passes at once)"""
    m, p = mc.values, px.reindex(mc.index).values; out = m.copy(); acc = np.nan; wait = 0; lp = np.nan
    for t in range(len(m)):
        if not (np.isfinite(m[t]) and np.isfinite(p[t]) and p[t] > 0 and m[t] > 0): continue
        s = m[t] / p[t]
        if np.isfinite(acc) and not (1 / up < s / acc < up) and not (1 / up < m[t] / (acc * lp) < up) and wait < days: out[t] = acc * p[t]; wait += 1
        else: acc = s; wait = 0
        lp = p[t]
    return pd.Series(out, mc.index)
G = lambda x, c: x[c] if x is not None and c in x and x[c].notna().any() else None
def main(write=True):
    rows, M, cache, chk = [], [], {}, []
    first = {}; last = {}
    for j, e in enumerate(ent): h = np.flatnonzero(np.isfinite(C[:, j])); first[e], last[e] = cal[h[0]], cal[h[-1]]
    gid = {r['ent']: r for r in csv.DictReader(open(B + '/id_check_llama.csv'))}
    for j, e in enumerate(ent):
        s = e.split('#')[0]; o = {}; kind = np.nan; src = []; why = []
        if e == 'BCC#1': M.append(dict(ent=e, kind='', defillama='', coinmetrics='', reason='single trading day with a re-used ticker, left out')); continue
        ck = e if e in CHAINS else s if s in CHAINS else None
        if s in APPS:
            kind = 1; src = [f"{i}:{IDS[i]['name']}" for i in APPS[s]['ids']]; why.append(APPS[s]['note'])
            if s not in cache: cache[s] = app(s, APPS[s])
            o = dict(cache[s])
        elif ck:
            kind = 2; src = ['chain:' + x for x in CHAINS[ck]['chains']] + [f"{i}:{IDS[i]['name']}" for i in CHAINS[ck]['ids']]; why.append(CHAINS[ck]['note'])
            k = '|'.join(src)
            if k not in cache: cache[k] = chain(ck, CHAINS[ck])
            o = dict(cache[k])
        # CoinMetrics
        close = pd.Series(C[:, j], cal); ea, aa = est_asset(e), act_asset(e); csrc = []
        def same(x):                                                                    # same-day price level: is it the same coin?
            p = G(x, 'PriceUSD')
            if p is None: return np.nan
            r = (p.reindex(cal) / close).dropna(); r = r[r > 0]; return float(r.median()) if len(r) else np.nan
        if aa:
            x = cache.setdefault('cm_' + aa, cm(aa)); q = same(x); chk.append((e, 'activity', aa, nm.get(aa), q))
            ven = s == 'VEN'                                                             # VEN = 100 VET: only the counts of the ERC-20 contract are used
            if x is not None and not ven and abs(q - 1) > .05: why.append(f'CoinMetrics {aa} dropped: same-day price ratio {q:.3f}')
            elif x is not None:
                csrc.append(f'activity={aa} ({nm.get(aa)})'); o['adr'], o['tx'] = G(x, 'AdrActCnt'), G(x, 'TxCnt')
                if not ven: o['mvrv'], o['mcap_cm'], o['supply_cm'] = (G(x, c) for c in ('CapMVRVCur', 'CapMrktCurUSD', 'SplyCur'))
                if G(x, 'FeeTotNtv') is not None and G(x, 'PriceUSD') is not None: o['cmfee'] = x['FeeTotNtv'] * x['PriceUSD']
        if ea:
            x = cache.setdefault('cm_' + ea, cm(ea)); q = same(x); chk.append((e, 'mcap_est', ea, nm.get(ea), q))
            if x is not None and G(x, 'CapMrktEstUSD') is not None and (np.isnan(q) or abs(q - 1) < .05):
                csrc.append(f'mcap={ea} ({nm.get(ea)})'); o['mcap_est'] = x['CapMrktEstUSD']; o['mcap_ok'] = confirm(x['CapMrktEstUSD'], x['PriceUSD']) if G(x, 'PriceUSD') is not None else x['CapMrktEstUSD']; o['supply_est'] = x['CapMrktEstUSD'] / x['PriceUSD'] if G(x, 'PriceUSD') is not None else None
            elif x is not None: why.append(f'CoinMetrics {ea} dropped: same-day price ratio {q:.3f}')
        for k in ('mcap_est', 'mcap_ok', 'supply_est', 'mcap_cm', 'supply_cm'):
            if o.get(k) is not None: o[k] = o[k].where(o[k] > 0)                          # a supply of 0 is a missing supply
        o = {k: v for k, v in o.items() if v is not None and v.notna().any()}
        if csrc and np.isnan(kind): kind = 2 if s in CM_CHAIN else 1
        n = 0; used = []
        if o:
            D = pd.DataFrame(index=FULL); g = o.get
            put = lambda k, v: D.__setitem__(k, v) if v is not None else None
            if g('fees') is not None: put('fees_1d', o['fees']); [put(f'fees_{k}d', roll(o['fees'], k)) for k in (7, 30, 90)]; f0 = o['fees'].first_valid_index(); D['fees_seen_days'] = np.where(FULL >= f0, (FULL - f0).days + 1, np.nan); put('fees_live_share', g('fees_live_share'))
            if g('rev') is not None: [put(f'rev_{k}d', roll(o['rev'], k)) for k in (7, 30, 90)]
            if g('hold') is not None: [put(f'holders_rev_{k}d', roll(o['hold'], k)) for k in (7, 30)]
            if g('tvl') is not None: put('tvl', o['tvl']); f0 = o['tvl'].first_valid_index(); D['tvl_seen_days'] = np.where(FULL >= f0, (FULL - f0).days + 1, np.nan); [put(k, g(k)) for k in ('tvl_exown', 'tvl_live_share')]
            put('tvl_staking', g('tvl_staking'))
            for k in ('dex', 'ecofees', 'ecorev'):
                if g(k) is not None: [put(f"{'dexvol' if k == 'dex' else k}_{w}d", roll(o[k], w)) for w in (7, 30)]
            put('stables_chain', g('stables_chain'))
            for k, nme in (('adr', 'adr_act'), ('tx', 'tx_cnt')):
                if g(k) is not None: [put(f'{nme}_{w}d', o[k].rolling(w, min_periods=int(np.ceil(.8 * w))).mean()) for w in (7, 30)]
            if g('cmfee') is not None: [put(f'cm_fees_{w}d', roll(o['cmfee'], w)) for w in (7, 30)]
            for k in ('mcap_est', 'mcap_cm', 'supply_est', 'supply_cm', 'mvrv'): put(k, o[k].ffill(limit=3) if g(k) is not None else None)
            ok = o['mcap_ok'].ffill(limit=3) if g('mcap_ok') is not None else None
            if ok is not None or 'mcap_cm' in D: D['mcap'] = ok.combine_first(D['mcap_cm']) if ok is not None and 'mcap_cm' in D else ok if ok is not None else D['mcap_cm']
            D.index = D.index + LAG                                                      # value of day D goes to row D+1
            D = D[(D.index >= first[e]) & (D.index <= last[e])]; val = [c for c in D if c not in ('fees_seen_days', 'tvl_seen_days', 'fees_live_share', 'tvl_live_share')]; D = D[D[val].notna().any(axis=1)]
            if len(D): D.insert(0, 'kind', float(kind)); D.insert(0, 'ent', e); D.insert(0, 'date', D.index); rows.append(D.reset_index(drop=True)); n = len(D); used = [c for c in D if c not in ('date', 'ent', 'kind') and D[c].notna().any()]
        if s in OUT: why.append('LEFT OUT on DefiLlama: ' + OUT[s] if s not in APPS and not ck else OUT[s])
        if not why: why.append('no DefiLlama entry with this project name' + ('' if csrc else '; no CoinMetrics community data'))
        i = gid.get(e)
        M.append(dict(ent=e, first=str(first[e].date()), last=str(last[e].date()), kind='' if np.isnan(kind) or not n else int(kind), defillama='; '.join(src), coinmetrics='; '.join(csrc), rows=n, series=' '.join(used), price_id=i['gecko'] if i else '', price_ratio='/'.join(i[k] or '-' for k in ('r10', 'r50', 'r90')) if i else '',
                      fees_first=str(o['fees'].first_valid_index().date()) if 'fees_1d' in used else '', fees_adapter=min((str(d.date()) for d in (adate(f'fees_p{x.split(":")[0]}') if not x.startswith('chain:') else adate('fees_c' + x[6:]) for x in src) if d is not None), default='') if 'fees_1d' in used else '', reason='; '.join(why)))
    d = pd.concat(rows, ignore_index=True); order = 'date ent kind fees_1d fees_7d fees_30d fees_90d rev_7d rev_30d rev_90d holders_rev_7d holders_rev_30d fees_seen_days fees_live_share tvl tvl_exown tvl_staking tvl_seen_days tvl_live_share dexvol_7d dexvol_30d ecofees_7d ecofees_30d ecorev_7d ecorev_30d stables_chain adr_act_7d adr_act_30d tx_cnt_7d tx_cnt_30d cm_fees_7d cm_fees_30d mcap mcap_est mcap_cm supply_est supply_cm mvrv'.split()
    assert not write or set(order) == set(d.columns), set(order) ^ set(d.columns)
    d = d.reindex(columns=order).sort_values(['date', 'ent']); assert not d.duplicated(['date', 'ent']).any(); d = d.replace([np.inf, -np.inf], np.nan).reset_index(drop=True)
    if write: d.to_parquet(OUTD + '/fundamentals.parquet', index=False); pd.DataFrame(M).to_csv(B + '/map.csv', index=False); pd.DataFrame(chk, columns=['ent', 'use', 'asset', 'name', 'price_ratio']).to_csv(B + '/id_check_cm.csv', index=False)
    # market-wide
    m = pd.DataFrame(index=FULL); L = lambda s: s
    a = stab('__all'); m['stables_total'] = a; m['stables_total_usd'] = stab('__all', 'totalCirculatingUSD')
    for k, f in (('dexvol', 'mkt_dex'), ('fees', 'mkt_fees'), ('rev', 'mkt_rev')):
        s = lead(chart(f)); m[f'{k}_total_1d'] = s; m[f'{k}_total_7d'] = roll(s, 7); m[f'{k}_total_30d'] = roll(s, 30)
    t = load('mkt_tvl'); m['tvl_total'] = lead(ser([x['date'] for x in t], [x['tvl'] for x in t]))
    for a in ('btc', 'eth'):
        x = cm(a); m[f'{a}_mvrv'] = x['CapMVRVCur']
        for w in (7, 30): m[f'{a}_adr_act_{w}d'] = x['AdrActCnt'].rolling(w, min_periods=int(np.ceil(.8 * w))).mean(); m[f'{a}_tx_cnt_{w}d'] = x['TxCnt'].rolling(w, min_periods=int(np.ceil(.8 * w))).mean()
    m.index = m.index + LAG; f = load('mkt_fng')['data']; m['fear_greed'] = ser([x['timestamp'] for x in f], [x['value'] for x in f]).ffill(limit=3).reindex(m.index)
    m = m.reindex(cal); m.insert(0, 'date', m.index); m = m.reset_index(drop=True)
    if write: m.to_parquet(OUTD + '/fundamentals_mkt.parquet', index=False)
    return d, m
if __name__ == '__main__': d, m = main(); print(d.shape, m.shape, d.ent.nunique())
