"""Fills that land on a minute with no trade.

  python stale_fills.py CACHE_DIR OUT_JSON

A 1-minute bar with zero volume carries the last price forward, so a market order "filled" on it would
really have been filled at the next trade. Every selected strategy is simulated again and its market
orders that land on such a minute (entries, signal exits and time exits) are re-priced at the open of
the next minute that traded, and 5 and 10 basis points worse than that. Stops and targets are resting
orders at their own price and are left alone. The daily marks stay at the recorded closes.
"""
import json
import sys

import numpy as np

import run_crypto as rc
import strategies_crypto as sc
from engine import daily_mtm, simulate

WORSE = (0.0, 0.0005, 0.0010)  # extra cost per re-priced fill, as a fraction of price


def market(sym, cache, res):
    m, cfg = rc.load(sym, cache), rc.CFG[sym]
    v = m.v
    nxt = np.where(v > 0, np.arange(len(v)), len(v) + 1)
    nxt = np.minimum(np.minimum.accumulate(nxt[::-1])[::-1], len(v) - 1)  # index of the next minute that traded
    sl = slice(m.split_day, m.n_days)
    rows = []
    for r in res["results"]:
        fn = {**sc.STRATEGIES, **sc.PAXG_ONLY}[r["name"]][0]
        sp = fn(m, **r["chosen"])
        tr = simulate(m.o, m.h, m.l, m.c, sp["entry"], sp["stop"], sp["target"], sp["max_hold"], sp["exit"], sp["last_bar"], sp["next_ok"])
        cost = cfg["fee"] + cfg["slip"](m.ts[tr["ent"]])
        base = float(daily_mtm(tr, cost, cost, m.day_close, m.day, m.n_days)[sl].mean())
        assert abs(base - r["oos"]["mean_daily"]) < 1e-12, r["name"]  # same trades as the stored result
        oos = m.day[tr["ext"]] >= m.split_day
        se = v[tr["ent"]] == 0
        sx = (v[tr["ext"]] == 0) & (tr["reason"] >= 2)
        out = []
        for w in WORSE:
            t2 = dict(tr)
            t2["epx"] = np.where(se, m.o[nxt[tr["ent"]]] * (1 + w), tr["epx"])
            t2["xpx"] = np.where(sx, m.o[nxt[tr["ext"]]] * (1 - w), tr["xpx"])
            out.append(float(daily_mtm(t2, cost, cost, m.day_close, m.day, m.n_days)[sl].mean()))
        rows.append(dict(name=r["name"], oos_trades=int(oos.sum()), stale_entries=int((se & oos).sum()), stale_exits=int((sx & oos).sum()),
                         base=base, next_traded=out[0], worse_5bp=out[1], worse_10bp=out[2]))
    big = max(rows, key=lambda x: abs(x["worse_10bp"] - x["base"]))
    out = dict(zero_volume_minutes=float((v[m.day >= m.split_day] == 0).mean()), strategies=len(rows),
               stale_fills=int(sum(x["stale_entries"] + x["stale_exits"] for x in rows)), fills=int(2 * sum(x["oos_trades"] for x in rows)),
               sign_changes=int(sum((x["base"] > 0) != (x[k] > 0) for x in rows for k in ("next_traded", "worse_5bp", "worse_10bp"))),
               above_zero={k: int(sum(x[k] > 0 for x in rows)) for k in ("base", "next_traded", "worse_5bp", "worse_10bp")},
               largest_move=dict(name=big["name"], base=big["base"], worse_10bp=big["worse_10bp"]), rows=rows)
    print("[%s] zero-volume minutes out-of-sample %.2f%%; %d of %d out-of-sample fills land on one; sign changes %d; above zero %s; "
          "largest move %s %+.4f%% -> %+.4f%% a day" % (sym, out["zero_volume_minutes"] * 100, out["stale_fills"], out["fills"], out["sign_changes"],
                                                      out["above_zero"], big["name"], big["base"] * 100, big["worse_10bp"] * 100))
    return out


if __name__ == "__main__":
    cache, dst = sys.argv[1], sys.argv[2]
    res = {sym: market(sym, cache, json.load(open(f"results/{sym.lower()}.json"))) for sym in ("PAXG", "BTC")}
    json.dump(res, open(dst, "w"), indent=1)
