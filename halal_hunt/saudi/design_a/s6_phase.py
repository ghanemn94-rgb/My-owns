"""Market phase rules on the equal-weight halal universe itself (idealised: whole basket in or out, 0.20% a side on each switch, no size limits)."""
from feats import *
import warnings, itertools; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); S = Study(P, U); T, C = U.shape; r = cc(P)
m = np.nan_to_num(np.nanmean(np.where(U, r, np.nan), 1)); q = np.nan_to_num(np.nanmean(np.where(U, S.F[1], np.nan), 1)); E = np.cumprod(1 + m); I = load_index(dates=P.dates).close.values
s = lambda x, n: roll(x[:, None], n, 'sum')[:, 0]; a = lambda x, n: roll(x[:, None], n)[:, 0]
br = np.nanmean(np.where(U, P.close_ff > roll(P.close_ff, 50), np.nan), 1); eem, wti, brent, spx = [ext(k, P.dates) for k in ('eem', 'wti', 'brent', 'spx')]
val = np.nansum(np.where(U, P.value, 0), 1); ldn = (P.ld_close & U).sum(1) / np.maximum(U.sum(1), 1)
def within(b, n): return roll(b[:, None].astype(float), n, 'max', 1)[:, 0] > 0
R = {'always': np.ones(T, bool)}
for n in (3, 5, 10, 15, 20, 30, 40, 60): 
    for z in (0, .01, .02, .03, .05): R[f'EW {n}d>{z}'] = s(m, n) > z
for n in (5, 10, 20, 50, 100, 200): R[f'EW>{n}avg'] = E > a(E, n); R[f'TASI>{n}avg'] = I > a(I, n)
for f, g in ((3, 10), (5, 20), (10, 30), (10, 50), (20, 50), (20, 100), (50, 200)): R[f'EW {f}avg>{g}avg'] = a(E, f) > a(E, g)
for z in (.3, .4, .5, .6, .7): R[f'breadth50>{z}'] = br > z
for k, x in (('eem', eem), ('wti', wti), ('brent', brent), ('spx', spx)):
    for n in (20, 60, 100, 200): R[f'{k}>{n}avg'] = x > a(x, n)
R['value 20d>60d'] = a(val, 20) > a(val, 60); R['value 5d>20d'] = a(val, 5) > a(val, 20)
for z in (.04, .05): 
    for n in (5, 10, 20, 60): R[f'EW day<-{z} within {n}'] = within(m < -z, n)
R['EW dd20<-.12 within 40'] = within(s(m, 20) < -.12, 40); R['EW dd10<-.12 within 60'] = within(s(m, 10) < -.12, 60)
def acc(b, cost=.002):
    b = b.astype(float); w = np.r_[0, b[:-1]]                       # state decided at t-1 holds from the open of t to the next open: return q[t-1]
    ret = b * q; sw = np.abs(np.diff(np.r_[0, b])); g = (1 + ret) * (1 - cost * sw); o = []
    for i0, i1 in S.per + [(P.i0, T)]: o.append(100 * (np.exp(np.log(g[i0:i1]).sum() / (i1 - i0)) - 1))
    e = np.cumprod(g[P.i0:]); return o + [100 * (e / np.maximum.accumulate(e) - 1).min(), b[P.i0:].mean(), sw[P.i0:].sum()]
D = pd.DataFrame({k: acc(v) + acc(v, 0)[2:3] for k, v in R.items()}, index=['A', 'B', 'all', 'maxdd', 'in', 'switches', 'zero cost']).T; pd.set_option('display.width', 200); print(D.sort_values('all').tail(25).round(3)); print(D.loc['always'])
rows = {}
ks = list(R)
for x, y in itertools.combinations(ks, 2):
    rows[x + ' AND ' + y] = acc(R[x] & R[y]); rows[x + ' OR ' + y] = acc(R[x] | R[y])
Z = pd.DataFrame(rows, index=['A', 'B', 'all', 'maxdd', 'in', 'switches']).T; print(len(Z), 'pairs of phase rules'); print(Z.sort_values('all').tail(12).round(3)); print('best by part A'); print(Z.sort_values('A').tail(12).round(3)); w = Z[['A', 'B']].min(axis=1); print('best worst part'); print(Z.loc[w.sort_values().tail(12).index].round(3))
print('hindsight: in on every up day, zero cost', round(100 * (np.exp(np.log(1 + np.maximum(q[P.i0:], 0)).mean()) - 1), 3), ' with 0.4% a round trip only when worth it (DP)')
c = np.log(1 - .002); a0, a1 = 0., -9e9
for x in np.log(1 + q[P.i0:]): a0, a1 = max(a0, a1 + c), max(a1, a0 + c) + x
print('   DP perfect timing of the basket at base cost', round(100 * (np.exp(max(a0, a1 + c) / (T - P.i0)) - 1), 3))
