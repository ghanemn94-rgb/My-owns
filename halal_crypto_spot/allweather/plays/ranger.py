"""The sideways specialist: what to do when Bitcoin has no trend, and how to scalp sudden panics. Spot, long only, weight 0 or 1.

ONE UNIT: N = one normal daily move (phases.py: standard deviation of 4-hour returns over 90 days x sqrt(6), usually 3-5%).

scalp      PANIC SCALP, in hot_up, calm_up and wild_range. If price at a 5-minute close is at least 1.5 N AND at least 5% (both in logs, so a real fall of 4.88%) below where it closed 2 hours earlier, buy with everything at the next open and sell 2 hours later.
           The 5% is there because the bounce is about a quarter of N or more, while the round trip always costs 0.40%: after small falls in quiet years the bounce only paid the fee.
           If the panic is still going on (the condition is true again) the 2 hours start again. No stop, no target, no averaging down. A trade that has started finishes its 2 hours even if the phase changes.
turn       THE TURN, in wild_range only. If price is below its 50-day average (known at each 4-hour close), buy with everything and hold until the phase is no longer wild_range; it does not sell when price rises above the average.
           Why: a wild sideways market UNDER the average is mostly a fall that has ended; a wild sideways market ABOVE it is mostly a top. If the next phase is an up phase, the trend rule should take the position over.
wild       turn, and while turn is in cash the panic scalp, both only in wild_range. This is the full plan for wild_range.
wild_scalp turn in wild_range plus the panic scalp in all three phases: everything the ranger does.
cash       0 all the time: the plan for calm_range. Grids, band scalps, 50/50 rebalancing and holding lost or made nothing there; breakouts out of it worked only before 2018.

Chosen on 2012-2019 only, after about 560 scored settings. 2020 was opened once, afterwards, and changed nothing: both rules stayed positive but earned less, and simply holding wild_range beat turn in 2020.
The scalp must be automatic: bought 5 minutes later it kept about half of its 2014-2017 profit. Tried and dropped: grids (steps 0.5, 1, 1.5 N, at least 2.5%), buying the band low, false breakdowns, 50/50 rebalancing, compression then breakout, dip buying with a new-high exit, stops and half-size-then-add versions of turn."""
import numpy as np, pandas as pd, numba as nb, lib, phases
FALL, LEAST, WINDOW, HOLD = 1.5, .05, 24, 24           # in N; log price; 2 hours of 5-minute bars; 2 hours of 5-minute bars
MEANT_FOR = {"scalp": ("hot_up", "calm_up", "wild_range"), "turn": ("wild_range",), "wild": ("wild_range",), "wild_scalp": ("hot_up", "calm_up", "wild_range"), "cash": ("calm_range",)}


@nb.njit(cache=True)
def _scalp(panic, ok, hold):
    W = np.zeros(len(panic)); left = 0
    for t in range(len(panic)):
        if left > 0: left -= 1
        if panic[t] and ok[t]: left = hold
        W[t] = left > 0
    return W


@nb.njit(cache=True)
def _turn(ok, cheap):
    W = np.zeros(len(ok)); on = False
    for t in range(len(ok)): on = ok[t] and (on or cheap[t]); W[t] = on
    return W


def play(D, P):
    f = phases.features(D); c = np.log(D.bars("5min")["c"]); N = lib.to5(f["N"], "4h", D); panic = (c - c.shift(WINDOW) < -(FALL * N).clip(lower=LEAST)).to_numpy(); wild = (P == "wild_range").to_numpy()
    turn = _turn(wild, (lib.to5(f["H"], "4h", D) < 0).to_numpy()); scalp = _scalp(panic, P.isin(MEANT_FOR["scalp"]).to_numpy(), HOLD)
    return pd.DataFrame({"scalp": scalp, "turn": turn, "wild": np.maximum(turn, _scalp(panic, wild, HOLD)), "wild_scalp": np.maximum(turn, scalp), "cash": 0.}, c.index)
