"""Fourth round: train on all shares of the main market (banks and insurers too), predict and trade the halal ones only; and a random-forest type model.
usage: run_models3b.py outdir"""
from model import *
from sklearn.ensemble import ExtraTreesRegressor
import time
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
P = load_panel(); X = features(P, load_ext(), load_index(dates=P.dates)); U = universe(P); UA = P.tradable & ~P.fund[None, :] & (P.age >= 60) & (np.nan_to_num(P.med20) >= 1e6)
t, c, M, names = matrix(P, X, UA); print('rows all', len(t), 'halal', U.sum())
for h in (5, 3, 1, 10):
    a = time.time(); p = wf(P, t, c, M, labels(P, h, UA, 'dem'), h, seeds=1); np.save(f'{out}/gbm_demA_{h}.npy', np.where(U, p, np.nan).astype(np.float32)); print('demA', h, round(time.time() - a), flush=True)
t, c, M, names = matrix(P, X, U); h = 5; y = labels(P, h, U, 'dem')[t, c]; o = np.full(P.close.shape, np.nan); M = np.nan_to_num(M, nan=0.); a = time.time(); B = refits(P)
for s, e in zip(B[:-1], B[1:]):
    tr = (t >= FIRST) & (t <= s - h - 12) & np.isfinite(y); te = (t >= s) & (t < e)
    g = ExtraTreesRegressor(200, min_samples_leaf=100, max_features=.3, n_jobs=2, max_samples=.5, bootstrap=True, random_state=1).fit(M[tr], y[tr]); o[t[te], c[te]] = g.predict(M[te])
np.save(f'{out}/et_dem_5.npy', o.astype(np.float32)); print('et', round(time.time() - a))
