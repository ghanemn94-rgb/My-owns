"""As-traded level of 2021-2026 found again on the tick grid (rawfactor.segments, the lead's own tool for the design years, never run by him on the sealed years) for the shares whose level is off the grid.
Writes rawfix.pkl: corrected multiplier per day for these codes."""
from aud import *
import pickle; os.environ['HUNT_UNLOCK'] = '1'; sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi')
import rawfactor as rf
D = load(); q = pd.read_csv(TMP + '/rawlevel.csv'); bad = q[q.off_pct > 3].code.tolist(); dt = pd.DatetimeIndex(D.dates); T3 = pd.Timestamp('2025-06-29'); FIX = {}; k0 = D.raw / D.close
def tick(p, new): return np.where(new, np.select([p < 24.9999, p < 49.9999, p < 99.9999, p < 249.999, p < 499.999], [.01, .02, .05, .1, .2], .5), np.select([p < 9.9999, p < 24.9999, p < 49.9999, p < 99.9999], [.01, .02, .05, .1], .2))
def offs(x3, k, new): p = x3 * k[:, None]; t = tick(p, new[:, None]); return ((np.abs(p / t - np.round(p / t)) * t > np.maximum(.12 * t, 2e-4 * p)).sum(1) >= 2)
for c in bad:
    j = int(np.flatnonzero(D.codes == c)[0]); m = D.ok[:, j] & (dt >= pd.Timestamp('2020-06-01')) & (dt < T3); ix = np.flatnonzero(m); d = pd.DataFrame(dict(date=dt[ix], open=D.open[ix, j], high=D.high[ix, j], low=D.low[ix, j])); x3 = d[['open', 'high', 'low']].to_numpy()
    K_end = float(k0[ix[-1], j]); marks = [e for e in rf.load_marks(f'{ROOT}/_sealed/raw_argaam/{c}.marks.json') if d.date.iloc[0] <= e[0] < T3]
    K, br, todo = rf.segments(d, K_end, marks, max(1e-4, .008 / max(K_end, .05))); K = np.abs(K); new = np.zeros(len(d), bool); s = (d.date >= '2021-01-01').to_numpy(); o0, o1 = offs(x3, k0[ix, j], new)[s].mean(), offs(x3, K, new)[s].mean(); r = K / k0[ix, j]
    print(c, D.name[j][:24], 'off grid %.0f%% -> %.0f%%' % (100 * o0, 100 * o1), 'days whose level changes by more than 1%%: %d of %d, ratio %.2f to %.2f' % ((np.abs(r[s] - 1) > .01).sum(), s.sum(), r[s].min(), r[s].max()), '| 2021 start: panel raw close %.2f, corrected %.2f' % (D.raw[ix[s.argmax()], j], D.close[ix[s.argmax()], j] * K[s.argmax()]), [(str(pd.Timestamp(b['date']).date()), round(float(b['g']), 3), b['kind'][:12]) for b in br if b['kind'] != 'end'][:6])
    if o1 < o0: FIX[c] = (ix, K)
pickle.dump(FIX, open(TMP + '/rawfix.pkl', 'wb')); print(len(FIX), 'codes corrected')
