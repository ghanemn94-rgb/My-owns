"""Third round: bigger trees and longer training, one seed. usage: run_models3.py outdir"""
from model import *
import time
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
P = load_panel(); X = features(P, load_ext(), load_index(dates=P.dates)); U = universe(P); t, c, M, names = matrix(P, X, U)
J = [(f'gbm_demL_{h}', h, 'dem', M, dict(seeds=1, rounds=600, params=dict(num_leaves=127, min_data_in_leaf=300))) for h in (5, 3, 10)]
for name, h, kind, A, kw in J:
    f = f'{out}/{name}.npy'
    if os.path.exists(f): continue
    a = time.time(); p = wf(P, t, c, A, labels(P, h, U, kind), h, **kw); np.save(f, p.astype(np.float32)); print(name, round(time.time() - a, 1), flush=True)
