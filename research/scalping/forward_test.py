"""Score the frozen top candidates on data that did not exist when they were chosen.

  python forward_test.py freeze 2026-12-08          (once: fixes the candidates and the start date)
  python forward_test.py CACHE_CRYPTO CACHE_YAHOO [--json OUT]
  python forward_test.py CACHE_CRYPTO CACHE_YAHOO --since DATE          (a look at another window: figures, no verdict)
  python forward_test.py CACHE_CRYPTO CACHE_YAHOO --universe ADBE,CL,...  (the frozen stock rules on other stocks: no verdict)

Nothing is fitted here. Parameters and filters are read from results/frozen_candidates.json,
which `freeze` copies once from results/top_candidates.json and never overwrites, so re-running
the backtests later cannot change what is under test. Cost assumptions come from the run_* modules.
For each candidate the base rule and its proposed change are simulated over the full history
(indicators need the past), and only days on or after the frozen start date are scored. The first
scored session, 8 December 2026, had begun when the candidates were frozen; none of its bars was
used to choose them.

The test has a fixed length, set before it starts: 365 days for the crypto rules and 252 sessions
for the stock rules, counted from the frozen start date. It is judged ONCE, on the run that first
covers the whole length; later days are ignored, and that first final result is written to
results/forward_verdicts.json and shown again by every later run. Every earlier run is marked
"interim" and gives no verdict, because a rule with no edge that is checked every month or week
shows a "pass" at some point far more often than the 5% the test allows. A run with --since or
--universe is a look at other data, not the test, and never gives a verdict.

  PASS (final run only) = changed rule's average daily net return above zero with t >= 1.65 and
  not below the base rule's; for the stock rules also a positive alpha, that is a positive part
  of the daily return left after taking out the stocks' own open-to-close move (least squares).

A pass means the rule made money on fresh data. It does not mean it earns 0.2% a day.
The BTC dip-buy proposal (resting limit orders at a 0% maker fee) cannot be scored from bars,
because bars do not show whether a resting order would have filled; only its base rule is scored,
and each of its signals is listed with its market-order result, to be paired with the real orders.
The script works from files published after the fact: it does not tell you when a signal occurs.

Refresh the caches first: prep_data.py rebuilds the crypto cache from ALL Binance kline files, old
and new (it does not add to an existing cache), and merges the latest Yahoo 1-minute / 5-minute
stock bars into the hold-out cache. A market whose cache is missing is skipped.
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
VERDICTS = "results/forward_verdicts.json"  # each rule's first final result
T_PASS = 1.65
LENGTH = {"crypto": 365, "stocks": 252}  # fixed test length, in scored days


def score(daily, n_trades):
    if len(daily) == 0:
        return dict(days=0, trades=0, mean_daily=0.0, t=0.0, mdd=0.0)
    s = stats(daily)
    return dict(days=s["days"], trades=int(n_trades), mean_daily=s["mean_daily"], t=s["t"], mdd=s["mdd"])


def alpha_beta(daily, market):
    """Least-squares intercept and slope of the rule's daily return on the market's daily return."""
    if len(daily) < 3 or np.var(market) == 0:
        return 0.0, 0.0
    a, b = np.linalg.lstsq(np.column_stack([np.ones(len(market)), market]), daily, rcond=None)[0]
    return float(a), float(b)


def verdict(base, imp, d_base, d_imp, length, market=None):
    """Paired difference, test status and (on the final run only) the verdict.
    market: for the stock rules, the stocks' equal-weight open-to-close return on the scored sessions."""
    out = dict(planned_days=length, final=bool(imp["days"] >= length))
    if d_imp is None:  # the proposed change cannot be scored from bars
        return dict(out, passed=None)
    diff = d_imp - d_base
    sd = diff.std(ddof=1) if len(diff) > 1 else 0.0
    out.update(diff_mean_daily=float(diff.mean()) if len(diff) else 0.0,
               diff_t=float(diff.mean() / sd * np.sqrt(len(diff))) if sd > 0 else 0.0)
    ok = imp["mean_daily"] > 0 and imp["t"] >= T_PASS and imp["mean_daily"] >= base["mean_daily"]
    if market is not None:
        down = market < 0
        out["down_day_mean"] = float(d_imp[down].mean()) if down.any() else 0.0  # printed, not part of the verdict
        out["down_days"] = int(down.sum())
        out["alpha"], out["beta"] = alpha_beta(d_imp, market)
        ok = ok and out["alpha"] > 0
    out["passed"] = bool(ok) if out["final"] else None
    return out


def crypto(cache, top, since):
    out = {}
    for market in ("PAXG", "BTC"):
        cfg = rc.CFG[market]
        if not os.path.exists(f"{cache}/{cfg['file']}"):
            print(f"[{market}] no cache file {cache}/{cfg['file']}: skipped")
            continue
        m = rc.load(market, cache)
        if m.ts[0] != np.datetime64(cfg["start"], "s").astype(np.int64):
            sys.exit(f"[{market}] the cache starts on {np.datetime64(int(m.ts[0]), 's')}, not on {cfg['start']}: "
                     f"rebuild it from ALL kline files, the old ones and the new ones")
        first = int((np.datetime64(since, "s").astype(np.int64) - m.ts[0]) // 86400)
        if first < 0:
            sys.exit(f"[{market}] --since {since} is before the data starts ({cfg['start']})")
        if first >= m.n_days:
            print(f"[{market}] no data on or after {since} in the cache yet")
            continue
        last = min(first + LENGTH["crypto"], m.n_days)  # days beyond the fixed length are not scored
        flat = m.v[first * 1440:last * 1440].reshape(-1, 1440).sum(axis=1) == 0
        if flat.any():  # prep_data fills a missing file with flat prices and zero volume
            sys.exit(f"[{market}] {int(flat.sum())} of the scored days have no trade at all in the cache: a kline file is missing")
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
                still_open = (tr["reason"] == 3) & (tr["ext"] == m.n - 1)  # cut off by the end of the cache, not sold
                daily = daily_mtm(tr, cost, np.where(still_open, 0.0, cost), m.day_close, m.day, m.n_days)[first:last]
                series[tag] = daily
                xd = m.day[tr["ext"]]
                done = (xd >= first) & (xd < last) & ~still_open
                res[tag] = score(daily, done.sum())
                # average result of a finished trade before fees and slippage (the effect itself)
                res[tag]["before_costs_per_trade"] = float((tr["xpx"][done] / tr["epx"][done] - 1).mean()) if done.any() else 0.0
                if kind == "maker_orders":  # the real-order test pairs every signal with this market-order result
                    k = (m.day[tr["ent"]] >= first) & ~still_open  # no length cap: that test runs to 100 signals
                    net = tr["xpx"][k] * (1 - cost[k]) / (tr["epx"][k] * (1 + cost[k])) - 1
                    stamp = lambda i: str(np.datetime64(int(m.ts[i]), "s"))
                    res["market_order_trades"] = [
                        dict(signal_bar_close=stamp(a + 1), entry=float(b), exit_time=stamp(c), exit=float(d),
                             exit_by=("stop", "target", "signal", "time")[e], net=float(f))
                        for a, b, c, d, e, f in zip(tr["sig"][k], tr["epx"][k], tr["ext"][k], tr["xpx"][k], tr["reason"][k], net)]
            res["improvement"] = {"filter": info["best_in_sample"], "bnb_fee": "fees paid in BNB (0.075% per side)",
                                  "maker_orders": "resting limit orders on BTC/FDUSD: needs real orders, not scored here"}[kind]
            res.update(verdict(res["base"], res.get("improved", res["base"]), series["base"], series.get("improved"), LENGTH["crypto"]))
            if kind == "bnb_fee":  # the report's pass is "at the fee actually paid": give the verdict at each fee
                b = res["base"]
                res["passed_at_standard_fee"] = bool(b["mean_daily"] > 0 and b["t"] >= T_PASS) if res["final"] else None
            out[f"{market}: {name}"] = res
    return out


def stocks(ycache, top, since, label="STOCKS"):
    if not os.path.exists(f"{ycache}/SPY_1m.npz"):
        print(f"[STOCKS] no hold-out cache in {ycache}: skipped")
        return {}
    fsyms, fdays, elig, _, _ = at.load_fresh(ycache, verbose=True)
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
        res.update(verdict(res["base"], res["improved"], series["base"], series["improved"], LENGTH["stocks"], market=oc[mask]))
        out[f"{label}: {name}"] = res
    return out


def freeze(start):
    """Copy the candidates, their parameters and their proposed changes to FROZEN, once."""
    if os.path.exists(FROZEN):
        sys.exit(f"{FROZEN} already exists: the candidates under test are frozen and are not replaced")
    if str(np.datetime64(start, "D")) != start:  # must be a day written YYYY-MM-DD: it is compared as text with the session dates
        sys.exit(f"the start date must be written YYYY-MM-DD, not {start}")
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
    if str(np.datetime64(since, "D")) != since:
        sys.exit(f"--since must be written YYYY-MM-DD, not {since}")
    other = sys.argv[sys.argv.index("--universe") + 1].split(",") if "--universe" in sys.argv else None
    if other:  # the frozen stock rules on stocks outside the study: a second, independent check
        rs.UNIVERSE = other
        res = stocks(ycache, top, since, label="OTHER STOCKS")
    else:
        res = {**crypto(ccache, top, since), **stocks(ycache, top, since)}
    registered = since == top["frozen_on"] and not other
    if not registered:  # a window chosen afterwards is a look, not the test: figures only, never a verdict
        for v in res.values():
            v["passed"] = None
    else:  # judged once: the first final result of each rule is written down, and that record is what later runs show
        kept = json.load(open(VERDICTS)) if os.path.exists(VERDICTS) else {}
        new = {k: v for k, v in res.items() if v["final"] and k not in kept}
        if new:
            kept.update(new)
            json.dump(kept, open(VERDICTS, "w"), indent=1, default=float)
        for k in res:
            if k in kept:  # the dip buy's market-order trade list keeps growing for the real-order test
                res[k] = dict(kept[k], **{a: res[k][a] for a in ("market_order_trades",) if a in res[k]})
    print(f"Frozen candidates scored on days from {since}; fixed length {LENGTH['crypto']} days (crypto) / {LENGTH['stocks']} sessions (stocks), "
          f"judged once on the final run (PASS = changed rule's mean > 0, t >= {T_PASS}, not below base; stocks also alpha > 0 "
          f"against the stocks' open-to-close return)")
    if other:
        print("Stocks scored: " + ", ".join(other))
    for k, v in res.items():
        b, i = v["base"], v.get("improved")
        days = (i or b)["days"]
        status = "not the frozen stocks: no verdict" if other else \
                 f"not the frozen test, which starts on {top['frozen_on']}: no verdict" if not registered else \
                 ("FINAL: " + ("PASS" if v["passed"] else "not passed")) if (v["final"] and v["passed"] is not None) else \
                 ("FINAL: base rule only, no verdict" if v["final"] else f"interim ({days} of {v['planned_days']} {'sessions' if k.startswith('STOCKS') else 'days'}): no verdict")
        if v.get("passed_at_standard_fee") is not None and v["passed"] is not None:
            status += " at the BNB fee, %s at the standard fee" % ("PASS" if v["passed_at_standard_fee"] else "not passed")
        line = "%-46s base %+.4f%%/d (t %5.2f, %3d trades, mdd %5.1f%%)" % (k, b["mean_daily"] * 100, b["t"], b["trades"], b["mdd"] * 100)
        if i is not None:
            line += " | changed %+.4f%%/d (t %5.2f, %3d trades, mdd %5.1f%%) | diff %+.4f%%/d (t %5.2f)" % (
                i["mean_daily"] * 100, i["t"], i["trades"], i["mdd"] * 100, v["diff_mean_daily"] * 100, v["diff_t"])
        if "alpha" in v:
            line += " | alpha %+.4f%%/d (beta %.2f) | down-market days (%d) %+.4f%%/d" % (
                v["alpha"] * 100, v["beta"], v["down_days"], v["down_day_mean"] * 100)
        if "before_costs_per_trade" in b:
            line += " | before costs %+.3f%% per trade" % (b["before_costs_per_trade"] * 100)
        print(line + " | " + status)
        print("    proposed change: %s" % v["improvement"])
        for t in v.get("market_order_trades", []):
            print("      signal at %s: entry %.2f, exit %.2f at %s (%s), net %+.3f%%" % (
                t["signal_bar_close"], t["entry"], t["exit"], t["exit_time"], t["exit_by"], t["net"] * 100))
    if "--json" in sys.argv:
        json.dump(dict(since=since, length=LENGTH, results=res), open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1, default=float)
