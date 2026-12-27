"""The five kinds of trading of the hybrid as dated trades for account.run.   import sleeves as Z; Z.night(D) ...
Every function reads D only and returns the columns of account.COLS. w = share of the SLEEVE's budget. First versions: the rules of the fourth search in the account's format; better ones are added by the search files hybrid/s_*.py"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import numpy as np, pandas as pd, panel as P, account as A, two_events as V, two_winners as G, two_ml as M; X = P.X; K = X.K
M.W = f'{K.S}/work/hyb_ml'; os.makedirs(M.W, exist_ok=True); X.load = lambda era, wide=False: P.load(era)            # models of the hybrid learn from the repaired old panel
def conv(D, x, K_, entry='p0935', kin='open', s_out0='o', w=None):
    """ph_in / ph_out trades of two_*.py -> clock slots; entry = clock price of the purchase"""
    x = x.copy(); t, j = x.t_in.values, x.j.values
    x['s_in'] = 0
    if entry: p = np.asarray(D[entry])[t, j].astype(float); x['px_in'] = np.where(np.isfinite(p), p, x.px_in); x['s_in'] = A.SLOT[entry]
    x['s_out'] = np.where(x.ph_out == 1, 7, 0); x['k_in'] = kin; x['k_out'] = np.where(x.ph_out == 1, 'close', 'open'); x['w'] = (x.w if 'w' in x else 1. / K_) if w is None else w; return x[A.COLS].reset_index(drop=True)
def night(D, K_=1, level='base', **k):
    """swing of one night: the K_ stocks with the best predicted overnight edge after cost, 15:50 -> next opening print"""
    x = M.overnight(D, K_=K_, level=level, **k); x['ph_out'] = 0; return conv(D, x, K_, 'p1550', 'close')
def swing(D, K_=2, level='base', **k): return conv(D, V.beat(D, None, level, entry='p0935', K_=K_, **k), K_)
def day(D, level='base', **k): x = V.sameday(D, level=level, out='p1550', **k); x['ph_out'] = 1; y = conv(D, x, 1, None); y['s_in'] = 0; y['s_out'] = 6; return y[A.COLS]
def momentum(D, K_=5, level='base', **k): return conv(D, G.group_trend(D, None, level, K=K_, **k), K_)
