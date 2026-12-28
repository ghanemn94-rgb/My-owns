"""Is a product missing from the Coinbase list? Compare with two independent archives (check/ext): Tardis (recording since 2019-03-30) and Kaiko reference data (trades since 2014), both downloaded 2026-12-27."""
import json, pandas as pd, numpy as np, os
C = os.path.dirname(os.path.abspath(__file__)); R = C + "/.."; P = json.load(open(R + "/products.json")); I = {p["id"] for p in P}; B = {p["base_currency"] for p in P}
z = np.load(R + "/../../sealed/coins.npz", allow_pickle=True); panel = {e.split("#")[0] for e in z["ent"].astype(str)}
K = pd.DataFrame(json.load(open(C + "/ext/kaiko_cbse.json"))["data"]); T = pd.DataFrame(json.load(open(C + "/ext/tardis_coinbase.json"))["availableSymbols"])
K["id"] = K.exchange_pair_code; K["s"] = pd.to_datetime(K.trade_start_time, format="ISO8601").dt.tz_localize(None).dt.floor("D"); K["e"] = pd.to_datetime(K.trade_end_time, format="ISO8601").dt.tz_localize(None).dt.floor("D"); T["s"] = pd.to_datetime(T.availableSince).dt.tz_localize(None)
for n, X in (("tardis", T), ("kaiko", K)):
    g = sorted(set(X.id) - I); print(n, len(X), "products gone from the API", len(g), "| without the -USDC books:", [i for i in g if not i.endswith("-USDC")]); b = sorted({i.split("-")[0] for i in X.id} - B); print("  base tickers gone:", b, "of these in the panel:", [x for x in b if x in panel])
print(K[~K.id.str.split("-").str[0].isin(B)][["id", "trade_start_time", "trade_end_time", "trade_count"]].to_string())
F = pd.Series({k: pd.Timestamp(a) for a, k in json.load(open(R + "/firsts.json"))}); d = (F - K.groupby(K.id.str.split("-").str[0]).s.min()).dt.days.dropna(); print("first candle minus first Kaiko trade, bases", len(d), "same day", (d == 0).sum(), "other", d[d != 0].to_dict())
d = (F - T[T.s > "2019-04-02"].groupby(T.id.str.split("-").str[0]).s.min()).dt.days.dropna(); print("first candle minus Tardis start: bases", len(d), "within one day", (d.abs() <= 1).sum(), "later than that", d[d > 1].to_dict(), "earlier", d[d < -1].to_dict())
