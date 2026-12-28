"""Simple rules without learning: reversal and momentum over many windows, best k names, fixed holding time. And how good a ranking must be to pay 0.30% a day."""
from acct import *
from ic import daily_ic
P = load_panel(); X = features(P, load_ext(), load_index(dates=P.dates)); T, C = P.close.shape; U = universe(P, 3e6); yr = pd.DatetimeIndex(P.dates).year.values
if sys.argv[1] == 'simple':
    rows = []
    for f, sg in [(f'r{n}', s) for n in (1, 3, 5, 10, 20, 60, 120, 250) for s in (-1, 1)] + [('mom12_1', 1), ('mom6_1', 1), ('hi250', 1), ('rs5', -1), ('rs20', -1), ('clv', 1), ('vr1', -1), ('iv60', -1), ('dy', 1)]:
        for k in (1, 3, 5, 10):
            for h in (1, 3, 5, 10, 20): rows.append(dict(f=f, sign=sg, k=k, hold=h, **line(P, sg * X[f].astype(float), k, h)))
    R = pd.DataFrame(rows); R['mn'] = R[['A', 'B']].min(axis=1); R.to_csv(sys.argv[2], index=False); pd.set_option('display.width', 200)
    print(len(R)); print(R.sort_values('mn', ascending=False).head(15).round(3).to_string(index=False)); print(R.sort_values('all0', ascending=False).head(8).round(3).to_string(index=False))
    b = R.loc[R.groupby(['f', 'sign'])['all'].idxmax()]; print(b.sort_values('all', ascending=False).round(3).to_string(index=False))
else:       # invented signals with a chosen rank correlation with the true return of the next h sessions: which quality would reach the target?
    rng = np.random.default_rng(0)
    for h in (1, 5, 10, 20):
        y = target(P, h); r = xrank(y, U & np.isfinite(y)); z = np.where(np.isfinite(r), r * np.sqrt(12), np.nan)
        for rho in (0., .05, .1, .15, .2, .25, .3, .4, .5):
            o = {k: [] for k in (1, 3, 5, 10)}; q = []
            for i in range(3):
                s = np.where(np.isfinite(z), rho * np.nan_to_num(z) + np.sqrt(1 - rho ** 2) * rng.standard_normal((T, C)), np.nan); q.append(np.nanmean(daily_ic(s, y, U)[P.i0:]))
                for k in o: o[k].append(pday(slots(P, s, k, h, part=1e9)['equity']))
            print('hold', h, 'rank corr %.3f' % np.mean(q), {k: round(float(np.median(v)), 3) for k, v in o.items()}, flush=True)
