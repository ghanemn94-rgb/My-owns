"""Risk profile of the top-ranked candidates, used for the trading guidelines in REPORT.md.

  python risk_profile.py CACHE_CRYPTO CACHE_STOCKS OUT_JSON

For each candidate (frozen parameters, base rule and the proposed improvement) it reports
  * per-trade statistics: distance to the stop at entry, average and tail losses, losing streaks;
  * the same rule at risk-based size: position = RISK x equity / (stop distance + round-trip cost),
    capped at the available cash, so that a stopped trade costs about RISK of account equity. The
    order is sized on the signal bar's close, the last price known before the fill, and the units
    bought are held until the exit;
  * the same book with the daily loss limit enforced: the day's result is measured from the
    equity at the start of the day with open positions marked at each 1-minute close; when it
    reaches -DAY_LIMIT everything is sold at the next minute's open and nothing is bought until
    the next day (00:00 UTC for crypto, the next session for stocks);
  * the book with the daily limit again at half the planned risk (RISK / 2), re-sized trade by
    trade (the cash cap and the minimum commission do not halve with the risk);
  * how often the monthly account stop (MONTH_LIMIT below month-start equity) would have triggered;
  * the number of forward trades needed to confirm an edge on fresh data;
  * the chance that the fixed-length forward test (forward_test.py) ends in a pass, when the days
    of the backtest are resampled as measured and when they are shifted to a zero average.
"""
import json
import sys

import numpy as np

import analyze_top as at
import run_crypto as rc
import run_stocks as rs
import strategies_crypto as sc
import strategies_stocks as ss
from engine import daily_mtm, simulate, stats

RISK = 0.005         # planned loss of a stopped-out trade, as a share of account equity (0.5%)
DAY_LIMIT = 0.010    # daily loss limit: flat for the rest of the day once the day is down 1% of equity
MONTH_LIMIT = 0.05   # account stop: no more trading this month once equity is 5% below its month-start level
DD_CAP = 0.10        # a strategy is stopped when its drawdown from its equity peak reaches 10% of the account
TEST_DAYS = {"crypto": 365, "stocks": 252}  # length of the forward test (forward_test.LENGTH)
Z = 1.645 + 0.842    # one-sided 5% test with 80% power


def streak(r):
    best = cur = 0
    for x in r:
        cur = cur + 1 if x < 0 else 0
        best = max(best, cur)
    return best


def need_trades(mean, sd):
    """Trades needed to show a per-trade mean this large is above zero (5% one-sided, 80% power)."""
    return None if mean <= 0 or sd <= 0 else int(np.ceil((Z * sd / mean) ** 2))


def book(daily, month):
    """Summary of one daily return series; `month` labels each day with its calendar month."""
    s = stats(daily)
    lows = {}
    for mth in np.unique(month):
        lows[int(mth)] = float(np.cumprod(1.0 + daily[month == mth]).min() - 1.0)  # lowest daily close vs month-start equity
    worst = min(lows, key=lows.get)
    return dict(mean_daily=s["mean_daily"], sd_daily=s["sd_daily"], t=s["t"], mdd=s["mdd"], worst_day=s["worst_day"],
                days_worse_than_limit=int((daily < -DAY_LIMIT - 1e-12).sum()),
                worst_month_low=lows[worst], worst_month=worst, months=len(lows),
                months_account_stop=int(sum(v <= -MONTH_LIMIT for v in lows.values())))


def drawdown_sim(daily, length, paths=50000, block=10, seed=7, chunk=5000):
    """How deep a drawdown the backtest's own days imply over a test of `length` days.

    Stationary bootstrap (mean block 10 days) of the daily series: the median and the 95th
    percentile of the maximum drawdown, and the chance of reaching DD_CAP, for the series as
    measured and re-centred to a zero average."""
    rng = np.random.default_rng(seed)
    n = len(daily)
    dd = {"as_measured": [], "zero_mean": []}
    for _ in range(paths // chunk):
        idx = _blocks(rng, n, chunk, length, block)
        for tag, x in (("as_measured", daily), ("zero_mean", daily - daily.mean())):
            eq = np.cumprod(1.0 + x[idx], axis=1)
            dd[tag].append((eq / np.maximum(1.0, np.maximum.accumulate(eq, axis=1)) - 1.0).min(axis=1))
    out = dict(days=int(length), paths=int(paths // chunk * chunk))
    for tag, v in dd.items():
        v = np.concatenate(v)
        out[tag] = dict(mdd_median=float(np.median(v)), mdd_p95=float(np.percentile(v, 5)),
                        p_reach_cap=float((v <= -DD_CAP).mean()), p_reach_half_cap=float((v <= -DD_CAP / 2).mean()))
    return out


BLOCKS = (1, 5, 20, 40)  # other mean block lengths, to show how far the resampled figures depend on that choice


def block_sens(daily, length):
    """Chance of reaching DD_CAP at other mean block lengths (the main figures use 10 days)."""
    out = {}
    for b in BLOCKS:
        s = drawdown_sim(daily, length, paths=20000, block=b)
        out[str(b)] = dict(as_measured=s["as_measured"]["p_reach_cap"], zero_mean=s["zero_mean"]["p_reach_cap"])
    return out


def pass_sens(base, imp, length, market=None):
    """Chance of a pass at other mean block lengths."""
    out = {}
    for b in BLOCKS:
        s = pass_sim(base, imp, length, market=market, block=b)
        out[str(b)] = dict(repeat=s["repeat"]["p_pass"], zero=s["zero"]["p_pass"])
    return out


def _blocks(rng, n, rows, length, block):
    """Stationary-bootstrap day indices: blocks of geometric length (mean `block`) that wrap around."""
    idx = np.empty((rows, length), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n, rows)
    jump = rng.random((rows, length)) < 1.0 / block
    new = rng.integers(0, n, (rows, length))
    for t in range(1, length):
        idx[:, t] = np.where(jump[:, t], new[:, t], (idx[:, t - 1] + 1) % n)
    return idx


def pass_sim(base, imp, length, market=None, paths=20000, block=10, seed=11, chunk=2000):
    """Chance that the forward test of forward_test.py ends in a pass over `length` days.

    The days of the backtest are resampled (stationary bootstrap, mean block 10 days), the changed
    rule, its base rule and, for stocks, the stocks' open-to-close return together. Two cases:
    "repeat" uses the days as measured; "zero" shifts both rules by the changed rule's average, so
    that its true average is zero and its difference from the base rule stays as measured.
    Conditions: (1) average above zero with t >= 1.65; (2) average not below the base rule's;
    (3) stocks only: alpha against the stocks' open-to-close return above zero. Also reported for
    stocks: how often the average on the days the stocks fell is above zero."""
    rng = np.random.default_rng(seed)
    n = len(imp)
    keys = ("p_mean_t", "p_not_below_base", "p_alpha", "p_down_days", "p_pass", "p_pass_without_alpha", "p_pass_down_day_rule")
    cnt = {c: dict.fromkeys(keys, 0) for c in ("repeat", "zero")}
    for _ in range(paths // chunk):
        idx = _blocks(rng, n, chunk, length, block)
        for case, shift in (("repeat", 0.0), ("zero", float(imp.mean()))):
            x, b = imp[idx] - shift, base[idx] - shift
            mu, sd = x.mean(axis=1), x.std(axis=1, ddof=1)
            c1 = (mu > 0) & (mu >= 1.65 * sd / np.sqrt(length)) & (sd > 0)
            c2 = mu >= b.mean(axis=1)
            c3 = c4 = np.ones(chunk, bool)
            if market is not None:
                mk = market[idx]
                dm = mk - mk.mean(axis=1, keepdims=True)
                var = (dm ** 2).sum(axis=1)
                beta = np.where(var > 0, (dm * x).sum(axis=1) / np.where(var > 0, var, 1.0), 0.0)
                c3 = mu - beta * mk.mean(axis=1) > 0
                down = mk < 0
                c4 = (x * down).sum(axis=1) / np.maximum(down.sum(axis=1), 1) > 0
            for k, v in (("p_mean_t", c1), ("p_not_below_base", c2), ("p_alpha", c3), ("p_down_days", c4), ("p_pass", c1 & c2 & c3),
                         ("p_pass_without_alpha", c1 & c2), ("p_pass_down_day_rule", c1 & c2 & c4)):
                cnt[case][k] += int(v.sum())
    total = paths // chunk * chunk
    drop = () if market is not None else ("p_alpha", "p_down_days", "p_pass_without_alpha", "p_pass_down_day_rule")
    return dict(days=int(length), paths=int(total), source_days=int(n),
                **{c: {k: v / total for k, v in d.items() if k not in drop} for c, d in cnt.items()})


def trade_stats(r, stopdist, reason, hold, n_days, unit, frac, cap):
    """Per-trade figures. r: net return on the position; frac: share of equity at risk-based size."""
    loss = r[r < 0]
    has_stop = bool(np.isfinite(stopdist).any())
    return dict(
        trades=int(len(r)), trades_per_day=float(len(r) / n_days), win=float((r > 0).mean()),
        mean_trade=float(r.mean()), sd_trade=float(r.std(ddof=1)) if len(r) > 1 else 0.0,
        avg_loss=float(loss.mean()) if len(loss) else 0.0, p5_trade=float(np.percentile(r, 5)), worst_trade=float(r.min()),
        stop_exit_share=float((reason == 0).mean()), has_stop=has_stop,
        stop_dist_median=float(np.nanmedian(stopdist)) if has_stop else None,
        stop_dist_p90=float(np.nanpercentile(stopdist, 90)) if has_stop else None,
        no_stop_unit=None if has_stop else float(unit[0]),
        max_losing_streak=int(streak(r)), avg_hold_min=float(np.mean(hold)),
        avg_loss_equity_full=float(cap * loss.mean()) if len(loss) else 0.0, worst_trade_equity_full=float(cap * r.min()),
        mean_position=float(frac.mean()), worst_trade_equity=float((frac * r).min()),
        share_trades_over_risk=float((frac * r < -RISK * 1.1).mean()),
        forward_test=dict(trades_to_confirm_observed_mean=need_trades(float(r.mean()), float(r.std(ddof=1)) if len(r) > 1 else 0.0)))


def crypto_book(m, sp, entry, cfg, risk=None, unit_no_stop=np.nan, limit=None):
    """Daily returns of an account that trades one rule, one position at a time, minute-exact.

    Each trade buys with the share f of the equity at the fill: f = 1 when `risk` is None, else
    min(1, risk / (unit + round-trip cost)), where unit is the distance from the signal bar's
    close (the last price known when the order is sized) to the stop, or `unit_no_stop` for a rule
    without a stop. The units bought are held until the exit. The account (cash + units x price)
    is marked at each UTC day's last close; the entry cost falls on the entry day and the exit
    cost on the exit day, as in engine.daily_mtm, which this reproduces when f = 1.

    With `limit`, the day's result is measured from the equity at 00:00 UTC with the position
    marked at each 1-minute close. At the first close where it is at or below -limit the position
    is sold at the next minute's open (same per-side cost) and no signal is taken until one that
    fills on the next UTC day; the same pause follows an ordinary exit that leaves the day at or
    below -limit. From the next day on the rule trades again, including signals that fall inside
    the time the cut trade would still have been open, so the trade list is simulated again after
    each such event. Returns (daily series, info); info lists the UTC days on which the limit
    was reached, those on which a position was sold early, and those on which a signal that
    would have been filled the same day was passed over."""
    o, c, day, dclose, n_days = m.o, m.c, m.day, m.day_close, m.n_days
    eq = np.full(n_days, np.nan)   # equity at each day's last close
    E, filled = 1.0, 0             # equity while flat; first day whose close is not written yet
    cut_days, skip_days, reached, taken, fracs = [], [], set(), 0, []
    start = 0                      # first signal bar that may still be taken
    while True:
        mask = entry if start == 0 else np.concatenate([np.zeros(start, bool), entry[start:]])
        tr = simulate(m.o, m.h, m.l, m.c, mask, sp["stop"], sp["target"], sp["max_hold"], sp["exit"], sp["last_bar"], sp["next_ok"])
        cost = cfg["fee"] + cfg["slip"](m.ts[tr["ent"]]) if len(tr["ent"]) else np.zeros(0)
        restart = None
        for k in range(len(tr["ent"])):
            j, e, x, ck = int(tr["sig"][k]), int(tr["ent"][k]), int(tr["ext"][k]), float(cost[k])
            if risk is None:
                f = 1.0
            else:
                unit = 1.0 - sp["stop"][j] / c[j] if sp["stop"] is not None and np.isfinite(sp["stop"][j]) else unit_no_stop
                f = min(1.0, risk / (max(unit, 0.0) + 2.0 * ck))
            d = int(day[e])
            if d > filled:
                eq[filled:d] = E
                filled = d
            day0 = eq[d - 1] if d > 0 else 1.0          # equity at 00:00 UTC of day d
            cash, units = E * (1.0 - f), E * f / (tr["epx"][k] * (1.0 + ck))
            taken += 1
            fracs.append(f)
            t0, event = e, False
            while True:
                b = min(x - 1, (d + 1) * 1440 - 1)       # closes at which the position can still be marked today
                hit = -1
                if limit is not None and b >= t0:
                    w = (cash + units * c[t0:b + 1]) / day0 - 1.0 <= -limit
                    i = int(w.argmax())
                    if w[i]:
                        hit = t0 + i
                if hit >= 0:                             # forced sale at the open of hit + 1 (<= x)
                    if day[hit + 1] != d:                # limit reached on the day's last close: sold at the next day's first open
                        eq[d] = cash + units * c[hit]
                        filled = d + 1
                    E = cash + units * o[hit + 1] * (1.0 - ck)
                    cut_days.append(d)
                    event = True
                    break
                if day[x] > d:                           # still open at the day's close
                    eq[d] = cash + units * dclose[d]
                    filled = d + 1
                    day0, d, t0 = eq[d], d + 1, (d + 1) * 1440
                    continue
                E = cash + units * tr["xpx"][k] * (1.0 - ck)   # ordinary exit today
                event = limit is not None and E / day0 - 1.0 <= -limit
                break
            if event:
                reached.add(d)
                resume = x if hit < 0 else hit + 1       # first signal bar the rule could have used again
                restart = max((d + 1) * 1440 - 1, resume)
                if entry[resume:restart].any():
                    skip_days.append(d)
                if sp["next_ok"] is not None:
                    restart = max(restart, int(sp["next_ok"][e]))
                break
        if restart is None:
            break
        start = restart
    eq[filled:] = E
    daily = eq / np.concatenate([[1.0], eq[:-1]]) - 1.0
    return daily, dict(cut_days=np.array(cut_days, dtype=int), skip_days=np.array(skip_days, dtype=int),
                       reached_days=np.array(sorted(reached), dtype=int), trades_taken=int(taken),
                       mean_position=float(np.mean(fracs)) if fracs else 0.0)


def limit_info(info, lo, hi):
    """The daily-limit events of crypto_book that fall on days [lo, hi)."""
    inside = lambda a: int(((a >= lo) & (a < hi)).sum())
    changed = np.union1d(info["cut_days"], info["skip_days"])
    return dict(trades_cut_by_limit=inside(info["cut_days"]), days_signal_skipped=inside(info["skip_days"]),
                days_limit_reached=inside(info["reached_days"]), days_limit_acted=inside(changed))


def month_of(first_day_epoch, n):
    """Calendar month (YYYYMM) of each of n consecutive UTC days starting at the given epoch day."""
    d = (first_day_epoch + np.arange(n)).astype("datetime64[D]")
    return (d.astype("datetime64[Y]").astype(int) + 1970) * 100 + d.astype("datetime64[M]").astype(int) % 12 + 1


# ============================================================================= crypto
def crypto_profile(m, tr, cost, stopdist, sizedist, sel, lo, hi, unit_no_stop, full, books, sens=False):
    """Profile of the trades in `sel` over days [lo, hi): full size, risk-based size, risk-based
    size with the daily loss limit, and the latter at half the planned risk. `books` holds the
    daily series of the whole sample (crypto_book); `stopdist` is measured from the fill and
    reported, `sizedist` from the signal close and used for sizing."""
    sub = {k: v[sel] for k, v in tr.items()}
    c, sd = cost[sel], stopdist[sel]
    r = sub["xpx"] * (1 - c) / (sub["epx"] * (1 + c)) - 1
    unit = np.maximum(sizedist[sel], 0.0) if np.isfinite(sd).any() else np.full(len(r), unit_no_stop)
    frac = np.minimum(1.0, RISK / (unit + 2.0 * c))
    month = month_of(m.ts[0] // 86400 + lo, hi - lo)
    out = trade_stats(r, sd, sub["reason"], sub["ext"] - sub["ent"], hi - lo, unit, frac, 1.0)
    out.update(full_size=book(full[lo:hi], month), risk_sized=book(books["risk_sized"][0][lo:hi], month))
    for tag in ("with_limits", "half_risk"):
        daily, info = books[tag]
        out[tag] = dict(book(daily[lo:hi], month), **limit_info(info, lo, hi), stop_sim=drawdown_sim(daily[lo:hi], TEST_DAYS["crypto"]))
        if sens:
            out[tag]["stop_sim_blocks"] = block_sens(daily[lo:hi], TEST_DAYS["crypto"])
    out["half_risk"]["mean_position"] = float(np.minimum(1.0, RISK / 2 / (unit + 2.0 * c)).mean())
    return out


def crypto(cache, top):
    out = {}
    for market in ("PAXG", "BTC"):
        m, cfg = rc.load(market, cache), rc.CFG[market]
        out[market] = {}
        for name, info in top["crypto"][market].items():
            fn = {**sc.STRATEGIES, **sc.PAXG_ONLY}[name][0]
            menu = at.WEEKEND_FILTERS if name.startswith("Weekend") else at.CRYPTO_FILTERS
            p, best = info["params"], info["best_in_sample"]
            res, fulls = {}, {}
            for tag, filt in (("base", None), ("improved", menu[best](m, p))):
                sp = fn(m, **p)
                entry = sp["entry"] if filt is None else sp["entry"] & filt
                tr = simulate(m.o, m.h, m.l, m.c, entry, sp["stop"], sp["target"], sp["max_hold"], sp["exit"],
                              sp["last_bar"], sp["next_ok"])
                cost = cfg["fee"] + cfg["slip"](m.ts[tr["ent"]])
                r = tr["xpx"] * (1 - cost) / (tr["epx"] * (1 + cost)) - 1
                has_stop = sp["stop"] is not None
                sd = (1.0 - sp["stop"][tr["sig"]] / tr["epx"]) if has_stop else np.full(len(r), np.nan)        # from the fill
                sz = (1.0 - sp["stop"][tr["sig"]] / m.c[tr["sig"]]) if has_stop else np.full(len(r), np.nan)   # from the signal close
                oos = m.day[tr["ext"]] >= m.split_day
                # a rule without a fixed stop is sized by the loss that 95% of its in-sample trades stayed within
                unit = -np.percentile(r[~oos], 5) if (~oos).any() else np.nan
                full = daily_mtm(tr, cost, cost, m.day_close, m.day, m.n_days)
                fulls[tag] = full
                if tag == "base" and info.get("proposal") == "bnb_fee":  # what the forward test scores as the changed rule
                    bnb = 0.00075 + cfg["slip"](m.ts[tr["ent"]])
                    fulls["tested"] = daily_mtm(tr, bnb, bnb, m.day_close, m.day, m.n_days)
                books = dict(risk_sized=crypto_book(m, sp, entry, cfg, RISK, unit),
                             with_limits=crypto_book(m, sp, entry, cfg, RISK, unit, DAY_LIMIT),
                             half_risk=crypto_book(m, sp, entry, cfg, RISK / 2, unit, DAY_LIMIT))
                assert np.allclose(crypto_book(m, sp, entry, cfg)[0], full, atol=1e-12)  # same accounting as engine.daily_mtm at full size
                res[tag] = dict(oos=crypto_profile(m, tr, cost, sd, sz, oos, m.split_day, m.n_days, unit, full, books, sens=tag == "base"),
                                full=crypto_profile(m, tr, cost, sd, sz, np.ones(len(r), bool), 0, m.n_days, unit, full, books))
            out[market][name] = dict(params=p, improvement=best, **res)
            if info.get("proposal") != "maker_orders":  # the maker-order test needs real orders and is not scored from bars
                tested = fulls.get("tested", fulls["improved"])
                sim = {seg: pass_sim(fulls["base"][sl], tested[sl], TEST_DAYS["crypto"])
                       for seg, sl in (("oos", slice(m.split_day, m.n_days)), ("full", slice(0, m.n_days)))}
                out[market][name]["pass_sim"] = sim
                print("[%s] %-32s chance of a pass in %d days: days repeat (OOS days) %.1f%%, (all days) %.1f%% | true average zero %.1f%% / %.1f%%" % (
                    market, name, TEST_DAYS["crypto"], sim["oos"]["repeat"]["p_pass"] * 100, sim["full"]["repeat"]["p_pass"] * 100,
                    sim["oos"]["zero"]["p_pass"] * 100, sim["full"]["zero"]["p_pass"] * 100))
            b = res["base"]["oos"]
            print("[%s] %-32s OOS %3d trades, win %.2f, avg loss %.2f%%, worst %.2f%%, stop dist median %s, streak %d | position %.0f%%, "
                  "worst trade %.2f%% of equity | sized %+.4f%%/d, MDD %.1f%%, worst day %.2f%%, days < -1%%: %d | with daily limit "
                  "%+.4f%%/d, MDD %.1f%%, worst day %.2f%%, limit reached on %d days (cut %d, signal skipped %d), worst month %.1f%%, account stops %d | half risk "
                  "%+.4f%%/d, MDD %.1f%%, position %.0f%%" % (
                      market, name, b["trades"], b["win"], b["avg_loss"] * 100, b["worst_trade"] * 100,
                      "none" if b["stop_dist_median"] is None else "%.2f%%" % (b["stop_dist_median"] * 100), b["max_losing_streak"],
                      b["mean_position"] * 100, b["worst_trade_equity"] * 100, b["risk_sized"]["mean_daily"] * 100,
                      b["risk_sized"]["mdd"] * 100, b["risk_sized"]["worst_day"] * 100, b["risk_sized"]["days_worse_than_limit"],
                      b["with_limits"]["mean_daily"] * 100, b["with_limits"]["mdd"] * 100, b["with_limits"]["worst_day"] * 100,
                      b["with_limits"]["days_limit_reached"], b["with_limits"]["trades_cut_by_limit"],
                      b["with_limits"]["days_signal_skipped"], b["with_limits"]["worst_month_low"] * 100, b["with_limits"]["months_account_stop"],
                      b["half_risk"]["mean_daily"] * 100, b["half_risk"]["mdd"] * 100, b["half_risk"]["mean_position"] * 100))
    # weekend reversion: what the fee lever is worth when the threshold is re-selected in-sample at each fee
    m, cfg = rc.load("PAXG", cache), rc.CFG["PAXG"]
    fn, grid, _ = sc.PAXG_ONLY["Weekend dislocation reversion"]
    fees = {}
    for label, fee in (("standard 0.10% per side", 0.0010), ("BNB discount 0.075% per side", 0.00075),
                       ("0.05% per side", 0.0005), ("zero fee", 0.0)):
        rows = []
        for p in grid:
            sp = fn(m, **p)
            tr = simulate(m.o, m.h, m.l, m.c, sp["entry"], sp["stop"], sp["target"], sp["max_hold"], sp["exit"], sp["last_bar"], sp["next_ok"])
            ev = rc.evaluate(m, cfg, tr, fee)
            rows.append((ev["is"]["mean_daily"], p, ev))
        best = max(rows, key=lambda x: x[0])
        fees[label] = dict(params=best[1], is_mean_daily=best[2]["is"]["mean_daily"], oos_mean_daily=best[2]["oos"]["mean_daily"],
                           oos_trades=best[2]["oos"].get("trades", 0), oos_mdd=best[2]["oos"]["mdd"], oos_t=best[2]["oos"]["t"])
        print("[PAXG] weekend reversion at %-28s -> %s: IS %+.4f%%/d, OOS %+.4f%%/d (%d trades, t %.2f)" % (
            label, best[1], best[0] * 100, fees[label]["oos_mean_daily"] * 100, fees[label]["oos_trades"], fees[label]["oos_t"]))
    out["PAXG"]["weekend_fee_lever"] = fees
    out["BTC"]["dip_ladder_maker_lever"] = maker_lever(cache, top)
    return out


def maker_lever(cache, top):
    """Dip buy executed with resting limit orders on a pair with a 0% maker fee (BTC/FDUSD):
    no fee on the entry or on target exits, the standard taker fee plus slippage on stop and time
    exits. Estimated on the BTC/USDT trade list with unchanged fill prices (an optimistic assumption)."""
    m, cfg = rc.load("BTC", cache), rc.CFG["BTC"]
    name = "Volatility-scaled dip buy"
    p = top["crypto"]["BTC"].get(name, {}).get("params") or {"tf": 5, "kdip": 2.0}
    sp = sc.dip_ladder(m, **p)
    tr = simulate(m.o, m.h, m.l, m.c, sp["entry"], sp["stop"], sp["target"], sp["max_hold"], sp["exit"], sp["last_bar"], sp["next_ok"])
    taker = cfg["fee"] + cfg["slip"](m.ts[tr["ent"]])
    day = m.day[tr["ext"]]
    res = {"params": p, "target_exit_share": float((tr["reason"] == 1).mean())}
    for label, c_in, c_out in (("taker", taker, taker), ("maker", np.zeros(len(taker)), np.where(tr["reason"] == 1, 0.0, taker))):
        r = tr["xpx"] * (1 - c_out) / (tr["epx"] * (1 + c_in)) - 1
        full = daily_mtm(tr, c_in, c_out, m.day_close, m.day, m.n_days)
        row = {}
        for seg, sel, sl in (("is", day < m.split_day, slice(0, m.split_day)), ("oos", day >= m.split_day, slice(m.split_day, m.n_days))):
            st = stats(full[sl], r[sel])
            row.update({f"{seg}_mean_daily": st["mean_daily"], f"{seg}_t": st["t"], f"{seg}_mdd": st["mdd"], f"{seg}_trades": st["trades"]})
        res[label] = row
        print("[BTC] dip buy, %-5s fees: IS %+.4f%%/d, OOS %+.4f%%/d (t %.2f, MDD %.1f%%)" % (
            label, row["is_mean_daily"] * 100, row["oos_mean_daily"] * 100, row["oos_t"], row["oos_mdd"] * 100))
    return res


# ============================================================================= stocks
def stock_candidates(syms, spy, fn, p):
    """run_stocks.candidates plus four columns: the distance to the stop from the fill, the exit
    reason, the signal bar's close and the distance to the stop from that close (what is known
    when the order is sized)."""
    rows = []
    for si, n in enumerate(rs.UNIVERSE):
        s = syms[n]
        sp = fn(s, spy, **p)
        tr = simulate(s.o, s.h, s.l, s.c, sp["entry"], sp["stop"], sp["target"], sp["max_hold"], sp["exit"], s.last_bar, s.next_ok)
        if len(tr["ent"]) == 0:
            continue
        day = tr["ent"] // ss.M
        score = np.nan_to_num(np.asarray(sp["score"], dtype=float)[day], nan=-1e9, posinf=1e9, neginf=-1e9)
        sig = s.c[tr["sig"]]
        sd = (1.0 - sp["stop"][tr["sig"]] / tr["epx"]) if sp["stop"] is not None else np.full(len(day), np.nan)
        sz = (1.0 - sp["stop"][tr["sig"]] / sig) if sp["stop"] is not None else np.full(len(day), np.nan)
        rows.append(np.column_stack([day, tr["ent"] % ss.M, score, tr["epx"], tr["xpx"], np.full(len(day), si),
                                     tr["ext"] - tr["ent"], sd, tr["reason"], sig, sz]))
    return np.concatenate(rows) if rows else np.zeros((0, 11))


def stock_pnl(notional, epx, xpx):
    """Net result of one stock trade in dollars, with run_stocks' cost model at this position size
    (the minimum commission weighs more on a smaller order)."""
    buy = epx * (1 + rs.SLIPPAGE) + rs.HALF_SPREAD
    sell = xpx * (1 - rs.SLIPPAGE) - rs.HALF_SPREAD
    shares = notional / buy
    proceeds = shares * sell
    fee_in = np.minimum(np.maximum(rs.MIN_FEE, rs.PER_SHARE * shares), 0.05 * notional)
    fee_out = np.minimum(np.maximum(rs.MIN_FEE, rs.PER_SHARE * shares), 0.05 * proceeds)
    return proceeds - fee_out - fee_in - notional


def stock_sizes(px, unit, risk=RISK):
    """Dollars per trade: risk x account / (stop distance + round-trip cost), at most one slot.
    `px` is the signal bar's close and `unit` the distance from it to the stop: the order is sized
    before the fill is known."""
    slot = rs.ACCOUNT / rs.SLOTS
    n = np.full(len(px), slot)
    for _ in range(50):  # the cost share depends on the size through the minimum commission
        cost = -stock_pnl(n, px, px) / n
        n = np.minimum(slot, risk * rs.ACCOUNT / (unit + cost))
    return n


def stocks_limited(syms, kept, notional, n_days, limit=DAY_LIMIT):
    """Daily returns on the account with the daily loss limit enforced. Positions are marked at
    each 1-minute close at what a sale would realise after costs; when the day is down `limit` of
    the account, open positions are sold at the next minute's open and later entries are skipped."""
    daily = np.zeros(n_days)
    cut = skipped = reached = acted = 0
    day = kept[:, 0].astype(int)
    for d in np.unique(day):
        rows = np.flatnonzero(day == d)
        em, hold = kept[rows, 1].astype(int), kept[rows, 6].astype(int)
        xm = em + hold                                    # minute of the natural exit
        path = np.zeros((len(rows), ss.M))                # running result of each trade, in dollars
        for j, k in enumerate(rows):
            s = syms[rs.UNIVERSE[int(kept[k, 5])]]
            if xm[j] > em[j]:
                path[j, em[j]:xm[j]] = stock_pnl(notional[k], kept[k, 3], s.C[d, em[j]:xm[j]])
            path[j, xm[j]:] = stock_pnl(notional[k], kept[k, 3], kept[k, 4])
        below = path.sum(0) <= -limit * rs.ACCOUNT
        if not below.any():
            daily[d] = path[:, -1].sum() / rs.ACCOUNT
            continue
        t = int(below.argmax())                           # first close at or below the limit
        reached += 1
        before = cut + skipped
        total = 0.0
        for j, k in enumerate(rows):
            if em[j] > t:                                 # not entered yet: skipped
                skipped += 1
            elif xm[j] <= t:                              # already closed
                total += path[j, -1]
            else:                                         # open: sold at the next minute's open (the natural exit if it comes first)
                s = syms[rs.UNIVERSE[int(kept[k, 5])]]
                total += stock_pnl(notional[k], kept[k, 3], s.O[d, t + 1]) if t + 1 < xm[j] else path[j, -1]
                cut += t + 1 < xm[j]
        daily[d] = total / rs.ACCOUNT
        acted += cut + skipped > before                   # the limit changed the day's result
    return daily, dict(trades_cut_by_limit=int(cut), trades_skipped_by_limit=int(skipped), days_limit_reached=int(reached),
                       days_limit_acted=int(acted))


def stock_profile(syms, days, kept, r, sel_days, unit_no_stop, sens=False):
    """kept: the trades the portfolio took (rs.portfolio); r: their net return on a full slot."""
    idx = np.flatnonzero(sel_days)
    sel = np.isin(kept[:, 0].astype(int), idx)
    k, r = kept[sel], r[sel]
    sd = k[:, 7]
    unit = np.where(np.isfinite(k[:, 10]), np.maximum(k[:, 10], 0.0), unit_no_stop)
    slot = rs.ACCOUNT / rs.SLOTS
    notional, half = stock_sizes(k[:, 9], unit), stock_sizes(k[:, 9], unit, RISK / 2)
    month = np.array([int(d[:4]) * 100 + int(d[5:7]) for d in days[sel_days]])
    d_of = k[:, 0].astype(int)
    full = np.zeros(len(days)); np.add.at(full, d_of, stock_pnl(np.full(len(k), slot), k[:, 3], k[:, 4]) / rs.ACCOUNT)
    sized_r = stock_pnl(notional, k[:, 3], k[:, 4]) / rs.ACCOUNT
    sized = np.zeros(len(days)); np.add.at(sized, d_of, sized_r)
    limited, info = stocks_limited(syms, k, notional, len(days))
    limited_half, info_half = stocks_limited(syms, k, half, len(days))
    assert np.allclose(stock_pnl(np.full(len(k), slot), k[:, 3], k[:, 4]) / slot, r)  # same cost model as run_stocks.portfolio
    out = trade_stats(r, sd, k[:, 8], k[:, 6], int(sel_days.sum()), unit, notional / rs.ACCOUNT, 1.0 / rs.SLOTS)
    out["worst_trade_equity"] = float(sized_r.min())
    out["share_trades_over_risk"] = float((sized_r < -RISK * 1.1).mean())
    out.update(full_size=book(full[sel_days], month), risk_sized=book(sized[sel_days], month),
               with_limits=dict(book(limited[sel_days], month), **info,
                                stop_sim=drawdown_sim(limited[sel_days], TEST_DAYS["stocks"])),
               half_risk=dict(book(limited_half[sel_days], month), **info_half, mean_position=float((half / rs.ACCOUNT).mean()),
                              worst_trade_equity=float((stock_pnl(half, k[:, 3], k[:, 4]) / rs.ACCOUNT).min()),
                              share_at_cap=float((half >= slot * (1 - 1e-9)).mean()),
                              stop_sim=drawdown_sim(limited_half[sel_days], TEST_DAYS["stocks"])))
    out["share_at_cap"] = float((notional >= slot * (1 - 1e-9)).mean())
    if sens:
        out["with_limits"]["stop_sim_blocks"] = block_sens(limited[sel_days], TEST_DAYS["stocks"])
        out["half_risk"]["stop_sim_blocks"] = block_sens(limited_half[sel_days], TEST_DAYS["stocks"])
    # round-trip cost as a share of the position at each size (the minimum commission weighs more on a small order)
    cost = lambda n: float((-stock_pnl(n, k[:, 3], k[:, 3]) / n).mean())
    out["cost_share"] = dict(full_slot=cost(np.full(len(k), slot)), risk_sized=cost(notional), half_risk=cost(half))
    return out


def sizing_example(price=150.0, stop=0.0102):
    """Worked example of the sizing rule for one stock order (run_stocks' account and cost model)."""
    out = dict(account=rs.ACCOUNT, price=price, stop_distance=stop)
    for tag, risk in (("planned", RISK), ("first_year", RISK / 2)):
        n = float(stock_sizes(np.array([price]), np.array([stop]), risk)[0])
        buy = price * (1 + rs.SLIPPAGE) + rs.HALF_SPREAD
        out[tag] = dict(risk=risk, dollars=n, shares=int(n // buy), cost_share=float(-stock_pnl(np.array([n]), price, price)[0] / n),
                        loss_if_stopped=float(-stock_pnl(np.array([n]), price, price * (1 - stop))[0]))
    return out


def stocks(cache, top):
    syms, days = rs.load(cache)
    spy = syms["SPY"]
    pre = days < rs.SPLIT
    menu = at.stock_menu(syms, spy)
    oc = np.nan_to_num(np.mean([syms[n].dclose / syms[n].dopen - 1 for n in rs.UNIVERSE], axis=0))  # the stocks' open-to-close return
    out = {}
    for name, info in top["stocks"]["improvements"].items():
        fn, p, best = ss.STRATEGIES[name][0], info["params"], info["best_in_sample"]
        res, fulls = {}, {}
        for tag, filt in (("base", None), ("improved", menu[best])):
            c = stock_candidates(syms, spy, fn, p)
            if filt is not None:
                c = c[filt(c, rs.UNIVERSE)]
            daily, r, kept = rs.portfolio(c, len(days))
            fulls[tag] = daily
            is_tr = np.isin(kept[:, 0].astype(int), np.flatnonzero(pre))
            unit = -np.percentile(r[is_tr], 5) if is_tr.any() else np.nan
            res[tag] = dict(oos=stock_profile(syms, days, kept, r, ~pre, unit, sens=tag == "base"),
                            full=stock_profile(syms, days, kept, r, np.ones(len(days), bool), unit))
            assert abs(res[tag]["full"]["full_size"]["mean_daily"] - daily.mean()) < 1e-12
        out[name] = dict(params=p, improvement=best, **res)
        sim = {seg: pass_sim(fulls["base"][sel], fulls["improved"][sel], TEST_DAYS["stocks"], market=oc[sel])
               for seg, sel in (("oos", ~pre), ("is", pre), ("full", np.ones(len(days), bool)))}
        out[name]["pass_sim"] = sim
        out[name]["pass_sim_blocks"] = {seg: pass_sens(fulls["base"][sel], fulls["improved"][sel], TEST_DAYS["stocks"], market=oc[sel])
                                        for seg, sel in (("oos", ~pre), ("full", np.ones(len(days), bool)))}
        print("[STOCKS] %-34s chance of a pass in %d sessions, days repeat: OOS days %.1f%% (mean and t %.1f%%, not below base %.1f%%, alpha %.1f%%, "
              "down days %.1f%%, old rule %.2f%%), IS days %.1f%%, all days %.1f%% | true average zero: %.1f%% / %.1f%% / %.1f%%" % (
                  name, TEST_DAYS["stocks"], sim["oos"]["repeat"]["p_pass"] * 100, sim["oos"]["repeat"]["p_mean_t"] * 100,
                  sim["oos"]["repeat"]["p_not_below_base"] * 100, sim["oos"]["repeat"]["p_alpha"] * 100, sim["oos"]["repeat"]["p_down_days"] * 100,
                  sim["oos"]["repeat"]["p_pass_down_day_rule"] * 100, sim["is"]["repeat"]["p_pass"] * 100, sim["full"]["repeat"]["p_pass"] * 100,
                  sim["oos"]["zero"]["p_pass"] * 100, sim["is"]["zero"]["p_pass"] * 100, sim["full"]["zero"]["p_pass"] * 100))
        b = res["base"]["oos"]
        print("[STOCKS] %-34s OOS %3d trades, win %.2f, avg loss %.2f%%, worst %.2f%%, stop dist median %.2f%%, streak %d | position "
              "%.0f%%, worst trade %.2f%% of equity | sized %+.4f%%/d, MDD %.1f%%, worst day %.2f%%, days < -1%%: %d | with daily limit "
              "%+.4f%%/d, MDD %.1f%%, worst day %.2f%%, limit reached on %d days (cut %d, skipped %d), worst month %.1f%%, account stops %d | half risk "
              "%+.4f%%/d, MDD %.1f%%, position %.0f%%, at the cap %.0f%%" % (
                  name, b["trades"], b["win"], b["avg_loss"] * 100, b["worst_trade"] * 100, b["stop_dist_median"] * 100,
                  b["max_losing_streak"], b["mean_position"] * 100, b["worst_trade_equity"] * 100, b["risk_sized"]["mean_daily"] * 100,
                  b["risk_sized"]["mdd"] * 100, b["risk_sized"]["worst_day"] * 100, b["risk_sized"]["days_worse_than_limit"],
                  b["with_limits"]["mean_daily"] * 100, b["with_limits"]["mdd"] * 100, b["with_limits"]["worst_day"] * 100,
                  b["with_limits"]["days_limit_reached"], b["with_limits"]["trades_cut_by_limit"],
                  b["with_limits"]["trades_skipped_by_limit"], b["with_limits"]["worst_month_low"] * 100,
                  b["with_limits"]["months_account_stop"], b["half_risk"]["mean_daily"] * 100, b["half_risk"]["mdd"] * 100,
                  b["half_risk"]["mean_position"] * 100, b["half_risk"]["share_at_cap"] * 100))
    return out


if __name__ == "__main__":
    ccache, scache, outp = sys.argv[1:4]
    top = json.load(open("results/top_candidates.json"))
    res = dict(risk_per_trade=RISK, daily_loss_limit=DAY_LIMIT, monthly_account_stop=MONTH_LIMIT, drawdown_cap=DD_CAP,
               crypto=crypto(ccache, top), stocks=stocks(scache, top), sizing_example=sizing_example())
    json.dump(res, open(outp, "w"), indent=1, default=float)
    print("saved", outp)
