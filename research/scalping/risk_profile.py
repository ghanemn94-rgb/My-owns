"""Risk profile of the top-ranked candidates, used for the trading guidelines in REPORT.md.

  python risk_profile.py CACHE_CRYPTO CACHE_STOCKS OUT_JSON

For each candidate (frozen parameters, base rule and the proposed improvement) it reports
  * per-trade statistics: distance to the stop at entry, average and tail losses, losing streaks;
  * the same trades at risk-based size: position = RISK / (stop distance + round-trip cost),
    capped at the available cash, so that a stopped trade costs about RISK of account equity;
  * the same book with the daily loss limit enforced: the day's result is measured from the
    equity at the start of the day with open positions marked at each 1-minute close; when it
    reaches -DAY_LIMIT everything is sold at the next minute's open and nothing is bought until
    the next day (00:00 UTC for crypto, the next session for stocks);
  * how often the monthly account stop (MONTH_LIMIT below month-start equity) would have triggered;
  * the number of forward trades needed to confirm an edge on fresh data.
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


def drawdown_sim(daily, length, paths=5000, block=10, seed=7):
    """How deep a drawdown the backtest's own days imply over a test of `length` days.

    Stationary bootstrap (mean block 10 days) of the daily series: the median and the 95th
    percentile of the maximum drawdown, and the chance of reaching DD_CAP, for the series as
    measured, re-centred to a zero average, and both again at half the position size."""
    rng = np.random.default_rng(seed)
    n = len(daily)
    idx = np.empty((paths, length), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n, paths)
    jump = rng.random((paths, length)) < 1.0 / block
    new = rng.integers(0, n, (paths, length))
    for t in range(1, length):
        idx[:, t] = np.where(jump[:, t], new[:, t], (idx[:, t - 1] + 1) % n)
    out = dict(days=int(length), paths=int(paths))
    for tag, x in (("as_measured", daily), ("zero_mean", daily - daily.mean()), ("half_size", 0.5 * daily),
                   ("half_size_zero_mean", 0.5 * (daily - daily.mean()))):
        eq = np.cumprod(1.0 + x[idx], axis=1)
        dd = (eq / np.maximum(1.0, np.maximum.accumulate(eq, axis=1)) - 1.0).min(axis=1)
        out[tag] = dict(mdd_median=float(np.median(dd)), mdd_p95=float(np.percentile(dd, 5)),
                        p_reach_cap=float((dd <= -DD_CAP).mean()), p_reach_half_cap=float((dd <= -DD_CAP / 2).mean()))
    return out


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


def crypto_limited(m, tr, cost, frac, limit=DAY_LIMIT):
    """Daily returns of a sized book of one-at-a-time trades with the daily loss limit enforced.

    The day's result is measured from the equity at 00:00 UTC, the open position marked at each
    1-minute close (as in engine.daily_mtm: entry cost on the entry day, later days against the
    previous daily close). At the first close where it is at or below -limit the position is sold
    at the next minute's open (same per-side cost) and no entry is taken for the rest of that UTC
    day; a trade cut this way is not re-entered. Returns (daily series, info)."""
    o, c, day, dclose = m.o, m.c, m.day, m.day_close
    fac = np.ones(m.n_days)
    flat = np.zeros(m.n_days, bool)  # limit reached: no entries for the rest of this day
    cut = skipped = 0
    for k in range(len(tr["ent"])):
        e, x, f, ck = int(tr["ent"][k]), int(tr["ext"][k]), float(frac[k]), float(cost[k])
        if flat[day[e]]:
            skipped += 1
            continue
        ref, t0, final = tr["epx"][k] * (1.0 + ck), e, tr["xpx"][k] * (1.0 - ck)
        while True:
            d = int(day[t0])
            last = (d + 1) * 1440 - 1                    # last minute of day d
            b = min(x - 1, last)                         # closes at which the position can still be marked today
            hit = -1
            if b >= t0:
                w = fac[d] * (1.0 + f * (c[t0:b + 1] / ref - 1.0)) - 1.0 <= -limit
                i = int(w.argmax())
                if w[i]:
                    hit = t0 + i
            if hit >= 0:                                 # forced sale at the open of hit + 1 (<= x)
                px = o[hit + 1] * (1.0 - ck)
                if day[hit + 1] == d:
                    fac[d] *= 1.0 + f * (px / ref - 1.0)
                else:                                    # limit reached on the day's last close: sold at the next day's first open
                    fac[d] *= 1.0 + f * (c[hit] / ref - 1.0)
                    fac[d + 1] *= 1.0 + f * (px / c[hit] - 1.0)
                flat[d] = True
                cut += 1
                break
            if day[x] > d:                               # still open at the day's close
                fac[d] *= 1.0 + f * (dclose[d] / ref - 1.0)
                ref, t0 = dclose[d], (d + 1) * 1440
                continue
            fac[d] *= 1.0 + f * (final / ref - 1.0)      # natural exit today
            flat[d] |= fac[d] - 1.0 <= -limit
            break
    return fac - 1.0, dict(trades_cut_by_limit=int(cut), trades_skipped_by_limit=int(skipped), days_limit_acted=int(flat.sum()))


def month_of(first_day_epoch, n):
    """Calendar month (YYYYMM) of each of n consecutive UTC days starting at the given epoch day."""
    d = (first_day_epoch + np.arange(n)).astype("datetime64[D]")
    return (d.astype("datetime64[Y]").astype(int) + 1970) * 100 + d.astype("datetime64[M]").astype(int) % 12 + 1


# ============================================================================= crypto
def crypto_profile(m, tr, cost, stopdist, sel, lo, hi, unit_no_stop):
    """Profile of the trades in `sel` over days [lo, hi): full size, risk-based size, and
    risk-based size with the daily loss limit."""
    sub = {k: v[sel] for k, v in tr.items()}
    c, sd = cost[sel], stopdist[sel]
    r = sub["xpx"] * (1 - c) / (sub["epx"] * (1 + c)) - 1
    unit = sd if np.isfinite(sd).any() else np.full(len(r), unit_no_stop)
    frac = np.minimum(1.0, RISK / (unit + 2.0 * c))
    month = month_of(m.ts[0] // 86400 + lo, hi - lo)
    series = lambda f: daily_mtm(sub, c, c, m.day_close, m.day, m.n_days, f)[lo:hi]
    limited, info = crypto_limited(m, sub, c, frac)
    out = trade_stats(r, sd, sub["reason"], sub["ext"] - sub["ent"], hi - lo, unit, frac, 1.0)
    out.update(full_size=book(series(1.0), month), risk_sized=book(series(frac), month),
               with_limits=dict(book(limited[lo:hi], month), **info,
                                stop_sim=drawdown_sim(limited[lo:hi], TEST_DAYS["crypto"])))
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
            res = {}
            for tag, filt in (("base", None), ("improved", menu[best](m, p))):
                sp = fn(m, **p)
                entry = sp["entry"] if filt is None else sp["entry"] & filt
                tr = simulate(m.o, m.h, m.l, m.c, entry, sp["stop"], sp["target"], sp["max_hold"], sp["exit"],
                              sp["last_bar"], sp["next_ok"])
                cost = cfg["fee"] + cfg["slip"](m.ts[tr["ent"]])
                r = tr["xpx"] * (1 - cost) / (tr["epx"] * (1 + cost)) - 1
                sd = (1.0 - sp["stop"][tr["sig"]] / tr["epx"]) if sp["stop"] is not None else np.full(len(r), np.nan)
                oos = m.day[tr["ext"]] >= m.split_day
                # a rule without a fixed stop is sized by the loss that 95% of its in-sample trades stayed within
                unit = -np.percentile(r[~oos], 5) if (~oos).any() else np.nan
                res[tag] = dict(oos=crypto_profile(m, tr, cost, sd, oos, m.split_day, m.n_days, unit),
                                full=crypto_profile(m, tr, cost, sd, np.ones(len(r), bool), 0, m.n_days, unit))
            out[market][name] = dict(params=p, improvement=best, **res)
            b = res["base"]["oos"]
            print("[%s] %-32s OOS %3d trades, win %.2f, avg loss %.2f%%, worst %.2f%%, stop dist median %s, streak %d | position %.0f%%, "
                  "worst trade %.2f%% of equity | sized %+.4f%%/d, MDD %.1f%%, worst day %.2f%%, days < -1%%: %d | with daily limit "
                  "%+.4f%%/d, MDD %.1f%%, worst day %.2f%%, limit days %d (cut %d, skipped %d), worst month %.1f%%, account stops %d" % (
                      market, name, b["trades"], b["win"], b["avg_loss"] * 100, b["worst_trade"] * 100,
                      "none" if b["stop_dist_median"] is None else "%.2f%%" % (b["stop_dist_median"] * 100), b["max_losing_streak"],
                      b["mean_position"] * 100, b["worst_trade_equity"] * 100, b["risk_sized"]["mean_daily"] * 100,
                      b["risk_sized"]["mdd"] * 100, b["risk_sized"]["worst_day"] * 100, b["risk_sized"]["days_worse_than_limit"],
                      b["with_limits"]["mean_daily"] * 100, b["with_limits"]["mdd"] * 100, b["with_limits"]["worst_day"] * 100,
                      b["with_limits"]["days_limit_acted"], b["with_limits"]["trades_cut_by_limit"],
                      b["with_limits"]["trades_skipped_by_limit"], b["with_limits"]["worst_month_low"] * 100,
                      b["with_limits"]["months_account_stop"]))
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
    """run_stocks.candidates plus the distance to the stop at entry and the exit reason (last two columns)."""
    rows = []
    for si, n in enumerate(rs.UNIVERSE):
        s = syms[n]
        sp = fn(s, spy, **p)
        tr = simulate(s.o, s.h, s.l, s.c, sp["entry"], sp["stop"], sp["target"], sp["max_hold"], sp["exit"], s.last_bar, s.next_ok)
        if len(tr["ent"]) == 0:
            continue
        day = tr["ent"] // ss.M
        score = np.nan_to_num(np.asarray(sp["score"], dtype=float)[day], nan=-1e9, posinf=1e9, neginf=-1e9)
        sd = (1.0 - sp["stop"][tr["sig"]] / tr["epx"]) if sp["stop"] is not None else np.full(len(day), np.nan)
        rows.append(np.column_stack([day, tr["ent"] % ss.M, score, tr["epx"], tr["xpx"], np.full(len(day), si),
                                     tr["ext"] - tr["ent"], sd, tr["reason"]]))
    return np.concatenate(rows) if rows else np.zeros((0, 9))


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


def stock_sizes(epx, unit):
    """Dollars per trade: RISK of the account / (stop distance + round-trip cost), at most one slot."""
    slot = rs.ACCOUNT / rs.SLOTS
    n = np.full(len(epx), slot)
    for _ in range(4):  # the cost share depends on the size through the minimum commission
        cost = -stock_pnl(n, epx, epx) / n
        n = np.minimum(slot, RISK * rs.ACCOUNT / (unit + cost))
    return n


def stocks_limited(syms, kept, notional, n_days, limit=DAY_LIMIT):
    """Daily returns on the account with the daily loss limit enforced. Positions are marked at
    each 1-minute close at what a sale would realise after costs; when the day is down `limit` of
    the account, open positions are sold at the next minute's open and later entries are skipped."""
    daily = np.zeros(n_days)
    cut = skipped = acted = 0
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
        acted += 1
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
    return daily, dict(trades_cut_by_limit=int(cut), trades_skipped_by_limit=int(skipped), days_limit_acted=int(acted))


def stock_profile(syms, days, kept, r, sel_days, unit_no_stop):
    """kept: the trades the portfolio took (rs.portfolio); r: their net return on a full slot."""
    idx = np.flatnonzero(sel_days)
    sel = np.isin(kept[:, 0].astype(int), idx)
    k, r = kept[sel], r[sel]
    sd = k[:, 7]
    unit = np.where(np.isfinite(sd), sd, unit_no_stop)
    slot = rs.ACCOUNT / rs.SLOTS
    notional = stock_sizes(k[:, 3], unit)
    month = np.array([int(d[:4]) * 100 + int(d[5:7]) for d in days[sel_days]])
    d_of = k[:, 0].astype(int)
    full = np.zeros(len(days)); np.add.at(full, d_of, stock_pnl(np.full(len(k), slot), k[:, 3], k[:, 4]) / rs.ACCOUNT)
    sized_r = stock_pnl(notional, k[:, 3], k[:, 4]) / rs.ACCOUNT
    sized = np.zeros(len(days)); np.add.at(sized, d_of, sized_r)
    limited, info = stocks_limited(syms, k, notional, len(days))
    assert np.allclose(stock_pnl(np.full(len(k), slot), k[:, 3], k[:, 4]) / slot, r)  # same cost model as run_stocks.portfolio
    out = trade_stats(r, sd, k[:, 8], k[:, 6], int(sel_days.sum()), unit, notional / rs.ACCOUNT, 1.0 / rs.SLOTS)
    out["worst_trade_equity"] = float(sized_r.min())
    out["share_trades_over_risk"] = float((sized_r < -RISK * 1.1).mean())
    out.update(full_size=book(full[sel_days], month), risk_sized=book(sized[sel_days], month),
               with_limits=dict(book(limited[sel_days], month), **info,
                                stop_sim=drawdown_sim(limited[sel_days], TEST_DAYS["stocks"])))
    return out


def stocks(cache, top):
    syms, days = rs.load(cache)
    spy = syms["SPY"]
    pre = days < rs.SPLIT
    menu = at.stock_menu(syms, spy)
    out = {}
    for name, info in top["stocks"]["improvements"].items():
        fn, p, best = ss.STRATEGIES[name][0], info["params"], info["best_in_sample"]
        res = {}
        for tag, filt in (("base", None), ("improved", menu[best])):
            c = stock_candidates(syms, spy, fn, p)
            if filt is not None:
                c = c[filt(c, rs.UNIVERSE)]
            daily, r, kept = rs.portfolio(c, len(days))
            is_tr = np.isin(kept[:, 0].astype(int), np.flatnonzero(pre))
            unit = -np.percentile(r[is_tr], 5) if is_tr.any() else np.nan
            res[tag] = dict(oos=stock_profile(syms, days, kept, r, ~pre, unit),
                            full=stock_profile(syms, days, kept, r, np.ones(len(days), bool), unit))
            assert abs(res[tag]["full"]["full_size"]["mean_daily"] - daily.mean()) < 1e-12
        out[name] = dict(params=p, improvement=best, **res)
        b = res["base"]["oos"]
        print("[STOCKS] %-34s OOS %3d trades, win %.2f, avg loss %.2f%%, worst %.2f%%, stop dist median %.2f%%, streak %d | position "
              "%.0f%%, worst trade %.2f%% of equity | sized %+.4f%%/d, MDD %.1f%%, worst day %.2f%%, days < -1%%: %d | with daily limit "
              "%+.4f%%/d, MDD %.1f%%, worst day %.2f%%, limit days %d (cut %d, skipped %d), worst month %.1f%%, account stops %d" % (
                  name, b["trades"], b["win"], b["avg_loss"] * 100, b["worst_trade"] * 100, b["stop_dist_median"] * 100,
                  b["max_losing_streak"], b["mean_position"] * 100, b["worst_trade_equity"] * 100, b["risk_sized"]["mean_daily"] * 100,
                  b["risk_sized"]["mdd"] * 100, b["risk_sized"]["worst_day"] * 100, b["risk_sized"]["days_worse_than_limit"],
                  b["with_limits"]["mean_daily"] * 100, b["with_limits"]["mdd"] * 100, b["with_limits"]["worst_day"] * 100,
                  b["with_limits"]["days_limit_acted"], b["with_limits"]["trades_cut_by_limit"],
                  b["with_limits"]["trades_skipped_by_limit"], b["with_limits"]["worst_month_low"] * 100,
                  b["with_limits"]["months_account_stop"]))
    return out


if __name__ == "__main__":
    ccache, scache, outp = sys.argv[1:4]
    top = json.load(open("results/top_candidates.json"))
    res = dict(risk_per_trade=RISK, daily_loss_limit=DAY_LIMIT, monthly_account_stop=MONTH_LIMIT, drawdown_cap=DD_CAP,
               crypto=crypto(ccache, top), stocks=stocks(scache, top))
    json.dump(res, open(outp, "w"), indent=1, default=float)
    print("saved", outp)
