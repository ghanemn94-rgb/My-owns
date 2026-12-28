"""Own facts against the designer's facts, then own training, own score, own account for b1 and b2. The designer's modules are imported here only for the comparison."""
from feats_b import *
import pickle, time, stress
D = load(); a = time.time(); F, M = facts(D); print('own facts', len(F), 'share', len(M), 'market', round(time.time() - a, 1), 's', flush=True); U = univ(D)
sys.path[:0] = ['/home/user/My-owns/halal_hunt/saudi', '/home/user/My-owns/halal_hunt/saudi/design_b']
import lib, feat, model
P = lib.load_panel(); X = feat.features(P, feat.load_ext(), lib.load_index(dates=P.dates)); t, c, Z, names = model.matrix(P, X, lib.universe(P)); order = [n[2:] if n.startswith('R_') else n for n in names]; print('designer facts', len(names)); assert set(order) == set(F) | set(M), set(order) ^ (set(F) | set(M))
assert (U == lib.universe(P)).all(); t2, c2, Y = table(D, F, M, U, order); d = np.abs(Y - Z); bad = [(order[i], int((d[:, i] > 1e-4).sum()), round(float(np.nanmax(d[:, i])), 4), int((np.isnan(Y[:, i]) != np.isnan(Z[:, i])).sum())) for i in range(len(order)) if (d[:, i] > 1e-4).any() or (np.isnan(Y[:, i]) != np.isnan(Z[:, i])).any()]
print('rows', len(t2), 'columns that differ (name, rows differing by more than 1e-4, largest, missing-value mismatches)', bad)
for h in (1, 3, 5, 10):
    y = np.where(U, outcome(D, h), np.nan); y0 = np.where(U, model.target(P, h), np.nan); print('outcome', h, 'largest difference', np.nanmax(np.abs(y - y0)), 'missing mismatch', int((np.isnan(y) != np.isnan(y0)).sum()))
a = time.time(); s = learn(D, U, t2, c2, Y); print('own training', round(time.time() - a), 's', flush=True)
pickle.dump(dict(score=s, state=state_b(D, F, M), order=order), open(TMP + '/own_b.pkl', 'wb')); np.save(TMP + '/table_b.npy', Y)
