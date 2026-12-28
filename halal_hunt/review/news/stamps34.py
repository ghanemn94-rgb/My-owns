"""REVIEW news, part 2. True public time: the exchange's own time printed inside the shrimp_notice post, against the stamp used and against the second in which the price first jumped (raw prints)."""
from base import *; import re
sh = {}
for l in open(DR / "raw/tg/shrimp_notice.jsonl"):
    j = json.loads(l); u = j.get("url") or j.get("id") or j.get("post"); sh[str(u).split("/")[-1]] = j
E, O1, O2 = orders(SR); X = E.set_index("event_id"); D = pd.read_pickle(TMP / "N2_f1.pkl").set_index("event_id"); R = []
for o in O2:
    i = o["id"]; e = X.loc[i]; ts = e.ts.value // 1000; ex = None
    ids = [f[-1].split("/")[-1] for f in e.followups if f[1] == "shrimp_notice"] + ([e.url.split("/")[-1]] if "shrimp_notice" in e.url else [])
    for k in ids:
        m = re.search(r"(20\d\d-\d\d-\d\d \d\d:\d\d:\d\d)", json.dumps(sh.get(k, {}), ensure_ascii=False).split('"text"')[-1])
        if m: ex = pd.Timestamp(m[1]) - pd.Timedelta("9h"); break
    f = TMP / "tapes" / f"{i}.npz"; row = dict(event=i, leg=o["leg"], stamp=str(e.ts)[5:19], exchange_time=str(ex)[5:19] if ex is not None else None, pnl=round(D.pnl[i]))
    if f.exists():
        z = np.load(f); t, p = z["t"], z["p"]; q = z["p"] * z["q"]; b = (t >= ts - 300_000_000) & (t < ts - 180_000_000); base_p = p[t < ts - 180_000_000][-1]; w = (t >= ts - 180_000_000) & (t < ts + 120_000_000)
        for th in (1.03, 1.05): h = t[w & (p >= base_p * th)]; row[f"first+{round(100*(th-1))}%"] = (h[0] - ts) / 1e6 if len(h) else np.nan
        last = lambda s: p[t < ts + s * 1_000_000][-1]; pk = p[w].max() / base_p - 1
        row["at_stamp%"] = 100 * (last(0) / base_p - 1); row["+5s"] = 100 * (last(5) / base_p - 1); row["+15s"] = 100 * (last(15) / base_p - 1); row["+60s"] = 100 * (last(60) / base_p - 1); row["peak-3..+2m%"] = 100 * pk; row["entry_vwap%"] = 100 * (D.avg_in[i] / base_p - 1); row["done_before_entry"] = (D.avg_in[i] / base_p - 1) / pk
    R.append(row)
R = pd.DataFrame(R); pd.set_option("display.width", 250, "display.max_columns", 40); print(R.round(2).to_string()); R.to_pickle(TMP / "stamps34.pkl")
for l in (1, 2): q = R[R.leg == l]; print("leg", l, "median seconds of first +3% against the stamp", q["first+3%"].median(), "| jumped before the stamp:", int((q["first+3%"] < 0).sum()), "of", int(q["first+3%"].notna().sum()), "| median share of the first 2-minute peak already gone at the average buy", round(q.done_before_entry.median(), 2))
