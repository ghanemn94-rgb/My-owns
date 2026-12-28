"""All gates and checks of the two frozen rules on the design period. usage: gates.py forecast.pkl"""
import sys; sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi')
import candidates_b as cb, pickle
from acct import *
from ic import daily_ic
P = load_panel(); F = pickle.load(open(sys.argv[1], 'rb')); T, C = P.close.shape; sp = parts(P); I = load_index(dates=P.dates)
def wo(R, n=10):
    """compound % a day when the gain of the n best trades is replaced by 0: each trade's gain is divided by the equity at the close before its entry"""
    e = R['equity']; t = R['trades']; i0 = int(np.searchsorted(P.dates, R['dates'][0])); g = (t.got - t.paid).values; b = e[np.maximum(t.entry_row.values - i0 - 1, 0)]; f = np.log1p(g / b); f = np.sort(f)[::-1][:n]
    return 100 * (np.exp((np.log(e[-1] / e[0]) - f.sum()) / (len(e) - 1)) - 1), f
for name, c in cb.CANDIDATES.items():
    S = c.signal(P, F); print('=====', name)
    for s, (a, b) in sp.items():
        o = {}
        for cst in (0., .002, .0025, .003, .004): R = c.run(P, S, cost=cst, start=a, end=b); o[cst] = round(pday(R['equity']), 4)
        R = c.run(P, S, start=a, end=b); q = summ(R); w, f = wo(R); W = c.run(P, S, fill='worst', start=a, end=b); N = c.run(P, S, part=1e9, start=a, end=b)
        print(s, 'by cost', o, 'avg %.4f dd %.1f trades %d mean trade %.2f%% hit %.0f%% hold %.1f' % (q['avg'], q['dd'], q['n'], q['tr'], q['hit'], (R['trades'].exit_row - R['trades'].entry_row).mean()), 'without best 10 %.4f (best %.1f%% of equity)' % (w, 100 * f[0]), 'worst fill %.4f' % pday(W['equity']), 'no size limit %.4f' % pday(N['equity']), 'turnover/yr %.0f' % metrics(R)['turnover_per_year'])
    R = c.run(P, S); m = metrics(R); print('by year', m['by_year'], 'months up %.0f%% worst month %.1f%%' % (m['months_up_pct'], m['worst_month_pct'])); print('by year no size limit', metrics(c.run(P, S, part=1e9))['by_year']); print('stats', {k: round(v) for k, v in m['stats'].items()})
    print('by year double cost', metrics(c.run(P, S, cost=.004))['by_year'])
    tm = name.startswith('b2'); nb = {}
    for k in (3, 4, 5, 6, 8):
        for bf in (.0005, .00075, .001, .0015, .002):
            for mv in (2.5e6, 5e6): S1 = cb.rules(P, F, timing=tm, k=k, buffer=bf, min_value=mv); nb[k, bf, mv] = tuple(pday(cb.run(P, S1, start=sp[s][0], end=sp[s][1])['equity']) for s in ('all', 'A', 'B'))
    V = np.array(list(nb.values())); print('neighbours', len(V), 'median all/A/B', np.median(V, 0).round(4), 'min', V.min(0).round(4), 'max', V.max(0).round(4))
    for d in (1, 2, 5):
        L = SimpleNamespace(score=np.vstack([np.full((d, C), np.nan), F.score[:-d]]), state=np.vstack([np.zeros((d, C)), F.state[:-d]])); print('signal used', d, 'sessions late', [round(pday(cb.run(P, cb.rules(P, L, timing=tm), start=a, end=b)['equity']), 4) for a, b in sp.values()])
    # random names with the same number of slots and the same holding times as the rule
    H = max(1, round((R['trades'].exit_row - R['trades'].entry_row).mean())); mv = cb.MIN_VALUE; rr = []
    for i in range(30): rr.append([pday(slots(P, np.random.default_rng(i).random((T, C)), 5, H, mv=mv, span=s)['equity']) for s in sp])
    print('random picks, 5 slots, hold', H, 'median', np.median(rr, 0).round(4), 'best of 30', np.max(rr, 0).round(4))
    pm = []
    for i in range(3):          # noise with about the same spread and persistence as the scores, handed to the same shares and days
        Z = pd.DataFrame(np.random.default_rng(i).standard_normal((T, C))).ewm(span=5).mean().values; Z = np.where(np.isfinite(F.score), Z / np.nanstd(Z[P.i0:]) * np.nanstd(F.score[P.i0:]), np.nan)
        pm.append([round(pday(cb.run(P, cb.rules(P, SimpleNamespace(score=Z, state=F.state), timing=tm), start=a, end=b)['equity']), 3) for a, b in sp.values()])
    print('noise in place of the scores, all/A/B', pm)
