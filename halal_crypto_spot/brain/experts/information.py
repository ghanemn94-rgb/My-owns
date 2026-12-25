"""Family 'information': what the chain, the crowd and the macro world say, instead of the Bitcoin price chart.
Rules and parameters were chosen on 2014-2017 only. Every expert decides once a day at 00:00 UTC (the 20:00 bar), so lib.DAILY (0.15%) applies to each expert alone.
Every threshold is relative to the signal's own trailing window, never an absolute level. Lookbacks are averaged ('vote') instead of picking the best one, so weights move in steps.
MVRV = market value / realised value (realised value = what all coins cost when they last moved). fng has no data before Feb 2018: 'mood_rising' was fixed blind, by analogy with 'attention_rising'."""
import numpy as np, pandas as pd, lib


def _mean(x, n): return x.rolling(n, min_periods=n).mean()
def _med(x, n, k=None): return x.rolling(n, min_periods=k or n).median()
def _gt(a, b): return (a > b).astype(float).where(a.notna() & b.notna())                       # 1 / 0, NaN while either side is unknown
def _vote(xs): return sum(xs) / len(xs)                                                          # NaN until every voter has an opinion
def _held(event, n, known): return event.astype(float).rolling(n, min_periods=1).max().where(known)      # 1 on the event day and the n-1 days after it


def experts(D):
    ch, f = D.feed("chain", "1D").ffill(), lambda name, col: D.feed(name, "1D")[col].ffill()                      # ffill: one missing row must not silence an expert for a year
    views, eur, vix, fng, mvrv = np.log(f("wiki", "views").clip(lower=1)), f("eurusd", "eurusd"), f("vix", "vix"), f("fear", "fng"), np.log(ch["CapMVRVCur"])
    realised = np.log(ch["PriceUSD"] * ch["SplyCur"] / ch["CapMVRVCur"]); hashrate = np.log(_mean(ch["HashRate"], 14)); v7 = _mean(views, 7); E = {}
    E["capital_inflow"] = _vote([_gt(realised.diff(n), _med(realised.diff(n), 365)) for n in (14, 28, 56)])          # money entering faster than normal
    drop = mvrv.diff(7); floor = drop.rolling(365, min_periods=365).quantile(.05); shock = drop < floor
    E["valuation_shock"] = _vote([_held(shock, n, floor.notna()) for n in (14, 28)])                                  # holders' profit wiped out unusually fast: buy, half out after 14 days, rest after 28
    E["miner_growth"] = _vote([_gt(hashrate.diff(n), _med(hashrate.diff(n), 365)) for n in (14, 28, 56)])             # miners expanding faster than normal
    E["attention_rising"] = _vote([_gt(v7, _mean(views, n)) for n in (21, 28, 42)])                                   # the crowd is arriving
    E["quiet_inflow"] = _gt(-v7, -_med(v7, 180, 60)) * _gt(realised.diff(28), 0 * realised)                            # nobody is looking but money still comes in
    E["dollar_weak"] = _vote([_gt(eur, _mean(eur, n)) for n in (50, 100, 200)])                                       # dollar falling against the euro
    E["risk_calm"] = _vote([_gt(-_mean(vix, 5), -_med(vix, n)) for n in (91, 182, 365)])                              # stock market fear below its own normal
    E["mood_rising"] = _gt(_mean(fng, 7), _mean(fng, 28))                                                             # crowd mood improving
    return lib.daily_to_4h(pd.DataFrame(E), D)
