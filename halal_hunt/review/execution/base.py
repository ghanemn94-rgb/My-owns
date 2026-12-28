"""Rebuilds the scores of the frozen model, checks that b2 gives the lead's 0.0859% a session, and caches the scores in the scratchpad.
Shared loader of the execution review. Nothing here is a new rule."""
import os, sys, pickle
os.environ['HUNT_UNLOCK'] = '1'; os.environ.setdefault('OMP_NUM_THREADS', '2'); os.environ.setdefault('NUMBA_CACHE_DIR', '/tmp/claude-0/s/746854440310/scratchpad/execution/numba')
sys.dont_write_bytecode = True
H = '/home/user/My-owns/halal_hunt'; TMP = '/tmp/claude-0/s/746854440310/scratchpad/execution'; sys.path[:0] = [H + '/saudi', H + '/saudi/design_b', H]
import numpy as np, pandas as pd, lib, candidates_b as cb
P = lib.load_panel(sealed=True); i0 = P.i1; i1 = int(np.searchsorted(P.dates, np.datetime64('2026-12-25')))
def scores():
    f = TMP + '/G.pkl'
    if not os.path.exists(f):
        G = cb.forecast(P); pickle.dump((G.score, G.state), open(f, 'wb'))
    s, st = pickle.load(open(f, 'rb')); from types import SimpleNamespace; return SimpleNamespace(score=s, state=st)
def perday(e, cap=None): return 100 * ((max(e[-1], 1e-9) / (cap or lib.CAPITAL)) ** (1 / len(e)) - 1)
if __name__ == '__main__':
    G = scores(); S = cb.rules(P, G, timing=True); R = cb.run(P, S, start=i0, end=i1); t = R['trades']
    L = pd.read_csv(H + '/results/sealed_trades_b2_ml_buffer_market.csv')
    print('b2 per day', perday(R['equity']), 'trades', len(t), 'same trades as lead', len(L) == len(t) and np.allclose(L.paid, t.paid) and (L.code.values == t.code.values).all()); print(R['stats'])
