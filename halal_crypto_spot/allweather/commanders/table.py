"""THE FIXED COMMANDER: one written table. The phase of the market (phases.py) says which play may BUY and how much of the account it may use. Spot, long only, never above 100%, cash when nothing acts.

ONE UNIT: N = one normal daily move (90-day volatility, usually 3-5%). All highs, lows and averages are 4-hour closes unless stated.

  PHASE       WHAT WE DO                                                                                                                                   MOST IN BITCOIN
  hot_up      RIDE. Buy a new 3-day high with everything, sell everything at a 5-day low.                                                                  100%
  calm_up     SNOWBALL. Half at a new 3-day high, the other half once price is 1 N above that purchase. Sell everything at a 5-day low.                    50%, then 100%
  recovery    HALF RIDE. As hot_up with half the money, no adding: most new rises inside a bear market fail.                                               50%
  wild_range  BUY FEAR. Under the 50-day average: hold until this phase ends. Otherwise, and faster: after a fall of 1.5 N and 5% in 2 hours, hold 2 hours. 100%
  calm_range  CASH. Nothing tested paid the fee here, and more than half of these phases break downwards.                                                  0%
  down        SHORT SCALPS. Cash, except on a day that breaks out: 5-minute close above the day's open + 1 x yesterday's range. Hold 18 hours. Eight       50%
              clocks (a 'day' starts every 3 hours) each buy one eighth, so the position grows only while the move is confirmed again.
  crash       ONE PURCHASE when the crash begins. Sell at the 80-hour average or after 3 days. Never a second purchase in the same crash.                  50%
THE IDEA BEHIND THE SIZES: with the trend, or after panic in a market without a trend, up to everything. Against the big trend (recovery, down, crash) never more than half. Quiet and without direction: nothing.
A larger position that arrives in recovery from another rising phase is not cut.

WHEN PLAYS OVERLAP
  1 The target is the LARGEST weight any play asks for, never the sum. So coins are handed from one play to the next without selling and buying back.
  2 The phase only decides who may BUY. A play that has bought ends its trade by its own rule: the rides sell when no rising phase is left, scalps and the crash purchase run out their own clock.
  3 Trade only when the target is 25 points or more away from the last weight ordered, or when it is 0% or 100%. The 50% in down is a cap on the eight clocks together. If yesterday's range was zero (exchange closed) a clock does not trade.

Chosen on 2014-2019 out of about 240 scored rows, neighbours and controls included (the plays had about 2,700 before that). Every row had to add money in BOTH 2014-17 and 2018-19.
RESULT, % of the account per day net of 0.20% per side, 2014-17 / 2018-19 / 2020: 0.321 / 0.238 / 0.295, worst fall 2014-20 -19% on daily closes, -32% on 5-minute prices. 2020 was opened once, afterwards, and changed nothing but this text.
DO NOT EXPECT THIS. These are picked winners, and the standard clock is the LUCKIEST of the 48 possible starting minutes of a 4-hour bar: their average is 0.285 / 0.186 / 0.269 with a worst fall of -26% (-40% on the worst clock). On 3 of 8 clocks 12 March 2020 cost about 12%.
2020 was not blind either: the plays' 2020 results were known when "no panic scalp in crash" and "half size in down" were chosen. With both rejected options 2020 would have made 0.191 with a worst fall of -43%.
The system that is tested is therefore commanders/allweather.py: this table on four clocks with a quarter of the money each.
IS THE SWITCHING WORTH IT? Averaged over clocks the phases add NO return, only a smaller fall and a better Sharpe. On the standard clock: the same kinds of play without any phases made 0.338 / 0.173 / 0.228 with a worst fall of -35%. Shifted labels averaged 0.06 in 2014-19 and none of 297 matched the real ones.
  What matters is telling rising, wild, falling and quiet apart. Swapping hot_up with recovery, inside the rising group, changed nothing (0.297 against 0.293 in 2014-19).
WEAKEST ROW: down. It adds about 0.01 a day, is not proven, and lost a little in 2020: that is why it may use only half. Cash there is just as defensible."""
import importlib, numpy as np, pandas as pd, numba as nb, lib
STEP = .25                                             # smallest change of weight that is traded
TABLE = ((("hot_up", "calm_up", "recovery"), "snowball", "up_snow", 1.),      # phases in which the play may buy, play, column, most of the account
         (("wild_range",), "ranger", "wild", 1.),
         (("calm_range",), None, "cash", 0.),
         (("down",), "scalper", "brk", .5),
         (("crash",), "bear", "crash_half", .5))


@nb.njit(cache=True)
def _patient(target, step):
    """Change the weight only for a move of `step` or more, or to go all out or all in."""
    w = np.zeros(len(target)); cur = 0.
    for t in range(len(target)):
        x = target[t]
        if abs(x - cur) >= step - 1e-9 or x <= 0 or x >= 1: cur = x
        w[t] = cur
    return w


def asks(D, P, table=TABLE):
    """What each row of the table asks for, before the largest is taken. Each play sees only its own phases; everywhere else it may not buy."""
    see = lambda phases: P.where(P.isin(phases), "other")
    return pd.DataFrame({f"{play}.{col}": importlib.import_module("plays." + play).play(D, see(phases))[col].clip(upper=most) for phases, play, col, most in table if play})


def weights(D, P=None):
    a = asks(D, lib.phase5(D) if P is None else P); return pd.Series(_patient(a.max(axis=1).to_numpy(), STEP), a.index)
