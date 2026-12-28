"""Second round, horizon 5: average of five seeds, raw instead of ranked facts, small trees, ranks and raw facts together. usage: run_models2.py outdir"""
from model import *
import time
out = sys.argv[1]; os.makedirs(out, exist_ok=True); h = 5
P = load_panel(); X = features(P, load_ext(), load_index(dates=P.dates)); U = universe(P); t, c, M, names = matrix(P, X, U); MR = matrix(P, X, U, ranks=False)[2]; sm = [i for i, n in enumerate(names) if not n.startswith('m_')]
J = [('gbm_demS5_5', M, dict(seeds=5)), ('gbm_demR_5', MR, dict(seeds=3)), ('gbm_demM_5', M, dict(seeds=3, rounds=200, params=dict(num_leaves=8, min_data_in_leaf=3000))), ('gbm_demB_5', np.column_stack([M, MR[:, sm]]), dict(seeds=3))]
for name, A, kw in J: a = time.time(); np.save(f'{out}/{name}.npy', wf(P, t, c, A, labels(P, h, U, 'dem'), h, **kw).astype(np.float32)); print(name, round(time.time() - a, 1), flush=True)
