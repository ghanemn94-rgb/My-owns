"""Deeper checks on the top-ranked candidates of each market.

  python analyze_top.py CACHE_CRYPTO CACHE_STOCKS CACHE_YAHOO OUT_JSON

1. One proposed improvement per candidate, evaluated in-sample (the decision sample) and, as a
   single exploratory look, out-of-sample. Parameters stay frozen at the values chosen earlier.
2. Stocks: robustness of the best candidates (months, market up/down days, drop-one-stock) and a
   fresh hold-out window from a different vendor (Yahoo 1-minute bars after the dataset ends).
"""
import json
import sys

import numpy as np
import pandas as pd

import run_crypto as rc
import run_stocks as rs
import strategies_crypto as sc
import strategies_stocks as ss
from engine import NAN, daily_mtm, rank_key, shift, simulate, sma, stats
from prep_data import HALAL, _session_grid

OUT = {}


# ============================================================================= crypto filters
def daily_trend(m, n):
    """True on every minute of a day whose PREVIOUS daily close is above its n-day average."""
    dc = m.c.reshape(m.n_days, 1440)[:, -1]
    ok = shift((dc > sma(dc, n)).astype(float)) > 0
    return np.repeat(ok, 1440)


def vol_floor(m, tf, days=30):
    """True when ATR% on tf bars is above its trailing median (moves large relative to costs)."""
    i = sc.Ind(m, tf)
    a = i.atr() / i.c
    med = pd.Series(a).rolling(days * 1440 // tf).median().to_numpy()
    return m.up(tf, a > med, False, bool) if tf > 1 else (a > med)


def run_crypto_variant(market, m, name, params, filt, label):
    cfg = rc.CFG[market]
    fn = {**sc.STRATEGIES, **sc.PAXG_ONLY}[name][0]
    res = {}
    for tag, f in (("base", None), (label, filt)):
        sp = fn(m, **params)
        entry = sp["entry"] if f is None else sp["entry"] & f
        tr = simulate(m.o, m.h, m.l, m.c, entry, sp["stop"], sp["target"], sp["max_hold"], sp["exit"],
                      sp["last_bar"], sp["next_ok"])
        ev = rc.evaluate(m, cfg, tr)
        ev["oos"].pop("daily", None)
        res[tag] = {seg: dict(mean_daily=ev[seg]["mean_daily"], trades=ev[seg].get("trades", 0), win=ev[seg].get("win", 0),
                              gross_trade=ev[seg]["gross_trade"], mdd=ev[seg]["mdd"], t=ev[seg]["t"]) for seg in ("is", "oos")}
        # in-sample mean on the days when every filter has its history (see WARM): the like-for-like comparison
        cost = cfg["fee"] + cfg["slip"](m.ts[tr["ent"]]) if len(tr["ent"]) else 0.0
        res[tag]["is_common"] = float(daily_mtm(tr, cost, cost, m.day_close, m.day, m.n_days)[WARM:m.split_day].mean())
    for tag, v in res.items():
        if tag == "base" and label != list(CRYPTO_FILTERS)[0] and label != list(WEEKEND_FILTERS)[0]:
            continue
        if tag == "base":
            print(f"[{market}] {name} {params}")
        print("    %-28s IS %+.4f%%/d, after warm-up %+.4f%%/d (%4d tr, gross %+6.1f bps/tr, mdd %5.1f%%) | OOS %+.4f%%/d (%4d tr, gross %+6.1f bps/tr, mdd %5.1f%%)" % (
            tag, v["is"]["mean_daily"] * 100, v["is_common"] * 100, v["is"]["trades"], v["is"]["gross_trade"] * 1e4, v["is"]["mdd"] * 100,
            v["oos"]["mean_daily"] * 100, v["oos"]["trades"], v["oos"]["gross_trade"] * 1e4, v["oos"]["mdd"] * 100))
    return res


def weekend_flags(m):
    """Friday 22:00 UTC close versus Thursday 22:00 close, carried through the weekend."""
    dc = m.c.reshape(m.n_days, 1440)[:, 1319]
    up = np.repeat(dc >= shift(dc), 1440)
    mark = np.where((m.dow == 4) & (m.mod == 1320), up.astype(float), NAN)
    return pd.Series(mark).ffill().to_numpy() > 0


def entry_dow(m):
    """Weekday (UTC) of the minute in which a signal on this bar would be filled, i.e. of the next bar."""
    return np.append(m.dow[1:], m.dow[-1])


# The longest filter (200-day average) cannot act before day 200. Filters are compared with each
# other and with the unfiltered rule on the in-sample days after that, when all of them are live.
WARM = 200
CRYPTO_FILTERS = {
    "daily trend filter (previous close above 50-day average)": lambda m, p: daily_trend(m, 50),
    "bull-regime filter (previous close above 200-day average)": lambda m, p: daily_trend(m, 200),
    "volatility floor (ATR% above its 30-day median)": lambda m, p: vol_floor(m, p.get("tf", 5)),
    "weekdays only (no entries on Saturday or Sunday, UTC)": lambda m, p: entry_dow(m) < 5,
}
WEEKEND_FILTERS = {
    "skip weekends after a falling Friday": lambda m, p: weekend_flags(m),
    "Saturday entries only": lambda m, p: entry_dow(m) == 5,
    "volatility floor (ATR% above its 30-day median)": lambda m, p: vol_floor(m, 5),
}


def top_three(results):
    """The three best-ranked strategies (engine.rank_key: enough out-of-sample trades, profitable in
    both samples first, then out-of-sample average daily net return)."""
    key = lambda r: rank_key(r["oos"].get("trades", 0), r["is_"]["mean_daily"], r["oos"]["mean_daily"])
    return [r["name"] for r in sorted(results, key=key)[:3]]


def crypto_part(cache):
    out = {}
    for market in ("PAXG", "BTC"):
        m = rc.load(market, cache)
        results = json.load(open(f"results/{market.lower()}.json"))["results"]
        chosen = {r["name"]: r["chosen"] for r in results}
        names = top_three(results)
        out[market] = {}
        for name in names:
            p = chosen[name]
            menu = WEEKEND_FILTERS if name.startswith("Weekend") else CRYPTO_FILTERS
            variants = {}
            for label, f in menu.items():
                r = run_crypto_variant(market, m, name, p, f(m, p), label)
                variants["base"] = r["base"]
                variants[label] = r[label]
            best = max((k for k in variants if k != "base"), key=lambda k: variants[k]["is_common"])
            helps = variants[best]["is_common"] > variants["base"]["is_common"]
            # what the report proposes: the in-sample-selected filter if it helps in-sample; otherwise a cost change
            # (resting limit orders for the BTC dip buy, whose entry and target are known prices; BNB fees elsewhere)
            proposal = "filter" if helps else ("maker_orders" if (market, name) == ("BTC", "Volatility-scaled dip buy") else "bnb_fee")
            out[market][name] = dict(params=p, variants=variants, best_in_sample=best, improves_in_sample=bool(helps), warm_days=WARM,
                                     proposal=proposal)
            print(f"  -> best in-sample option for {name}: {best} (improves IS: {helps})")
    out["turn_of_candle"] = {market: turn_of_candle(rc.load(market, cache)) for market in ("PAXG", "BTC")}
    return out


def turn_of_candle(m):
    """Average 1-minute return (basis points) in the first minute after each quarter-hour boundary
    (the published 'turn-of-the-candle' effect), in-sample versus out-of-sample."""
    r = np.diff(np.log(m.c), prepend=np.log(m.o[0])) * 1e4
    oos, first = m.day >= m.split_day, m.mod % 15 == 0
    res = {}
    for seg, sel in (("is", ~oos), ("oos", oos)):
        x = r[sel & first]
        res[seg] = dict(mean_bps=float(x.mean()), se_bps=float(x.std(ddof=1) / np.sqrt(len(x))), n=int(len(x)),
                        other_minutes_bps=float(r[sel & ~first].mean()))
    print("  turn of the candle: IS %+.3f bps (se %.3f), OOS %+.3f bps (se %.3f)" % (
        res["is"]["mean_bps"], res["is"]["se_bps"], res["oos"]["mean_bps"], res["oos"]["se_bps"]))
    return res


# ============================================================================= stocks
def stock_eval(syms, spy, days, fn, p, split_mask, cand_filter=None, universe=None):
    uni = rs.UNIVERSE if universe is None else universe
    old = rs.UNIVERSE
    rs.UNIVERSE = uni
    try:
        c = rs.candidates(syms, spy, fn, p)
    finally:
        rs.UNIVERSE = old
    if cand_filter is not None and len(c):
        c = c[cand_filter(c, uni)]
    daily, r, kept = rs.portfolio(c, len(days))
    gd, gr, gk = rs.portfolio(c, len(days), gross=True)
    res = {}
    for seg, dm in (("is", split_mask), ("oos", ~split_mask)):
        if dm.sum() == 0:
            continue
        di = np.flatnonzero(dm)
        tsel = np.isin(kept[:, 0].astype(int), di) if len(kept) else np.zeros(0, bool)
        s = stats(daily[dm], r[tsel], periods=252)
        res[seg] = dict(mean_daily=s["mean_daily"], trades=s.get("trades", 0), win=s.get("win", 0), mdd=s["mdd"], t=s["t"],
                        gross_daily=float(gd[dm].mean()))
    return res, daily, kept


def tiebreak_sensitivity(syms, c, n_days, masks, draws=1000, seed=5):
    """How much a rule's result depends on which signals get the slots when more stocks qualify in
    the same minute than there are slots. `c` holds the rule's candidate trades with its own score
    in column 2 (run_stocks.portfolio: earliest entry first, then highest score). The score is
    replaced by its negative, by the opening relative volume, by the alphabetical order of the
    tickers and by `draws` random orders; the average daily net return is reported per sample."""
    day, si = c[:, 0].astype(int), c[:, 5].astype(int)
    crowded = np.zeros(n_days, int)
    for d, cnt in zip(*np.unique(day, return_counts=True)):
        crowded[d] = cnt
    rvol = np.array([syms[rs.UNIVERSE[x]].rvol5[dd] for x, dd in zip(si, day)])

    def run(score):
        cc = c.copy()
        cc[:, 2] = np.nan_to_num(score, nan=-1e9)
        return rs.portfolio(cc, n_days)[0]

    orders = {"published": c[:, 2], "lowest_score": -c[:, 2], "opening_relative_volume": rvol, "alphabetical": -si.astype(float)}
    daily = {k: run(v) for k, v in orders.items()}
    assert np.array_equal(daily["published"], rs.portfolio(c, n_days)[0])
    rng = np.random.default_rng(seed)
    rnd = np.array([[run(rng.random(len(c)))[m].mean() for m in masks.values()] for _ in range(draws)])
    out = {}
    for j, (seg, m) in enumerate(masks.items()):
        out[seg] = dict({k: float(v[m].mean()) for k, v in daily.items()},
                        random_mean=float(rnd[:, j].mean()), random_p5=float(np.percentile(rnd[:, j], 5)),
                        random_p95=float(np.percentile(rnd[:, j], 95)),
                        published_beats_random_share=float((rnd[:, j] < daily["published"][m].mean()).mean()),
                        sessions=int(m.sum()), sessions_with_more_candidates_than_slots=int((crowded[m] > rs.SLOTS).sum()),
                        candidates=int(np.isin(day, np.flatnonzero(m)).sum()))
    out["draws"] = draws
    return out


def stock_menu(syms, spy):
    """Candidate filters for the stock strategies. Each takes the candidate-trade rows (see
    run_stocks.candidates) and returns a keep-mask; every input is known before the entry."""
    def per_trade(attr):
        def get(c, uni):
            d, si = c[:, 0].astype(int), c[:, 5].astype(int)
            return np.array([getattr(syms[uni[x]], attr)[dd] for x, dd in zip(si, d)])
        return get

    def uptrend20(c, uni):  # stock's previous close above its 20-day average
        d, si = c[:, 0].astype(int), c[:, 5].astype(int)
        res = np.zeros(len(d), bool)
        for x in np.unique(si):
            ok = syms[uni[x]].pclose > syms[uni[x]].sma20_prev
            res[si == x] = ok[d[si == x]]
        return res

    return {
        "market filter (SPY first 5-minute bar closes up)": lambda c, u: spy.C5[c[:, 0].astype(int), 0] > spy.O5[c[:, 0].astype(int), 0],
        "market filter (SPY does not gap down more than 0.3%)": lambda c, u: spy.gap[c[:, 0].astype(int)] >= -0.003,
        "in-play filter (opening relative volume at least 1.5x)": lambda c, u: per_trade("rvol5")(c, u) >= 1.5,
        "gap cap (skip opening gaps above 3%)": lambda c, u: np.abs(per_trade("gap")(c, u)) <= 0.03,
        "price floor (entry price at least $75, lower per-share cost)": lambda c, u: c[:, 3] >= 75.0,
        "daily uptrend filter (previous close above 20-day average)": uptrend20,
    }


def _on_grid(z, step):
    """Drop the bar that was still forming when the file was downloaded (off-grid timestamp)."""
    ok = z["ts"] % step == 0
    return {k: z[k][ok] for k in ("ts", "o", "h", "l", "c", "v")}


def _clean_minute_volume(d1, d5):
    """Yahoo's 1-minute volumes contain impossible prints: now and then one minute shows many times
    the volume of the 5-minute bar that contains it. Where the minutes of a 5-minute bar add up to
    more than that bar, the largest minute is cut down to what the other minutes leave over."""
    t1, v1, t5, v5 = d1["ts"], d1["v"].astype(float).copy(), d5["ts"], d5["v"]
    i = np.minimum(np.searchsorted(t5, t1 - t1 % 300), len(t5) - 1)
    ok = (t5[i] == t1 - t1 % 300) & (v5[i] > 0)
    tot = np.zeros(len(t5))
    np.add.at(tot, i[ok], v1[ok])
    fixed = 0
    for b in np.flatnonzero(tot > 1.05 * v5):
        idx = np.flatnonzero(ok & (i == b))
        for _ in range(len(idx)):
            if v1[idx].sum() <= 1.05 * v5[b]:
                break
            k = idx[np.argmax(v1[idx])]
            v1[k] = max(v5[b] - (v1[idx].sum() - v1[k]), 0.0)
            fixed += 1
    return v1, fixed


def _cap_volume_prints(g, k=50.0, n=20):
    """Some impossible prints are repeated by the 5-minute file, or sit in a 5-minute bar whose own
    volume is zero, so the reconciliation above cannot see them. Any bar that shows more than k
    times the usual volume of its minute of the session is set to that usual volume. "Usual" is the
    median of that minute over the previous n sessions of the same stock; the first n sessions in
    the cache share the median over those n sessions. A session's reference is therefore fixed once
    the cache holds n sessions: adding later sessions never changes an earlier one.
    Works in place on a session grid; returns a mask of the bars changed (sessions x minutes)."""
    v, have = g["v"], g["have"]
    raw = np.where(have, v, np.nan)  # as downloaded: references never depend on earlier corrections
    changed = np.zeros(v.shape, bool)
    for d in range(v.shape[0]):
        past = raw[max(0, d - n):d] if d >= n else raw[:n]
        ok = ~np.isnan(past).all(axis=0)
        med = np.zeros(v.shape[1])
        med[ok] = np.nanmedian(past[:, ok], axis=0)
        bad = have[d] & (med > 0) & (raw[d] > k * med)
        v[d, bad] = med[bad]
        changed[d] = bad
    return changed


def load_fresh(ycache, verbose=False):
    """Hold-out bars from a second vendor (Yahoo), for sessions after the main dataset ends.

    A session is simulated on true 1-minute bars when every stock has them complete; otherwise on
    5-minute bars expanded to pseudo 1-minute bars with identical 5-minute aggregates (older than
    the 1-minute history, or a hole in it). Sessions that are complete in neither (early closes)
    are not simulated but still serve as the previous session of the next one, and a session still
    in progress at download time is left out. The first 15 sessions only warm up the daily
    features (ATR, relative volume) and cannot trade.
    Returns (symbols, simulated sessions, eligible mask, true-1-minute mask, info).
    """
    per, fixed, capped, cap_days = {}, 0, 0, {}
    for n in rs.UNIVERSE + ["SPY"]:
        d1, d5 = (_on_grid(np.load(f"{ycache}/{n}_{iv}.npz"), step) for iv, step in (("1m", 60), ("5m", 300)))
        v1, k = _clean_minute_volume(d1, d5)
        fixed += k
        g1 = _session_grid(d1["ts"], d1["o"], d1["h"], d1["l"], d1["c"], v1)
        ch1 = _cap_volume_prints(g1)
        capped += int(ch1.sum())
        ts5 = np.repeat(d5["ts"], 5) + np.tile(np.arange(5) * 60, len(d5["ts"]))
        o5 = np.repeat(d5["c"], 5); h5 = o5.copy(); l5 = o5.copy(); c5 = o5.copy(); v5 = np.repeat(d5["v"] / 5.0, 5)
        o5[0::5] = d5["o"]; h5[0::5] = d5["h"]; l5[0::5] = d5["l"]
        g5 = _session_grid(ts5, o5, h5, l5, c5, v5)
        ch5 = _cap_volume_prints(g5)
        capped += int(ch5.sum()) // 5  # counted in 5-minute bars
        i1, i5 = {d: k for k, d in enumerate(g1["days"])}, {d: k for k, d in enumerate(g5["days"])}
        n1, n5 = g1["have"].sum(axis=1), g5["have"].sum(axis=1)
        days = sorted(set(i1) | set(i5))
        rows, src = [], []
        for d in days:
            a, b = i1.get(d), i5.get(d)
            if a is not None and n1[a] >= 375 and g1["have"][a, 388:].all():  # 15:58 (the exit bar) and 15:59 are there
                rows.append((g1, a)); src.append(1)  # complete 1-minute session
                cap_days[d] = cap_days.get(d, 0) + int(ch1[a].sum())
            elif b is not None and n5[b] >= 375 and g5["have"][b, 385:].all():  # the 15:55 bar is there
                rows.append((g5, b)); src.append(5)  # complete 5-minute session
                cap_days[d] = cap_days.get(d, 0) + int(ch5[b].sum()) // 5
            else:
                rows.append((g5, b) if b is not None else (g1, a)); src.append(0)  # incomplete: not simulated
        per[n] = dict(days=np.array(days), src=dict(zip(days, src)), **{k: np.stack([g[k][i] for g, i in rows]) for k in "ohlcv"})
    common = sorted(set.intersection(*[set(v["days"]) for v in per.values()]))
    complete = lambda d: all(v["src"][d] > 0 for v in per.values())
    in_progress = []
    if not complete(common[-1]):  # no close yet: cannot even serve as a previous session
        in_progress = [common.pop()]
    fdays = np.array([d for d in common if complete(d)])
    only_1m = np.array([all(v["src"][d] == 1 for v in per.values()) for d in fdays])
    elig = np.flatnonzero(np.isin(common, fdays)) >= 15
    fsyms = {n: ss.Sym(n, v, np.isin(v["days"], fdays), np.isin(v["days"], common)) for n, v in per.items()}
    info = dict(sessions=len(common), all_sessions=[str(d) for d in common], not_simulated=[str(d) for d in common if not complete(d)],
                in_progress=[str(d) for d in in_progress], minute_volumes_corrected=int(fixed),
                volume_bars_capped=int(capped),
                # the same count for the bars of the sessions that are actually simulated and can trade
                volume_bars_capped_scored=int(sum(cap_days.get(d, 0) for d in fdays[elig])))
    if verbose:
        print("[FRESH] sessions %d, simulated %d (1-minute %d, 5-minute %d), not simulated %s, in progress %s, "
              "1-minute volume prints corrected %d, bars capped at 50x their slot median %d" % (
                  len(common), len(fdays), int(only_1m.sum()), int((~only_1m).sum()), info["not_simulated"], info["in_progress"],
                  fixed, capped))
    return fsyms, fdays, elig, only_1m, info


def stocks_part(cache, ycache):
    syms, days = rs.load(cache)
    spy = syms["SPY"]
    is_mask = days < rs.SPLIT
    results = json.load(open("results/stocks.json"))["results"]
    chosen = {r["name"]: r["chosen"] for r in results}
    oc = np.mean([syms[n].dclose / syms[n].dopen - 1 for n in rs.UNIVERSE], axis=0)
    out = {"improvements": {}, "robustness": {}, "fresh": {}, "fresh_improved": {}}
    menu = stock_menu(syms, spy)
    for name in top_three(results):
        fn, p = ss.STRATEGIES[name][0], chosen[name]
        base, daily, kept = stock_eval(syms, spy, days, fn, p, is_mask)
        variants = {"base": base}
        for label, f in menu.items():
            variants[label], _, _ = stock_eval(syms, spy, days, fn, p, is_mask, f)
        best = max((k for k in variants if k != "base"), key=lambda k: variants[k]["is"]["mean_daily"])
        helps = variants[best]["is"]["mean_daily"] > base["is"]["mean_daily"]
        out["improvements"][name] = dict(params=p, variants=variants, best_in_sample=best, improves_in_sample=bool(helps))
        print(f"[STOCKS] {name} {p}")
        for tag, v in variants.items():
            print("    %-58s IS %+.4f%%/d (%3d tr) | OOS %+.4f%%/d (%3d tr, win %.2f, mdd %5.1f%%, t %.2f)" % (
                tag, v["is"]["mean_daily"] * 100, v["is"]["trades"], v["oos"]["mean_daily"] * 100, v["oos"]["trades"],
                v["oos"]["win"], v["oos"]["mdd"] * 100, v["oos"]["t"]))
        print(f"  -> best in-sample option: {best} (improves IS: {helps})")
        # robustness of the base rule over the whole sample
        months = pd.Series(daily, index=pd.to_datetime(days)).groupby(lambda d: d.strftime("%Y-%m")).mean()
        up = oc > 0
        X = np.column_stack([np.ones(len(days)), np.nan_to_num(oc)])
        beta = np.linalg.lstsq(X, daily, rcond=None)[0]
        resid = daily - X @ beta
        se = np.sqrt(resid.var(ddof=2) * np.linalg.inv(X.T @ X)[0, 0])
        drop = {}
        for n in rs.UNIVERSE:
            r2, d2, _ = stock_eval(syms, spy, days, fn, p, is_mask, universe=[u for u in rs.UNIVERSE if u != n])
            drop[n] = float(d2.mean())
        rob = dict(full_mean=float(daily.mean()), full_t=float(daily.mean() / daily.std(ddof=1) * np.sqrt(len(daily))),
                   months={k: float(v) for k, v in months.items()}, pos_months=int((months > 0).sum()), n_months=int(len(months)),
                   mean_on_up_market_days=float(daily[up].mean()), mean_on_down_market_days=float(daily[~up].mean()),
                   share_up_days=float(up.mean()), alpha_vs_open_to_close=float(beta[0]), alpha_t=float(beta[0] / se),
                   beta=float(beta[1]), drop_one_min=float(min(drop.values())), drop_one_worst=min(drop, key=drop.get),
                   drop_one=drop)
        # the same split by market direction and the weight of the single best month, for each sample on its own
        mkey = np.array([str(d)[:7] for d in days])
        for seg, dm in (("full", np.ones(len(days), bool)), ("is", is_mask), ("oos", ~is_mask)):
            x, mk = daily[dm], mkey[dm]
            sums = pd.Series(x).groupby(mk).sum()
            bm = sums.idxmax()
            bd = int(x.argmax())
            rob[seg] = dict(mean=float(x.mean()), days=int(dm.sum()), up_days=int(up[dm].sum()), down_days=int((~up[dm]).sum()),
                            best_day=str(days[dm][bd]), best_day_return=float(x[bd]),
                            best_day_share=float(x[bd] / x.sum()) if x.sum() > 0 else None,
                            mean_without_best_day=float(np.delete(x, bd).mean()),
                            mean_on_up_market_days=float(x[up[dm]].mean()), mean_on_down_market_days=float(x[~up[dm]].mean()),
                            best_month=bm, best_month_share=float(sums[bm] / x.sum()) if x.sum() > 0 else None,
                            mean_without_best_month=float(x[mk != bm].mean()), pos_months=int((sums > 0).sum()), n_months=int(len(sums)))
        rob["tiebreak"] = tiebreak_sensitivity(syms, rs.candidates(syms, spy, fn, p), len(days), {"is": is_mask, "oos": ~is_mask})
        out["robustness"][name] = rob
        tb = rob["tiebreak"]["oos"]
        print("      slot allocation, OOS: published %+.4f%%/d, lowest score %+.4f, opening relative volume %+.4f, alphabetical %+.4f, "
              "random %+.4f (5-95%%: %+.4f to %+.4f); more candidates than slots on %d of %d sessions" % (
                  tb["published"] * 100, tb["lowest_score"] * 100, tb["opening_relative_volume"] * 100, tb["alphabetical"] * 100,
                  tb["random_mean"] * 100, tb["random_p5"] * 100, tb["random_p95"] * 100,
                  tb["sessions_with_more_candidates_than_slots"], tb["sessions"]))
        print("    full sample %.4f%%/d (t %.2f); months positive %d/%d; up-market days %+.4f%%/d, down-market days %+.4f%%/d; "
              "alpha vs open-to-close %+.4f%%/d (t %.2f), beta %.2f; worst drop-one (%s) %+.4f%%/d" % (
                  rob["full_mean"] * 100, rob["full_t"], rob["pos_months"], rob["n_months"], rob["mean_on_up_market_days"] * 100,
                  rob["mean_on_down_market_days"] * 100, rob["alpha_vs_open_to_close"] * 100, rob["alpha_t"], rob["beta"],
                  rob["drop_one_worst"], rob["drop_one_min"] * 100))
        for seg in ("full", "is", "oos"):
            v = rob[seg]
            print("      %-4s %+.4f%%/d | up-market days (%d) %+.4f, down-market days (%d) %+.4f | best month %s = %s of the total, without it %+.4f%%/d | months positive %d/%d" % (
                seg, v["mean"] * 100, v["up_days"], v["mean_on_up_market_days"] * 100, v["down_days"], v["mean_on_down_market_days"] * 100,
                v["best_month"], "n/a" if v["best_month_share"] is None else "%.0f%%" % (v["best_month_share"] * 100),
                v["mean_without_best_month"] * 100, v["pos_months"], v["n_months"]))

    # ---- fresh hold-out: sessions after the dataset ends, parameters and filters frozen
    fsyms, fdays, elig, only_1m, finfo = load_fresh(ycache, verbose=True)
    foc = np.mean([fsyms[n].dclose / fsyms[n].dopen - 1 for n in rs.UNIVERSE], axis=0)
    fbh = np.mean([fsyms[n].dclose / fsyms[n].pclose - 1 for n in rs.UNIVERSE], axis=0)
    fbefore = [d for d in finfo["all_sessions"] if d < str(fdays[elig][0])][-1]
    out["fresh"]["window"] = dict(start=str(fdays[elig][0]), end=str(fdays[elig][-1]), days=int(elig.sum()),
                                  days_at_1m=int((elig & only_1m).sum()), days_at_5m=int((elig & ~only_1m).sum()),
                                  open_to_close_mean=float(foc[elig].mean()), buy_hold_mean=float(fbh[elig].mean()),
                                  buy_hold_total=float(np.prod(1.0 + fbh[elig]) - 1.0),
                                  # equal dollar amounts bought at the last close before the window and held to its last close
                                  # (this includes the sessions inside the window that are not simulated)
                                  held_total=float(np.mean([fsyms[n].dclose[elig][-1] / fsyms[n].pclose[elig][0] - 1 for n in rs.UNIVERSE])),
                                  held_from=str(fbefore),
                                  not_simulated=[d for d in finfo["not_simulated"] if d >= str(fdays[elig][0])],
                                  minute_volumes_corrected=finfo["minute_volumes_corrected"],
                                  volume_bars_capped=finfo["volume_bars_capped"],
                                  volume_bars_capped_scored=finfo["volume_bars_capped_scored"])
    print("[FRESH] Yahoo window", out["fresh"]["window"])
    for name, (fn, params, tf) in ss.STRATEGIES.items():
        p = chosen[name]
        c = rs.candidates(fsyms, fsyms["SPY"], fn, p)
        daily, r, kept = rs.portfolio(c, len(fdays))
        mask = (elig & only_1m) if tf == "1m" else elig
        tsel = np.isin(kept[:, 0].astype(int), np.flatnonzero(mask)) if len(kept) else np.zeros(0, bool)
        st = stats(daily[mask], r[tsel], periods=252)
        out["fresh"][name] = dict(mean_daily=st["mean_daily"], trades=st.get("trades", 0), win=st.get("win", 0), mdd=st["mdd"],
                                  t=st["t"], days=int(mask.sum()))
    fmenu = stock_menu(fsyms, fsyms["SPY"])
    for name, info in out["improvements"].items():
        c = rs.candidates(fsyms, fsyms["SPY"], ss.STRATEGIES[name][0], info["params"])
        res = {}
        for tag, filt in (("base", None), ("improved", fmenu[info["best_in_sample"]])):
            cc = c if filt is None or len(c) == 0 else c[filt(c, rs.UNIVERSE)]
            daily, r, kept = rs.portfolio(cc, len(fdays))
            tsel = np.isin(kept[:, 0].astype(int), np.flatnonzero(elig)) if len(kept) else np.zeros(0, bool)
            st = stats(daily[elig], r[tsel], periods=252)
            res[tag] = dict(mean_daily=st["mean_daily"], trades=st.get("trades", 0), win=st.get("win", 0), mdd=st["mdd"], t=st["t"])
        out["fresh_improved"][name] = dict(filter=info["best_in_sample"], **res)
        print("    fresh window, %-34s base %+.4f%%/d (%d tr) | with %s: %+.4f%%/d (%d tr)" % (
            name, res["base"]["mean_daily"] * 100, res["base"]["trades"], info["best_in_sample"],
            res["improved"]["mean_daily"] * 100, res["improved"]["trades"]))
    # ---- the same frozen rules on the Halal-rated stocks that are NOT in the study (same vendor, same sessions)
    others, old = [n for n in HALAL if n not in rs.UNIVERSE], rs.UNIVERSE
    rs.UNIVERSE = others
    try:
        osyms, odays, oelig, _, _ = load_fresh(ycache)
        omenu = stock_menu(osyms, osyms["SPY"])
        ooc = np.mean([osyms[n].dclose / osyms[n].dopen - 1 for n in others], axis=0)
        out["fresh_other"] = dict(universe=others, days=int(oelig.sum()), start=str(odays[oelig][0]), end=str(odays[oelig][-1]),
                                  open_to_close_mean=float(ooc[oelig].mean()),
                                  held_total=float(np.mean([osyms[n].dclose[oelig][-1] / osyms[n].pclose[oelig][0] - 1 for n in others])),
                                  rules={})
        for name, info in out["improvements"].items():
            c = rs.candidates(osyms, osyms["SPY"], ss.STRATEGIES[name][0], info["params"])
            res = {}
            for tag, filt in (("base", None), ("improved", omenu[info["best_in_sample"]])):
                cc = c if filt is None or len(c) == 0 else c[filt(c, others)]
                daily, r, kept = rs.portfolio(cc, len(odays))
                tsel = np.isin(kept[:, 0].astype(int), np.flatnonzero(oelig)) if len(kept) else np.zeros(0, bool)
                st = stats(daily[oelig], r[tsel], periods=252)
                res[tag] = dict(mean_daily=st["mean_daily"], trades=st.get("trades", 0), win=st.get("win", 0), mdd=st["mdd"], t=st["t"])
            out["fresh_other"]["rules"][name] = dict(filter=info["best_in_sample"], **res)
            print("    fresh window, 12 other Halal stocks, %-34s base %+.4f%%/d (%d tr) | with %s: %+.4f%%/d (%d tr)" % (
                name, res["base"]["mean_daily"] * 100, res["base"]["trades"], info["best_in_sample"],
                res["improved"]["mean_daily"] * 100, res["improved"]["trades"]))
    finally:
        rs.UNIVERSE = old
    top = sorted(((v["mean_daily"], k) for k, v in out["fresh"].items() if k != "window"), reverse=True)
    for mean, k in top:
        v = out["fresh"][k]
        print("    %-46s fresh %+.4f%%/d  trades %3d  win %.2f  mdd %5.1f%%  t %5.2f" % (k, mean * 100, v["trades"], v["win"], v["mdd"] * 100, v["t"]))
    return out


if __name__ == "__main__":
    ccache, scache, ycache, outp = sys.argv[1:5]
    OUT["crypto"] = crypto_part(ccache)
    OUT["stocks"] = stocks_part(scache, ycache)
    json.dump(OUT, open(outp, "w"), indent=1, default=float)
    print("saved", outp)
