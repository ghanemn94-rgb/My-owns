"""market-wide gauges, each known at the close of t. dict name -> vector (NaN = unknown)"""
import numpy as np, pandas as pd, info
def mean(v, n, s=.7): return pd.Series(v).rolling(int(n), min_periods=max(1, int(np.ceil(s * n)))).mean().values
def tpct(v, n=365, mn=120): return pd.Series(v).rolling(int(n), min_periods=mn).rank(pct=True).values
def raw(D, X1):
    P, C, E, F = (info.market(D, k) for k in ("positioning", "coinbase", "events", "fundamentals")); c = D.C[:, D.btc]; R = np.full(D.C.shape, np.nan); R[1:] = D.C[1:] / D.C[:-1] - 1; e = np.zeros(D.EL.shape, bool); e[1:] = D.EL[:-1]; n = (e & np.isfinite(R)).sum(1)
    ew = np.where(n > 0, np.nansum(np.where(e, R, 0), 1) / np.maximum(n, 1), 0); G = dict(btc=c, ew=np.cumprod(1 + ew), ewr=ew)
    G["neg"] = P["fund_share_neg"]; G["fund7"] = P["fund_7d_median"]; G["ls"] = np.log(P["ls_all_median"]); G["tb"] = np.nanmedian(np.where(D.EL, D.TBQ / np.where(D.QV > 0, D.QV, np.nan), np.nan), 1)
    u = C["usdt_usd"] - 1; G["usdt"] = np.where(np.isfinite(u), u, np.where(np.isfinite(X1["prem"]), X1["prem"], C["btc_premium"])); G["biz"] = X1["bizbreadth"]; G["art"] = np.nan_to_num(E["mkt_articles_1d"]); G["stab"] = F["stables_total"]; G["fg"] = F["fear_greed"]; G["mvrv"] = F["btc_mvrv"]; return G
def breadth(D, n=50): C = pd.DataFrame(D.C); up = (C > C.rolling(int(n), min_periods=int(.8 * n)).mean()).values & D.EL; return up.sum(1) / np.maximum(D.EL.sum(1), 1)
