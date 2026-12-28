"""How far can this model go? Concentration, waiting for strong forecasts only, fills at the day's average price, and the hindsight ceiling. usage: limits.py forecast.pkl"""
import sys; sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi')
import candidates_b as cb, pickle
from acct import *
P = load_panel(); F = pickle.load(open(sys.argv[1], 'rb')); sp = parts(P); n = 0
def acc(S, **kw): return [round(pday(cb.run(P, S, start=a, end=b, **kw)['equity']), 3) for a, b in sp.values()]
print('CONCENTRATION: b1 with k slots, shares that can fill a whole slot; compound % a session, all | A | B')
for k in (1, 2, 3, 5, 8, 10, 15, 20):
    S = cb.rules(P, F, k=k, min_value=minval(k)); R = cb.run(P, S); q = summ(R); print(k, 'base', acc(S), 'zero cost', acc(S, cost=0.), 'no size limit base', acc(S, part=1e9), 'zero cost', acc(S, cost=0., part=1e9), 'simple avg %.3f sd %.2f dd %.0f' % (q['avg'], 100 * np.std(np.diff(R['equity']) / R['equity'][:-1]), q['dd']))
print('SAME with a universe of 3.75m SAR and no size limit'); 
for k in (1, 2, 3, 5): S = cb.rules(P, F, k=k); print(k, 'base', acc(S, part=1e9), 'zero cost', acc(S, cost=0., part=1e9))
print('ONLY STRONG FORECASTS: enter above x, leave below x/3; no size limit, base cost')
for k in (1, 3, 5):
    for x in (.0015, .002, .003, .004, .006):
        s = np.where(universe(P, 3.75e6), F.score, np.nan); kth = -np.sort(-np.nan_to_num(s, nan=-9.), 1)[:, k - 1:k]; ex = (~(s >= kth - .001) | ~(s >= x / 3)) & P.tradable; S = (np.where(s > x, s, np.nan), ex, k); R = cb.run(P, S, part=1e9)
        inv = (R['npos'] > 0).mean(); print(k, x, acc(S, part=1e9), 'days with a position %.2f, slots used %.2f, trades %d, mean trade %.2f%%' % (inv, R['npos'].mean() / k, len(R['trades']), 100 * R['trades'].ret.mean())); n += 1
print('FILL AT THE AVERAGE PRICE OF THE DAY after the decision, both sides (not the open)'); keep = lib._prices
lib._prices = lambda P, fill: (np.where(np.isfinite(P.vwap), P.vwap, P.open),) * 2
for nm in cb.CANDIDATES: S = cb.CANDIDATES[nm].signal(P, F); print(nm, 'base', acc(S), 'zero cost', acc(S, cost=0.), 'double', acc(S, cost=.004))
lib._prices = keep
print('CEILING with hindsight: 240 settings of k, buffer, universe, market state'); Q = []
for tm in (False, True):
    for k in (1, 2, 3, 5, 8, 12):
        for bf in (.0003, .0005, .00075, .001, .0015):
            for mv in (1e6, 3.75e6, 7.5e6, 20e6):
                S = cb.rules(P, F, timing=tm, k=k, buffer=bf, min_value=mv); Q.append((tm, k, bf, mv, *acc(S), *acc(S, cost=0.), *acc(S, part=1e9), *acc(S, cost=0., part=1e9)))
c = ['tm', 'k', 'buf', 'mv'] + [f'{x}_{s}' for x in ('base', 'zero', 'baseNL', 'zeroNL') for s in sp]; Q = pd.DataFrame(Q, columns=c); pd.set_option('display.width', 220)
for x in c[4:]: r = Q.loc[Q[x].idxmax()]; print('best', x, r[x], r[['tm', 'k', 'buf', 'mv']].tolist())
r = Q.loc[Q.base_A.idxmax()]; print('chosen on 2010-16 only:', r.to_dict()); print('rank agreement of the settings between A and B', round(Q.base_A.corr(Q.base_B, method='spearman'), 2)); print('settings with 0.30 or more at base cost, any part:', int((Q[['base_all', 'base_A', 'base_B', 'baseNL_all', 'baseNL_A', 'baseNL_B']] >= .3).any(axis=1).sum()), 'of', len(Q))
