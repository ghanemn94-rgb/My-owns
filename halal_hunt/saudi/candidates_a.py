"""Track S, angle (a): the two best designs. NEITHER MEETS THE GATES OF PROTOCOL.md (about 0.10% a session in design against 0.30% required).
They are kept only so that the lead can report, for information, what the best design would have made.

    from lib import load_panel, metrics
    from candidates_a import CANDIDATES, run
    R = run(P, 'a1_wide_range', cost=0.0020)              # design panel
    R = run(P, 'a1_wide_range', cost=0.0020, start=P.i1)  # sealed panel, locked run only
Uses the share panel only (no index, no outside data, no random numbers). Everything in row t is known at the close of t.

MARKET PHASE (both designs). m(t) = average return of the day, dividends included, over the halal universe of day t (universe(P): halal equity, listed 60+ sessions,
traded today, 20-session median value 1m SAR or more). The market is ON at the close of t when the sum of m over the last 20 sessions is above +2%, or when some day of the
last 60 sessions had m below -5% (a panic). When it is OFF: sell everything at the next open and hold cash.
RANKING inside the universe, while ON (p(x) = percentile of x among the universe of that day, 0 to 1):
  a1_wide_range  p(60-session high / 60-session low, both adjusted for dividends), minus 1 if the value traded of any of the last 5 sessions was above 5 times the 20-session median before it.
  a2_cheap_beta  [1 - p(as-traded price)] + p(beta to m over 60 sessions).
Twelve equal places, each equity/12 when bought. Free places go to the highest scores, bought at the next open (a buy waits at most 5 sessions). A share is sold at the next open when its
score leaves the top 40% of the universe (on a day when the share itself is outside the universe it is not ranked and is kept), or when the market goes OFF.
Ties in a rank share the average rank; a missing value counts as 0.5.
Design figures (design_a/s12_gates.py), % a session at 0.20% a side: a1 0.103 (2010-16 0.100, 2017-20 0.108), double cost 0.091, without best ten trades 0.071, neighbours 0.084;
a2 0.092 (0.094, 0.088), 0.086, 0.056, 0.085. Random shares with the same market phase: 0.067. The market phase gives most of the result."""
import sys; sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi')
import numpy as np, pandas as pd
from lib import universe, simulate_slots, COST, CAPITAL

SLOTS, KEEP, LOOK, UP, PANIC, PANIC_DAYS = 12, .6, 20, .02, -.05, 60

def _roll(X, n, f, mp=None): return getattr(pd.DataFrame(X).rolling(n, min_periods=mp or n), f)().values
def _rank(X, U): return np.nan_to_num(pd.DataFrame(np.where(U, X, np.nan)).rank(axis=1, pct=True).values, nan=.5)

def _base(P, U):
    c = P.close_ff; r = np.full_like(c, np.nan); r[1:] = (c[1:] + P.div[1:]) / c[:-1] - 1
    x = np.where(U, r, np.nan); n = np.isfinite(x).sum(1); m = np.where(n > 0, np.nansum(x, 1) / np.maximum(n, 1), 0.); return c, r, m

def phase(P, U=None, look=LOOK, up=UP, panic=PANIC, panic_days=PANIC_DAYS):
    U = universe(P) if U is None else U; m = _base(P, U)[2]
    return (_roll(m[:, None], look, 'sum')[:, 0] > up) | (_roll((m < panic)[:, None].astype(float), panic_days, 'max', 1)[:, 0] > 0)

def score_wide_range(P, U):
    c, r, m = _base(P, U); tc = np.exp(np.cumsum(np.log1p(np.where(np.isfinite(r), r, 0.)), 0)); f = tc / c; hi, lo = pd.DataFrame(P.high).fillna(pd.DataFrame(c)).values * f, pd.DataFrame(P.low).fillna(pd.DataFrame(c)).values * f
    rng = np.where(P.age >= 60, _roll(hi, 60, 'max') / _roll(lo, 60, 'min'), np.nan); med = np.full_like(P.med20, np.nan); med[1:] = P.med20[:-1]
    v = np.where(P.main, np.nan_to_num(P.value), np.nan); surge = np.nan_to_num(_roll((v / med > 5).astype(float), 5, 'max', 1)); return _rank(rng, U) - surge

def score_cheap_beta(P, U):
    c, r, m = _base(P, U); R = np.where(np.isfinite(r), r, 0.); M = m[:, None]
    cov = _roll(R * M, 60, 'mean') - _roll(R, 60, 'mean') * _roll(M, 60, 'mean'); var = _roll(M * M, 60, 'mean') - _roll(M, 60, 'mean') ** 2; beta = np.where(P.age >= 60, cov / var, np.nan)
    return 1 - _rank(P.raw_close, U) + _rank(beta, U)

SCORES = {'a1_wide_range': score_wide_range, 'a2_cheap_beta': score_cheap_beta}; CANDIDATES = list(SCORES)

def signals(P, name, keep=KEEP, min_value=1e6, **ph):
    """(score, exit), both T x C, known at the close of each row"""
    U = universe(P, min_value); on = phase(P, None, **ph)[:, None]; q = np.where(U, SCORES[name](P, U), np.nan); top = pd.DataFrame(q).rank(axis=1, pct=True).values > keep
    return np.where(on, q, np.nan), ~on | (U & ~top)

def run(P, name, cost=COST, fill='open', capital=CAPITAL, start=None, end=None, slots=SLOTS, **kw):
    s, x = signals(P, name, **kw); return simulate_slots(P, s, x, slots=slots, cost=cost, fill=fill, capital=capital, start=start, end=end)
