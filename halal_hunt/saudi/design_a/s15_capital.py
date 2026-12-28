"""Capital events (rights issues, bonus issues, capital cuts): path around the first session at the new price (day 0). A Saudi feature: after a rights issue the price
is reset to a computed reference and can stay locked at the limit for days. Row 'causal' uses only what is seen at the close of day 0 or later."""
from common import *
import warnings; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); S = Study(P, U); T, C = U.shape; b = pd.read_csv(ROOT + '/rawbreaks.csv', parse_dates=['date']); G = tr_open(P); r = cc(P); m = np.nan_to_num(np.nanmean(np.where(U, r, np.nan), 1))
E = {'rights (no text, ratio > 1.03)': [], 'bonus': [], 'capital cut': []}
for x in b.itertuples():
    if x.kind in ('end', 'unresolved') or 'NOT' in x.kind or x.code not in P.pos or not np.isfinite(x.g): continue
    j = P.pos[x.code]; t = int(x.pos)
    # position of the break in the panel: the row where raw / adjusted changes
    k = P.raw_close[:, j] / P.close_ff[:, j]; w = [q for q in range(max(1, np.searchsorted(P.dates, np.datetime64(x.date.date())) - 25), min(T, np.searchsorted(P.dates, np.datetime64(x.date.date())) + 26)) if np.isfinite(k[q]) and np.isfinite(k[q - 1]) and abs(np.log(k[q] / k[q - 1]) + np.log(x.g)) < .01]
    if not w or w[0] < P.i0 or not P.halal[j] or P.fund[j]: continue
    t = w[0]; key = 'capital cut' if x.g < .97 else 'bonus' if 'bonus' in x.kind else 'rights (no text, ratio > 1.03)' if x.g > 1.03 else None
    if key: E[key].append((t, j, x.g))
Eo = np.cumsum(np.nan_to_num(np.r_[0, [np.nanmean(np.where(U[t], S.F[1][t], np.nan)) if t < T - 2 else 0 for t in range(T - 1)]]))                 # EW log-ish index by open, row t+1 -> t+2 stored at t+1
for key, L in E.items():
    L = sorted(set(L)); print('\n==', key, len(L), 'events; by year', pd.Series([str(P.dates[t])[:4] for t, _, _ in L]).value_counts().sort_index().to_dict())
    for (a, z, nm) in ((-20, 0, 'buy open day -20, sell open day 0'), (-10, 0, 'buy -10, sell 0'), (-5, 0, 'buy -5, sell 0'), (-3, 1, 'buy -3, sell +1'), (-1, 5, 'buy -1, sell +5'), (-1, 10, 'buy -1, sell +10'), (-1, 20, 'buy -1, sell +20'), (-5, 10, 'buy -5, sell +10'), (0, 5, 'buy 0, sell +5'), (1, 3, 'causal: buy +1, sell +3'), (1, 6, 'causal: buy +1, sell +6'), (1, 11, 'causal: buy +1, sell +11'), (1, 21, 'causal: buy +1, sell +21'), (6, 26, 'causal: buy +6, sell +26'), (11, 61, 'causal: buy +11, sell +61')):
        o = []
        for i0, i1 in S.per:
            x, locked = [], 0
            for t, j, g in L:
                if not i0 <= t < i1 or t + a < 1 or t + z >= T: continue
                if not P.tradable[t + a, j] or P.lu_open[t + a, j]: locked += 1; continue
                x.append((G[t + z, j] / G[t + a, j] - 1, G[t + z, j] / G[t + a, j] - 1 - (Eo[t + z] - Eo[t + a])))
            x = np.array(x) if x else np.zeros((0, 2)); n = len(x); o.append(f'n={n:3d} not buyable {locked:3d}  mean {100 * x[:, 0].mean():6.2f}  above market {100 * x[:, 1].mean():6.2f} (t {x[:, 1].mean() / x[:, 1].std() * np.sqrt(n):4.1f})  median {100 * np.median(x[:, 0]):6.2f}' if n > 4 else f'n={n}')
        print(f'{nm:34s}', ' | '.join(o))
    if key.startswith('rights'):
        lim = [int(streak(P.lu_close[t:t + 25, [j]])[:, 0].max()) if P.lu_close[t, j] else 0 for t, j, g in L]; print('longest limit-up run when day 0 closed at the limit:', pd.Series(lim).value_counts().sort_index().to_dict()); print([(str(P.dates[t]), int(P.codes[j]), round(g, 2), l) for (t, j, g), l in zip(L, lim)])

print('\n== cash dividends (ex-date = day 0), halal universe'); D = [(t, j) for t, j in zip(*np.where((P.div > 0) & np.repeat(P.halal[None, :] & ~P.fund[None, :], T, 0))) if t >= P.i0 + 21 and U[t - 21, j]]
for a, z in ((-20, 0), (-10, 0), (-5, 0), (-1, 1), (-1, 5), (0, 5), (0, 20), (-10, 10)):
    o = []
    for i0, i1 in S.per:
        x = np.array([(G[t + z, j] / G[t + a, j] - 1, G[t + z, j] / G[t + a, j] - 1 - (Eo[t + z] - Eo[t + a])) for t, j in D if i0 <= t < i1 and t + z < T and P.tradable[t + a, j] and not P.lu_open[t + a, j]]); o.append(f'n={len(x)} mean {100 * x[:, 0].mean():.2f} above market {100 * x[:, 1].mean():.2f} (t {x[:, 1].mean() / x[:, 1].std() * np.sqrt(len(x)):.1f})')
    print(f'buy {a} sell {z}', ' | '.join(o))
# account: needs the meeting date to be known 11 sessions ahead (published invitation); NOT testable for look-ahead with this panel
import candidates_a as K
sg, ex = K.signals(P, 'a1_wide_range')
for days in (20, 15, 10, 5):
    for keys in (('bonus',), ('bonus', 'capital cut')):
        sc, x = np.full((T, C), np.nan), np.ones((T, C), bool)
        for k in keys:
            for t, j, g in E[k]: sc[max(0, t - days - 1):t - 1, j] = 1.; x[max(0, t - days - 1):t - 1, j] = False
        sc = np.where(U, sc, np.nan); o = {}
        for n in (1, 2, 3, 5): R = simulate_slots(P, sc, x, slots=n); o[n] = (round(metrics(R)['per_day_pct'], 3), len(R['trades']), round(100 * R['trades'].ret.mean(), 2))
        comb = simulate_slots(P, np.where(np.isfinite(sc), 10., sg), np.where(np.isfinite(sc), False, ex), slots=8); print(f'event account {keys} from day -{days} to the open of day 0: slots -> (% a session, trades, mean trade %)', o, ' joined with a1 (8 places):', round(metrics(comb)['per_day_pct'], 3))
