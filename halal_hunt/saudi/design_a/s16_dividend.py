"""Run-up before the ex-date of cash dividends. Day 0 = ex-date. ASSUMPTION to be tested outside this panel: the ex-date is public `days` sessions ahead.
The version 'anniversary' needs no such assumption: it expects the ex-date of last year again."""
from common import *
import candidates_a as K, warnings; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); S = Study(P, U); T, C = U.shape; G = tr_open(P); iB = int(np.searchsorted(P.dates[P.i0:], SPLIT)); sg, ex = K.signals(P, 'a1_wide_range')
Eo = np.cumsum(np.nan_to_num(np.r_[0, [np.nanmean(np.where(U[t], S.F[1][t], np.nan)) if t < T - 2 else 0 for t in range(T - 1)]]))
ev = [(t, j) for t, j in zip(*np.where(P.div > 0)) if P.halal[j] and not P.fund[j] and t >= P.i0]; Y = pd.DataFrame([(str(P.dates[t])[:4], int(str(P.dates[t])[5:7]), P.div[t, j] / P.close_ff[t - 1, j]) for t, j in ev], columns=['y', 'm', 'yield']); print('events by year', Y.groupby('y').size().to_dict()); print('by month', Y.groupby('m').size().to_dict(), 'median yield', round(Y['yield'].median(), 4))
print('path above market, mean % a session, by day relative to the ex-date (open to open; day k = open of k to open of k+1)'); 
for i0, i1 in S.per:
    o = {}
    for k in range(-25, 11):
        x = [G[t + k + 1, j] / G[t + k, j] - 1 - (Eo[t + k + 1] - Eo[t + k]) for t, j in ev if i0 <= t < i1 and t + k + 1 < T and U[t - 26, j]]; o[k] = round(100 * np.nanmean(x), 2)
    print(o)
def parts(R): e = R['equity']; N = len(e) - 1; f = lambda i, j: 100 * (np.exp(np.log(e[j] / e[i]) / (j - i)) - 1); return tuple(round(float(f(*a)), 3) for a in ((0, N), (0, iB - 1), (iB - 1, N)))
def windows(days, sell=0, min_yield=0.):
    sc, keep = np.full((T, C), np.nan), np.zeros((T, C), bool)
    for t, j in ev:
        y = P.div[t, j] / P.close_ff[t - 1, j]
        if y < min_yield: continue
        a = max(0, t - days - 1); z = t - 1 + sell; sc[a:z, j] = y; keep[a:z, j] = True          # last decision row z sells at the open of day `sell`
    return np.where(U, sc, np.nan), ~keep
rows = []
for days in (3, 5, 7, 10, 15, 20):
    for sell in (0, 1):
        for my in (0., .01, .02):
            sc, x = windows(days, sell, my)
            for n in (1, 2, 3, 5, 8): R = simulate_slots(P, sc, x, slots=n); rows.append((days, sell, my, n) + parts(R) + (round(metrics(R)['max_dd_pct'], 1), len(R['trades']), round(100 * R['trades'].ret.mean(), 2), round((R['npos'] > 0).mean(), 2)))
D = pd.DataFrame(rows, columns=['days', 'sell', 'min yield', 'slots', 'all', 'A', 'B', 'dd', 'trades', 'mean trade', 'days in']); pd.set_option('display.width', 200); print(D.sort_values('all').tail(20).to_string()); print(D[(D.sell == 0) & (D['min yield'] == 0)].to_string())
print('joined with a1: event places first, then a1'); 
for days in (5, 10, 15):
    sc, x = windows(days)
    for n in (4, 6, 8, 12): R = simulate_slots(P, np.where(np.isfinite(sc), 10 + np.nan_to_num(sc), sg), np.where(np.isfinite(sc), False, ex), slots=n); print(days, n, parts(R), round(metrics(R)['max_dd_pct'], 1), len(R['trades']))
print('anniversary: expected ex-date = last year\'s ex-date + 365 days'); d = P.dates; exd = {}
for t, j in [(t, j) for t, j in zip(*np.where(P.div > 0)) if P.halal[j] and not P.fund[j]]: exd.setdefault(j, []).append(t)
for a, z in ((25, 5), (20, 0), (15, 0), (15, -5), (10, 0), (10, -10), (5, -5)):
    sc, x = np.full((T, C), np.nan), np.ones((T, C), bool)
    for j, L in exd.items():
        for t0 in L:
            c = int(np.searchsorted(d, d[t0] + np.timedelta64(365, 'D')));
            if c >= T: continue
            lo, hi = max(t0 + 1, c - a), min(T, c - z)
            nx = [q for q in L if lo - 40 <= q < hi]                                             # already went ex this year: nothing to wait for from that row on
            if nx: hi = min(hi, nx[0])
            if hi > lo: sc[lo:hi, j] = P.div[t0, j] / P.close_ff[t0 - 1, j]; x[lo:hi, j] = False
    sc = np.where(U, sc, np.nan); print(f'window {a} to {z} sessions before the anniversary', {n: parts(simulate_slots(P, sc, x, slots=n)) for n in (2, 4, 8, 15)})
