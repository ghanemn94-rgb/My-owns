"""Ceiling with hindsight: greedy choice of phase and ranking on the WHOLE design period (not a rule anyone may trade; an upper mark)."""
from feats import *
import warnings, itertools; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); X, m = features(P, U); T, C = U.shape; m = np.nan_to_num(m); I = load_index(dates=P.dates).close.values
s = lambda x, n: roll(x[:, None], n, 'sum')[:, 0]; av = lambda x, n: roll(x[:, None], n)[:, 0]; within = lambda b, n: roll(b[:, None].astype(float), n, 'max', 1)[:, 0] > 0; br = ext('brent', P.dates); E = np.cumsum(m)
PH = {'up20|panic60': (s(m, 20) > .02) | within(m < -.05, 60), 'up20|dd60': (s(m, 20) > .02) | within(s(m, 10) < -.12, 60), 'EW>10avg|dd60': (E > av(E, 10)) | within(s(m, 10) < -.12, 60), '3avg>10avg|brent': (av(E, 3) > av(E, 10)) | (br > av(br, 20)), 'EW>10avg': E > av(E, 10)}
R = {k: np.nan_to_num(rk(x, U), nan=.5) for k, x in X.items()}; R['surge5'] = np.nan_to_num(roll((X['value1_20'] > 5).astype(float), 5, 'max', 1)); n0 = 0
def run(q, D, n, hold, cost):
    global n0; n0 += 1; q = np.where(U, q, np.nan); rn = pd.DataFrame(q).rank(axis=1, pct=True).values; off = np.repeat(~D[:, None], C, 1); ex = off | (~(rn > .6) & U) if hold is None else off
    e = simulate_slots(P, np.where(D[:, None], q, np.nan), ex, slots=n, hold=hold or 10 ** 6, cost=cost)['equity']; return 100 * (np.exp(np.log(e[-1] / e[0]) / (len(e) - 1)) - 1)
for cost, grid in ((.002, ((6, None), (12, None))), (0., ((6, 3), (12, 3)))):
    for pn, D in PH.items():
        for n, hold in grid:
            cur = np.zeros((T, C)); best = -9; path = []
            for step in range(5):
                tr = max(((run(cur + sg * x + 1e-9 * R['medval'], D, n, hold, cost), k, sg) for k, x in R.items() for sg in (1, -1)), key=lambda z: z[0])
                if tr[0] < best + .001: break
                best = tr[0]; cur = cur + tr[2] * R[tr[1]]; path.append(('+' if tr[2] > 0 else '-') + tr[1])
            print(f'cost {cost} {pn} n={n} hold={hold}: {best:.3f} {path}', flush=True)
print('runs', n0)
