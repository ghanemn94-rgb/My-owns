"""inputs of the fusion model. build() -> D, dict family -> dict name -> matrix days x coins (raw values, known at the close of t; NaN = unknown)"""
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lib"))
import numpy as np, pandas as pd, coins, info, warnings; warnings.filterwarnings("ignore")
HF = "conc_1 conc_7 maxhr_7 vwapgap_1 vwapgap_28 tbgap_1 tbgap_7 late6_1 us_1 asia_1 jump_7 tb6_1 acf_7 xsz_7".split()
def rm(X, n, share=.7): return pd.DataFrame(X).rolling(n, min_periods=max(1, int(np.ceil(share * n)))).mean().values
def sh(X, k): Y = np.full(X.shape, np.nan); Y[k:] = X[:-k]; return Y
def L(X): return np.where(X > 0, np.log(np.where(X > 0, X, 1)), np.nan)
def rk(X, U, mn=8):
    """rank -0.5..0.5 inside the day among U with a value; no value = 0"""
    X = np.where(U & np.isfinite(X), X, np.nan); R = pd.DataFrame(X).rank(axis=1).values; n = np.isfinite(X).sum(1, keepdims=True); return np.where(n >= mn, np.nan_to_num((R - .5) / np.maximum(n, 1) - .5), 0.).astype("f4")
def price(D):
    C = pd.DataFrame(D.C); LC = np.log(C); P = LC.values; R = LC.diff(); H, Lo = pd.DataFrame(D.H), pd.DataFrame(D.L); Q = np.where(D.QV > 0, D.QV, np.nan); F = {}
    for k in (1, 3, 7, 14, 30, 60, 120): F[f"ret{k}"] = P - sh(P, k)
    for k in (28, 60, 365): F[f"high{k}"] = (C / H.rolling(k, min_periods=int(.7 * k) if k < 365 else 90).max()).values
    v30 = R.rolling(30, min_periods=21).std().values; F["sm30"] = F["ret30"] / v30; F["vol30"] = v30; F["vol7_30"] = R.rolling(7, min_periods=5).std().values / v30
    b = R.iloc[:, D.btc]; w = 60; mb = b.rolling(w, min_periods=42).mean(); vb = (b ** 2).rolling(w, min_periods=42).mean() - mb ** 2
    cov = R.mul(b, axis=0).rolling(w, min_periods=42).mean() - R.rolling(w, min_periods=42).mean().mul(mb, axis=0); beta = cov.div(vb, axis=0); F["beta60"] = beta.values
    F["corr60"] = (cov.div(np.sqrt(vb), axis=0) / R.rolling(w, min_periods=42).std()).values; bd = b.where(b < 0); F["downbeta"] = (R.mul(bd, axis=0).rolling(w, min_periods=12).mean().div((bd ** 2).rolling(w, min_periods=12).mean(), axis=0)).values
    res = R - beta.shift(1).mul(b, axis=0); F["idvol30"] = res.rolling(30, min_periods=21).std().values; F["resid7"] = res.rolling(7, min_periods=5).sum().values; F["resid30"] = res.rolling(30, min_periods=21).sum().values
    F["max7"] = R.rolling(7, min_periods=5).max().values; F["max30"] = R.rolling(30, min_periods=21).max().values; F["skew30"] = R.rolling(30, min_periods=21).skew().values
    F["range7"] = rm(np.log(D.H / D.L), 7); F["clv7"] = rm((2 * D.C - D.H - D.L) / np.where(D.H > D.L, D.H - D.L, np.nan), 7)
    q7, q30, q90 = rm(D.QV, 7), rm(D.QV, 30), rm(D.QV, 90); F["vshock7"] = L(q7 / q30); F["vtrend"] = L(q30 / q90); F["liq"] = L(D.LQ); F["amihud"] = L(rm(np.abs(R.values) / Q, 30))
    n7, n30, n90 = rm(D.N, 7), rm(D.N, 30), rm(D.N, 90); F["nshock7"] = L(n7 / n90); F["size7_30"] = L((q7 / n7) / (q30 / n30)); F["tb7"] = rm(D.TBQ, 7) / q7; F["tb30"] = rm(D.TBQ, 30) / q30; F["age"] = np.where(np.isfinite(D.C), D.AGE, np.nan).astype(float)
    return F
def hourly(D):
    cols = ["hours", "tbs"] + sorted({h.rsplit("_", 1)[0] for h in HF} - {"tbgap"}); A = pd.read_parquet(os.environ["COINS_DIR"] + "/hourly.parquet", columns=["pair", "date"] + cols); A = A[(A.date <= D.idx[-1]) & (A.date >= D.idx[0])]
    pr = A.pair.cat.categories.astype(str); code = A.pair.cat.codes.values; row = D.idx.get_indexer(A.date); V = A[cols].values.astype("f4"); del A; T, N = D.C.shape; LIVE = np.isfinite(D.C); syms = np.unique(D.sym); G = {}
    for q in ("USDT", "BTC"):
        pos = {p[:-len(q)]: i for i, p in enumerate(pr) if p.endswith(q)}; lut = np.full(len(pr), -1)
        for s, i in pos.items():
            j = np.searchsorted(syms, s)
            if j < len(syms) and syms[j] == s: lut[i] = j
        j = lut[code]; k = (j >= 0) & (row >= 0); M = np.full((len(cols), T, len(syms)), np.nan, "f4"); M[:, row[k], j[k]] = V[k].T; G[q] = M
    use = np.nan_to_num(G["USDT"][0]) >= 20; X = np.where(use[None], G["USDT"], G["BTC"]); ok = np.nan_to_num(X[0]) >= 20; gap = G["USDT"][1] - G["BTC"][1]; js = np.searchsorted(syms, D.sym); Z = {}
    for h in HF: a, w = h.rsplit("_", 1); x = np.where(ok, gap if a == "tbgap" else X[cols.index(a)], np.nan)[:, js]; Z["h_" + h] = rm(np.where(LIVE, x, np.nan), int(w), .75)
    return Z
def positioning(D, tb7):
    P = info.load(D, "positioning"); F = {}; F["fund7"] = P["funding_7d"]; F["fund30"] = P["funding_30d"]; F["fundchg"] = P["funding_7d"] / 7 - P["funding_30d"] / 30; F["prem7"] = P["premium_mean_7d"]
    r = L(np.clip(P["fut_qv_to_spot"], 1e-4, None)); F["heat"] = rm(r, 7) - rm(r, 90); F["futspot"] = rm(r, 7); F["oichg7"] = P["oi_coins_chg_7d"]; F["oi2vol"] = L(P["oi_to_spotvol"]); la = L(P["ls_all"]); F["ls7"] = rm(la, 7); F["lschg"] = rm(la, 7) - rm(la, 30)
    F["topgap"] = rm(L(P["ls_top_pos"]), 7) - rm(la, 7); F["spotfut"] = tb7 - rm(P["fut_taker_share"], 7); d = P["days_since_perp_listed"]; F["perpyoung"] = np.where(np.isfinite(d), np.exp(-d / 60), np.nan); return F
GROW = [("fees_30d", 1e4, 1), ("rev_30d", 1e4, 1), ("dexvol_30d", 1e6, 1), ("tvl", 1e6, 2), ("ecofees_30d", 1e4, 1), ("stables_chain", 1e6, 0), ("adr_act_30d", 100, 0), ("tx_cnt_30d", 100, 0)]; VAL = ["fees_30d", "rev_30d", "tvl", "dexvol_30d", "adr_act_30d"]
def fundamentals(D, U, g=30):
    A = info.load(D, "fundamentals"); P = L(D.C); m = L(rm(D.C, 30, .8)); q = {0: 0., 1: m - sh(m, g), 2: sh(P, 2) - sh(P, g + 2)}; F = {}; mc = np.where(A["mcap"] > 1e6, A["mcap"], np.nan)
    for k, fl, u in GROW: b = sh(A[k], g); F["g_" + k] = L(A[k]) - L(np.where(b >= fl, b, np.nan)) - q[u]
    X = np.stack([np.where(D.EL, F["g_" + k], np.nan) for k, _, _ in GROW]); n = np.isfinite(X).sum(0); mean = np.nansum(X, 0) / np.maximum(n, 1); c = (n > 0).sum(1); breadth = np.where(c >= 5, ((mean > 0) & (n > 0)).sum(1) / np.maximum(c, 1), np.nan)
    for k in VAL:                                                                       # ranked inside applications and inside chains
        x = L(np.where(A[k] > 0, A[k], np.nan) / mc); y = np.zeros(x.shape, "f4"); has = np.isfinite(x)
        for kd in (1, 2): y += rk(x, U & (A["kind"] == kd), 5)
        F["v_" + k] = np.where(has, y, np.nan)
    F["mvrv"] = A["mvrv"]; s = L(A["mcap"]) - P; d = s - sh(s, 90); F["supply90"] = np.where(np.abs(d) < 1.6, d, np.nan)
    shr = lambda Z: np.where(np.isfinite(Z).any(0), np.nansum(Z, 0) / (np.isfinite(Z).sum(0) + 2), np.nan)
    nn = lambda M: np.where(np.isfinite(M) & U, rk(M, U), np.nan); F["G"] = shr(np.stack([nn(F["g_" + k]) for k, _, _ in GROW])); F["V"] = shr(np.stack([F["v_" + k] for k in VAL])); return F, breadth
def events(D):
    E = info.load(D, "events"); rec = lambda k, h=14.: (lambda z: np.where(z < .0025, 0., z))(np.nan_to_num(np.exp(-np.where(E["days_since_" + k] >= 0, E["days_since_" + k], np.nan) / h))); F = {}      # older than 84 days = never
    for a, k in dict(airdrop="ev_airdrop_support", swap="ev_token_swap_or_rename", risk="ev_risk_label_added", newpair="ev_new_pair", perpadd="ev_margin_or_futures_added", earn="ev_staking_or_earn_product", promo="ev_trading_competition_or_promo").items(): F["e_" + a] = rec(k)
    F["e_margout"] = np.maximum(rec("ev_margin_futures_loan_delist"), rec("evb_margin_futures_loan_delist")); u = np.nan_to_num(E["days_to_upgrade"], nan=99.); F["e_uppast"] = ((u <= 0) & (u > -10)).astype(float); F["e_upsoon"] = ((u >= 2) & (u <= 14)).astype(float)
    F["e_art7"] = np.nan_to_num(E["ann_7d"]); F["e_art30"] = np.nan_to_num(E["ann_30d"]); out = np.nan_to_num((E["days_since_ev_delisting_spot"] < 400) | (E["days_since_evb_main_pair_removed"] < 400)).astype(bool); return F, out
def coinbase(D):
    X = info.load(D, "coinbase"); cb = X["cb_qv"]; has = np.isfinite(cb); q = np.where(has, D.QV, np.nan); s = lambda w: rm(cb, w) / (rm(cb, w) + rm(q, w)); s7, s30, s90 = s(7), s(30), s(90); F = {}
    F["c_sh7_30"] = s7 - s30; F["c_sh30_90"] = s30 - s90; F["c_sh30"] = s30; F["c_prem7"] = X["cb_premium_rel_7d"]; F["c_prem30"] = rm(X["cb_premium_rel"], 30, .5); F["c_flow"] = L(rm(cb, 7) / rm(cb, 90)) - L(rm(q, 7) / rm(q, 90))
    d = X["days_since_cb_list"]; F["c_new"] = np.where((d >= 0) & (d <= 30), 1., np.where(d > 30, 0., np.nan)); q = np.where(D.EL, X["cb_premium"], np.nan); return F, np.where(np.isfinite(q).sum(1) >= 4, np.nanmedian(q, 1), np.nan)
def cross(D, U, F):
    r = lambda f, k: rk(F[f][k], U); calm = rk(-np.abs(F["PRICE"]["ret30"]), U); lowf = r("POS", "fund7") * -1; X = {}
    X["x_use"] = r("FUND", "G") + lowf + calm; X["x_cash"] = r("CB", "c_sh7_30") - r("POS", "oichg7") + calm; X["x_spotled"] = (r("PRICE", "ret7") + .5) * (r("PRICE", "tb30") - r("POS", "heat")); X["x_newsrun"] = (r("PRICE", "ret7") + .5) * F["EVENT"]["e_art7"].clip(0, 3)
    X["x_valuetrend"] = r("FUND", "V") + r("PRICE", "ret30"); X["x_crowd"] = (r("POS", "fund7") + r("POS", "prem7") + r("POS", "heat") + r("POS", "oichg7") + 2) * (r("PRICE", "nshock7") + .5); return X
def build():
    D = coins.load(); U = np.isfinite(D.C) & (D.AGE >= 90) & (D.LQ >= 1e6); F = {"PRICE": price(D), "HOUR": hourly(D)}; F["POS"] = positioning(D, F["PRICE"]["tb7"]); F["FUND"], bb = fundamentals(D, U); F["EVENT"], out = events(D); F["CB"], prem = coinbase(D); F["CROSS"] = cross(D, U, F)
    return D, U, F, dict(bizbreadth=bb, prem=prem, out=out)
if __name__ == "__main__":
    import time; t = time.time(); D, U, F, X = build(); print(round(time.time() - t), U.sum(), D.EL.sum(), {k: len(v) for k, v in F.items()}); y = D.idx.year.values
    for f in F:
        for k, v in F[f].items(): print(f, k, v.shape == D.C.shape, " ".join(f"{np.isfinite(v)[D.EL & (y == a)[:, None]].mean():.2f}" for a in range(2018, 2024)), "%.4g %.4g %.4g" % tuple(np.nanpercentile(v[D.EL], [1, 50, 99])))
    import resource; print("GB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6)
