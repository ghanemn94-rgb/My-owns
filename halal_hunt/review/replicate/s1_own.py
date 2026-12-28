"""Step 1a. Own facts, own training, own score for b2 on the full panel (2009 to 2026); then the frozen file's scores with the lead's code, both saved for the later steps.
Own part: feats_b.py/aud.py (written during the audit without lib.py). The lead's modules are imported only for the frozen score and the column order."""
from feats_b import *
import pickle, time
os.makedirs(TMP, exist_ok=True); D = load(); U = univ(D); a = time.time()
f = TMP + '/frozen.pkl'
os.environ['HUNT_UNLOCK'] = '1'; sys.path[:0] = ['/home/user/My-owns/halal_hunt/saudi', '/home/user/My-owns/halal_hunt/saudi/design_b']
import lib, feat, model, candidates_b as cb
P = lib.load_panel(sealed=True); assert (U == lib.universe(P)).all(), 'universe differs'
X = feat.features(P, feat.load_ext(True), lib.load_index(True, dates=P.dates)); t, c, Z, names = model.matrix(P, X, U); order = [n[2:] if n.startswith('R_') else n for n in names]
F, M = facts(D); print('own facts', len(F), len(M), round(time.time() - a), 's', flush=True); assert set(order) == set(F) | set(M)
t2, c2, Y = table(D, F, M, U, order); assert (t == t2).all() and (c == c2).all(); d = np.abs(Y - Z); late = t >= D.i1
print('universe rows', len(t), 'of them 2021-2026', int(late.sum())); 
for i, n in enumerate(order):
    k = (d[:, i] > 1e-4); nm = np.isnan(Y[:, i]) != np.isnan(Z[:, i])
    if k.any() or nm.any(): print('  fact differs', n, 'rows', int(k.sum()), 'in 2021+', int((k & late).sum()), 'largest', round(float(np.nanmax(d[:, i])), 4), 'missing mismatch', int(nm.sum()))
s = learn(D, U, t2, c2, Y); print('own training', round(time.time() - a), 's', flush=True); st = state_b(D, F, M)
pickle.dump(dict(score=s, state=st, order=order), open(TMP + '/own.pkl', 'wb')); np.save(TMP + '/table.npy', Y)
G = cb.forecast(P); pickle.dump(dict(score=G.score, state=G.state), open(f, 'wb')); print('frozen forecast', round(time.time() - a), 's')
o = np.isfinite(s) & np.isfinite(G.score); q = o.copy(); q[:D.i1] = False
print('correlation own/frozen score, all %.5f, 2021+ %.5f' % (np.corrcoef(s[o], G.score[o])[0, 1], np.corrcoef(s[q], G.score[q])[0, 1]), 'days 2021+ on which the market state has the other sign', int((np.sign(st) != np.sign(G.state)).any(1)[D.i1:D.end].sum()))
