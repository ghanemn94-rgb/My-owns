"""Accounting, no-leverage, delisting and lookahead checks."""
import numpy as np, pandas as pd
from engine import simulate, stats
ix = pd.date_range("2020-01-01", periods=6); mk = lambda **k: pd.DataFrame(k, index=ix, dtype=float)
nan = np.nan

def test_accounting():
    O = mk(BTC=[10, 10, 12, 12, 11, 11]); C = mk(BTC=[10, 11, 12, 13, 11, 11]); W = mk(BTC=[1, 1, 0, 0, 0, 0])
    R = simulate(W, {"open": O, "close": C}, "2020-01-02", cost=0.01, start=1000.)
    q = 1000 / 1.01 / 10                                   # decided at close d1, filled at open d2 = 10
    assert abs(R.eq.iloc[1] - q * 11) < 1e-9 and abs(R.eq.iloc[3] - q * 12 * .99) < 1e-9      # sold at OPEN d4 = 12, not close 13
    assert len(R.trades) == 1 and abs(R.trades.pnl[0] - (q * 12 * .99 - 1000)) < 1e-9

def test_delisting():
    O = mk(BTC=[1] * 6, X=[10, 10, 5, nan, nan, nan]); C = mk(BTC=[1] * 6, X=[10, 10, 4, nan, nan, nan]); W = mk(BTC=[0] * 6, X=[1] * 6)
    R = simulate(W, {"open": O, "close": C}, "2020-01-02", cost=0.0, start=1000.)
    assert abs(R.eq.iloc[-1] - 100 * 4 * .9) < 1e-9

def test_no_leverage():
    try: simulate(mk(BTC=[1.2] * 6), {"open": mk(BTC=[1] * 6), "close": mk(BTC=[1] * 6)}, "2020-01-02"); assert False
    except AssertionError as e: assert "leveraged" in str(e)

def test_strategies_have_no_lookahead():
    """Corrupt every bar after day t: targets up to t must not change by a single bit."""
    try: import strategies
    except ImportError: return
    from data import load
    D = load(); cut = pd.Timestamp("2019-08-15"); rng = np.random.default_rng(0)
    B = {k: v.copy() for k, v in D.items()}
    for k in B: m = B[k].index > cut; B[k].loc[m] = B[k].loc[m] * np.exp(rng.normal(0, .5, B[k].loc[m].shape))
    for name, f in strategies.FINAL.items():
        a, b = f(D)[:cut], f(B)[:cut]; assert np.array_equal(a.to_numpy(), b.to_numpy()), name
        assert (a.to_numpy() > 0).sum() > 100, name

if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
