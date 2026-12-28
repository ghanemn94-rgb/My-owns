"""Train all model variants walk-forward, save the predictions. usage: run_models.py outdir part"""
from model import *
import time, pickle
out, part = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
P = load_panel(); X = features(P, load_ext(), load_index(dates=P.dates)); U = universe(P); t, c, M, names = matrix(P, X, U)
sm = [i for i, n in enumerate(names) if not n.startswith('m_')]
J = []
for h in (1, 3, 5, 10, 20):
    J += [(f'gbm_dem_{h}', h, 'dem', 'gbm', {}), (f'gbm_rank_{h}', h, 'rank', 'gbm', {}), (f'ridge_dem_{h}', h, 'dem', 'ridge', {}), (f'ridge_rank_{h}', h, 'rank', 'ridge', {}), (f'gbm_raw_{h}', h, 'raw', 'gbm', {}), (f'gbm_top_{h}', h, 'top', 'gbm', {})]
J = J[::2] if part == '0' else J[1::2]
for name, h, kind, algo, kw in J:
    f = f'{out}/{name}.npy'
    if os.path.exists(f): continue
    a = time.time(); A = M[:, sm] if algo == 'ridge' else M; p = wf(P, t, c, A, labels(P, h, U, kind), h, algo, **kw); np.save(f, p.astype(np.float32)); print(name, round(time.time() - a, 1), flush=True)
