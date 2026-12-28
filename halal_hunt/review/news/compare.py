"""REVIEW news, part 4. Design against sealed: how many events, how many orders, fills, average and median trade, and how much of the move is gone when the rule may buy."""
from base import *
pd.set_option("display.width", 300, "display.max_columns", 40); P, SP, KD = [], [], []
for root, span in ((DR, DSPAN), (SR, SPAN)):
    E, O1, O2 = orders(root); D = S.run(O2, root=root, fill=1, **span)[1].set_index("event_id"); ids = {o["id"]: o for o in O2}
    leg1 = (E.exchange == "Binance") & (E.kind == "new_spot") & ~E.stamp_late; leg2 = E.exchange.isin(["Coinbase", "Upbit", "Bithumb"]) & ((E.kind == "new_spot") | ((E.kind == "new_pair") & (E.subkind == "krw_market"))) & ~E.stamp_late & (E.quote == "USD"); full = pd.read_pickle(root / "events.pkl")
    f1 = full[(full.exchange == "Binance") & (full.kind == "new_spot") & full.halal]; print("allowed first listings on Binance", len(f1), "usable", int(f1.usable.sum()), "| no earlier market", int((f1.venue == "").sum()), "| traded before stamp", int(f1["flags"].astype(str).str.contains("traded_before").sum()))
    for l, k in ((1, leg1), (2, leg2)):
        for e in E[k & (E.ts >= span["start"])].to_dict("records"):
            tp = S.Tape(e["event_id"], root); s = e["ts"].value // 60_000_000_000; a = s - 1; m0 = S.first_full_minute(e["ts"]); p0 = tp.close(a); v = tp.at(m0); w = (tp.t > a) & (tp.t <= s + 60)
            if p0 is None or not w.any(): continue
            pk = tp.c[w].max() / p0 - 1; pk5 = tp.c[(tp.t > a) & (tp.t <= s + 5)]; d = D.loc[e["event_id"]] if e["event_id"] in D.index else None; xv = tp.at(m0 + 60)
            P.append(dict(leg=l, year=e["ts"].year, id=e["event_id"], traded=d is not None and d.spent > 0, order=e["event_id"] in ids, before=100 * (tp.close(m0 - 1) / p0 - 1), entry=100 * (v[0] / p0 - 1) if v else np.nan, peak60=100 * pk, gone=(v[0] / p0 - 1) / pk if v and pk > .03 else np.nan, after60=100 * (tp.close(m0 + 60) / v[0] - 1) if v else np.nan, usd=v[2] if v else 0., usual=e["pre_usd_24h"] / 1440, ret=100 * d.ret if d is not None else np.nan, filled=d.spent / d.asked if d is not None else np.nan, asked=d.asked if d is not None else np.nan, spent=d.spent if d is not None else np.nan, pnl=d.pnl if d is not None else np.nan))
            f = root / "sec" / f"{e['event_id']}.npz"
            if f.exists():
                z = np.load(f); t = z["t"].astype(np.int64); a_ = z["a"]; ts = e["ts"].value / 1e9; b = t < ts - 120
                if not b.any(): continue
                q0 = a_[b][-1, 3]; h = (t >= ts - 120) & (t < ts + 300)
                if not h.any(): continue
                pk = a_[h, 1].max() / q0 - 1
                if pk < .05: continue
                g = lambda s_: t[h & (a_[:, 1] >= q0 * (1 + s_ * pk))][0] - ts; SP.append(dict(leg=l, year=e["ts"].year, peak5=100 * pk, half=g(.5), most=g(.8), done60=(a_[t < ts + 60][-1, 3] / q0 - 1) / pk))
P = pd.DataFrame(P); P["period"] = np.where(P.year >= 2025, "sealed 2025-26", np.where(P.year == 2021, "design 2021", "design other")); P.to_pickle(TMP / "compare.pkl")
yrs = lambda x: {"design 2021": 1, "sealed 2025-26": 725 / 365.25}.get(x, 6)
for l in (1, 2):
    print(f"=== leg {l}, by year"); G = P[P.leg == l].groupby("year"); print(pd.DataFrame(dict(candidates=G.size(), orders=G.order.sum(), traded=G.traded.sum(), move_at_order=G.before.median(), entry_move=G.entry.median(), peak60=G.peak60.median(), gone=G.gone.median(), next60_mean=G.after60.mean(), next60_med=G.after60.median(), fill_minute_usd=G.usd.median(), filled=G.filled.mean(), avg=G.ret.mean(), med=G.ret.median(), win=G.ret.apply(lambda x: (x.dropna() > 0).mean()), pnl=G.pnl.sum())).round(2).to_string())
print("=== both legs, traded orders"); Q = P[P.traded]
for nm, k in (("design 2018-24", Q.year < 2025), ("  of it 2021", Q.year == 2021), ("  of it 2022-24", Q.year.between(2022, 2024)), ("sealed 2025-26", Q.year >= 2025)):
    q = Q[k]; print(f"{nm:18s} trades {len(q):3d} filled {q.filled.mean():.3f} money put in / money asked {q.spent.sum() / q.asked.sum():.3f} avg {q.ret.mean():.2f} median {q.ret.median():.2f} win {(q.ret > 0).mean():.2f} dollar-weighted {100 * q.pnl.sum() / q.spent.sum():.2f} | leg1 n {int((q.leg == 1).sum())} avg {q.ret[q.leg == 1].mean():.2f} med {q.ret[q.leg == 1].median():.2f} | leg2 n {int((q.leg == 2).sum())} avg {q.ret[q.leg == 2].mean():.2f} med {q.ret[q.leg == 2].median():.2f} win {(q.ret[q.leg == 2] > 0).mean():.2f}")
SP = pd.DataFrame(SP); G = SP.groupby("year"); print("=== seconds from the stamp until 50% / 80% of the peak of the first five minutes (Binance second bars, moves of 5% or more)"); print(pd.DataFrame(dict(n=G.size(), peak5=G.peak5.median(), half=G.half.median(), most=G.most.median(), done60=G.done60.median())).round(2).to_string())
