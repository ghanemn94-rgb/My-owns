"""Step 2b. All halal universe share-days of 2021-2026: close-to-close and open-to-open moves of the panel against the second source."""
from aud import *
import glob
pd.set_option('display.width', 220); pd.set_option('display.max_rows', 300)
D = load(); U = univ(D); a = D.i1; dt = pd.DatetimeIndex(D.dates); yr = dt.year.to_numpy(); X = {k: np.full((D.T, D.C), np.nan) for k in ('open', 'close', 'value')}; src = np.array([''] * D.C, dtype=object); extra = []
for j, c in enumerate(D.codes):
    f = f'{TMP}/argaam/{int(c)}.csv'
    if os.path.exists(f): y = pd.read_csv(f, parse_dates=['date']).drop_duplicates('date').set_index('date'); src[j] = 'argaam'
    else:
        f = f'{ROOT}/_sealed/raw_yahoo/{int(c)}.csv.gz'
        if not os.path.exists(f): continue
        y = pd.read_csv(f, parse_dates=['date']).drop_duplicates('date').set_index('date'); y['value'] = y.close * y.volume; src[j] = 'yahoo'
    y = y[(y.close > 0) & (y.volume > 0)] if len(y) else y
    for k in X: X[k][:, j] = y[k].reindex(dt).to_numpy() if len(y) else np.nan
    if D.halal[j] and len(y):
        n = (np.isfinite(X['close'][a:D.end, j]) & ~D.traded[a:D.end, j] & (D.age[a:D.end, j] >= 0)).sum()
        if n > 5: r = np.flatnonzero(np.isfinite(X['close'][:, j]) & ~D.traded[:, j] & (D.age[:, j] >= 0) & (np.arange(D.T) >= a)); extra.append((int(c), D.name[j][:30], src[j], int(n), str(D.dates[r[0]]), str(D.dates[r[-1]])))
print('second source of the halal shares', pd.Series(src[D.halal]).value_counts().to_dict()); print('sessions with trading in the second source that the panel lacks (more than 5):'); print(pd.DataFrame(extra, columns='code name second n first last'.split()).to_string())
m = np.zeros_like(U); m[a:D.end] = U[a:D.end]
for nm, P0, P1 in (('close to close', D.close, X['close']), ('open to open', D.open, X['open'])):
    r1 = np.full((D.T, D.C), np.nan); r2 = r1.copy(); r1[1:] = P0[1:] / P0[:-1] - 1; r2[1:] = P1[1:] / P1[:-1] - 1; ok = m & np.isfinite(r1) & np.isfinite(r2); d = np.where(ok, r1 - r2, np.nan); print(nm, 'universe share-days', int(m.sum()), 'compared', int(ok.sum()), 'differ > 0.5 points: %.3f%%, > 3 points: %d' % (100 * (np.abs(d[ok]) > .005).mean(), int((np.abs(d[ok]) > .03).sum())), {int(y): round(100 * float((np.abs(d[ok & (yr == y)[:, None]]) > .005).mean()), 3) for y in range(2021, 2027)}, 'mean difference by source', {s: round(1e4 * float(np.nanmean(d[:, src == s])), 3) for s in ('argaam', 'yahoo')}, 'basis points')
    w = np.argwhere(np.abs(np.nan_to_num(d)) > .03); q = pd.DataFrame([(int(D.codes[j]), D.name[j][:26], src[j], str(D.dates[t]), round(100 * r1[t, j], 1), round(100 * r2[t, j], 1), bool(D.synth[t, j] | D.synth[t - 1, j])) for t, j in w], columns='code name second date panel second_ blocked'.split())
    print(q[~q.blocked].sort_values('date').to_string() if nm[0] == 'c' else q[~q.blocked].groupby('code').size().sort_values(ascending=False).head(20).to_dict())
v = np.where(m, D.value / X['value'] - 1, np.nan); print('value traded differs by more than 5%%: %.3f%% of share-days' % (100 * (np.abs(v[np.isfinite(v)]) > .05).mean()))
