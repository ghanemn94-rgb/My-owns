"""REVIEW news, part 2. Each trade of N2 (one-minute fill) held against the raw prints: same minute average and volume as the stored bars? when did the price react to the stamp? what did the buy minute look like? is one odd print making the trade?"""
from base import *
E, O1, O2 = orders(SR); X = E.set_index("event_id"); D = pd.read_pickle(TMP / "N2_f1.pkl").set_index("event_id").sort_values("pnl"); R = []
D5 = S.run(O2, root=SR, fill=5, **SPAN)[1].set_index("event_id")
for i in D.index:
    e, d = X.loc[i], D.loc[i]; f = TMP / "tapes" / f"{i}.npz"; ts = e.ts.value // 1000; m0 = d.m0.value // 1000; tp = S.Tape(i, SR); row = dict(event=i, venue=e.venue, pnl=d.pnl, ret=100 * d.ret, spent=d.spent)
    k = int(m0 // 60_000_000); v = tp.at(k); row.update(bar_vwap=v[0], bar_usd=v[2])
    # stored bars: price before stamp, move in entry minute
    s0 = int(ts // 60_000_000); g = lambda a, b: tp.qv[(tp.t >= a) & (tp.t < b)].sum(); row["usual_usd_min"] = g(s0 - 1440, s0) / 1440
    if f.exists():
        z = np.load(f); t, p, q, buy = z["t"], z["p"], z["q"], z["buy"]; w = lambda a, b: (t >= a) & (t < b); M = w(m0, m0 + 60_000_000)
        row["tape_vwap_diff_%"] = 100 * ((p[M] * q[M]).sum() / q[M].sum() / v[0] - 1); row["tape_usd_ratio"] = (p[M] * q[M]).sum() / v[2]
        pre = w(ts - 60_000_000, ts); p0 = p[t < ts][-1]; h = t[(t >= ts - 120_000_000) & (p >= p0 * 1.03) & (t < m0)]; row["first+3%_s"] = (h[0] - ts) / 1e6 if len(h) else np.nan; row["move_60s_before_%"] = 100 * (p0 / p[t < ts - 60_000_000][-1] - 1); row["move_10m_before_%"] = 100 * (p0 / p[t < ts - 600_000_000][-1] - 1)
        row["move_to_entry_%"] = 100 * (p[t < m0][-1] / p0 - 1); row["min_range_%"] = 100 * (p[M].max() / p[M].min() - 1); row["prints"] = int(M.sum()); row["biggest_print_%vol"] = 100 * (p[M] * q[M]).max() / (p[M] * q[M]).sum(); row["taker_buy_usd"] = (p * q)[M & buy].sum()
        # exit: tape average over the sale minutes against prices of the 5 minutes before and after
        a, b = d.decided.value // 1000, d["last"].value // 1000; Y = w(a, b); xv = (p * q)[Y].sum() / q[Y].sum(); row["exit_tape"] = xv / (d.got / (1 - .002) / (d.spent / 1.002 / d.avg_in)); Z = w(a - 300_000_000, a); row["exit_vs_5m_before_%"] = 100 * (xv / ((p * q)[Z].sum() / q[Z].sum()) - 1)
    else: x = tp.close(s0 - 1); row["move_to_entry_%"] = 100 * (tp.close(k - 1) / x - 1)
    row["pnl_f5"] = D5.pnl[i]; row["ret_f5"] = 100 * D5.ret[i]; row["fill_f5"] = D5.spent[i] / D5.asked[i]; R.append(row)
R = pd.DataFrame(R); R.to_pickle(TMP / "check34.pkl"); pd.set_option("display.width", 330, "display.max_columns", 60, "display.max_colwidth", 34); num = R.columns[2:]; print(R[R.columns[:17]].round(3).to_string()); print(R[["event"] + list(R.columns[17:])].round(3).to_string())
