"""AUDIT: site stamp of each N1 event against EVERY mirror post of the same announcement; which minute does the market react in?"""
import sys, pathlib, re; H = pathlib.Path(__file__).resolve().parent; sys.path[:0] = [str(H), str(H.parent)]
import numpy as np, pandas as pd, mysim as S, parse_tg as TG, parse_binance as PB
R = TG.all_rows(); R = R[(R.ts < "2025") & (R.exchange == "Binance") & (R.kind == "mirror")]; E = S.events(); B = E[(E.exchange == "Binance") & (E.kind == "new_spot") & (E.ts >= "2018")]
norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())[:60]; R = R.assign(n=R.title.map(norm)); rows = []
for e in B.to_dict("records"):
    code = e["url"].rsplit("/", 1)[-1]; m = R[((R.code == code) | (R.n == norm(e["title"]))) & (abs(R.ts - e["ts"]) < pd.Timedelta("1D"))].sort_values("ts")
    tp = S.Tape(e["event_id"]); s = pd.Timestamp(e["ts"]).as_unit("ns").value // (60 * 10 ** 9); base = max(tp.qv[(tp.t >= s - 1440) & (tp.t < s)].sum() / 1440, 1.0); p0 = tp.close(s - 1); react = None
    for k in range(0, 16):                                                                          # first minute with a price move of 2% and 10 times the usual volume
        if abs(tp.close(s + k) / p0 - 1) > .02 and tp.qv[tp.t == s + k].sum() > 10 * base: react = k; break
    rows.append(dict(coin=e["coin"], ts=e["ts"], react_after_s=None if react is None else round((s + react) * 60 - pd.Timestamp(e["ts"]).as_unit("ns").value / 1e9), first_fill_s=round(S.first_full_minute(e["ts"]) * 60 - pd.Timestamp(e["ts"]).as_unit("ns").value / 1e9), mirrors=" ".join(f"{c[:8]}:{(t - e['ts']).total_seconds():.0f}" for c, t in zip(m.ch, m.ts))))
D = pd.DataFrame(rows); pd.set_option("display.width", 200, "display.max_colwidth", 110, "display.max_rows", 100); print(D.to_string())
D["early"] = D.react_after_s.astype(float) >= D.first_fill_s.astype(float); print("events where the market had not reacted before the first buy minute began:", int(D.early.sum()), "of", len(D), D[D.early].coin.tolist()); D.to_pickle("/tmp/claude-0/s/746854440310/scratchpad/audit-N/react.pkl")
