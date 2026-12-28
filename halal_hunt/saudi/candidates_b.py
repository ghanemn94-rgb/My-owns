"""Frozen rules of angle (b), the learning model. Chosen on the design period only (2010-03 to 2020-12). NEITHER MEETS THE SELECTION GATES of PROTOCOL.md
(0.30% a day): they are the best designs of this angle, for an information run only.

    from lib import load_panel; from candidates_b import CANDIDATES
    P = load_panel(sealed=True)                                       # needs HUNT_UNLOCK=1
    S = CANDIDATES['b1_ml_buffer'].signal(P)                          # trains walk-forward, about 5 minutes; use the same S for every cost
    R = CANDIDATES['b1_ml_buffer'].run(P, S, cost=0.002, start=P.i1)  # dict of simulate_slots; metrics(R)['per_day_pct']

Needs beside the panel: index.csv, ext_design.csv and, for sealed rows, _sealed/index.csv and _sealed/ext.csv (design_b/get_ext.py wrote them).
The rule in words
1. Universe at each close: halal main-market shares (no funds), traded that day, listed for 60 sessions, 20-session median value of at least 1m SAR.
2. Facts (design_b/feat.py): 73 facts per share, each turned into its rank of the day, plus 23 facts on the market (equal-weight halal return, breadth, limit moves,
   dispersion, turnover, TASI against its 200-session mean, S&P 500, Brent, VIX, the last three only up to the day before).
3. Four LightGBM models forecast the return from the next open to the open 1, 3, 5 and 10 sessions later minus the mean of the universe that day (clipped at 15% x root of
   the horizon). Settings: 300 trees, step 0.03, 31 leaves, 1000 rows a leaf at least, 30% of columns and 50% of rows a tree, L2 10. Refit at the first session of each calendar
   year on all earlier rows from May 2009 whose outcome ended at least 10 sessions before (gap = horizon + 12 rows).
4. Score = mean over the four horizons of forecast / horizon: expected excess return per session.
5. Five equal slots. At each close buy the highest scores among shares with a median value of at least 3.75m SAR (a full slot of $10,000 at 1%).
   Sell when the score is more than 0.10% a session below the fifth best score of the day, or when the share leaves the universe of this step. Trades at the next open.
b2 adds a market state: score + 0.08% x beta (60 sessions, 0.3 to 2.0) when the equal-weight halal index is above its 10-session mean, minus the same when below;
   buy only when the score is above 0.10% a session, sell also when it is below 0.
Design results, compound % a session at 0.20% a side, $50,000 (all | 2010-16 | 2017-20): b1 0.107 | 0.121 | 0.178, b2 0.109 | 0.123 | 0.180. At 0.40%: b1 0.089, b2 0.085.
The whole period is lower than its parts because the grown account meets the 1% order limit. Chosen with both parts in view, so these are not evidence of future profit.
Written with lightgbm 4.7.0 (pip install lightgbm). design_b/gates.py and design_b/limits.py print every check."""
import os, sys
_H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [p for p in (_H, _H + '/design_b') if p not in sys.path]
import numpy as np, pandas as pd
from types import SimpleNamespace
import lib
from feat import features, load_ext
from model import matrix, labels, refits, wf

HORIZONS = (1, 3, 5, 10); SLOTS = 5; BUFFER = .0010; MIN_VALUE = 3.75e6; MU = .0008; PARAMS = dict(deterministic=True, force_row_wise=True)

def forecast(P):
    """T x C expected excess return per session, and what b2 needs. Row t uses rows up to t only (models: rows up to the refit minus the gap)"""
    sealed = bool(P.dates[-1] >= lib.SEAL); X = features(P, load_ext(sealed), lib.load_index(sealed, dates=P.dates)); U = lib.universe(P); t, c, M, _ = matrix(P, X, U)
    s = sum(wf(P, t, c, M, labels(P, h, U, 'dem'), h, params=PARAMS) / h for h in HORIZONS) / len(HORIZONS)
    m = np.cumsum(np.log1p(np.nan_to_num(X['m_r1'][:, 0].astype(float)))); up = np.where(m > pd.Series(m).rolling(10).mean().values, 1., -1.); beta = np.clip(np.nan_to_num(X['b60'].astype(float), nan=1.), .3, 2.)
    return SimpleNamespace(score=s, state=up[:, None] * beta)

def rules(P, F, timing=False, k=SLOTS, buffer=BUFFER, min_value=MIN_VALUE, mu=MU, enter=.0010, leave=0.):
    s = F.score + mu * F.state if timing else F.score; s = np.where(lib.universe(P, min_value), s, np.nan)
    kth = -np.sort(-np.nan_to_num(s, nan=-9.), 1)[:, k - 1:k]; ex = ~(s >= kth - buffer)
    if timing: ex |= ~(s >= leave); s = np.where(s > enter, s, np.nan)
    return s, ex & P.tradable, k                                                      # a suspended share keeps its place until it trades again

def run(P, S, cost=lib.COST, fill='open', start=None, end=None, **kw): return lib.simulate_slots(P, S[0], S[1], slots=S[2], cost=cost, fill=fill, start=start, end=end, **kw)

CANDIDATES = {
    'b1_ml_buffer': SimpleNamespace(signal=lambda P, F=None: rules(P, F or forecast(P)), run=run),
    'b2_ml_buffer_market': SimpleNamespace(signal=lambda P, F=None: rules(P, F or forecast(P), timing=True), run=run)}
