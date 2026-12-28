"""How much of b1/b2 is luck of the random seed? Own facts and corrected outcomes, other seeds; then a 60-session gap before each refit; then no outside data."""
from feats_b import *
import pickle
D = load(); own = pickle.load(open(TMP + '/own_b.pkl', 'rb')); Y = np.load(TMP + '/table_b.npy'); U = univ(D); t, c = np.nonzero(U); st = own['state']; names = own['order']; out = {}
def rep(nm, s):
    for r, kw in (('b1', {}), ('b2', dict(state=st))):
        q, x = rule_b(D, s, **kw); R = account(D, q, x, 5); out[nm, r] = (*split(D, R), rate(account(D, q, x, 5, start=D.i17).eq), dd(R.eq)); print(nm, r, 'all/2010-16/2017-20', np.round(out[nm, r][:3], 4), 'fresh money 2017-20 %.4f dd %.1f' % out[nm, r][3:], flush=True)
S = [own['score']]
for sd in (1, 2, 3, 4, 5): s = learn(D, U, t, c, Y, seed=sd); S.append(s); rep(f'seed {sd}', s)
rep('mean of six seeds', np.mean(S, 0)); np.save(TMP + '/seedmean.npy', np.mean(S, 0))
rep('gap of 60 sessions before each refit', learn(D, U, t, c, Y, gap=60)); k = [i for i, n in enumerate(names) if not any(z in n for z in ('spx', 'brent', 'vix', 'boil'))]; print('columns without outside data', len(k)); rep('no outside data', learn(D, U, t, c, Y[:, k]))
