"""Step 5: build sealed/fundamentals.parquet, sealed/fundamentals_mkt.parquet, map.csv and id_check_cm.csv from ./http.
Rerun order: fetch_fundamentals.py, fetch_cm.py, adapter_dates.py, check_ids.py, build_fundamentals.py; then test_causal.py, coverage.py (idx/ holds the index files, spec.py the mapping, check/ the audit scripts).
Timing: a source value labelled day D covers D (flows) or is a snapshot of D (levels); it is written to row D+1. Exceptions: DefiLlama FLOWS labelled 2024-07-24..2025-03-09 go to row D+2, because many adapters
stamped values one day early then (see EARLY); Fear & greed (published 00:00 UTC of its own day) stays on its day. All windows look back only. Levels may be carried forward 3 days, flows are never carried forward.
CoinMetrics exchange flows are downloaded but NOT written: their status-time shows the history was recomputed in 2026 with address tags known only then."""
import os, re, gzip, json, csv, sys, warnings, numpy as np, pandas as pd
from fetch_cm import *
warnings.filterwarnings('ignore', message='Sorting by default')
R6 = os.path.abspath(B + '/../..'); OUTD = R6 + '/sealed'
z = np.load(OUTD + '/coins.npz'); cal = pd.DatetimeIndex(z['cal']).as_unit('ns'); ent = z['ent'].astype(str); C = z['c']
FULL = pd.date_range('2009-01-01', cal[-1]); LAG = pd.Timedelta(days=1); T_ = np.arange(len(FULL))
# In this stretch dozens of DefiLlama adapters (ORCA, RAY, NEAR, ICX, ALGO, NTRN, MANTA, STRK, Terra ...) put a value on the label of the day BEFORE the day it covers: their labels match the exchange volume of D+1, not D
# (check/labels.py; edges found: 2024-07-28 and 2025-03-07, a few days added). All flows of DefiLlama get one more day of lag there.
EARLY = (pd.Timestamp('2024-07-24'), pd.Timestamp('2025-03-09'))
FFILL, END = 3, 180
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
def clean(s, copies=0, low=1e-3):
    """two source faults become missing days (looking back only): (1) the exact value of the day before again (from 1,000 USD) = a copy, not a new figure; stablecoins (counts, may stand still) only after 30 equal days;
    (2) a sudden collapse: a value below 1/1000 (levels: 1/10) of the median of the last 30 non-zero values, if that median is 10,000 or more, is not believed for 3 days; from the 4th day on it counts as real (a halted or drained protocol)"""
    v = s.dropna()
    if not len(v): return s
    run = v.groupby((v != v.shift()).cumsum()).cumcount(); med = v[v.abs() >= 1].abs().rolling(30, min_periods=1).median().reindex(v.index).ffill().shift(); fall = (v.abs() < med * low) & (med >= 10000); n = fall.groupby((fall != fall.shift()).cumsum()).cumcount()
    return v.mask((run > copies) & (v.abs() >= 1000) | fall & (n < 3)).reindex(s.index)
def chart(name):
    d = load(name)
    if not d or not d.get('totalDataChart'): return None
    a = d['totalDataChart']; return clean(ser([x[0] for x in a], [x[1] for x in a]))
def frame(parts):
    parts = [p for p in parts if p is not None and p.notna().any()]
    if not parts: return None
    X = pd.concat(parts, axis=1); X.columns = range(X.shape[1]); return X
def state(X):
    """per part: day number of its first value, age of its last value in days, size = mean of its last values (30-day window at the last value, kept for END days; after that the part counts as ended)"""
    o = X.notna().values; t = T_[:, None]; last = np.maximum.accumulate(np.where(o, t, -1), 0); age = np.where(last >= 0, t - last, 10 ** 6); st = np.where(o.any(0), o.argmax(0), 10 ** 6)[None, :]
    return o, st, age, X.rolling(30, min_periods=1).mean().where(o).ffill(limit=END).abs().fillna(0).values
def gap(size, bad):
    """True where the missing parts were more than 5% of the whole"""
    b = size.sum(1); m = (size * bad).sum(1); return (m > .05 * b) & (m > 0)
def level(parts):
    """sum of versions for levels (value locked, stablecoins): a gap is carried 3 days; after that the sum is missing if the silent part was >5% of the whole, until it returns or has been silent for 180 days"""
    X = frame(parts)
    if X is None: return None
    o, st, age, size = state(X); live = age <= FFILL; F = X.ffill(limit=FFILL).values; bad = ~live & (T_[:, None] >= st)
    return pd.Series(np.where(live.any(1) & ~gap(size, bad), np.nansum(np.where(live, F, 0), 1), np.nan), FULL)
def flow(parts, tag, wins, one=False):
    """sum of versions for flows, as windows of w days. Per part: sum of the days that are there, scaled to the days of the window since the part began; at least 80% of them must be there and the last one be at most 3 days old.
    Parts that fail this and were >5% of the whole make the window missing (until they return or have been silent for 180 days). The whole must have 80% of w days of history (scaled to w). No value is carried forward."""
    X = frame(parts); r = {}
    if X is None: return r
    o, st, age, size = state(X); t = T_[:, None]; t0 = st.min(); V = np.where(o, X.values, 0); began = t >= st
    if one: r[f'{tag}_1d'] = pd.Series(np.where(o.any(1) & ~gap(size, ~o & began), np.where(o, V, np.where((age <= FFILL) & began, X.rolling(30, min_periods=1).mean().ffill(limit=FFILL).values, 0)).sum(1), np.nan), FULL)
    cs, cn = np.vstack([np.zeros(V.shape[1]), V.cumsum(0)]), np.vstack([np.zeros(V.shape[1]), o.cumsum(0)])
    for w in wins:
        lo = np.maximum(T_ + 1 - w, 0); s = X.fillna(0).rolling(w, min_periods=1).sum().values if w <= 30 else cs[T_ + 1] - cs[lo]; n = cn[T_ + 1] - cn[lo]; days = np.minimum(w, t - st + 1); ok = began & (age <= FFILL) & (n >= np.ceil(.8 * days - 1e-9)) & (n > 0)
        tot = np.where(ok, s * days / np.maximum(n, 1), np.where(began, s, 0)).sum(1); span = np.minimum(w, T_ - t0 + 1)
        r[f'{tag}_{w}d'] = pd.Series(np.where(ok.any(1) & (span >= np.ceil(.8 * w)) & ~gap(size, ~ok & began), tot * w / np.maximum(span, 1), np.nan), FULL)
    return r
def mean_win(s, w):
    """mean of w days, 80% of the days needed, last value at most 3 days old"""
    return s.rolling(w, min_periods=int(np.ceil(.8 * w))).mean().where(s.ffill(limit=FFILL).notna())
def seen(s):
    f0 = s.first_valid_index(); return pd.Series(np.where(FULL >= f0, (FULL - f0).days + 1, np.nan), FULL)
AD = {r['key']: r for r in csv.DictReader(open(B + '/adapter_dates.csv'))}
def adate(key):
    d = AD.get(key, {}).get('first_commit'); return pd.Timestamp(d) if d else None
def live_share(parts, keys, n=30):
    """share of the trailing n-day value that comes from adapters which already existed on the row's day (unknown date = not live)"""
    num = 0.; den = 0.; any_ = False
    for p, k in zip(parts, keys):
        if p is None or not p.notna().any(): continue
        v = p.abs().rolling(n, min_periods=1).mean().fillna(0); d = adate(k); any_ = True; den = den + v
        if d is not None: num = num + v.where(v.index + LAG >= d, 0)
    return (num / den.where(den > 0)) if any_ else None
def tvl_child(i, own):
    d = load(f'tvl_p{i}')
    if not d or not d.get('tvl'): return None, None, None
    t = lead(clean(ser([x['date'] for x in d['tvl']], [x['totalLiquidityUSD'] for x in d['tvl']]), low=.1)); ex = None
    ti = d.get('tokensInUsd') or []
    if ti and not d.get('misrepresentedTokens'):
        ow = ser([x['date'] for x in ti], [sum(float(v or 0) for k, v in (x.get('tokens') or {}).items() if k.upper() in own) for x in ti]); al = ser([x['date'] for x in ti], [sum(float(v or 0) for v in (x.get('tokens') or {}).values()) for x in ti])
        ex = (t - ow).clip(lower=0).where((al - t).abs() <= .1 * t + 1000)                         # breakdown must add up to the total
    st = d['chainTvls'].get('staking', {}).get('tvl') or []; st = lead(clean(ser([x['date'] for x in st], [x['totalLiquidityUSD'] for x in st]), low=.1)) if st else None
    return t, ex, st
def fee_block(P, keys):
    """fees, revenue, holders revenue + their live shares. Revenue counts only from the first fee day on"""
    F = [None if p is None else lead(p) for p in P['fees']]; o = flow(F, 'fees', (7, 30, 90), one=True); X = frame(F)
    if X is not None: f0 = X.dropna(how='all').index[0]; o['fees_seen_days'] = pd.Series(np.where(FULL >= f0, (FULL - f0).days + 1, np.nan), FULL); o['fees_live_share'] = live_share(F, ['fees_' + k for k in keys])
    for k, tag, w in (('rev', 'rev', (7, 30, 90)), ('hold', 'holders_rev', (7, 30))):
        G_ = [None if p is None or f is None else p.where(f.notna().cummax()) for p, f in zip(P[k], F)]; r = flow(G_, tag, w); o.update(r)
        if r: o[tag + '_live_share'] = live_share(G_, [f'{k}_{x}' for x in keys])
    return o
def app(tok, a):
    ids = a['ids']; own = {x.upper() for x in a['own']}; keys = [f'p{i}' for i in ids]; o = fee_block({k: [chart(f'{k}_{x}') for x in keys] for k in ('fees', 'rev', 'hold')}, keys)
    D = [chart('dex_' + x) for x in keys]; D = [None if p is None else lead(p) for p in D]; r = flow(D, 'dexvol', (7, 30)); o.update(r)
    if r: o['dexvol_live_share'] = live_share(D, ['dex_' + x for x in keys])
    tid = [i for i in ids if not IDS[i].get('excludeTvlFromParent')]; T = [tvl_child(i, own) for i in tid]            # flagged children hold money that is already counted in a sister version
    o['tvl'] = level([t[0] for t in T]); o['tvl_live_share'] = live_share([t[0] for t in T], [f'tvl_p{i}' for i in tid]); o['tvl_staking'] = level([t[2] for t in T])
    if o['tvl'] is not None:
        o['tvl_seen_days'] = seen(o['tvl']); bad = 0.; good = []
        for t, e, _ in T:
            if t is None: continue
            e2 = e if e is not None else t * np.nan; bad = bad + t.fillna(0).where(e2.isna(), 0); good.append(e2.fillna(t))
        x = level(good); o['tvl_exown'] = x.where(bad <= .05 * x) if x is not None else None                # versions without a usable breakdown may be 5% of the result at most
    return o
def chain_tvl(c):
    d = load(f'tvl_c{c}'); return lead(clean(ser([x['date'] for x in d], [x['tvl'] for x in d]), low=.1)) if isinstance(d, list) and d else None
def stab(c, f='totalCirculating'):
    d = load(f'stab_c{c}') if c != '__all' else load('mkt_stables'); return lead(clean(ser([x['date'] for x in d], [(x.get(f) or {}).get('peggedUSD') for x in d]), 29, .1)) if isinstance(d, list) and d else None
def chain(tok, c):
    ch, ids = c['chains'], c['ids']; keys = [f'c{x}' for x in ch] + [f'p{i}' for i in ids]; o = fee_block({k: [chart(f'{k}_{x}') for x in keys] for k in ('fees', 'rev', 'hold')}, keys)
    for k, tag in (('dex', 'dexvol'), ('ecofees', 'ecofees'), ('ecorev', 'ecorev')): o.update(flow([None if p is None else lead(p) for p in (chart(f'{k}_c{x}') for x in ch)], tag, (7, 30)))
    o['tvl'] = level([chain_tvl(x) for x in ch]); o['stables_chain'] = level([stab(s) for x in ch for s in STN.get(x, [x])])
    if o['tvl'] is not None: o['tvl_seen_days'] = seen(o['tvl'])
    return o
def cm(a):
    d = load('cm_' + a)
    if not d or not d.get('data'): return None
    x = pd.DataFrame(d['data']); x.index = pd.to_datetime(x['time'].str[:10]).astype('datetime64[ns]'); x = x.drop(columns=['asset', 'time']).apply(pd.to_numeric, errors='coerce'); return x[~x.index.duplicated()].reindex(FULL)
def jumps(x, up=1.5):
    """days on which the estimated supply AND the market cap jump by more than x1.5 (a redenomination moves only the supply)"""
    m = x['CapMrktEstUSD'].where(x['CapMrktEstUSD'] > 0); s = m / x['PriceUSD'].where(x['PriceUSD'] > 0); f = lambda v: (np.log(v / v.ffill().shift())).abs() > np.log(up); return f(s) & f(m)
def confirm(mc, px, batch, up=1.5):
    """market cap with errors of the supply figure held back. A jump of supply and market cap by more than x1.5 against the accepted supply is used only after the new supply has lasted: rise up to x20: 5 days, larger rise: 30 days,
    fall: 30 days, fall to less than a third: 180 days; 30 days at least when it began on a day on which 5 or more coins jumped together (batch error of the source). A return within 120 days to the supply from before the last accepted jump counts at once (not on such a batch day)."""
    m, p, bt = mc.values, px.reindex(mc.index).values, batch.values; out = m.copy(); acc = prev = lp = np.nan; wait = 0; when = 0; lo, hi = 1 / up, up
    for t in range(len(m)):
        if not (np.isfinite(m[t]) and np.isfinite(p[t]) and p[t] > 0 and m[t] > 0): continue
        s = m[t] / p[t]; r = s / acc
        if not np.isfinite(acc) or lo < r < hi: acc = s; wait = 0
        elif lo < m[t] / (acc * lp) < hi: acc = s; prev = np.nan; wait = 0                  # redenomination: price moves the other way
        elif np.isfinite(prev) and .8 < s / prev < 1.25 and t - when <= 120 and not bt[t]: acc = s; prev = np.nan; wait = 0
        else:
            if wait == 0: b = bt[t]
            need = 5 if hi <= r <= 20 else 30 if r > 1 / 3 else 180; need = max(need, 30) if b else need
            if wait >= need: prev = acc; when = t; acc = s; wait = 0
            else: out[t] = acc * p[t]; wait += 1
        lp = p[t]
    return pd.Series(out, mc.index)
G = lambda x, c: x[c] if x is not None and c in x and x[c].notna().any() else None
FLOWS = ('fees', 'rev', 'holders_rev', 'dexvol', 'ecofees', 'ecorev'); isflow = lambda c: c.startswith(FLOWS)
def to_rows(D, idx):
    """label day -> row day: row t holds the label t-1; for DefiLlama flows inside the EARLY stretch the label t-2"""
    lab = idx - LAG; a = D.reindex(lab).set_axis(idx); fl = [c for c in D if isflow(c)]; e = (lab >= EARLY[0]) & (lab <= EARLY[1])
    if fl and e.any(): a.loc[e, fl] = D[fl].reindex(lab[e] - LAG).values
    return a
ORDER = '''date ent kind fees_1d fees_7d fees_30d fees_90d rev_7d rev_30d rev_90d holders_rev_7d holders_rev_30d fees_seen_days fees_live_share rev_live_share holders_rev_live_share tvl tvl_exown tvl_staking tvl_seen_days tvl_live_share
dexvol_7d dexvol_30d dexvol_live_share ecofees_7d ecofees_30d ecorev_7d ecorev_30d stables_chain adr_act_7d adr_act_30d tx_cnt_7d tx_cnt_30d cm_fees_7d cm_fees_30d mcap mcap_est mcap_cm supply_est supply_cm mvrv'''.split()
AUX = [c for c in ORDER if c.endswith(('_seen_days', '_live_share'))]
def main(write=True):
    rows, M, cache, chk = [], [], {}, []; first = {}; last = {}
    for j, e in enumerate(ent): h = np.flatnonzero(np.isfinite(C[:, j])); first[e], last[e] = cal[h[0]], cal[h[-1]]
    gid = {r['ent']: r for r in csv.DictReader(open(B + '/id_check_llama.csv'))}
    batch = pd.Series(0, FULL)
    for a in sorted({est_asset(e) for e in ent} - {None}):
        x = cache.setdefault('cm_' + a, cm(a))
        if G(x, 'CapMrktEstUSD') is not None and G(x, 'PriceUSD') is not None: batch = batch + jumps(x).astype(int)
    batch = batch >= 5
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
        close = pd.Series(C[:, j], cal); ea, aa = est_asset(e), act_asset(e); csrc = []; est = led = None
        def same(x):                                                                    # same-day price level: is it the same coin?
            p = G(x, 'PriceUSD')
            if p is None: return np.nan
            r = (p.reindex(cal) / close).dropna(); r = r[r > 0]; return float(r.median()) if len(r) else np.nan
        pos = lambda v: None if v is None else v.where(v > 0)                            # a supply of 0 is a missing supply
        if aa:
            x = cache.setdefault('cm_' + aa, cm(aa)); q = same(x); chk.append((e, 'activity', aa, nm.get(aa), q))
            ven = s == 'VEN'                                                             # VEN = 100 VET: only the counts of the ERC-20 contract are used
            if x is not None and not ven and abs(q - 1) > .05: why.append(f'CoinMetrics {aa} dropped: same-day price ratio {q:.3f}')
            elif x is not None:
                cut, what, note = CM_CUT.get(s, ('2100-01-01', 'all', '')); on = np.broadcast_to((FULL < pd.Timestamp(cut))[:, None], x.shape); y2 = x.where(on); y = y2 if what == 'all' else x; csrc.append(f'activity={aa} ({nm.get(aa)})')
                if note and first[e] <= pd.Timestamp(cut) + LAG or note and what == 'supply': why.append(f"CoinMetrics on-chain columns{' for supply (mcap_cm, supply_cm, mvrv)' if what == 'supply' else ''} end {cut}: {note}" if cut > '2016' else f'no mcap_cm, supply_cm, mvrv: {note}')
                elif note: why.append(f'no CoinMetrics on-chain columns: {note} on {cut}')
                for c, k in (('AdrActCnt', 'adr_act'), ('TxCnt', 'tx_cnt')):
                    if G(y, c) is not None: o.update({f'{k}_{w}d': mean_win(y[c], w) for w in (7, 30)})
                if not ven: o['mvrv'], o['mcap_cm'], o['supply_cm'] = (pos(G(y2, c)) for c in ('CapMVRVCur', 'CapMrktCurUSD', 'SplyCur')); led = o['mcap_cm']
                if G(y, 'FeeTotNtv') is not None and G(y, 'PriceUSD') is not None: f_ = y['FeeTotNtv'] * y['PriceUSD']; o.update({f'cm_fees_{w}d': mean_win(f_, w) * w for w in (7, 30)})
        if ea:
            x = cache.setdefault('cm_' + ea, cm(ea)); q = same(x); chk.append((e, 'mcap_est', ea, nm.get(ea), q))
            if x is not None and G(x, 'CapMrktEstUSD') is not None and (np.isnan(q) or abs(q - 1) < .05):
                csrc.append(f'mcap={ea} ({nm.get(ea)})'); v = pos(x['CapMrktEstUSD']); o['mcap_est'] = est = v
                if G(x, 'PriceUSD') is not None:
                    if 'cf_' + ea not in cache: cache['cf_' + ea] = confirm(v, x['PriceUSD'], batch)
                    est = cache['cf_' + ea]; o['supply_est'] = v / x['PriceUSD'].where(x['PriceUSD'] > 0)
            elif x is not None: why.append(f'CoinMetrics {ea} dropped: same-day price ratio {q:.3f}')
        o['mcap'] = led if s in LEDGER and led is not None and led.notna().any() else est
        if e in MCAP_BAD and o['mcap'] is not None: a_, b_, w_ = MCAP_BAD[e]; o['mcap'] = o['mcap'].where((FULL < a_) | (FULL > b_)); why.append(f'mcap blank for {a_}..{b_}: {w_}')
        for k in ('mcap', 'mcap_est', 'mcap_cm', 'supply_est', 'supply_cm', 'mvrv'):
            if o.get(k) is not None: o[k] = o[k].ffill(limit=FFILL)
        o = {k: v for k, v in o.items() if v is not None and v.notna().any()}
        if csrc and np.isnan(kind): kind = 2 if s in CM_CHAIN else 1
        n = 0; used = []
        if o:
            D = to_rows(pd.DataFrame(o), cal[(cal >= first[e]) & (cal <= last[e])]); D = D[D[[c for c in D if c not in AUX]].notna().any(axis=1)]
            for a_, b_ in (('fees_seen_days', 'fees_'), ('fees_live_share', 'fees_30d'), ('rev_live_share', 'rev_30d'), ('holders_rev_live_share', 'holders_rev_30d'), ('dexvol_live_share', 'dexvol_30d'), ('tvl_seen_days', 'tvl'), ('tvl_live_share', 'tvl')):
                if a_ in D and b_ == 'fees_': D[a_] = D[a_].where(D[[c for c in D if re.fullmatch(r'fees_\d+d', c)]].notna().any(axis=1))
                elif a_ in D: D[a_] = D[a_].where(D[b_].notna()) if b_ in D else np.nan   # helper columns only where the value itself exists
            if len(D): D.insert(0, 'kind', float(kind)); D.insert(0, 'ent', e); D.insert(0, 'date', D.index); rows.append(D.reset_index(drop=True)); n = len(D); used = [c for c in D if c not in ('date', 'ent', 'kind') and D[c].notna().any()]
        if s in OUT: why.append('LEFT OUT on DefiLlama: ' + OUT[s] if s not in APPS and not ck else OUT[s])
        if not why: why.append('no DefiLlama entry with this project name' + ('' if csrc else '; no CoinMetrics community data'))
        i = gid.get(e); fd = [adate('fees_' + ('c' + x[6:] if x.startswith('chain:') else 'p' + x.split(':')[0])) for x in src]
        M.append(dict(ent=e, first=str(first[e].date()), last=str(last[e].date()), kind='' if np.isnan(kind) or not n else int(kind), defillama='; '.join(src), coinmetrics='; '.join(csrc), rows=n, series=' '.join(used), price_id=i['gecko'] if i else '', price_ratio='/'.join(i[k] or '-' for k in ('r10', 'r50', 'r90')) if i else '',
                      fees_first=str((o['fees_seen_days'].first_valid_index()).date()) if 'fees_1d' in used else '', fees_adapter=min((str(d.date()) for d in fd if d is not None), default='') if 'fees_1d' in used else '', reason='; '.join(why)))
    d = pd.concat(rows, ignore_index=True)
    assert not write or set(ORDER) == set(d.columns), set(ORDER) ^ set(d.columns)
    d = d.reindex(columns=ORDER).sort_values(['date', 'ent']); assert not d.duplicated(['date', 'ent']).any(); d = d.replace([np.inf, -np.inf], np.nan).reset_index(drop=True)
    if write: d.to_parquet(OUTD + '/fundamentals.parquet', index=False); pd.DataFrame(M).to_csv(B + '/map.csv', index=False); pd.DataFrame(chk, columns=['ent', 'use', 'asset', 'name', 'price_ratio']).to_csv(B + '/id_check_cm.csv', index=False); print('days with 5 or more supply jumps', [str(x.date()) for x in FULL[batch.values]])
    # market-wide
    o = {'stables_total': level([stab('__all')]), 'stables_total_usd': level([stab('__all', 'totalCirculatingUSD')])}
    for k, f in (('dexvol', 'mkt_dex'), ('fees', 'mkt_fees'), ('rev', 'mkt_rev')): o.update(flow([lead(chart(f))], k + '_total', (7, 30), one=True))
    t = load('mkt_tvl'); o['tvl_total'] = level([lead(clean(ser([x['date'] for x in t], [x['tvl'] for x in t]), low=.1))])
    for a in ('btc', 'eth'):
        x = cm(a); o[f'{a}_mvrv'] = x['CapMVRVCur'].ffill(limit=FFILL)
        for w in (7, 30): o[f'{a}_adr_act_{w}d'] = mean_win(x['AdrActCnt'], w); o[f'{a}_tx_cnt_{w}d'] = mean_win(x['TxCnt'], w)
    m = to_rows(pd.DataFrame(o), cal); f = load('mkt_fng')['data']; m['fear_greed'] = ser([x['timestamp'] for x in f], [x['value'] for x in f]).ffill(limit=FFILL).reindex(cal)
    m.insert(0, 'date', m.index); m = m.reset_index(drop=True); old = 'date stables_total stables_total_usd dexvol_total_1d dexvol_total_7d dexvol_total_30d fees_total_1d fees_total_7d fees_total_30d rev_total_1d rev_total_7d rev_total_30d tvl_total btc_mvrv btc_adr_act_7d btc_tx_cnt_7d btc_adr_act_30d btc_tx_cnt_30d eth_mvrv eth_adr_act_7d eth_tx_cnt_7d eth_adr_act_30d eth_tx_cnt_30d fear_greed'.split(); assert set(old) == set(m.columns); m = m[old]
    if write: m.to_parquet(OUTD + '/fundamentals_mkt.parquet', index=False)
    return d, m
if __name__ == '__main__': d, m = main(); print(d.shape, m.shape, d.ent.nunique())
