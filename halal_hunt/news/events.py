"""All sources -> one table: one row per (announcement, coin), with the earliest trustworthy public stamp. No price is read here.
Writes data/news/events_all.pkl (design) and data/news/_sealed/events_all.pkl (from 2025-01-01).
Stamp rule: earliest public stamp of any source; exception: a Binance site stamp that lies more than 10 minutes before EVERY relay is not trusted
(the site shows some stamps exactly 12 hours early) and the first relay stamp is used instead (flag cms_early)."""
import json, pathlib, re, collections
import numpy as np, pandas as pd
import parse_binance as PB, parse_tg as TG, classify as CL
D = pathlib.Path(__file__).resolve().parent.parent / "data" / "news"; CUT = pd.Timestamp("2025-01-01"); H = pd.Timedelta
TGURL = lambda ch, i: f"https://t.me/{ch}/{i}"
norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())[:70]


def binance_posts(R):
    """CMS articles + titles seen only by relays -> posts with all stamps"""
    B = PB.rows().reset_index(drop=True); M = R[R.kind == "mirror"].copy(); M["n"] = M.title.map(norm); B["n"] = B.title.map(norm)
    bc = dict(zip(B.code, B.index)); g = B.groupby("n").groups; hit = []
    for r in M.itertuples():
        h = bc.get(r.code)
        if h is None and r.n in g:
            c = min(g[r.n], key=lambda i: abs(B.ts[i] - r.ts)); h = c if abs(B.ts[c] - r.ts) < H("4D") else None
        hit.append(h)
    M["hit"] = hit; S = collections.defaultdict(list)
    for r in M[M.hit.notna()].itertuples(): S[int(r.hit)].append((r.ts, r.ch, r.id))
    out = []
    for r in B.itertuples():
        s = sorted(x for x in S.get(r.Index, []) if x[1] != "coin_listings"); fl = []
        first = s[0] if s else None; ts, src = r.ts, "binance_cms"
        if first and (first[0] - r.ts) > H("600s"): ts, src = first[0], first[1]; fl.append("cms_early")
        elif first and first[0] < r.ts: ts, src = first[0], first[1]
        if not s: fl.append("one_source")
        out.append(dict(exchange="Binance", ts=ts, kind=r.kind, subkind=r.subkind, coins=r.coins, markets=r.markets, title=r.title, url=r.url, source=src, ts_site=r.ts, ts_relay=first[0] if first else pd.NaT,
                        relay=first[1] if first else "", relay_url=TGURL(first[1], first[2]) if first else "", trade_start=r.trade_start, flags=fl))
    # titles only the relays have (the site list is not complete): group equal titles within 4 days
    U = M[M.hit.isna() & (M.ch != "coin_listings")].sort_values("ts"); done = {}
    for r in U.itertuples():
        if len(r.n) < 12: continue
        k = done.get(r.n)
        if k is not None and r.ts - out[k]["ts"] < H("4D"): continue
        kd, sb = PB.kind_of(r.title); cs, mk, how = PB.coins_of(r.title, kd, sb, None)
        if kd == "other" or not cs or re.search(r"binance\.us|promotion|update|starts in|claim|ticket|will complete|competition|winners?$|airdrop.*holders", r.title, re.I): continue
        if kd == "new_spot" and not re.search(r"lists |will list|will add|introducing|opens? trading|token sale", r.title, re.I): continue
        done[r.n] = len(out)
        out.append(dict(exchange="Binance", ts=r.ts, kind=kd, subkind=sb, coins=cs, markets=mk, title=r.title, url=("https://www.binance.com/en/support/announcement/" + r.code) if isinstance(r.code, str) and len(r.code) == 32 else TGURL(r.ch, r.id),
                        source=r.ch, ts_site=pd.NaT, ts_relay=r.ts, relay=r.ch, relay_url=TGURL(r.ch, r.id), trade_start=None, flags=["not_in_site_list"]))
    # the NewListingsFeed bot (2024-10 on)
    for r in R[(R.exchange == "Binance") & R.kind.isin(["new_spot", "futures"])].itertuples():
        out.append(dict(exchange="Binance", ts=r.ts, kind=r.kind, subkind=r.subkind, coins=[PB.base(c) for c in r.coins], markets={}, title=r.title, url=TGURL(r.ch, r.id), source=r.ch, ts_site=pd.NaT, ts_relay=r.ts, relay=r.ch,
                        relay_url=TGURL(r.ch, r.id), trade_start=None, flags=["bot_only"]))
    return pd.DataFrame(out)


def other_posts(R):
    R = R[~((R.exchange == "Coinbase") & R.title.str.contains("migration of|migration to|Coinbase UK", case=False))]
    Q = R[(R.exchange != "Binance") & R.kind.isin(["listing", "delisting", "roadmap", "futures"]) & (R.ch != "coin_listings")].copy()
    Q["url"] = [TGURL(c, i) for c, i in zip(Q.ch, Q.id)]; Q["flags"] = [(["edited"] if e else []) + (["changed_notice"] if c else []) for e, c in zip(Q.edited, Q.change)]
    Q["source"] = Q.ch; Q["ts_site"] = pd.NaT; Q["ts_relay"] = Q.ts; Q["relay"] = Q.ch; Q["relay_url"] = Q.url; Q["trade_start"] = None
    return Q[["exchange", "ts", "kind", "subkind", "coins", "markets", "title", "url", "source", "ts_site", "ts_relay", "relay", "relay_url", "trade_start", "flags"]]


RENAMED = set("STRAX GLM PUNDIX G POL RENDER POLYX HPO REI XYM KAIA D VIC AGIX FET XNO EGLD VET S A POWR GXS ZBC XEC LUNA BTT FNSA HEI T".split()) - {"POWR", "FET", "T", "AGIX", "LUNA"}
BEFORE = {("Coinbase", c) for c in "BTC ETH LTC BCH".split()}


def explode(P):
    X = []
    for r in P.to_dict("records"):
        for c in dict.fromkeys(r["coins"]):
            if c == "USD" and "TUSD" in r["coins"]: continue
            if r["exchange"] == "Coinbase" and c in ("BTCAUCTION", "USD", "EUR"): continue
            m = r["markets"]; m = m.get(c, "") if isinstance(m, dict) else (m or "")
            X.append({**{k: v for k, v in r.items() if k != "coins"}, "ticker": c, "coin": CL.canon(c, r["exchange"], r["ts"]), "markets": m, "n_coins": len(r["coins"])})
    return pd.DataFrame(X)


def cluster(X, days):
    """posts of one (exchange, coin, kind) closer than `days` -> one event, earliest stamp; the rest become follow-ups. A later post that names a new quote market starts a new event."""
    out = []; X = X.sort_values("ts"); X = X.reset_index(drop=True)
    for _, g in X.groupby(["exchange", "coin", "kind"], sort=False):
        cur = None
        for r in g.to_dict("records"):
            ms = set(filter(None, r["markets"].split(",")))
            if cur is not None and r["ts"] - cur["ts"] <= H(days=days) and (not ms or not cur["_m"] or ms <= cur["_m"] or r["ts"] - cur["ts"] < H("12h") or (r["exchange"] == "Binance" and r["kind"] == "new_spot")):
                cur["_m"] |= ms; cur["followups"].append((r["ts"], r["source"], r["subkind"], r["title"][:110], r["url"])); cur["flags"] = cur["flags"] if r["ts"] > cur["ts"] else cur["flags"]
                if not cur["markets"] and r["markets"]: cur["markets"] = r["markets"]
                if cur["trade_start"] is None and r["trade_start"] is not None: cur["trade_start"] = r["trade_start"]
                continue
            cur = {**r, "_m": ms, "followups": []}; out.append(cur)
    return pd.DataFrame(out).drop(columns="_m")


def first_days():
    """(exchange, coin) -> {quote: first day with a candle} from the exchanges' public market-data APIs (dates only; coins that are delisted today are missing). Bithumb's day starts at 15:00 UTC (midnight in Seoul)"""
    F = {}
    for ex, f in (("Upbit", "upbit_first_day.json"), ("Bithumb", "bithumb_first_day.json")):
        if (D / "raw" / f).exists():
            for m, t in json.load(open(D / "raw" / f)).items():
                if t: q, c = m.split("-"); t = str(pd.Timestamp(t) + H("9h" if ex == "Bithumb" else "0h")); F.setdefault((ex, CL.canon(c, ex, t)), {})[q] = pd.Timestamp(t).normalize(); F.setdefault((ex, CL.canon(c, ex, "2026-12-01")), {}).setdefault(q, pd.Timestamp(t).normalize())
    if (D / "raw" / "coinbase_first_day.json").exists():
        for c, t in json.load(open(D / "raw" / "coinbase_first_day.json")).items():
            if t: F.setdefault(("Coinbase", CL.canon(c, "Coinbase", t)), {})["USD"] = pd.Timestamp(t)
    return F


def build():
    R = TG.all_rows(); FD = first_days(); P = pd.concat([binance_posts(R), other_posts(R)], ignore_index=True); X = explode(P[P.kind != "other"])
    api = R[(R.kind == "other") & R.subkind.isin(["market_live", "wallet_added"])].copy(); api["url"] = [TGURL(c, i) for c, i in zip(api.ch, api.id)]
    A = []
    for r in api.itertuples():
        for c in r.coins:
            if r.exchange == "Coinbase" and c in ("BTCAUCTION", "USD", "EUR"): continue
            c0 = PB.base(c); A.append(dict(exchange=r.exchange, ts=r.ts, sub=r.subkind, ticker=c0, coin=CL.canon(c0, r.exchange, r.ts), markets=r.markets.get(c, "") if isinstance(r.markets, dict) else "", title=r.title, url=r.url))
    A = pd.DataFrame(A).sort_values("ts").drop_duplicates(["exchange", "sub", "coin", "markets"]).reset_index(drop=True)
    # listings
    L = X[X.kind.isin(["new_spot", "listing"])].copy(); L["kind"] = "new_spot"
    E = cluster(L, 15)
    # exchanges other than Binance: a market that the exchange's public API showed although no notice is on file -> an event of its own (subkind api_market)
    add = []; Eg = {k: g.ts.values for k, g in E.groupby(["exchange", "coin"])}; seenapi = set()
    for r in A[(A["sub"] == "market_live") & A.exchange.isin(["Upbit", "Bithumb", "Coinbase"])].itertuples():
        t = Eg.get((r.exchange, r.coin)); near = t is not None and ((r.ts - pd.DatetimeIndex(t) < H("20D")) & (r.ts - pd.DatetimeIndex(t) > -H("3D"))).any()
        if near or (r.exchange, r.coin) in seenapi or (r.exchange, r.coin) in BEFORE: continue
        seenapi.add((r.exchange, r.coin))
        if t is not None and (pd.DatetimeIndex(t) < r.ts).any() and r.exchange == "Coinbase": continue                        # a further quote currency on Coinbase
        add.append(dict(exchange=r.exchange, ts=r.ts, kind="new_spot", subkind="api_market", ticker=r.ticker, coin=r.coin, markets=r.markets, title=r.title, url=r.url, source="shrimp_notice", ts_site=pd.NaT, ts_relay=r.ts, relay="shrimp_notice", relay_url=r.url,
                        trade_start=None, flags=["api_only"] + (["renamed_coin"] if r.coin in RENAMED else []), n_coins=1, followups=[]))
    E = pd.concat([E, pd.DataFrame(add)], ignore_index=True).sort_values("ts").reset_index(drop=True)
    # first time on the exchange, or a new market of a coin that is there already?
    seen = {}; kind = []; sub = []; first = []
    for r in E.itertuples():
        k = (r.exchange, r.coin); p = seen.get(k); old = {q for q, t in FD.get(k, {}).items() if t < r.ts.normalize() - H("1D")} if "renamed_coin" not in r.flags else set(); m = set(filter(None, r.markets.split(",")))
        if r.exchange in ("Upbit", "Bithumb"):
            if old and old - (p or set()): p = (p or set()) | (old if p is not None or not (old <= m) else set())      # it traded there already, although no notice is on file
            if p is None: kind.append("new_spot"); sub.append(r.subkind if r.subkind == "api_market" else "krw_only_first_seen" if m == {"KRW"} and r.exchange == "Upbit" else "krw_new" if "KRW" in m or not m else "crypto_market_new")
            else: kind.append("new_pair"); sub.append("krw_market" if "KRW" in m and "KRW" not in p else "other_market")
        else: kind.append("new_spot"); sub.append(r.subkind)
        first.append(p is None); seen[k] = (p or set()) | m
    E["kind"], E["subkind"], E["is_first"] = kind, sub, first
    # the others
    parts = [E]
    for k, d in (("futures", 10), ("delisting", 15), ("new_pair", 1), ("roadmap", 30)):
        G = cluster(X[X.kind == k], d); G["is_first"] = ~G.duplicated(["exchange", "coin"])
        if k == "new_pair" and (D / "raw" / "binance_first_trade.csv").exists():                          # "Binance adds XYZ/BTC, XYZ/ETH": the coin was not on Binance before (its archive starts after the stamp) -> first listing
            T0 = pd.read_csv(D / "raw" / "binance_first_trade.csv", parse_dates=["first_trade"]).groupby("coin").first_trade.min(); listed = set(E[E.exchange == "Binance"].coin)
            f = [i and c not in listed and c in T0.index and -H("1D") < T0[c] - t < H("10D") for i, c, t in zip(G.is_first, G.coin, G.ts)]; G.loc[f, ["kind", "subkind"]] = ["new_spot", "first_pairs"]
        parts.append(G)
    W = A[A["sub"] == "wallet_added"].sort_values("ts").drop_duplicates(["exchange", "coin"])
    lastseen = E.groupby(["exchange", "coin"]).ts.min(); keep = []
    for r in W.itertuples():
        t = lastseen.get((r.exchange, r.coin)); keep.append(t is None or r.ts < t)                                             # wallet seen before any listing notice
    W = W[keep]; parts.append(pd.DataFrame(dict(exchange=W.exchange, ts=W.ts, kind="wallet_added", subkind="api_wallet", ticker=W.ticker, coin=W.coin, markets="", title=W.title, url=W.url, source="shrimp_notice", ts_site=pd.NaT, ts_relay=W.ts, relay="shrimp_notice",
                                               relay_url=W.url, trade_start=None, flags=[["api_only"] for _ in range(len(W))], n_coins=1, followups=[[] for _ in range(len(W))], is_first=True)))
    E = pd.concat(parts, ignore_index=True).sort_values(["ts", "exchange", "coin"]).reset_index(drop=True)
    # API stamps near the event
    Ag = {k: g for k, g in A.groupby(["exchange", "coin"])}; ml, wa = [], []
    for r in E.itertuples():
        g = Ag.get((r.exchange, r.coin)); a = b = pd.NaT
        if g is not None and r.kind in ("new_spot", "new_pair", "roadmap", "wallet_added"):
            q = g[(g["sub"] == "market_live") & (g.ts > r.ts - H("2D")) & (g.ts < r.ts + H("20D"))].ts; a = q.min() if len(q) else pd.NaT
            q = g[(g["sub"] == "wallet_added") & (g.ts > r.ts - H("60D")) & (g.ts < r.ts + H("20D"))].ts; b = q.min() if len(q) else pd.NaT
        ml.append(a); wa.append(b)
    E["ts_market_live"], E["ts_wallet"] = ml, wa
    E["ts"] = E.ts.dt.floor("s"); E["trade_start"] = pd.to_datetime(E.trade_start)
    E["lag_relay_s"] = (E.ts_relay - E.ts_site).dt.total_seconds()
    fl = []
    for r in E.itertuples():
        f = list(r.flags)
        if pd.notna(r.ts_market_live) and r.ts_market_live < r.ts - H("60s") and r.kind == "new_spot": f.append("market_live_before_stamp")
        if r.exchange == "Binance" and r.kind == "new_spot" and pd.notna(r.trade_start) and r.trade_start <= r.ts: f.append("trade_start_before_stamp")
        if r.subkind == "postponed": f.append("postponed")
        if r.kind in ("new_spot", "new_pair") and r.exchange != "Binance":                                    # candles older than the stamp in the very market that is announced
            q = FD.get((r.exchange, r.coin), {}); ms = [x for x in r.markets.split(",") if x in q] if r.exchange != "Coinbase" else list(q)
            if ms and max(q[x] for x in ms) < r.ts.normalize(): f.append("relisted" if (r.exchange, r.coin, r.ts.year) == ("Coinbase", "XRP", 2023) else "traded_before_stamp")   # XRP had been taken off in 2021
        if "edited" in f and any(b != r.source and abs((a - r.ts).total_seconds()) <= 180 for a, b, *_ in r.followups): f.remove("edited"); f.append("edited_but_confirmed")
        fl.append(";".join(dict.fromkeys(f)))
    E["flags"] = fl; E["n_followups"] = E.followups.str.len()
    c = [CL.classify(x) for x in E.coin]; E["halal"] = [x[0] for x in c]; E["category"] = [x[1] for x in c]; E["class_reason"] = [x[2] for x in c]
    E["event_id"] = [f"{x.upper()}_{t:%Y%m%dT%H%M%S}_{c}" + ("" if k in ("new_spot",) else "_" + {"futures": "FUT", "delisting": "DEL", "new_pair": "PAIR", "roadmap": "ROAD", "wallet_added": "WAL"}[k]) for x, t, c, k in zip(E.exchange, E.ts, E.coin, E.kind)]
    dup = E.event_id.duplicated(); E = E[~dup].reset_index(drop=True)
    first_cols = ["event_id", "ts", "exchange", "coin", "ticker", "kind", "subkind", "is_first", "markets", "halal", "category", "title", "url", "source", "ts_site", "ts_relay", "relay", "lag_relay_s", "relay_url", "trade_start", "ts_market_live", "ts_wallet", "n_coins", "n_followups", "flags", "class_reason", "followups"]
    return E[first_cols], int(dup.sum())


if __name__ == "__main__":
    E, d = build(); (D / "_sealed").mkdir(exist_ok=True)
    E[E.ts < CUT].to_pickle(D / "events_all.pkl"); E[E.ts >= CUT].to_pickle(D / "_sealed" / "events_all.pkl"); print("rows", len(E), "design", (E.ts < CUT).sum(), "sealed", (E.ts >= CUT).sum(), "duplicate ids dropped", d)
    T = E.drop_duplicates("coin")[["coin", "halal", "category", "class_reason"]].copy(); T["source"] = [CL.classify(c)[3] for c in T.coin]
    tk = E.groupby("coin").apply(lambda g: " ".join(sorted({f"{a}:{b}" for a, b in zip(g.exchange, g.ticker)})), include_groups=False); T["tickers"] = T.coin.map(tk); T.columns = ["coin", "allowed", "category", "reason", "source", "tickers"]
    T = T.sort_values(["allowed", "category", "coin"], ascending=[False, True, True])
    if not (D / "classification.csv").exists() or True: T.to_csv(D / "classification.csv", index=False); T.to_csv(pathlib.Path(__file__).resolve().parent / "classification.csv", index=False)
    print("coins", len(T), "allowed", int(T.allowed.sum()), "unknown", int((T.category == "unknown").sum()))
    P = E[E.ts < CUT]; print(P.groupby(["exchange", "kind", "subkind"]).agg(n=("coin", "size"), halal=("halal", "sum")).to_string())
