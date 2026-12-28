"""Step 2. Every b2 trade of 2021-2026 against a second public source (Yahoo where the panel is Argaam, Argaam where the panel is Yahoo).
Compared: open-to-open move of the trade. Then the 25 best and 15 worst in detail: corporate actions inside the trade, halts, opens near the limit."""
from feats_b import *
import pickle, json, glob
pd.set_option('display.width', 260); pd.set_option('display.max_rows', 500); pd.set_option('display.max_columns', 40)
D = load(); RR, eb = pickle.load(open(TMP + '/acc.pkl', 'rb')); R = RR['b2, frozen scores, audit rule and account']; tr = R.tr.copy(); a = D.i1; T0 = pd.Timestamp('2021-01-01')
tr['code'] = D.codes[tr.c]; tr['ein'] = pd.to_datetime(D.dates[tr.in_]); tr['eout'] = pd.to_datetime(D.dates[np.minimum(tr.out, D.T - 1)]); SRC = {}; EV = {}
def second(c):
    f = f'{TMP}/argaam/{c}.csv'
    if os.path.exists(f): return 'argaam', pd.read_csv(f, parse_dates=['date']).drop_duplicates('date').set_index('date')
    f = f'{ROOT}/_sealed/raw_yahoo/{c}.csv.gz'
    if os.path.exists(f): y = pd.read_csv(f, parse_dates=['date']); return 'yahoo', y[(y.close > 0) & (y.volume > 0)].drop_duplicates('date').set_index('date') if len(y) else y
    return None, None
for c in sorted(set(tr.code)):
    SRC[c] = second(c); e = []
    for f in (f'{ROOT}/_sealed/raw_yahoo/{c}.ev.json',):
        if os.path.exists(f): e += [(pd.to_datetime(x['t'] + 10800, unit='s').normalize(), 'Y split %s:%s' % (x['num'], x['den'])) for x in json.load(open(f)) if x['kind'] == 'split']
    for f in (f'{ROOT}/_sealed/raw_argaam/{c}.marks.json', f'{TMP}/argaam/{c}.marks.json'):
        if os.path.exists(f):
            j = json.loads(open(f, encoding='utf-8-sig').read() or '[]'); j = [dict(t=t, text=x) for t, x in zip(j.get('time', []), j.get('text', []))] if isinstance(j, dict) else j
            e += [(pd.to_datetime(x['t'], unit='s').normalize(), 'A ' + (x['text'] or '').replace('<br/>', ' ')[:150]) for x in j]
    EV[c] = e
rows = []
for i, q in tr.iterrows():
    s, y = SRC[q.code]; j = q.c; t1, t2 = q.in_, min(q.out, D.T - 1); o1, o2 = D.open[t1, j], D.open[t2, j]; g = o2 / o1 - 1; d1, d2 = q.ein, q.eout; g2 = np.nan; w1 = w2 = np.nan
    if y is not None and len(y) and d1 in y.index and d2 in y.index and y.open[d1] > 0 and y.open[d2] > 0:
        g2 = y.open[d2] / y.open[d1] - 1; w1 = (y.open[d1] / y.close[d1]) / (o1 / D.close[t1, j]) - 1; w2 = (y.open[d2] / y.close[d2]) / (o2 / D.close[t2, j]) - 1
    ev = [f'{k.date()} {x}' for k, x in EV[q.code] if d1 - pd.Timedelta(days=5) <= k <= d2 + pd.Timedelta(days=5)]
    rows.append((s, g, g2, w1, w2, D.open[t1, j] / D.ref[t1, j] - 1, D.up[t1, j] / D.ref[t1, j] - 1, D.open[t2, j] / D.ref[t2, j] - 1, int((~D.ok[t1:t2 + 1, j]).sum()), D.div[t1 + 1:t2 + 1, j].sum() / o1, bool(D.synth[t1 - 1:t2 + 1, j].any()), '; '.join(ev)))
z = pd.DataFrame(rows, columns='src move move2 openin openout gap_in lim gap_out no_trade_days div synth events'.split(), index=tr.index); tr = pd.concat([tr, z], axis=1); tr['diff'] = tr.move2 - tr.move; tr.to_pickle(TMP + '/truth.pkl')
ok = tr.move2.notna(); print('trades', len(tr), 'with a second source', int(ok.sum()), tr.src.value_counts().to_dict(), 'moves differing by more than 0.5 points:', int((tr['diff'].abs() > .005).sum()), 'by more than 2 points:', int((tr['diff'].abs() > .02).sum()))
print('sum of gains (parts of the account), panel moves %.4f; the same trades with the second source %.4f' % (tr.gain[ok].sum(), (tr.gain + tr['diff'].fillna(0) * tr.paid / tr.eq0)[ok].sum())); 
v = tr[tr['diff'].abs() > .005]; print(v[['code', 'ein', 'eout', 'src', 'move', 'move2', 'diff', 'gain', 'openin', 'openout', 'events']].sort_values('diff').to_string())
print('by year: mean difference second minus panel, points', (100 * tr[ok].groupby(tr.ein.dt.year)['diff'].mean()).round(4).to_dict())
tr['name'] = [str(D.name[c])[:28] for c in tr.c]; w = ['code', 'name', 'ein', 'eout', 'gain', 'ret', 'src', 'move', 'move2', 'gap_in', 'lim', 'gap_out', 'no_trade_days', 'div', 'synth', 'events']
print('=== 25 largest gains'); print(tr.sort_values('gain').tail(25)[::-1][w].round(4).to_string()); print('=== 15 largest losses'); print(tr.sort_values('gain').head(15)[w].round(4).to_string())
print('entries whose open was 8% or more above the last close:', int((tr.gap_in > .08).sum()), 'gain of them', round(tr.gain[tr.gap_in > .08].sum(), 4), '| within 1.5 points of the limit', int((tr.gap_in > tr.lim - .015).sum()), round(tr.gain[tr.gap_in > tr.lim - .015].sum(), 4))
print('exits whose open was 8% or more below:', int((tr.gap_out < -.08).sum()), '| trades with sessions without trading', int((tr.no_trade_days > 0).sum()), 'gain', round(tr.gain[tr.no_trade_days > 0].sum(), 4)); print('trades that touch a blocked (sources disagree) bar the day before, or during:', int(tr.synth.sum()), 'gain', round(tr.gain[tr.synth].sum(), 4)); print('total gain', round(tr.gain.sum(), 4))
