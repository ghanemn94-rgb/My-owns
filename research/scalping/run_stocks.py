"""Run the stock strategy library on 1-minute bars of Shariah-screened U.S. stocks.

  python run_stocks.py CACHE_STOCKS_DIR OUT_JSON

Portfolio model (cash account, no margin, no shorting):
  * equity is split into SLOTS equal slots; each slot buys once per day (T+1 settlement means
    sale proceeds are not re-used the same day), each stock trades at most once per day;
  * when more signals than slots occur, earlier signals win, ties broken by the strategy's
    score (default: opening relative volume, i.e. "stocks in play");
  * each trade commits a dollar amount, so the number of shares is fractional (a sensitivity
    rounds it down to whole shares);
  * commission per side = max(MIN_FEE, PER_SHARE * shares), capped at 5% of the trade value,
    including 15% VAT; plus half a cent of spread per share and 1 bp of slippage per side.
Selection protocol: best in-sample parameter set -> report its out-of-sample result.
"""
import json
import sys

import numpy as np

from engine import simulate, stats
from strategies_stocks import M, STRATEGIES, Sym

# Rated HALAL by Abyan's screen on 2026-12-08 and with >= 90% one-minute bar coverage in the dataset
UNIVERSE = ["AAPL", "AMD", "AVGO", "CSCO", "INTC", "KO", "MRK", "MU", "NKE", "NVDA", "ORCL", "OXY", "SLB", "TSLA", "XOM"]
SPLIT = "2026-04-01"
ACCOUNT, SLOTS = 20_000.0, 2
VAT = 0.15
# Base case: Abyan's standard U.S. equity commission (twice the discounted first-month rate; the
# connector marks "standard = double" as needing confirmation), with VAT on the commission.
PER_SHARE, MIN_FEE = 0.015 * (1 + VAT), 1.89 * (1 + VAT)
HALF_SPREAD, SLIPPAGE = 0.005, 0.0001  # half a cent per share + 1 bp per side
# Other commission schedules for the sensitivity table. sell_frac / sell_per_share are regulatory
# fees passed on by some brokers on sales (SEC Section 31 fee, FINRA trading activity fee).
SCHEDULES = {
    "abyan_discount": dict(per_share=0.0075 * (1 + VAT), min_fee=0.945 * (1 + VAT)),
    "derayah": dict(per_share=0.0199 * (1 + VAT), min_fee=1.99 * (1 + VAT), sell_frac=0.0000206, sell_per_share=0.000195),
}


STOP_STRESS = 0.0005  # sensitivity: a stop also triggers when the recorded low comes within 5 bps of it
SLIP_STRESS = 0.0003  # sensitivity: 3 bps of slippage per side instead of 1 (market orders in the first minutes)
EARLY_CLOSES = []     # filled by load(): sessions in the data that are not simulated


def load(cache):
    """Returns (symbols, simulated sessions). Early-close sessions (13:00 ET, no real bars in the
    afternoon) are not simulated or counted, but they remain the "previous session" of the next one."""
    raw = {n: np.load(f"{cache}/{n}.npz") for n in UNIVERSE + ["SPY"]}
    common = sorted(set.intersection(*[set(r["days"]) for r in raw.values()]))
    # a session missing for one symbol would silently disappear for all of them
    assert all(len(r["days"]) == len(common) for r in raw.values()), "the symbols do not cover the same sessions"
    spy = raw["SPY"]
    early = set(spy["days"][spy["have"][:, 240:].mean(axis=1) < 0.5])
    days = [d for d in common if d not in early]
    EARLY_CLOSES[:] = sorted(str(d) for d in early if d in set(common))
    syms = {n: Sym(n, raw[n], np.isin(raw[n]["days"], days), np.isin(raw[n]["days"], common)) for n in raw}
    return syms, np.array(days)


def candidates(syms, spy, fn, p, stop_stress=0.0):
    """All trades the rule would take, one row per trade: day, entry minute, score, entry price,
    exit price, stock index, minutes held. stop_stress lowers every recorded low by that fraction
    when stops are checked (the bars are a sample of the tape, so true lows are at or below them)."""
    rows = []
    for si, n in enumerate(UNIVERSE):
        s = syms[n]
        sp = fn(s, spy, **p)
        tr = simulate(s.o, s.h, s.l * (1.0 - stop_stress), s.c, sp["entry"], sp["stop"], sp["target"], sp["max_hold"],
                      sp["exit"], s.last_bar, s.next_ok)
        if len(tr["ent"]) == 0:
            continue
        assert sp["stop"] is None or not np.isnan(sp["stop"][tr["sig"]]).any(), "a trade was entered while its stop was undefined"
        day = tr["ent"] // M
        score = np.nan_to_num(np.asarray(sp["score"], dtype=float)[day], nan=-1e9, posinf=1e9, neginf=-1e9)
        rows.append(np.column_stack([day, tr["ent"] % M, score, tr["epx"], tr["xpx"], np.full(len(day), si),
                                     tr["ext"] - tr["ent"]]))
    return np.concatenate(rows) if rows else np.zeros((0, 7))


def portfolio(c, n_days, account=ACCOUNT, slots=SLOTS, gross=False, per_share=PER_SHARE, min_fee=MIN_FEE,
              sell_frac=0.0, sell_per_share=0.0, slippage=SLIPPAGE, whole_shares=False):
    """Fill up to `slots` trades per day and return (daily returns, per-trade net returns, kept rows).

    Each trade commits one slot (account / slots dollars). Its return is the dollar profit after
    spread, slippage and commissions divided by the slot size; the day's return on total equity
    is the sum of the trade returns divided by the number of slots.
    """
    if len(c) == 0:
        return np.zeros(n_days), np.zeros(0), c
    order = np.lexsort((-c[:, 2], c[:, 1], c[:, 0]))
    c = c[order]
    day = c[:, 0].astype(int)
    first = np.concatenate([[True], day[1:] != day[:-1]])
    rank = np.arange(len(day)) - np.maximum.accumulate(np.where(first, np.arange(len(day)), 0))
    c = c[rank < slots]
    day, epx, xpx = c[:, 0].astype(int), c[:, 3], c[:, 4]
    if gross:
        r = xpx / epx - 1
    else:
        notional = account / slots
        buy = epx * (1 + slippage) + HALF_SPREAD
        sell = xpx * (1 - slippage) - HALF_SPREAD
        shares = np.floor(notional / buy) if whole_shares else notional / buy
        spent = shares * buy  # equals the slot unless shares are rounded down; the rest of the slot stays in cash
        proceeds = shares * sell
        fee_in = np.minimum(np.maximum(min_fee, per_share * shares), 0.05 * spent)
        fee_out = np.minimum(np.maximum(min_fee, per_share * shares), 0.05 * proceeds) + sell_frac * proceeds + sell_per_share * shares
        r = (proceeds - fee_out - fee_in - spent) / notional
    daily = np.zeros(n_days)
    np.add.at(daily, day, r / slots)
    return daily, r, c


def seg_stats(daily, r, c, sel_days, trade_sel):
    s = stats(daily[sel_days], r[trade_sel], c[trade_sel, 6] if len(c) else None, periods=252)
    return s


if __name__ == "__main__":
    cache, out = sys.argv[1:3]
    syms, days = load(cache)
    spy = syms["SPY"]
    D = len(days)
    is_days = days < SPLIT
    split = int(is_days.sum())
    results = []
    OC = np.mean([syms[n].dclose / syms[n].dopen - 1 for n in UNIVERSE], axis=0)  # equal-weight open-to-close return
    for name, (fn, params, tf) in STRATEGIES.items():
        rows = []
        for p in params:
            c = candidates(syms, spy, fn, p)
            daily, r, kept = portfolio(c, D)
            tsel = kept[:, 0] < split if len(kept) else np.zeros(0, bool)
            rows.append(dict(p=p, c=c, daily=daily, is_=seg_stats(daily, r, kept, is_days, tsel),
                             oos=seg_stats(daily, r, kept, ~is_days, ~tsel)))
        best = max(rows, key=lambda x: x["is_"]["mean_daily"])
        alt = {}
        for label, kw in (("gross", dict(gross=True)), ("acct_5k", dict(account=5_000.0)),
                          ("acct_100k", dict(account=100_000.0)), ("one_slot", dict(slots=1)),
                          ("four_slots", dict(slots=4)), ("abyan_discount", SCHEDULES["abyan_discount"]),
                          ("derayah", SCHEDULES["derayah"]), ("slip_3bp", dict(slippage=SLIP_STRESS)),
                          ("whole_shares", dict(whole_shares=True))):
            d2, r2, k2 = portfolio(best["c"], D, **kw)
            alt[label] = dict(oos_mean_daily=float(d2[~is_days].mean()), is_mean_daily=float(d2[is_days].mean()))
        d2, _, _ = portfolio(candidates(syms, spy, fn, best["p"], STOP_STRESS), D)
        alt["stop_stress"] = dict(oos_mean_daily=float(d2[~is_days].mean()), is_mean_daily=float(d2[is_days].mean()))
        gd, gr, gk = portfolio(best["c"], D, gross=True)
        gross_trade_oos = float(gr[gk[:, 0] >= split].mean()) if len(gk) and (gk[:, 0] >= split).any() else 0.0
        hind = max(rows, key=lambda x: x["oos"]["mean_daily"])
        d_oos = best["daily"][~is_days]
        beta = float(np.cov(d_oos, OC[~is_days])[0, 1] / OC[~is_days].var(ddof=1)) if d_oos.std() > 0 else 0.0
        alpha = float(d_oos.mean() - beta * OC[~is_days].mean())
        results.append(dict(name=name, tf=tf, n_params=len(params), chosen=best["p"], is_=best["is_"], oos=best["oos"],
                            oos_gross_trade=gross_trade_oos, alt=alt, beta=beta, alpha=alpha,
                            hindsight=dict(params=hind["p"], oos_mean_daily=hind["oos"]["mean_daily"]),
                            all=[dict(params=x["p"], is_mean=x["is_"]["mean_daily"], oos_mean=x["oos"]["mean_daily"],
                                      oos_trades=x["oos"].get("trades", 0)) for x in rows]))
        np.save(f"{cache}/daily_STK_{name.replace('/', '-').replace(' ', '_')}.npy", best["daily"][~is_days])
        o = best["oos"]
        print(f"{name}: OOS {o['mean_daily'] * 100:+.4f}%/d trades {o.get('trades', 0)} win {o.get('win', 0):.2f} "
              f"mdd {o['mdd'] * 100:.1f}% t {o['t']:.2f} | IS {best['is_']['mean_daily'] * 100:+.4f}%/d | gross "
              f"{alt['gross']['oos_mean_daily'] * 100:+.4f}%/d | {best['p']}", flush=True)
    # benchmarks: equal-weight buy & hold, and open-to-close only
    cc = np.mean([syms[n].dclose / syms[n].pclose - 1 for n in UNIVERSE], axis=0)
    oc = np.mean([syms[n].dclose / syms[n].dopen - 1 for n in UNIVERSE], axis=0)
    cc = np.nan_to_num(cc)

    def held(first, last):
        """Gain of equal dollar amounts bought at the close before session `first` (at that session's
        close when the data has no earlier one) and held, without rebalancing, to the close of `last`."""
        start = [syms[n].pclose[first] if np.isfinite(syms[n].pclose[first]) else syms[n].dclose[first] for n in UNIVERSE]
        return float(np.mean([syms[n].dclose[last] / p - 1 for n, p in zip(UNIVERSE, start)]))

    meta = dict(universe=UNIVERSE, start=str(days[0]), end=str(days[-1]), split=SPLIT, is_days=split, oos_days=int(D - split),
                account=ACCOUNT, slots=SLOTS, per_share=PER_SHARE, min_fee=MIN_FEE, vat=VAT, half_spread=HALF_SPREAD,
                slippage=SLIPPAGE, schedules=SCHEDULES, stop_stress=STOP_STRESS, slip_stress=SLIP_STRESS,
                early_closes_not_simulated=list(EARLY_CLOSES), parameter_sets=int(sum(r["n_params"] for r in results)),
                bench_buy_hold=dict(is_=stats(cc[is_days], periods=252), oos=stats(cc[~is_days], periods=252),
                                    full=stats(cc, periods=252)),
                bench_held=dict(is_=held(0, split - 1), oos=held(split, D - 1), full=held(0, D - 1)),
                bench_open_to_close=dict(is_=stats(oc[is_days], periods=252), oos=stats(oc[~is_days], periods=252)))
    json.dump(dict(meta=meta, results=results), open(out, "w"), indent=1, default=float)
    print("saved", out, "| days", D, "IS", split, "OOS", D - split)
    print("buy&hold OOS %.4f%%/d, open-to-close OOS %.4f%%/d" % (meta["bench_buy_hold"]["oos"]["mean_daily"] * 100,
                                                                  meta["bench_open_to_close"]["oos"]["mean_daily"] * 100))
