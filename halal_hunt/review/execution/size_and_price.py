"""Steps 2 and 3. Size of b2's orders against the opening auction / first minutes / first hour, and the move after the official open signed against the trader.
Made after seeing the sealed result; a check, not a rule. Input: the lead's trade list, the panel, Yahoo hourly bars (from 2024-01-23), 5-minute (60 days), 1-minute (7 days)."""
import os, sys, glob, warnings; warnings.filterwarnings('ignore')
os.environ['HUNT_UNLOCK'] = '1'; sys.dont_write_bytecode = True
H = '/home/user/My-owns/halal_hunt'; TMP = '/tmp/claude-0/s/746854440310/scratchpad/execution'; os.environ.setdefault('NUMBA_CACHE_DIR', TMP + '/numba'); sys.path.insert(0, H + '/saudi')
import numpy as np, pandas as pd, lib
P = lib.load_panel(sealed=True); T, C = P.close.shape; D = pd.DatetimeIndex(P.dates); pos = P.pos
def bars(f):
    d = pd.read_csv(f, parse_dates=['date']); d = d.dropna(subset=['close']); d['day'] = d.date.dt.normalize(); d['m'] = (d.date - d.day).dt.total_seconds() / 60 - 600; return d[d.m < 300]
def summary(kind, wins):
    """per share and day: first open o, for each window the volume-weighted average price / o (bar price = mean of o,h,l,c), end price / o, volume share of the official day volume"""
    out = []
    for f in glob.glob(kind):
        c = int(os.path.basename(f).split('.')[0]); d = bars(f)
        if not len(d) or c not in pos: continue
        y = pd.read_csv(f'{H}/data/saudi/_sealed/raw_yahoo/{c}.csv.gz', parse_dates=['date']).drop_duplicates('date').set_index('date')
        d['p'] = d[['open', 'high', 'low', 'close']].mean(axis=1); g = d.groupby('day'); r = pd.DataFrame({'o': g.open.first(), 'm0': g.m.first(), 'v0': g.volume.first(), 'vall': g.volume.sum()}); r['vday'] = y.volume.reindex(r.index); r['oday'] = y.open.reindex(r.index)
        for w in wins:
            e = d[d.m < w]; h = e.groupby('day'); pv = (e.p * e.volume).groupby(e.day).sum(); v = h.volume.sum(); r[f'avg{w}'] = np.where(v.reindex(r.index) > 0, pv.reindex(r.index) / v.reindex(r.index), h.p.mean().reindex(r.index)) / r.o; r[f'end{w}'] = h.close.last().reindex(r.index) / r.o; r[f'v{w}'] = v.reindex(r.index)
            r[f'twap{w}'] = h.p.mean().reindex(r.index) / r.o; r[f'hi{w}'] = h.high.max().reindex(r.index) / r.o; r[f'lo{w}'] = h.low.min().reindex(r.index) / r.o
        r['code'] = c; out.append(r.reset_index())
    R = pd.concat(out, ignore_index=True); R['row'] = np.searchsorted(P.dates, R.day.values.astype('datetime64[D]')); R = R[(R.row < T)]; R = R[P.dates[R.row.values] == R.day.values.astype('datetime64[D]')]
    j = R.code.map(pos).values; R['j'] = j; R['open'] = P.open[R.row, j]; R['value'] = P.value[R.row, j]; R['med'] = P.med20[R.row - 1, j]; R['vwap'] = P.vwap[R.row, j] / R.open; R['raw'] = P.raw_close[R.row, j]; R['pc'] = P.ref[R.row, j] / R.open
    R['uni'] = lib.universe(P, 3.75e6)[R.row - 1, j]; return R[R.m0 == 0]
if __name__ == '__main__':
    A = {'1h': summary(H + '/data/saudi/_sealed/raw_yahoo_1h/*.csv.gz', [60]), '5m': summary(TMP + '/5m/*.csv', [5, 15, 60]), '1m': summary(TMP + '/1m/*.csv', [1, 5, 15, 60])}
    # the hourly bar has no volume path inside it: estimate its true average price from high, low and end, with weights fitted on the 60 days that have 5-minute bars
    m = A['1h'].merge(A['5m'], on=['code', 'day'], suffixes=('_h', '_5')); X = np.column_stack([m.hi60_h - 1, m.lo60_h - 1, m.end60_h - 1]); y = (m.avg60_5 - 1).values; ok = np.isfinite(X).all(1) & np.isfinite(y); w = np.linalg.lstsq(X[ok], y[ok], rcond=None)[0]; e = y[ok] - X[ok] @ w
    print('weights on high, low, end:', w.round(3), 'R2', round(1 - e.var() / y[ok].var(), 3), 'error sd %', round(100 * e.std(), 3), 'mean error %', round(100 * e.mean(), 4)); R = A['1h']; R['h1'] = 1 + np.column_stack([R.hi60 - 1, R.lo60 - 1, R.end60 - 1]) @ w; pd.to_pickle(A, TMP + '/A.pkl')
    for k, R in A.items(): print(k, len(R), R.day.min().date(), R.day.max().date(), 'open equals official open', round(float(np.isclose(R.o, R.oday, rtol=2e-4).mean()), 4), 'first bar without volume', round(float((R.v0 == 0).mean()), 3))
