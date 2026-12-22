"""Independent check: archive-derived split-adjusted panel vs Yahoo daily bars, plus spot checks of the Sharia ratios.  usage: validate.py ROOT PANEL TICKERS DATES"""
import sys, numpy as np, pandas as pd
R = sys.argv[1]; P = f'{R}/{sys.argv[2]}/'; m = pd.read_parquet(P + 'meta.parquet'); d = pd.DatetimeIndex(pd.read_parquet(P + 'dates.parquet').d); z = np.load(P + 'screen.npz')
liq = np.nan_to_num(z['adv']) > 2e7; yt = set(pd.read_parquet(f'{R}/yh/yahoo_px.parquet', columns=['ticker']).ticker.unique())
idx = [j for j in np.where(liq.sum(0) > 250)[0] if m.ticker[j] in yt and m.in_yahoo[j]]; tk = sorted(set(m.ticker[idx]))
y = pd.read_parquet(f'{R}/yh/yahoo_px.parquet', columns=['ticker', 'd', 'o', 'c'], filters=[('ticker', 'in', tk)]).drop_duplicates(['ticker', 'd']); y = y[y.d <= min(d[-1], pd.Timestamp('2026-03-31'))]
yo, yc = [y.pivot(index='d', columns='ticker', values=k).reindex(d) for k in 'oc']; idx = [j for j in idx if m.ticker[j] in yc.columns]; C, O = [np.load(P + f'px_{k}.npy', mmap_mode='r') for k in 'co']
E, B = [], []
for j in idx:
    t = m.ticker[j]; a = pd.Series(C[:, j].astype(float), d); k = liq[:, j]; df = (a.pct_change(fill_method=None) - yc[t].pct_change(fill_method=None)).abs()[k]; op = (O[:, j] / yo[t].values / (a.values / yc[t].values) - 1); E.append((t, df.median() * 1e4, (df > .03).sum(), k.sum(), np.nanmedian(np.abs(op)[k]) * 1e4)); B += [(t, i.date(), round(v, 3)) for i, v in df[df > .15].items()]
e = pd.DataFrame(E, columns=['t', 'med_bp', 'n_bad', 'n', 'open_bp']); print(len(e), 'names | median |ret diff| bp', round(e.med_bp.median(), 2), '| 95pct', round(e.med_bp.quantile(.95), 2), '| days >3% diff:', e.n_bad.sum(), 'of', e.n.sum(), '| open diff bp', round(e.open_bp.median(), 2))
print('worst', e.sort_values('n_bad').tail(12)[['t', 'n_bad', 'n']].values.tolist()); print('>15% diffs', len(B), B[:60])
if len(sys.argv) > 3:
  for t in sys.argv[3].split(','):
      for j in m.index[m.ticker == t][-1:]:
          for dt in sys.argv[4].split(','): i = d.searchsorted(pd.Timestamp(dt)); print(t, dt, 'mcap $B %.0f debt %.3f cash %.3f int.inc %.4f halal %s' % (z['mc'][i, j] / 1e9, z['dr'][i, j], z['cr'][i, j], z['ir'][i, j], z['halal'][i, j]))
