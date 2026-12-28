"""Which facts of b1/b2 move when only the price unit of each share changes, and what does it do to the account?"""
from feats_b import *
import pickle
D = load(); d, B = pickle.load(open(TMP + '/cut/unit/out_b.pkl', 'rb')); G = pickle.load(open(TMP + '/frozen_b.pkl', 'rb')); o = np.isfinite(G['score']); s = B['score'][0]; own = pickle.load(open(TMP + '/own_b.pkl', 'rb')); print('correlation of the scores %.4f' % np.corrcoef(G['score'][o], s[o])[0, 1], 'spread of the score %.5f, of the change %.5f' % (np.std(G['score'][o]), np.std((G['score'] - s)[o])))
for r, kw in (('b1', {}), ('b2', dict(state=B['score'][1]))): q, x = rule_b(D, s, **kw); print(r, 'account after the change of unit', np.round(split(D, account(D, q, x, 5)), 4))
sys.path[:0] = ['/home/user/My-owns/halal_hunt/saudi', '/home/user/My-owns/halal_hunt/saudi/design_b']
import lib, feat, model
def tab(root): lib.ROOT = root; feat.ROOT = root; P = lib.load_panel(); X = feat.features(P, feat.load_ext(), lib.load_index(dates=P.dates)); t, c, Z, n = model.matrix(P, X, lib.universe(P)); return X, Z, n, lib.universe(P)
X0, Z0, n, U = tab(ROOT); X1, Z1, _, _ = tab(TMP + '/cut/unit'); e = np.abs(Z1 - Z0); L = []
for i, k in enumerate(n):
    c = int((e[:, i] > 1e-6).sum()); k0 = k[2:] if k.startswith('R_') else k; a, b = X0[k0].astype(float)[U], X1[k0].astype(float)[U]
    if c: L.append((k, c, round(float(np.nanmax(e[:, i])), 3), float(np.nanmax(np.abs(a - b)))))
print('facts whose value in the model table moves (name, rows, largest move of the rank, largest move of the raw fact):'); [print('  ', x) for x in sorted(L, key=lambda x: -x[1])]
