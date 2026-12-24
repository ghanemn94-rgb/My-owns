"""UNIFIED ACCOUNT (frozen). One ledger, one score, three calendars handled in uni.py. Weekly (Sunday 24:00 UTC) plus every day BTC's regime changes; exits checked daily.
score of anything = 1/4 x its trend growth rate (mean of the annualised 30- and 90-day log returns, a name's own part counted 1/4 and its market's part - BTC or the halal index - in full) minus 3/8 x its 90-day variance.
1 coins have first call while BTC is in V1's uptrend (V1's caps, breadth switch, slots and exits; coins are ordered by the score). 2 when BTC is not in an uptrend, the 4 places go to the best halal S&P 500 stocks
that are in an uptrend and score above the halal index. 3 what is left goes to the halal index while it is above its 200-session average, else cash. 4 the coin venue always keeps what coins may be asked to deploy
at the next signal (50% of the account while BTC is below its 200-day average, else V1's volatility cap); only the rest crosses to the stock broker, and every crossing takes 3 calendar days."""
import functools, numpy as np, uni; from dataclasses import replace
FROZEN = uni.P(compete=False, s=.25, park="reserve")
@functools.lru_cache(maxsize=1)
def stocks(): return uni.ES.StockData()
@functools.lru_cache(maxsize=4)
def data(coins): return uni.Data(coins, SD=stocks())
def neighbour(draw, p=FROZEN):
    if not draw: return p
    r = np.random.default_rng(draw); J = lambda v: int(round(v * r.uniform(.8, 1.2))); U = lambda v: float(v * r.uniform(.8, 1.2))
    q = dict(c_fast=J(p.c_fast), c_slow=J(p.c_slow), c_wide=J(p.c_wide), c_ema=J(p.c_ema), breadth_n=J(p.breadth_n), weekday=int(r.integers(0, 7)))      # same first six draws as the V1 baseline
    q |= {k: J(getattr(p, k)) for k in ("h1", "h2", "s_fast", "s_slow", "s_wide", "gate", "K", "hold", "cool")}
    q |= {k: U(getattr(p, k)) for k in ("k", "s", "resize", "min_move", "breadth", "bear_cap", "vt", "cap_lo", "slot_vol", "c_widen", "c_trail_at", "c_trail", "s_widen", "s_trail_at", "s_trail")}
    return replace(p, **q)
def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0):
    p = neighbour(draw); return uni.run(data(coins), start, end, replace(p, fee_c=p.fee_c * fee_mult, fee_s=p.fee_s * fee_mult, delay=delay))
