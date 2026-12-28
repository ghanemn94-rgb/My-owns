"""1) first Binance trade of every allowed coin (from the archive: which month, which minute) -> data/news/raw/binance_first_trade.csv (times only)
2) first 30 days of 1-minute bars from that first trade -> newcoin/<event_id>.npz   3) 1-second bars +-30 minutes around the stamp of events priced on Binance -> sec/<event_id>.npz
4) BTCUSDT minutes -> btcusdt_1m.npz (design) and _sealed/btcusdt_1m.npz.   Usage: python newcoin.py first|new|sec|btc [sealed]"""
import re, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd
import venues as V, prices as P, classify as CL
D, CUT, END = P.D, P.CUT, P.END; Q = ["USDT", "BUSD", "FDUSD", "USDC", "TUSD", "PAX", "BTC", "BNB", "ETH"]


def allowed():
    E = pd.concat([pd.read_pickle(D / "events_all.pkl"), pd.read_pickle(D / "_sealed/events_all.pkl")]); return sorted(set(E[E.halal].coin) | set(CL.CATEGORY))


def first_of(sym):
    m = V.binance_listing(sym)
    if not m: return None
    if m[0] >= "2025-01": d = V.binance_month(sym, m[0])                                                    # sealed: only the time of the first bar is looked at
    else: d = V.binance_month(sym, m[0])
    d = d[d.bv > 0]; return (d.index[0], m[0], m[-1]) if len(d) else None


def first(workers=10):
    C = allowed(); jobs = [(c, b + q, q) for c in C for b in P.BIN.get(c, [c]) for q in Q if b + q in P.SYMS]
    with ThreadPoolExecutor(workers) as ex: R = list(ex.map(lambda j: (j, first_of(j[1])), jobs))
    out = pd.DataFrame([dict(coin=j[0], symbol=j[1], quote=j[2], first_trade=r[0], first_month=r[1], last_month=r[2]) for j, r in R if r]); out.to_csv(D / "raw" / "binance_first_trade.csv", index=False); print("symbols", len(out), "coins", out.coin.nunique())


def table(): return pd.read_csv(D / "raw" / "binance_first_trade.csv", parse_dates=["first_trade"])


def new(sealed=False):
    F = table(); E = pd.read_pickle(D / ("_sealed/events_all.pkl" if sealed else "events_all.pkl")); E = E[E.halal & (E.exchange == "Binance") & (E.kind == "new_spot") & E.is_first]; rows = []
    for e in E.to_dict("records"):
        g = F[(F.coin == e["coin"])].sort_values("first_trade")
        if e["coin"] in ("BTT", "BCH", "XEC", "AGIX", "PHB"): g = g[abs(g.first_trade - e["ts"]) < pd.Timedelta("40D")]
        if e["coin"] == "LUNA":                                                                              # Terra 2.0 took over the ticker of the old coin: its first trade is the first bar after the listing notice
            x = V.binance("LUNABUSD", e["ts"], e["ts"] + pd.Timedelta("10D")); x = x[x.bv > 0]; g = pd.DataFrame([dict(coin="LUNA", symbol="LUNABUSD", quote="BUSD", first_trade=x.index[0])])
        if not len(g): rows.append(dict(event_id=e["event_id"], nc_symbol="")); continue
        t0 = g.first_trade.iloc[0]; near = g[g.first_trade <= t0 + pd.Timedelta("1D")]; near = near.assign(o=near.quote.map(Q.index)).sort_values("o"); s = near.iloc[0]
        a, b = s.first_trade, s.first_trade + pd.Timedelta("30D"); b = min(b, CUT if not sealed else END + pd.Timedelta("1min")); d = V.binance(s.symbol, a, b) if a < b else V.EMPTY()
        if s.quote in ("BTC", "BNB", "ETH"):
            if s.quote == "BTC": d = P.to_usd(d, a, b)
            else: d = V.EMPTY()
        r = dict(event_id=e["event_id"], nc_symbol=s.symbol, nc_first_trade=t0, nc_bars=len(d), nc_quote="USD" if s.quote not in ("BTC", "BNB", "ETH") else s.quote); rows.append(r)
        if len(d): f = D / ("_sealed/newcoin" if sealed else "newcoin") / (e["event_id"] + ".npz"); f.parent.mkdir(parents=True, exist_ok=True); np.savez_compressed(f, t=(d.index.astype("datetime64[s]").astype(np.int64) // 60).astype(np.int32), a=d[V.COL].to_numpy(np.float64))
    pd.DataFrame(rows).to_pickle(D / ("_sealed/newcoin_meta.pkl" if sealed else "newcoin_meta.pkl")); X = pd.DataFrame(rows); print("first listings", len(X), "with bars", int((X.nc_bars > 0).sum()))


def sec(sealed=False, workers=6):
    M = pd.read_pickle(D / ("_sealed/bars_meta.pkl" if sealed else "bars_meta.pkl")); M = M[M.venue == "binance"]; E = pd.read_pickle(D / ("_sealed/events_all.pkl" if sealed else "events_all.pkl")).set_index("event_id"); M = M[M.event_id.isin(E.index)]
    M = M[[E.kind[i] in ("new_spot", "futures", "roadmap", "wallet_added") or E.subkind[i] in ("krw_market", "other_market") for i in M.event_id]]; o = D / ("_sealed/sec" if sealed else "sec"); o.mkdir(parents=True, exist_ok=True)
    M["ts"] = [E.ts[i] for i in M.event_id]; todo = [r for r in M.to_dict("records") if not (o / (r["event_id"] + ".npz")).exists()]; print("seconds to do", len(todo), "of", len(M), flush=True)
    def one(r):
        t = r["ts"].floor("min"); a, b = t - pd.Timedelta("30min"), t + pd.Timedelta("30min"); b = min(b, CUT) if not sealed else b
        try: d = V.binance_1s(r["symbol"], a, b)
        except Exception as x: print(r["event_id"], repr(x)[:100]); return 0
        d = d[d.bv > 0]
        if len(d): np.savez_compressed(o / (r["event_id"] + ".npz"), t=d.index.astype("datetime64[s]").astype(np.int64), a=d[V.COL].to_numpy(np.float64))
        return int(len(d) > 0)
    with ThreadPoolExecutor(workers) as ex: print("with seconds", sum(ex.map(one, todo)))


def btc():
    for a, b, f in (("2017-08-17", "2025-01-01", "btcusdt_1m.npz"), ("2025-01-01", "2026-12-27", "_sealed/btcusdt_1m.npz")):
        d = V.binance("BTCUSDT", pd.Timestamp(a), pd.Timestamp(b)); np.savez_compressed(D / f, t=(d.index.astype("datetime64[s]").astype(np.int64) // 60).astype(np.int32), a=d[V.COL].to_numpy(np.float64)); print(f, len(d), d.index[0], d.index[-1])


if __name__ == "__main__":
    s = "sealed" in sys.argv; {"first": first, "new": lambda: new(s), "sec": lambda: sec(s), "btc": btc}[sys.argv[1]]()
