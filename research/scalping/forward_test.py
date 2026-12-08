"""Score the frozen top candidates on data that did not exist when they were chosen.

  python forward_test.py freeze 2026-12-08          (once: fixes the candidates and the start date)
  python forward_test.py CACHE_CRYPTO CACHE_YAHOO [--since DATE] [--json OUT]

Nothing is fitted here. Parameters and filters are read from results/frozen_candidates.json,
which `freeze` copies once from results/top_candidates.json and never overwrites, so re-running
the backtests later cannot change what is under test. Cost assumptions come from the run_* modules.
For each candidate the base rule and its proposed change are simulated over the full history
(indicators need the past), and only days on or after --since are scored.

The test has a fixed length, set before it starts: 365 days for the crypto rules and 252 sessions
for the stock rules, counted from --since. It is judged ONCE, on the run that first covers the
whole length; later days are ignored. Every earlier run is marked "interim" and gives no verdict,
because a rule with no edge that is checked every month or week shows a "pass" at some point
far more often than the 5% the test allows.

  PASS (final run only) = changed rule's average daily net return above zero with t >= 1.65 and
  not below the base rule's; for the stock rules also a positive average on the days the stocks
  fell from open to close.

A pass means the rule made money on fresh data. It does not mean it earns 0.2% a day.
The BTC dip-buy proposal (resting limit orders at a 0% maker fee) cannot be scored from bars,
because bars do not show whether a resting order would have filled; only its base rule is scored.

Refresh the caches first: prep_data.py rebuilds the crypto cache from new Binance kline files and
merges the latest Yahoo 1-minute / 5-minute stock bars into the hold-out cache.
"""
import json
import os
import sys

import numpy as np

import analyze_top as at
import run_crypto as rc
import run_stocks as rs
import strategies_crypto as sc
import strategies_stocks as ss
from engine import daily_mtm, simulate, stats

FROZEN = "results/frozen_candidates.json"
T_PASS = 1.65
LENGTH = {"crypto": 365, "stocks": 252}  # fixed test length, in scored days


def score(daily, n_trades):
    if len(daily) == 0:
        return dict(days=0, trades=0, mean_daily=0.0, t=0.0, mdd=0.0)
    s = stats(daily)
    return dict(days=s["days"], trades=int(n_trades), mean_daily=s["mean_daily"], t=s["t"], mdd=s["mdd"])


def verdict(base, imp, d_base, d_imp, length, down=None):
    """Paired difference, test status and (on the final run only) the verdict."""
    out = dict(planned_days=length, final=bool(imp["days"] >= length))
    if d_imp is None:  # the proposed change cannot be scored from bars
        return dict(out, passed=None)
    diff = d_imp - d_base
    sd = diff.std(ddof=1) if len(diff) > 1 else 0.0
    out.update(diff_mean_daily=float(diff.mean()) if len(diff) else 0.0,
               diff_t=float(diff.mean() / sd * np.sqrt(len(diff))) if sd > 0 else 0.0)
    ok = imp["mean_daily"] > 0 and imp["t"] >= T_PASS and imp["mean_daily"] >= base["mean_daily"]
    if down is not None:
        out["down_day_mean"] = float(d_imp[down].mean()) if down.any() else 0.0
        out["down_days"] = int(down.sum())
        ok = ok and out["down_day_mean"] > 0
    out["passed"] = bool(ok) if out["final"] else None
    return out


def crypto(cache, top, since):
    out = {}
    for market in ("PAXG", "BTC"):
        m, cfg = rc.load(market, cache), rc.CFG[market]
        first = int((np.datetime64(since, "s").astype(np.int64) - m.ts[0]) // 86400)
        if first >= m.n_days:
            print(f"[{market}] no data on or after {since} in the cache yet")
            continue
        last = min(first + LENGTH["crypto"], m.n_days)  # days beyond the fixed length are not scored
        for name, info in top["crypto"][market].items():
            fn = {**sc.STRATEGIES, **sc.PAXG_ONLY}[name][0]
            menu = at.WEEKEND_FILTERS if name.startswith("Weekend") else at.CRYPTO_FILTERS
            p = info["params"]
            sp = fn(m, **p)
            kind = info["proposal"]  # "filter", "bnb_fee" or "maker_orders" (see analyze_top.crypto_part)
            res, series = {}, {}
            for tag in ("base", "improved"):
                if tag == "improved" and kind == "maker_orders":
                    continue
                entry = sp["entry"] & menu[info["best_in_sample"]](m, p) if (tag == "improved" and kind == "filter") else sp["entry"]
                fee = 0.00075 if (tag == "improved" and kind == "bnb_fee") else cfg["fee"]
                tr = simulate(m.o, m.h, m.l, m.c, entry, sp["stop"], sp["target"], sp["max_hold"], sp["exit"], sp["last_bar"], sp["next_ok"])
                cost = fee + cfg["slip"](m.ts[tr["ent"]])
                daily = daily_mtm(tr, cost, cost, m.day_close, m.day, m.n_days)[first:last]
                series[tag] = daily
                xd = m.day[tr["ext"]]
                res[tag] = score(daily, ((xd >= first) & (xd < last)).sum())
            res["improvement"] = {"filter": info["best_in_sample"], "bnb_fee": "fees paid in BNB (0.075% per side)",
                                  "maker_orders": "resting limit orders on BTC/FDUSD: needs real orders, not scored here"}[kind]
            res.update(verdict(res["base"], res.get("improved", res["base"]), series["base"], series.get("improved"), LENGTH["crypto"]))
            out[f"{market}: {name}"] = res
    return out


def stocks(ycache, top, since):
    fsyms, fdays, elig, _, _ = at.load_fresh(ycache)
    mask = elig & (fdays >= since)
    if not mask.any():
        print(f"[STOCKS] no eligible sessions on or after {since} in the cache yet")
        return {}
    mask &= np.cumsum(mask) <= LENGTH["stocks"]  # sessions beyond the fixed length are not scored
    oc = np.mean([fsyms[n].dclose / fsyms[n].dopen - 1 for n in rs.UNIVERSE], axis=0)
    menu = at.stock_menu(fsyms, fsyms["SPY"])
    out = {}
    for name, info in top["stocks"]["improvements"].items():
        c = rs.candidates(fsyms, fsyms["SPY"], ss.STRATEGIES[name][0], info["params"])
        res, series = {}, {}
        for tag in ("base", "improved"):
            cc = c[menu[info["best_in_sample"]](c, rs.UNIVERSE)] if (tag == "improved" and len(c)) else c
            daily, r, kept = rs.portfolio(cc, len(fdays))
            n = np.isin(kept[:, 0].astype(int), np.flatnonzero(mask)).sum() if len(kept) else 0
            series[tag] = daily[mask]
            res[tag] = score(daily[mask], n)
        res["improvement"] = info["best_in_sample"]
        res.update(verdict(res["base"], res["improved"], series["base"], series["improved"], LENGTH["stocks"], down=oc[mask] < 0))
        out[f"STOCKS: {name}"] = res
    return out


def freeze(start):
    """Copy the candidates, their parameters and their proposed changes to FROZEN, once."""
    if os.path.exists(FROZEN):
        sys.exit(f"{FROZEN} already exists: the candidates under test are frozen and are not replaced")
    np.datetime64(start, "D")  # must be a date
    top = json.load(open("results/top_candidates.json"))
    keep = dict(frozen_on=start,
                crypto={mk: {name: {k: info[k] for k in ("params", "best_in_sample", "proposal")} for name, info in v.items()}
                        for mk, v in top["crypto"].items() if mk in ("PAXG", "BTC")},
                stocks=dict(improvements={name: {k: info[k] for k in ("params", "best_in_sample")}
                                          for name, info in top["stocks"]["improvements"].items()}))
    json.dump(keep, open(FROZEN, "w"), indent=1)
    print("saved", FROZEN)


if __name__ == "__main__":
    if sys.argv[1:2] == ["freeze"]:
        freeze(sys.argv[2])
        sys.exit(0)
    ccache, ycache = sys.argv[1:3]
    top = json.load(open(FROZEN))
    since = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else top["frozen_on"]
    res = {**crypto(ccache, top, since), **stocks(ycache, top, since)}
    print(f"Frozen candidates scored on days from {since}; fixed length {LENGTH['crypto']} days (crypto) / {LENGTH['stocks']} sessions (stocks), "
          f"judged once on the final run (PASS = changed rule's mean > 0, t >= {T_PASS}, not below base; stocks also > 0 on down-market days)")
    for k, v in res.items():
        b, i = v["base"], v.get("improved")
        days = (i or b)["days"]
        status = ("FINAL: " + ("PASS" if v["passed"] else "not passed")) if (v["final"] and v["passed"] is not None) else \
                 ("FINAL: base rule only, no verdict" if v["final"] else f"interim ({days} of {v['planned_days']} {'sessions' if k.startswith('STOCKS') else 'days'}): no verdict")
        line = "%-46s base %+.4f%%/d (t %5.2f, %3d trades, mdd %5.1f%%)" % (k, b["mean_daily"] * 100, b["t"], b["trades"], b["mdd"] * 100)
        if i is not None:
            line += " | changed %+.4f%%/d (t %5.2f, %3d trades, mdd %5.1f%%) | diff %+.4f%%/d (t %5.2f)" % (
                i["mean_daily"] * 100, i["t"], i["trades"], i["mdd"] * 100, v["diff_mean_daily"] * 100, v["diff_t"])
        if "down_day_mean" in v:
            line += " | down-market days (%d) %+.4f%%/d" % (v["down_days"], v["down_day_mean"] * 100)
        print(line + " | " + status)
        print("    proposed change: %s" % v["improvement"])
    if "--json" in sys.argv:
        json.dump(dict(since=since, length=LENGTH, results=res), open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1, default=float)
