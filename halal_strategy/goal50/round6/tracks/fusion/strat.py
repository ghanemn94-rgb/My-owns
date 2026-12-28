"""Track fusion: two learned coin models (what the price says, what everything else says) and one voted market gate.
COINS  Ridge + small sign-bound LightGBM forecast each coin's 7-day return minus the day's average; refit on the first day of every quarter from 2020-07 on all earlier days whose label has ended. PRICE model: daily and hour-by-hour price/volume inputs and
       three of them multiplied by the state of the market. INFORMATION model: futures positioning, network use and value, exchange news, Coinbase, and written crosses. Score = average of the two daily ranks. Every input is a rank inside the day, unknown = middle.
       Hold the best 20 of each day, each day's list for 7 days (7 overlapping lists); a coin that is no longer eligible, or has a delisting notice, is sold.
MARKET Bitcoin above its 50-day mean: three doubts are asked: do buyers not dominate (taker-buy share 30d <= 180d), do small futures accounts lean in (long/short 7d > 30d), does the exchange publish more than on 80% of the last year's days. At most one doubt: 100%, two: 50%, three: 0. An unknown answer counts half.
       Below it: cash, unless the market is washed out (share of coins with negative funding, 7-day mean: 0 at 30%, full at 50%) and small accounts do not lean in.
Row t uses only what is known at the close of t; orders fill at the next open. Spot, long only."""
import os, sys; sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lib")]
import functools, warnings, numpy as np, pandas as pd, lightgbm as lgb, coins, feats, gauges as Q; from feats import rk
warnings.filterwarnings("ignore"); TH = int(os.environ.get("LGB_THREADS", min(4, os.cpu_count() or 1)))
MODEL = dict(h=7, lam=.02, trees=150, leaves=8, mc=1000, ff=.4, l2=20., lr=.03, step=3, seeds=3, winfo=.5, clo=.3, chi=.6, phase=0); BOOK = dict(K=20, H=7, band=.005); GATE = dict(sma=50, nw=7, lo=.30, hi=.50, ls=7, ll=30, bs=30, bl=180, an=30, al=365, busy=.80)
# written direction of the inputs that some coins do not have; the trees may use them only that way, so "unknown" (= middle) cannot become a class of its own
SIGN = dict(fund7=-1, fund30=-1, fundchg=-1, prem7=-1, heat=-1, futspot=-1, oichg7=-1, oi2vol=-1, ls7=-1, lschg=-1, topgap=1, spotfut=1, perpyoung=-1, mvrv=-1, supply90=-1, G=1, V=1, c_sh7_30=1, c_sh30_90=1, c_sh30=1, c_prem7=1, c_prem30=1, c_flow=1, c_new=-1, x_use=1, x_cash=1, x_spotled=1, x_newsrun=-1, x_valuetrend=1, x_crowd=-1, s_size=1, s_beta=1, s_mom=1, s_fund=1, s_cb=1, **{"g_" + k: 1 for k, _, _ in feats.GROW}, **{"v_" + k: 1 for k in feats.VAL})
def params(draw=0):
    p = dict(MODEL, **BOOK, **GATE, draw=draw, share=1.)
    if draw:                                                                                                   # everything moves at once
        g = np.random.default_rng(6600 + draw); j = lambda v, w=.3: type(v)(round(v * g.uniform(1 - w, 1 + w))) if isinstance(v, int) else v * g.uniform(1 - w, 1 + w)
        p.update({k: j(v) for k, v in {**BOOK, **GATE}.items()}); p["busy"] = g.uniform(.68, .92); p["hi"] = max(p["hi"], p["lo"] + .05)
        p.update(h=int(g.integers(4, 11)), lam=float(.02 * 2 ** g.uniform(-1, 1)), trees=int(g.integers(100, 221)), leaves=int(g.integers(5, 13)), mc=int(g.integers(600, 1601)), ff=g.uniform(.3, .6), l2=j(20.), lr=g.uniform(.02, .04), step=int(g.integers(2, 5)), seeds=2, winfo=g.uniform(.35, .65), share=.7, clo=j(.3), chi=j(.6), phase=int(g.integers(0, 3)))
    return p
class _M: pass
@functools.lru_cache(maxsize=1)
def data():
    m = _M(); m.D, m.U, F, X1 = feats.build(); D, U = m.D, m.U; m.out = X1["out"]; m.EL = D.EL & ~m.out; m.G = G = Q.raw(D, X1); m.di, m.ci = np.nonzero(U); m.n = U.sum(1); r = lambda f, k: rk(F[f][k], U)
    lb, le = np.log(G["btc"]), np.log(G["ew"]); rel = le - lb; tr = np.clip((lb - np.log(Q.mean(G["btc"], 50))) / .1, -1, 1); alt = np.clip((rel - Q.mean(rel, 50)) / .2, -1, 1); v = lambda s: np.nan_to_num(s)[:, None].astype("f4")
    S = dict(s_size=-r("PRICE", "liq") * v(alt), s_beta=r("PRICE", "beta60") * v(tr), s_mom=r("PRICE", "ret30") * v(tr), s_fund=-r("POS", "fund7") * v(Q.mean(G["neg"], 7)), s_cb=r("CB", "c_sh7_30") * v(tr)); cols = []; m.names = []; own = []
    for f in F:
        for k in list(F[f]):
            if f != "CROSS" or k in ("x_use", "x_cash"): cols.append(rk(F[f][k], U)[m.di, m.ci]); m.names.append(k); own.append(0 if f in ("PRICE", "HOUR") else 1)
            F[f][k] = None
    for k, s in S.items(): cols.append(s[m.di, m.ci]); m.names.append(k); own.append(0 if k in ("s_size", "s_beta", "s_mom") else 1)
    m.X = np.stack(cols, 1); m.own = np.array(own); m.sign = np.array([SIGN.get(k, 0) for k in m.names]); O = D.O.copy(); last = pd.DataFrame(D.C).ffill().values; dead = np.isfinite(last) & ~np.isfinite(O); O[dead] = .9 * last[dead]; m.O = O; return m            # a coin that stopped trading: 90% of its last close, as in the simulator
def label(m, h, shift=0, clo=.3, chi=.6):
    Y = np.full(m.O.shape, np.nan); Y[:-1 - h] = m.O[1 + h:] / np.where(np.isfinite(m.D.O[1:-h]), m.D.O[1:-h], np.nan) - 1; Y = np.where(m.U, Y, np.nan); c = (h / 7) ** .5; y = np.clip(Y - np.nanmean(Y, 1, keepdims=True), -clo * c, chi * c)
    return (pd.DataFrame(y).shift(shift).values if shift else y)[m.di, m.ci]
def refits(idx, phase=0): return [t for t in range(1000, len(idx)) if idx[t].day == 1 and (idx[t].month - phase) % 3 == 1]                                   # 1000 days of history first (here: 2020-07-01)
def fit(p, c, shift=0):
    """walk-forward forecast from the inputs c: mean of the daily ranks of ridge and trees among eligible coins"""
    m = data(); X = m.X[:, c]; y = label(m, p["h"], shift, p["clo"], p["chi"]); ok = np.isfinite(y) & (m.n[m.di] >= 10); w = 1. / m.n[m.di]; T = len(m.D.idx); R = refits(m.D.idx, p["phase"]); a1 = np.full(len(y), np.nan); a2 = a1.copy()
    P = dict(objective="regression", num_leaves=p["leaves"], learning_rate=p["lr"], min_data_in_leaf=p["mc"], feature_fraction=p["ff"], bagging_fraction=.7, bagging_freq=1, lambda_l2=p["l2"], max_bin=31, num_threads=TH, deterministic=True, force_col_wise=True, verbose=-1, monotone_constraints=[int(x) for x in m.sign[c]])
    for a, b in zip(R, R[1:] + [T]):
        k = np.flatnonzero(ok & (m.di < a - p["h"] - shift - 1)); q = np.flatnonzero((m.di >= a) & (m.di < b)); v = (w[k] / w[k].sum()).astype("f4"); Z = X[k] * v[:, None]; A = (Z.T @ X[k]).astype(float); a1[q] = X[q] @ np.linalg.solve(A + p["lam"] * np.eye(len(A)), (Z.T @ y[k]).astype(float))
        k = k[(a - m.di[k]) % p["step"] == 0]; d = lgb.Dataset(X[k], y[k], weight=w[k] / w[k].mean(), params=dict(max_bin=31, verbose=-1, num_threads=TH)); a2[q] = np.mean([lgb.train(dict(P, seed=11 + 100 * p["draw"] + s), d, p["trees"]).predict(X[q], num_threads=TH) for s in range(p["seeds"])], 0)
    B = []
    for a in (a1, a2): M = np.full(m.U.shape, np.nan); M[m.di, m.ci] = a; B.append(np.where(np.isfinite(M) & m.D.EL, rk(M, m.D.EL), np.nan))
    return rk(B[0] + B[1], m.D.EL) + np.where(np.isfinite(B[0]), 0, np.nan)
@functools.lru_cache(maxsize=None)
def parts(draw=0, shift=0):
    p = params(draw); m = data(); g = np.random.default_rng(9900 + draw); f = []
    for o in (0, 1): c = np.flatnonzero(m.own == o); f.append(fit(p, np.sort(g.choice(c, int(round(p["share"] * len(c))), replace=False)) if draw else c, shift).astype("f4"))
    return f
def score(draw=0): p = params(draw); a, b = parts(draw); return (1 - p["winfo"]) * a + p["winfo"] * b
def votes(p):
    G = data().G; ab = lambda v, a, b: Q.mean(v, a) > Q.mean(v, b); up = G["btc"] > Q.mean(G["btc"], p["sma"], 1); wash = np.clip((np.nan_to_num(Q.mean(G["neg"], p["nw"])) - p["lo"]) / (p["hi"] - p["lo"]), 0, 1)
    return up, wash, ab(G["ls"], p["ls"], p["ll"]), ab(G["tb"], p["bs"], p["bl"]), Q.tpct(pd.Series(G["art"]).rolling(p["an"]).sum().values, p["al"], min(180, p["al"] // 2)) > p["busy"]
def gate(p):
    up, wash, lean, buy, busy = votes(p); ls = data().G["ls"]; calm = np.where(np.isfinite(Q.mean(ls, p["ls"])) & np.isfinite(Q.mean(ls, p["ll"])), ~lean, .5)            # small accounts unknown (before 2021-12) = half a vote, neither good nor bad
    return np.where(up, np.minimum(1, (buy * 1. + calm + ~busy) / 2), wash * calm)
def book(S, K, H, E=None):
    E = data().EL if E is None else E; F = np.where(E & np.isfinite(S), S, -np.inf); o = np.argsort(-F, 1, kind="stable")[:, :K]; W = np.zeros(E.shape)
    for t in range(len(W)): j = o[t][F[t, o[t]] > -np.inf]; W[t, j] = 1. / K
    c = np.cumsum(W, 0); X = c.copy(); X[H:] -= c[:-H]; return np.clip(X / H, 0, None)
@functools.lru_cache(maxsize=None)
def weights(draw=0):
    p = params(draw); W = book(score(draw), p["K"], p["H"]) * gate(p)[:, None]; W = np.where(data().EL, W, 0); return W / np.maximum(W.sum(1, keepdims=True), 1.)
def build(start, end, fee_mult=1.0, delay=0, draw=0): return coins.sim(data().D, weights(draw), start, end, fee=.0015 * fee_mult, band=params(draw)["band"], delay=delay)
if __name__ == "__main__":
    import time, resource; t = time.time(); n = build("2021-01-01", "2023-12-31"); print(coins.stats(n), coins.yearly(n), coins.stats(n["2021-12-31":]), round(time.time() - t), "s", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, "GB")
