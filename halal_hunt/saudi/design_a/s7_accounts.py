"""Accounts: market phase x ranking x number of shares x exit rule. Every run is kept in the table."""
from feats import *
import warnings, itertools, time; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); X, m = features(P, U); T, C = U.shape; m = np.nan_to_num(m); I = load_index(dates=P.dates).close.values; r = cc(P)
s = lambda x, n: roll(x[:, None], n, 'sum')[:, 0]; a = lambda x, n: roll(x[:, None], n)[:, 0]; within = lambda b, n: roll(b[:, None].astype(float), n, 'max', 1)[:, 0] > 0
eem = ext('eem', P.dates)
ph = {'all': np.ones(T, bool), 'up20': s(m, 20) > .02, 'up20|panic60': (s(m, 20) > .02) | within(m < -.05, 60), 'up20|dd60': (s(m, 20) > .02) | within(s(m, 10) < -.12, 60), 'EW>10avg': np.cumsum(m) > a(np.cumsum(m), 10), 'up20&eem': (s(m, 20) > .02) & (eem > a(eem, 60)), 'panic60': within(m < -.05, 60)}
R = {k: rk(x, U) for k, x in X.items()}; z = lambda *k: np.where(U, sum(np.nan_to_num(R[x.lstrip('-')], nan=.5) * (-1 if x[0] == '-' else 1) for x in k), np.nan)
sc = {'random': np.where(U, np.random.default_rng(1).random((T, C)), np.nan), 'cheap': z('-price'), 'mom20': z('mom20'), 'mom60': z('mom60'), 'mom5': z('mom5'), 'sector20': z('sector20'), 'sector60': z('sector60'), 'range60': z('range60'), 'vol60': z('vol60'), 'idio60': z('idio60'), 'beta60': z('beta60'), 'illiq': z('illiq60'), 'small': z('-medval'), 'newhigh': z('newhigh_count60'),
      'cheap+sector20': z('-price', 'sector20'), 'cheap+old': z('-price', 'age'), 'cheap+beta': z('-price', 'beta60'), 'cheap+sector60+mom60': z('-price', 'sector60', 'mom60'), 'old+range60': z('age', 'range60'), 'mom20+sector20': z('mom20', 'sector20'), 'resid60+sector60': z('resid60', 'sector60'), 'range20+volratio': z('range20', 'volratio'),
      'overnight20+sector20': z('overnight20', 'sector20'), 'old+idio': z('age', 'idio60'), 'lowbeta+newhigh': z('-beta60', 'newhigh_count60'), 'quiet+old+range60': z('-value5_60', 'age', 'range60'), 'mom250+lowbeta': z('mom250', '-beta60'), 'near250+sector60': z('near_high250', 'sector60'), 'medval+near250': z('medval', 'near_high250'), 'mom60 low (losers)': z('-mom60'), 'mom5 low': z('-mom5'), 'near_low250': z('-near_high250')}
rows = []; t0 = time.time(); iB = int(np.searchsorted(P.dates[P.i0:], SPLIT))
def part(R0):
    e = R0['equity']; n = len(e) - 1; f = lambda i, j: 100 * (np.exp(np.log(e[j] / e[i]) / (j - i)) - 1); return f(0, n), f(0, iB - 1), f(iB - 1, n), 100 * (e / np.maximum.accumulate(e) - 1).min()
for pn, D in ph.items():
    off = np.repeat(~D[:, None], C, 1)
    for sn, q in sc.items():
        sco = np.where(D[:, None], q, np.nan); rnk = pd.DataFrame(q).rank(axis=1, pct=True).values
        for n in (3, 6, 12):
            for hold in (5, 20, 10 ** 6):
                ex = off | (~(rnk > .6) & U) if hold == 10 ** 6 else off
                for cost in (.002, 0.):
                    if cost == 0 and n != 6: continue
                    A = simulate_slots(P, sco, ex, slots=n, hold=hold, cost=cost); rows.append((pn, sn, n, hold, cost) + part(A) + (len(A['trades']),))
D = pd.DataFrame(rows, columns=['phase', 'score', 'slots', 'hold', 'cost', 'all', 'A', 'B', 'dd', 'trades']); D.to_csv('/tmp/claude-0/s/746854440310/scratchpad/design_a/s7.csv', index=False); print(len(D), 'runs', round(time.time() - t0), 's')
pd.set_option('display.width', 220); b = D[D.cost > 0]; print(b.sort_values('all').tail(20).round(3).to_string()); b['w'] = b[['A', 'B']].min(axis=1); print('best worst part'); print(b.sort_values('w').tail(20).round(3).to_string()); print('zero cost'); print(D[D.cost == 0].sort_values('all').tail(8).round(3).to_string())
print('median by phase'); print(b.groupby(['phase', 'hold'])['all'].agg(['median', 'max']).round(3)); print(b.groupby('score')['all'].agg(['median', 'max']).round(3).sort_values('median'))
print('found on part A:'); print(b.sort_values('A').tail(15).round(3).to_string())
