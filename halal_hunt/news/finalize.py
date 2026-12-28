"""Joins events, bar statistics, the same-coin check and the new-coin/seconds files -> events.pkl + events.csv (design) and _sealed/events.pkl. Prints counts only; for the sealed part only row counts.
usable = allowed coin, traded at least 60 of the 1440 minutes before the stamp on the chosen venue, bars reach the fill minute, right coin, stamp not after the start of trading, not a mere renaming."""
import json, pathlib, sys
import numpy as np, pandas as pd
import lib as L
D = L.ROOT; CUT = L.DESIGN_END; BAD = "traded_before_stamp|renamed_coin|postponed"


def join(sealed):
    r = D / "_sealed" if sealed else D; E = pd.read_pickle(r / "events_all.pkl"); M = pd.read_pickle(r / "bars_meta.pkl").drop_duplicates("event_id", keep="last"); E = E.merge(M, on="event_id", how="left"); E["venue"] = E.venue.fillna("")
    if (r / "samecoin.pkl").exists(): E = E.merge(pd.read_pickle(r / "samecoin.pkl"), on="event_id", how="left")
    if (r / "newcoin_meta.pkl").exists(): E = E.merge(pd.read_pickle(r / "newcoin_meta.pkl"), on="event_id", how="left")
    F = pd.read_csv(D / "raw" / "binance_first_trade.csv", parse_dates=["first_trade"]).groupby("coin").first_trade.min(); ex = lambda d, i: (r / d / f"{i}.npz").exists()
    E["has_newcoin"] = [ex("newcoin", i) for i in E.event_id]; E["has_seconds"] = [ex("sec", i) for i in E.event_id]; fl = []
    for e in E.itertuples():
        f = [x for x in e._asdict()["flags"].split(";") if x]; f = [x for x in f if x != "trade_start_before_stamp"]
        if e.exchange == "Binance" and e.kind == "new_spot" and e.is_first and e.coin in F.index and e.coin not in ("BTT", "XEC", "BCH", "AGIX", "LUNA") and F[e.coin] < e.ts - pd.Timedelta("60s"): f.append("traded_before_stamp")
        fl.append(";".join(dict.fromkeys(f)))
    E["flags"] = fl; E["fill_minute"] = [L.first_fill_minute(t) for t in E.ts]; E["window_cut"] = (~pd.Series(sealed, index=E.index)) & (E.ts + pd.Timedelta("10D") > CUT)
    wrong = (E.same_ratio.notna() & ~E.same_ratio.between(.8, 1.25) & ~E.same_ratio.between(950, 1050)) if "same_ratio" in E else pd.Series(False, index=E.index)
    E["stamp_late"] = E.source == "coinnesskr"                                                             # news desk, 1-3 minutes and more behind the notice; all other sources are the site itself or bots within seconds
    E["wrong_coin"] = wrong; E["usable"] = E.halal & (E.venue != "") & (E.pre_min_24h >= 60) & (E.last_bar > E.fill_minute) & ~E["flags"].str.contains(BAD) & ~E.wrong_coin
    E = E.sort_values(["ts", "exchange", "coin"]).reset_index(drop=True); last = {}; h = []
    for e in E.itertuples(): p = last.get(e.coin); h.append(np.nan if p is None else (e.ts - p).total_seconds() / 3600); last[e.coin] = e.ts
    E["prev_event_h"] = h; E.to_pickle(r / "events.pkl"); E.drop(columns=["followups", "class_reason"]).to_csv(r / "events.csv", index=False); return E


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    for s in (False, True):
        if s and not (D / "_sealed" / "bars_meta.pkl").exists(): continue
        E = join(s); U = E[E.usable]; print("==== SEALED (row counts only)" if s else "==== DESIGN", "events", len(E), "allowed", int(E.halal.sum()), "with a market before", int((E.halal & (E.venue != "")).sum()), "usable", len(U), "coins", U.coin.nunique())
        U = U.assign(k=np.where((U.kind == "new_pair") & U.subkind.isin(["krw_market"]), "new_pair_krw", U.kind)); t = U.groupby(["exchange", "k", U.ts.dt.year]).size().unstack(fill_value=0); t["all"] = t.sum(axis=1); print(pd.concat([t, t.sum().to_frame(("all", "all")).T]).to_string())
        print("venues", U.venue.value_counts().to_dict(), "| BTC-quoted", int((U.quote == "BTC").sum()), "| approx volume", int(U.approx_qv.astype(bool).sum()), "| seconds", int(U.has_seconds.sum()), "| new-coin files", int(E.has_newcoin.sum()))
        X = E[E.halal & ~E.usable]; print("not usable because:", {"no earlier market found": int((X.venue == "").sum()), "traded <60 of the last 1440 minutes": int(((X.venue != "") & (X.pre_min_24h < 60)).sum()), "stamp after trading start": int(X["flags"].str.contains("traded_before").sum()), "renamed": int(X["flags"].str.contains("renamed").sum()), "wrong coin": int(X.wrong_coin.sum())})
