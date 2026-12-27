"""SNOWBALL: the uptrend specialist (hot_up, calm_up, recovery). Spot, long only, never above 100%, never buys below the last buy.

Decisions are made at 4-hour closes and traded at the next 5-minute open. All highs and lows are 4-hour CLOSES.
N = one normal daily move = standard deviation of 4-hour log returns over 90 days x sqrt(6), usually 3-5%.

SHARED TIMING
  Start   in an allowed up phase, at a close that is the highest of the last 3 days (up_confirm: 10 days).
  Stop    sell everything at a close that is the lowest of the last 5 days. While a position is open this level can only rise, so it is a stop that follows the profit.
  Phase   a position is carried from one up phase to another without selling. It is sold at once when the phase is no longer an up phase.
  Again   after a stop, the same start rule applies (a new 3-day or 10-day high). There is no waiting time.

A DIFFERENT SIZE FOR EACH PHASE (up_snow, hot_ride, calm_snow, rec_half)
  hot_up    100% at once. A smaller position that arrives from another phase is filled to 100% at the first close above the last buy. Adding in steps LOST to all-in here, on return and on risk.
  calm_up   50%, then 100% at the first close 1.0 N or more above the last buy. This is where the snowball earns its keep.
  recovery  50%, no adds: most new uptrends inside a bear market fail.

COLUMNS
  up_snow     the joined system: all three phases with the sizes above.
  up_confirm  snowball by proof instead of by price steps: 20% of the account for each of the 10, 20, 30, 60 and 90-day highs made since the start, each add above the last buy. hot_up fills to 100%, recovery is capped at 50%.
  up_full     control: 100% whenever up_snow has any position. More return, deeper falls.
  hot_ride    up_snow, but it starts only in hot_up.
  calm_snow   up_snow, but it starts only in calm_up. If hot_up follows, it rides on and fills up.
  rec_half    up_snow, but it starts only in recovery. Weak: do not expect more than a small early start."""
import numpy as np, pandas as pd, numba as nb, lib
UP = ("hot_up", "calm_up", "recovery"); HOT, CALM, REC = 1, 2, 3; DAY = 6
START, STOP, HALF, STEP, PROOF = 3, 5, .5, 1., (10, 20, 30, 60, 90)
MEANT_FOR = {"up_snow": UP, "up_confirm": UP, "up_full": UP, "hot_ride": ("hot_up",), "calm_snow": ("calm_up",), "rec_half": ("recovery",)}


@nb.njit(cache=True)
def _steps(c, N, p, high, low, may):
    """Phase sizes. may[q] = 1 if a position may START in phase q. Phases 1, 2, 3 are the up phases, 0 is everything else."""
    w = np.zeros(len(c)); cur = last = 0.
    for i in range(len(c)):
        q = p[i]
        if cur > 0:
            if q == 0 or c[i] <= low[i]: cur = 0.
            elif cur < 1 and ((q == HOT and c[i] > last) or (q == CALM and c[i] >= last + STEP * N[i])): cur, last = 1., c[i]
        elif may[q] and c[i] >= high[i] and c[i] > low[i]: cur, last = (1. if q == HOT else HALF), c[i]
        w[i] = cur
    return w


@nb.njit(cache=True)
def _proof(c, p, highs, low):
    """Confirmation sizes. highs[k] = highest close of the k-th lookback; each lookback counts once per position."""
    K = len(highs); w = np.zeros(len(c)); got = np.zeros(K, np.bool_); cur = last = 0.
    for i in range(len(c)):
        q = p[i]
        if q == 0 or c[i] <= low[i]: cur = 0.; got[:] = False
        elif cur == 0 or c[i] > last:
            new = False
            for k in range(K):
                if c[i] >= highs[k, i]: got[k] = new = True
            if new:
                t = 1. if q == HOT else min(got.sum() / K, HALF) if q == REC else got.sum() / K
                if t > cur + 1e-9: cur, last = t, c[i]
        w[i] = cur
    return w


def play(D, P):
    b = D.bars("4h")["c"]; c = np.log(b); N = (c.diff().rolling(90 * DAY, min_periods=30 * DAY).std() * DAY**.5).to_numpy(); x = c.to_numpy()
    p = P.reindex(b.index + pd.Timedelta("4h") - lib.FIVE).map({"hot_up": HOT, "calm_up": CALM, "recovery": REC}).fillna(0).to_numpy().astype(np.int64)      # the phase known at each 4-hour close
    top = lambda d: c.rolling(d * DAY).max().fillna(np.inf).to_numpy(); high, low = top(START), c.rolling(STOP * DAY).min().fillna(np.inf).to_numpy()
    go = lambda *names: _steps(x, N, p, high, low, np.array([0] + [int(n in names) for n in UP]))
    w = {"up_snow": go(*UP), "up_confirm": _proof(x, p, np.stack([top(d) for d in PROOF]), low)}; w["up_full"] = (w["up_snow"] > 0) * 1.
    w |= {"hot_ride": go("hot_up"), "calm_snow": go("calm_up"), "rec_half": go("recovery")}
    return lib.to5(pd.DataFrame(w, b.index), "4h", D).fillna(0.)
