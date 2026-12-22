"""Fill logic on hand-made bars, daily-target lock, lookahead."""
import sys, pathlib, numpy as np; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from scalpers import _run, prep, sig_union, features
def r(O, H, L, C, S, **k):
    a = lambda x: np.array(x, float).reshape(-1, 1); p = dict(K=1, tp=0., sl=0., trail=0., hold=99, cool=0, cost=0., day_tp=0.); p.update(k); return _run(a(S) > 0, a(O), a(H), a(L), a(C), *p.values())
eq, t = r([10, 10, 11, 12], [10, 10, 11, 12], [10] * 4, [10, 10, 11, 12], [1, 0, 0, 0], hold=2, cost=.01); assert abs(eq[-1] - .99 * 1.2 * .99) < 1e-12           # buy open 1, sell open 3
eq, t = r([10, 10, 10], [10, 10, 11], [10, 10, 9], [10, 10, 10], [1, 0, 0], tp=.05, sl=.05); assert t[0][4] == 1 and abs(t[0][3] + .05) < 1e-12                  # both touched: stop assumed first
eq, t = r([10, 10, 9], [10, 10, 9.2], [10, 10, 8], [10, 10, 9], [1, 0, 0], sl=.05); assert abs(t[0][3] + .1) < 1e-12                                             # gap through stop fills at open
eq, t = r([10, 10, 10, 10], [10, 10, 10.5, 10], [10] * 4, [10] * 4, [1, 0, 0, 0], tp=.05); assert t[0][4] == 4                                                    # touching target is not a fill
eq, t = r([10, 10, 10, 10.2, 10], [10, 10, 10.1, 10.2, 10], [10] * 5, [10, 10, 10.1, 10.2, 10], [1, 1, 1, 1, 0], day_tp=.003); assert len(t) == 1 and t[0][1] == 3  # locks after +1% close, sells next open, no re-entry
n_ = np.nan; T_ = 1000; z = np.full(T_, n_); z[:3] = 10; z[900:] = 9999; sg = np.zeros(T_); sg[0] = 1
eq, t = r(z, z, z, z, sg, hold=60); assert len(t) == 1 and t[0][4] == 5 and abs(t[0][3] + .1) < 1e-12                                                       # halted coin: written down, never sold at a reused ticker's price
X, ix = __import__('data1m').load_quarter('2022-04-01', ['BTC', 'LUNA_OLD']); assert not np.isfinite(X['LUNA_OLD'][ix > '2022-05-14']).any()                     # new LUNA must not leak into old LUNA
P = prep("2019-04-01"); n = "ETH"; from data1m import load_quarter; X, _ = load_quarter("2019-04-01"); cut = 60000; Y = {k: v.copy() for k, v in X.items()}
for k in Y: Y[k][cut:] *= np.random.default_rng(0).uniform(.5, 2, Y[k][cut:].shape).astype(np.float32)
a, b = [sig_union(features(Z[n], Z["BTC"])).to_numpy()[:cut] for Z in (X, Y)]; assert (a == b).all() and a.sum() > 5; print("scalping tests ok; signals checked:", a.sum())
