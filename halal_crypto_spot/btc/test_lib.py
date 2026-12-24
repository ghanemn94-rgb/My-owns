import numpy as np, pandas as pd, lib
from lib import _run, _limit, bars, minutes
a = lambda *x: np.array(x, float)
eq, n, to = _run(a(10, 10, 11, 12), a(10, 11, 12, 12), a(1, 1, 0, 0), .01); assert abs(eq[-1] - (1 / 1.01) / 10 * 12 * .99) < 1e-12 and n == 2      # signal bar 0 -> buy open 1; signal bar 2 -> sell open 3
eq, n, to = _run(a(10, 10, 20), a(10, 10, 20), a(.5, .5, .5), 0.); assert abs(eq[-1] - 1.5) < 1e-12 and n == 1
eq, n, to = _run(a(10, 10, 5), a(10, 10, 5), a(7, 7, 7), 0.); assert abs(eq[-1] - .5) < 1e-12                                                       # weight capped at 1: no leverage
z = lambda v, k: np.full(k, float(v)); V = z(1e12, 5); f = lambda O, H, L, C, bid, tp, sl, hd: _limit(O, H, L, C, V[:len(O)], bid, z(tp, len(O)), z(sl, len(O)), np.full(len(O), hd, float), 0., 0., 0., .01, 5e4)
eq, g = f(a(10, 10, 9.9, 10), a(10, 10, 9.95, 10.2), a(10, 9.8, 9.9, 9.95), a(10, 9.9, 9.95, 10.1), z(9.9, 4), .01, 0, 99); assert len(g) == 1 and abs(g[0] - .1 / 9.9) < 1e-9
eq, g = f(a(10, 10, 9.9), a(10, 10, 10.5), a(10, 9.8, 9.0), a(10, 9.85, 9.9), z(9.9, 3), .01, .02, 99); assert abs(g[0] + .02) < 1e-9             # stop before target
eq, g = f(a(10, 10), a(10, 10), a(10, 9.9), a(10, 10), z(9.9, 2), .01, 0, 99); assert len(g) == 0                                                    # a touch is not a fill
d = bars("1D"); assert str(d.index[0])[:10] == "2017-08-17" and str(d.index[-1])[:10] == "2020-12-31" and d.index.is_unique and (d.index.to_series().diff().dropna() == pd.Timedelta(days=1)).all()
for p in ("new", "old", "dec"):
    try: minutes(p); raise SystemExit("LOCK BROKEN " + p)
    except PermissionError: pass
sma = lambda get: (get("1D")["c"] > get("1D")["c"].rolling(50).mean()).astype(float); assert lib.prefix_test(sma)
try: lib.prefix_test(lambda get: (get("1D")["c"].shift(-1) > get("1D")["c"]).astype(float)); raise SystemExit("prefix_test missed a cheat")
except AssertionError: pass
w4 = (bars("4h")["c"] > bars("4h")["o"]).astype(float)
try: lib.run(w4, "1h"); raise SystemExit("run() accepted weights from another bar size")
except ValueError: pass
print("lib tests ok"); print("buy & hold", lib.stats(lib.hold_btc())); print("BTC > SMA50", lib.stats(lib.sma50()))
