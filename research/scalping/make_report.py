"""Build REPORT.md from the result files, so every number in the report comes from the code.

  python make_report.py > REPORT.md
"""
import json
import math
from datetime import date as _date

from engine import rank_key
from literature import LIT
from refs import REFS
from report_meta import CRYPTO, NEEDS_TESTING, STOCKS, tfs

R = "results"
J = {k: json.load(open(f"{R}/{k}.json")) for k in ("paxg", "btc", "paxg_gold", "stocks", "top_candidates", "risk_profile", "reality_check",
                                                      "data_quality")}
TARGET = 0.002
Z = 1.645 + 0.842
TOP = {"PAXG": list(J["top_candidates"]["crypto"]["PAXG"]), "BTC": list(J["top_candidates"]["crypto"]["BTC"]),
       "STOCKS": list(J["top_candidates"]["stocks"]["improvements"])}
out = []
w = out.append


# ----------------------------------------------------------------------------- formatting helpers
def pc(x, d=3):
    v = round(x * 100, d)
    while v == 0 and x != 0 and d < 5:  # never let rounding hide the sign of a small number
        d += 1
        v = round(x * 100, d)
    if v == 0:
        return f"{0:.{d}f}%"
    return f"{v:+.{d}f}%".replace("-", "−")


def loss(x, d=2):
    """A negative return written as a positive loss, e.g. -0.0031 -> '0.31%'."""
    return pc(-x, d).lstrip("+")


def month(m):
    """'2025-04' or 202504 -> 'April 2025'."""
    y, mo = (int(str(m)[:4]), int(str(m)[-2:]))
    return f"{_date(y, mo, 1):%B %Y}"


def dd(x):
    return f"{x * 100:.1f}%".replace("-", "−")


def num(x, d=2):
    return f"{x:+.{d}f}".replace("-", "−")


def day(s):
    y, m, d = (int(v) for v in s[:10].split("-"))
    return f"{d} {_date(y, m, d):%b %Y}"


_cited, _order = {}, []


def cite(keys):
    marks = []
    for k in keys:
        if k not in _cited:
            _order.append(k)
            _cited[k] = len(_order)
        marks.append(f"[{_cited[k]}]")
    return "".join(marks)


def rule_src(refs):
    """Where a rule comes from. "practitioner" is not a publication, so it is written out instead of numbered."""
    pubs = [k for k in refs if k != "practitioner"]
    if "practitioner" not in refs:
        return cite(pubs)
    return "common practice, no published test found" + (f"; related work {cite(pubs)}" if pubs else "")


def grade(trades, days, t, is_mean, oos_mean):
    if trades < 30:
        return "D"
    agree = (is_mean > 0) == (oos_mean > 0)
    if trades >= 200 and days >= 500 and agree and abs(t) >= 2:
        return "A"
    if trades >= 100 and agree:
        return "B"
    return "C"


def hold(minutes):
    """Average holding time in plain units."""
    if minutes >= 2880:
        return f"{minutes / 1440:.1f} days"
    return f"{minutes / 60:.0f} h" if minutes >= 90 else f"{minutes:.0f} min"


def table(header, rows):
    w("| " + " | ".join(header) + " |")
    w("|" + "|".join("---" for _ in header) + "|")
    for r in rows:
        w("| " + " | ".join(str(c) for c in r) + " |")
    w("")


# ----------------------------------------------------------------------------- collect rows
def crypto_tf(name, p):
    if "tf" in p:
        return tfs(p["tf"])
    return {"Time-of-day window": "1 min (clock rule)", "Intraday time-series momentum": "1 min (clock rule)",
            "Session opening-range breakout": "5 min", "Weekend dislocation reversion": "5 min"}.get(name, "1 min")


def collect_crypto(key, data_ref):
    res, meta = J[key]["results"], J[key]["meta"]
    period = f"{day(meta['split'])} – {day(meta['end'])} ({meta['oos_days']} days)"
    rows = []
    for r in res:
        cond, entry, exit_, refs = CRYPTO[r["name"]]
        o = r["oos"]
        rows.append(dict(name=r["name"], tf=crypto_tf(r["name"], r["chosen"]), cond=cond, entry=entry(r["chosen"]), exit=exit_(r["chosen"]),
                         period=period, trades=o["trades"], mean=o["mean_daily"], mdd=o["mdd"], t=o["t"], is_mean=r["is_"]["mean_daily"],
                         days=o["days"], refs=refs, data=data_ref, raw=r))
    return rows


def collect_gold():
    g = J["paxg_gold"]
    m = g["meta"]
    period = f"{day(m['split'])} – {day(m['end'])} ({m['oos_days']} days)"
    rows = []
    for r in g["results"]:
        cond, entry, exit_, refs = CRYPTO[r["name"]]
        o = r["oos"]
        rows.append(dict(name=r["name"], tf="1 min", cond=cond, entry=entry(r["chosen"]), exit=exit_(r["chosen"]), period=period,
                         trades=o["trades"], mean=o["mean_daily"], mdd=o["mdd"], t=o["t"], is_mean=r["is_"]["mean_daily"], days=o["days"],
                         refs=refs, data=["d_binance", "d_xau"], raw=r))
    return rows


def collect_stocks():
    res, meta = J["stocks"]["results"], J["stocks"]["meta"]
    period = f"{day(meta['split'])} – {day(meta['end'])} ({meta['oos_days']} sessions)"
    rows = []
    for r in res:
        cond, entry, exit_, refs = STOCKS[r["name"]]
        o = r["oos"]
        rows.append(dict(name=r["name"], tf="1 min" if r["tf"] == "1m" else "5 min", cond=cond, entry=entry(r["chosen"]), exit=exit_(r["chosen"]),
                         period=period, trades=o["trades"], mean=o["mean_daily"], mdd=o["mdd"], t=o["t"], is_mean=r["is_"]["mean_daily"],
                         days=o["days"], refs=refs, data=["d_stocks"], raw=r))
    return rows


def rank(rows):
    for r in rows:
        r["grade"] = grade(r["trades"], r["days"], r["t"], r["is_mean"], r["mean"])
    rows.sort(key=lambda r: rank_key(r["trades"], r["is_mean"], r["mean"]))
    for i, r in enumerate(rows):
        r["rank"] = i + 1
    return rows


ROWS = {"PAXG": rank(collect_crypto("paxg", ["d_binance"]) + collect_gold()), "BTC": rank(collect_crypto("btc", ["d_binance"])),
        "STOCKS": rank(collect_stocks())}
for mk in ROWS:  # the candidates analysed in depth must be the three best-ranked strategies
    assert [r["name"] for r in ROWS[mk][:3]] == TOP[mk], (mk, [r["name"] for r in ROWS[mk][:3]], TOP[mk])


def ranked_table(rows, lo, hi, top3=True):
    hdr = ["Rank", "Strategy", "Time frame", "Suitable market conditions", "Entry trigger", "Exit and stop-loss rules", "Test period (out-of-sample)",
           "Trades", "Avg daily net return", "Max drawdown", "Evidence", "Source"]
    body = []
    for r in rows[lo:hi]:
        star = top3 and r["rank"] <= 3
        name = f"**{r['name']}** (top 3)" if star else r["name"]
        both = "profitable in both samples; " if r["is_mean"] > 0 and r["mean"] > 0 else ""
        ev = f"{r['grade']} ({both}in-sample avg {pc(r['is_mean'])}; out-of-sample t {num(r['t'], 1)})"
        src = f"Backtest in this study on {cite(r['data'])}; rule: {rule_src(r['refs'])}"
        tf = r["tf"] + (f"; average hold {hold(r['raw']['oos']['avg_hold'])}" if r["raw"]["oos"].get("avg_hold") else "")
        body.append([r["rank"], name, tf, r["cond"], r["entry"], r["exit"], r["period"], r["trades"],
                     f"**{pc(r['mean'])}**" if star else pc(r["mean"]), dd(r["mdd"]), ev, src])
    table(hdr, body)


def needs_table(mk):
    hdr = ["Idea", "Time frame", "Suitable market conditions", "Entry trigger", "Exit and stop-loss rules", "Test period", "Trades",
           "Avg daily net return", "Max drawdown", "Status", "Source"]
    table(hdr, [[n, tf, cond, entry, ex, "", "", "", "", "Needs testing", rule_src(refs)] for n, tf, cond, entry, ex, refs in NEEDS_TESTING[mk]])


def by_name(mk, name):
    return next(r for r in ROWS[mk] if r["name"] == name)


def days_needed(sd, mu):
    return int(math.ceil((Z * sd / mu) ** 2))


# ============================================================================= report
pm, bm, sm = J["paxg"]["meta"], J["btc"]["meta"], J["stocks"]["meta"]
rcP, rcB, rcS = J["reality_check"]["PAXG"], J["reality_check"]["BTC"], J["reality_check"]["STOCKS"]
# "best" is the highest out-of-sample average among strategies with enough trades; it need not be rank 1
BEST = {mk: max((r for r in ROWS[mk] if r["grade"] != "D"), key=lambda r: r["mean"]) for mk in ROWS}
bestP, bestB, bestS = BEST["PAXG"], BEST["BTC"], BEST["STOCKS"]
fresh = J["top_candidates"]["stocks"]["fresh"]
fw = fresh["window"]
rob = J["top_candidates"]["stocks"]["robustness"]
DQ = J["data_quality"]
RISK = J["risk_profile"]
imp = J["top_candidates"]
NS = len(sm["universe"])
SINCE = "8 December 2026"  # first day of the forward tests (forward_test.py --since 2026-12-08)

GB = max((r for r in J["btc"]["results"] if r["oos"]["trades"] >= 100), key=lambda r: r["oos"]["gross_trade"])
n_pos = {mk: sum(r["mean"] > 0 for r in ROWS[mk]) for mk in ROWS}
toc = J["top_candidates"]["crypto"]["turn_of_candle"]
nine = [by_name(mk, n) for mk in ("PAXG", "BTC", "STOCKS") for n in TOP[mk]]
n_grade_c = sum(r["grade"] == "C" for r in nine)
n_losing_is = sum(r["is_mean"] <= 0 for r in nine)
hold_h = [r["raw"]["oos"]["avg_hold"] / 60 for r in nine]
# rules whose average holding time is under an hour: scalps in the strict sense
FAST = {mk: sorted((r for r in ROWS[mk] if 0 < (r["raw"]["oos"].get("avg_hold") or 0) < 60), key=lambda r: -r["mean"]) for mk in ROWS}
PSETS = {"PAXG": sum(r["n_params"] for r in J["paxg"]["results"]) + sum(len(r["all"]) for r in J["paxg_gold"]["results"]),
         "BTC": sum(r["n_params"] for r in J["btc"]["results"]), "STOCKS": sum(r["n_params"] for r in J["stocks"]["results"])}


def bound(rc, d=2):
    """The simultaneous 95% upper bound, as a range over the two standard-error estimates."""
    lo, hi = sorted([rc["upper_bound_any_strategy"], rc["plain_se"]["upper_bound_any_strategy"]])
    return f"{pc(lo, d)} to {pc(hi, d)}"


def bound_hi(rc):
    return max(rc["upper_bound_any_strategy"], rc["plain_se"]["upper_bound_any_strategy"])


def tot(x):
    return f"{x * 100:+.1f}%".replace("-", "−")


def mde(sd, n):
    """Smallest true average daily return a test of n days detects with 80% power (5% one-sided)."""
    return Z * sd / math.sqrt(n)


def rng(lo, hi, d=2, scale=100.0):
    """'0.50–0.60' or, when both ends round to the same figure, just '0.08'."""
    a, b = f"{lo * scale:.{d}f}", f"{hi * scale:.{d}f}"
    return a if a == b else f"{a}–{b}"


def times(n):
    return {1: "once", 2: "twice"}.get(n, f"{n} times")


def word(n):
    return ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"][n] if 0 <= n < 10 else str(n)


def names(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


# claims the prose relies on; if a re-run changes one of them the text must be revisited
assert bound_hi(rcP) < TARGET and bound_hi(rcB) < TARGET
assert bestS["mean"] < TARGET and rcS["reality_check_p"] > 0.10 and rcS["upper_bound_any_strategy"] > TARGET
assert bestP["mean"] > 0 > bestB["mean"]
assert bestB["name"] == TOP["BTC"][0] and bestS["name"] == TOP["STOCKS"][0]
assert toc["BTC"]["oos"]["mean_bps"] < 2 * toc["BTC"]["oos"]["se_bps"] and toc["BTC"]["is"]["mean_bps"] < 1.0
assert all(fresh[n]["mean_daily"] < 0 for n in TOP["STOCKS"])
assert n_pos["BTC"] == 0 and 0 < n_pos["PAXG"] <= 3
assert GB["oos"]["gross_trade"] < 0.0021
assert max(r["zero_fee_sel"]["oos_mean_daily"] for r in J["paxg"]["results"] + J["btc"]["results"]) < TARGET
assert all(FAST.values()) and all(r["mean"] < 0 for mk in FAST for r in FAST[mk])
assert 0.45 < bestS["mean"] / TARGET < 0.55

bhP, bhB, bhS, ocS = (pm["benchmark_buy_hold"]["oos"], bm["benchmark_buy_hold"]["oos"], sm["bench_buy_hold"]["oos"], sm["bench_open_to_close"]["oos"])
g = rob[bestS["name"]]
acct = {n: by_name("STOCKS", n)["raw"]["alt"] for n in TOP["STOCKS"]}
assert all(acct[n]["acct_5k"]["oos_mean_daily"] < 0 for n in TOP["STOCKS"])

w("# Scalping strategies for PAXG, Bitcoin and Shariah-compliant U.S. stocks")
w("")
w("Ranked evidence from 1-minute data of the actual instruments, and the answer to one question: can any long-only, unlevered "
  "scalping strategy average a net 0.2% a day on total account equity? Report date: 8 December 2026.")
w("")
w("## Bottom line")
w("")
w("**The evidence does not support a 0.2% average daily net return in any of the three markets.** In PAXG and Bitcoin the data rule "
  "it out for every strategy tested. In stocks the best result is about half the target, cannot be told apart from zero, came in a "
  "strongly rising market, and turned into a loss on fresh data.")
w("")
table(["Market", "Top-ranked strategy", "Highest out-of-sample average daily net return of any strategy",
       "Highest true average still compatible with the data, any strategy (95%)", "Buy and hold, same period", "Does the evidence support 0.2% a day?"],
      [["PAXG/USDT", f"{ROWS['PAXG'][0]['name']} ({pc(ROWS['PAXG'][0]['mean'])} a day)", f"{pc(bestP['mean'])} ({bestP['name']}, average hold {hold(bestP['raw']['oos']['avg_hold'])})", bound(rcP),
        f"{pc(bhP['mean_daily'])} a day ({tot(bhP['total'])} in total)", "No. Ruled out by the data"],
       ["BTC/USDT", f"{ROWS['BTC'][0]['name']} ({pc(ROWS['BTC'][0]['mean'])} a day)", f"{pc(bestB['mean'])} ({bestB['name']}, average hold {hold(bestB['raw']['oos']['avg_hold'])})", bound(rcB),
        f"{pc(bhB['mean_daily'])} a day ({tot(bhB['total'])} in total)", "No. Ruled out by the data"],
       ["Shariah-compliant U.S. stocks", f"{ROWS['STOCKS'][0]['name']} ({pc(ROWS['STOCKS'][0]['mean'])} a day)", f"{pc(bestS['mean'])} ({bestS['name']}, average hold {hold(bestS['raw']['oos']['avg_hold'])})",
        bound(rcS), f"{pc(bhS['mean_daily'])} a day ({tot(bhS['total'])} in total; open-to-close only: {pc(ocS['mean_daily'])} a day)",
        "No. Not ruled out statistically, but nothing supports it"]])
w("Three facts drive the result:")
w("")
w(f"- **Fees equal the target in crypto.** One Binance spot round trip costs 0.20% in fees (0.15% when fees are paid in BNB), before "
  f"spread {cite(['f_binance_fee'])}. A strategy that trades once a day at full size must earn about 0.4% gross per day just to net 0.2%. "
  f"The best gross edge found in Bitcoin among strategies with at least 100 trades was {GB['oos']['gross_trade'] * 1e4:.0f} basis points "
  f"per trade ({GB['name']}), against a cost of about 21 basis points per round trip.")
w(f"- **Without fees the edges are still small.** Re-selecting every strategy as if fees were zero, the best out-of-sample results are "
  f"{pc(max(r['zero_fee_sel']['oos_mean_daily'] for r in J['paxg']['results']))} a day in PAXG and "
  f"{pc(max(r['zero_fee_sel']['oos_mean_daily'] for r in J['btc']['results']))} a day in Bitcoin, against "
  f"{pc(bhP['mean_daily'])} and {pc(bhB['mean_daily'])} a day for simply holding each asset.")
w(f"- **In stocks, costs are small but the edge is market direction.** Out-of-sample, the best stock strategy earned "
  f"{pc(g['oos']['mean_on_up_market_days'], 2)} a day on the {g['oos']['up_days']} days the stocks rose and lost "
  f"{loss(g['oos']['mean_on_down_market_days'])} a day on the {g['oos']['down_days']} days they fell. In the fresh {fw['days']}-session window "
  f"({day(fw['start'])} – {day(fw['end'])}) the stocks fell {loss(fw['buy_hold_total'], 0)} in total ({loss(fw['open_to_close_mean'])} a day "
  f"from open to close), and all three top candidates lost money. That window is too short to prove anything, but it shows how far the "
  f"result depends on the direction of the market.")
w("")
w("What to do with this:")
w("")
w("- **Do not trade any of the nine top candidates with real money.** None has shown a reliable edge after costs.")
w(f"- **Worth a paper forward test:** {TOP['STOCKS'][0]} (stocks), the only candidate that made more than a trace of money in "
  f"both samples. The other two stock candidates can be scored alongside it at no extra effort.")
w("- **Worth recording only:** the PAXG weekend rule. Its edge existed before fees, has faded since May 2025, and is zero after fees.")
w("- **Not worth further testing:** the three Bitcoin candidates at taker fees and the two PAXG trend rules. Each loses out-of-sample, "
  "in-sample, or before costs; the reason is given under each candidate.")
w(f"- **None of the nine is a scalp in the strict sense.** They hold for {min(hold_h):.0f} to {max(hold_h):.0f} hours on average. The tested rules that do "
  f"hold for under an hour on average ({len(FAST['PAXG'])} in PAXG, {len(FAST['BTC'])} in Bitcoin, {len(FAST['STOCKS'])} in stocks) all lost "
  f"money out-of-sample; the best of them lost {loss(FAST['PAXG'][0]['mean'], 3)}, {loss(FAST['BTC'][0]['mean'], 3)} and {loss(FAST['STOCKS'][0]['mean'], 3)} a day.")
w(f"- **Stock results depend on account size.** They assume ${sm['account']:,.0f}. With $5,000 the minimum commission turns all three stock "
  f"candidates negative (see the notes under the stock table).")
w("")

# ----------------------------------------------------------------------------- how to read
w("## How to read the tables")
w("")
w("- **Out-of-sample** means the test period was not used to choose anything. Each strategy has a small grid of parameter sets. The set "
  "with the best in-sample result was chosen, and only its result on the later, unseen period is reported.")
w("- **Avg daily net return** is the average over every eligible day in the test period, including days with no trade, after exchange "
  "or broker fees, spread and slippage, as a percentage of total account equity.")
w("- **Trading model.** Long only, no leverage, no shorting. A signal on the close of a bar is filled at the open of the next 1-minute "
  "bar. If a stop and a target are touched in the same minute, the stop is assumed to fill first.")
w(f"- **Crypto:** one position at a time using the whole account. Costs per side: 0.10% fee {cite(['f_binance_fee'])} plus 0.005% "
  f"spread and slippage for BTC, and for PAXG 0.03% until 16 May 2025 (while PAXG was quoted in whole dollars) and 0.015% after.")
w("- **Max drawdown** is the largest peak-to-trough fall of account equity over the test period. For crypto the equity is marked to "
  "market at the close of every UTC day, so losses on positions held across days are counted when they happen. Falls inside a day are "
  "not counted; an audit measured the multi-day crypto rules on 1-minute prices and found drawdowns up to about 3 percentage points deeper.")
w("- **Buy and hold** is shown as the average of daily returns, the same measure used for the strategies, with the total gain over the "
  "period next to it. The average is higher than the compounded daily rate when prices swing widely.")
w("- **Time frame** gives the bar size the signal uses and the average time a position was held. Several crypto rules that are sold "
  "as intraday strategies hold for a day or more; they are kept in the tables and their holding time is shown.")
w(f"- **Stocks:** a ${sm['account']:,.0f} cash account split into {sm['slots']} slots. Each slot buys once a day and each stock trades at "
  f"most once a day, because sale proceeds settle the next day {cite(['f_cash'])}. All positions are closed by 15:58 ET. Costs per side: "
  f"commission of ${sm['per_share']:.5f} per share with a ${sm['min_fee']:.2f} minimum (Abyan's standard rate including 15% VAT, see "
  f"[Costs](#costs)), half a cent of spread per share and 0.01% slippage.")
w(f"- **Ranking** uses out-of-sample performance and evidence quality together, in three steps. Strategies with fewer than 30 "
  f"out-of-sample trades (grade D) go last, whatever their return. Strategies that made money both in-sample and out-of-sample go "
  f"first, because a rule chosen on a losing in-sample result would not have been traded. Within each group the higher out-of-sample "
  f"average ranks higher. So few strategies made money in both samples that a high rank can still carry a low grade: "
  f"{n_grade_c} of the nine top-three candidates are grade C and {n_losing_is} were selected with a losing in-sample result.")
w("- **Evidence grade** says how far the number can be trusted, not how good the strategy is. "
  "A: at least 200 trades over at least 500 days, in-sample and out-of-sample agree in sign, and the result is statistically clear (|t| ≥ 2). "
  "B: at least 100 trades and in-sample and out-of-sample agree in sign. "
  "C: 30–99 trades, or in-sample and out-of-sample disagree. "
  "D: fewer than 30 trades. The in-sample average and the out-of-sample t-statistic are shown next to the grade.")
w("- **Statistical terms.** The *t-statistic* is the average daily return divided by its standard error; between −2 and +2 the result "
  "cannot be told apart from zero. The *reality-check p-value* is the chance of seeing a best strategy this good if none of the "
  "strategies tested had any edge; it allows for the number tried. The *highest true average still compatible with the data* is a "
  "95% upper bound that holds for all strategies of a market at once: a true average above it would very probably have produced "
  "better results than the ones observed. *80% power, 5% one-sided* describes a test that passes a rule with no edge 5% of the time "
  "and detects a real edge of the stated size 80% of the time.")
w("- **Source** gives the data the backtest ran on and where the rule comes from. Published sources are cited for the idea; the "
  "numbers in the table are always from this study's own test on the actual instrument.")
w("")

# ----------------------------------------------------------------------------- PAXG
w("## PAXG/USDT: ranked strategies")
w("")
w(f"Instrument: PAXG/USDT spot on Binance, 1-minute bars {cite(['d_binance'])}. In-sample {day(pm['start'])} – {day(pm['split'])} "
  f"({pm['is_days']} days); out-of-sample {day(pm['split'])} – {day(pm['end'])} ({pm['oos_days']} days). Buying and holding PAXG over the "
  f"out-of-sample period gained {tot(bhP['total']).lstrip('+')} in total (its daily returns averaged {pc(bhP['mean_daily'])}, the measure used "
  f"for the strategies) with a maximum drawdown of {dd(bhP['mdd'])}.")
w("")
ranked_table(ROWS["PAXG"], 0, 20)
gm = J["paxg_gold"]["meta"]
wk = RISK["crypto"]["PAXG"]["weekend_fee_lever"]
wz = next(r for r in J["paxg"]["results"] if r["name"].startswith("Weekend"))
zp, sp_ = wz["zero_fee_sel"]["oos_periods"], wz["oos_periods"]
zb, za = zp["tick_change"]["before"], zp["tick_change"]["after"]
assert zb["mean_daily"] > 4 * za["mean_daily"] and za["t"] < 1.65 and wk["zero fee"]["oos_t"] > 2


def yr(y, v):
    return y if v["first"][5:] == "01-01" else f"{y} (from {day(v['first'])[:-5]})"


pos_rows = [r for r in ROWS["PAXG"] if r["mean"] > 0]
w("Notes:")
w("")
w(f"- Only {n_pos['PAXG']} of {len(ROWS['PAXG'])} strategies were above zero out-of-sample: "
  + names(f"{r['name']} ({pc(r['mean'])} a day)" for r in pos_rows) + f". The reality-check p-value for the best of the {rcP['strategies']} "
  f"strategies tested on the full period (the two gold-reference strategies have a shorter history) is {rcP['reality_check_p']:.2f}: a "
  f"result this good is what chance alone produces.")
if ROWS["PAXG"][0]["name"] != bestP["name"]:
    r1 = ROWS["PAXG"][0]
    w(f"- {r1['name']} ranks first because it is the only PAXG rule that made money in both samples, although its out-of-sample average is "
      f"only {pc(r1['mean'])} a day. {bestP['name']} has the highest out-of-sample average but was selected with a losing in-sample result "
      f"({pc(bestP['is_mean'])} a day).")
    assert sum(r["is_mean"] > 0 and r["mean"] > 0 for r in ROWS["PAXG"]) == 1
w(f"- {bestP['name']} is not a scalp: it held positions for {hold(bestP['raw']['oos']['avg_hold'])} on average and its returns moved "
  f"with gold (beta {bestP['raw']['beta']:.2f} to buy and hold). After allowing for that exposure it earned "
  f"{pc(bestP['raw']['alpha'])} a day, less than its share of gold's rise.")
w(f"- The two gold-reference strategies use the Binance XAUUSDT perpetual {cite(['d_xau'])} only as a signal and trade PAXG spot. That "
  f"reference exists only since December 2025, so their test period is {gm['oos_days']} days. PAXG's premium to gold had a standard "
  f"deviation of {gm['premium_sd_bps']:.0f} basis points, and gold's 1-minute return has a correlation of only "
  f"{gm['corr_gold_ret_leads_paxg_by_minutes']['1']:.2f} with PAXG's next-minute return: too little lead to pay a 0.2% round trip.")
w(f"- The weekend effect was real before fees, and it has faded. With zero fees the same rule, re-selected in-sample, earned "
  f"{pc(wk['zero fee']['oos_mean_daily'])} a day out-of-sample over {wk['zero fee']['oos_trades']} trades (t {num(wk['zero fee']['oos_t'], 1)}). "
  f"Almost all of that came while PAXG was still quoted in whole dollars: {pc(zb['mean_daily'])} a day before 16 May 2025 "
  f"(t {num(zb['t'], 1)}, {zb['trades']} trades) against {pc(za['mean_daily'])} a day since (t {num(za['t'], 1)}, {za['trades']} trades). By year: "
  + ", ".join(f"{yr(y, v)} {pc(v['mean_daily'])}" for y, v in zp["by_year"].items())
  + f". At the standard fee the rule earned {pc(wk['standard 0.10% per side']['oos_mean_daily'])} a day over the whole period: "
  + ", ".join(f"{pc(v['mean_daily'])} in {yr(y, v)}" for y, v in sp_["by_year"].items()) + ".")
nt = pm["no_trade_minute_share"]
w(f"- PAXG was thinly traded before 2025: {min(nt[y] for y in ('2021', '2022', '2023')) * 100:.0f}–{max(nt[y] for y in ('2021', '2022', '2023')) * 100:.0f}% "
  f"of minutes had no trade in 2021–2023 ({nt['2026'] * 100:.0f}% in 2026), and until 16 May 2025 prices moved in whole dollars. "
  f"In-sample fills are therefore optimistic, which makes the negative results more, not less, reliable.")
w("")

# ----------------------------------------------------------------------------- BTC
w("## BTC/USDT: ranked strategies")
w("")
w(f"Instrument: BTC/USDT spot on Binance, 1-minute bars {cite(['d_binance'])}. In-sample {day(bm['start'])} – {day(bm['split'])} "
  f"({bm['is_days']} days); out-of-sample {day(bm['split'])} – {day(bm['end'])} ({bm['oos_days']} days). Buying and holding Bitcoin over the "
  f"out-of-sample period gained {tot(bhB['total']).lstrip('+')} in total (its daily returns averaged {pc(bhB['mean_daily'])}, the measure used "
  f"for the strategies) with a maximum drawdown of {dd(bhB['mdd'])}.")
w("")
ranked_table(ROWS["BTC"], 0, 20)
hind = max(r["hindsight"]["oos_mean_daily"] for r in J["btc"]["results"])
w("Notes:")
w("")
w(f"- Every strategy lost money out-of-sample at the standard fee, so no strategy made money in both samples and the ranking is by "
  f"out-of-sample average alone. Even choosing parameters with hindsight, the best any of them managed was {pc(hind)} a day.")
zf = sorted(J["btc"]["results"], key=lambda r: -r["zero_fee_sel"]["oos_mean_daily"])[0]
w(f"- With zero fees, the best re-selected strategy ({zf['name']}) earned {pc(zf['zero_fee_sel']['oos_mean_daily'])} a day "
  f"(t {num(zf['zero_fee_sel']['oos_t'], 1)}), against an average of {pc(bhB['mean_daily'])} for buy and hold.")
w(f"- Strategies that trade often lose in proportion to their trade count: each round trip costs about 0.21%, and the gross edge per "
  f"trade is {GB['oos']['gross_trade'] * 1e4:.0f} basis points at best.")
w(f"- One published study reports the opposite: a \"turn-of-the-candle\" rule (buy for the first minute after each quarter-hour) that "
  f"made 214% a year after costs on Bitfinex in 2021, using about 96 round trips a day in a zero-fee tier; the authors' own estimate "
  f"of the effect fell by two-thirds in 2022 {cite(['shanaev2023'])}. On Binance BTC/USDT the average return of that minute was "
  f"{num(toc['BTC']['is']['mean_bps'], 2)} basis points in-sample and {num(toc['BTC']['oos']['mean_bps'], 2)} basis points out-of-sample "
  f"(standard error {toc['BTC']['oos']['se_bps']:.2f}): the effect is gone, and it was never large enough to pay a taker fee.")
w("")

# ----------------------------------------------------------------------------- stocks
early = sm["early_closes_not_simulated"]
w("## Shariah-compliant U.S. stocks: ranked strategies")
w("")
w(f"Universe: {NS} stocks rated Halal by Abyan's Shariah screen on 8 December 2026 {cite(['d_sharia'])} that also had "
  f"at least 90% 1-minute bar coverage: {', '.join(sm['universe'])}. SPY is used only as a market signal and is never traded. "
  f"Data: 1-minute bars {cite(['d_stocks'])}, {day(sm['start'])} – {day(sm['end'])}. In-sample {sm['is_days']} sessions; out-of-sample "
  f"{day(sm['split'])} – {day(sm['end'])} ({sm['oos_days']} sessions). Over the out-of-sample period an equal-weight holding of the "
  f"{NS} stocks gained {tot(bhS['total']).lstrip('+')} in total (its daily returns averaged {pc(bhS['mean_daily'])}), of which "
  f"{pc(ocS['mean_daily'])} a day came between the open and the close.")
w("")
ranked_table(ROWS["STOCKS"], 0, 20)
ssn = {r["name"]: r["alt"]["stop_stress"]["oos_mean_daily"] for r in J["stocks"]["results"]}
sl3 = {r["name"]: r["alt"]["slip_3bp"]["oos_mean_daily"] for r in J["stocks"]["results"]}
w("Notes:")
w("")
w(f"- The out-of-sample period is only {sm['oos_days']} sessions, so no stock strategy can earn a grade above B. The standard error "
  f"of the best strategy's average is about {rcS['best_se_plain'] * 100:.2f}% a day ({rcS['best_se'] * 100:.2f}% with the block bootstrap "
  f"used for the reality check), larger than the average itself.")
w(f"- The reality-check p-value for the best of {rcS['strategies']} strategies is {rcS['reality_check_p']:.2f}: no evidence that any of "
  f"them has a positive true average.")
w(f"- Fresh hold-out, {day(fw['start'])} – {day(fw['end'])} ({fw['days']} sessions, a different data vendor {cite(['d_yahoo'])}, parameters "
  f"frozen): " + "; ".join(f"{n} {pc(fresh[n]['mean_daily'], 2)} a day" for n in TOP["STOCKS"]) +
  f". The {NS} stocks fell {loss(fw['buy_hold_total'], 0)} in total in that window ({loss(fw['open_to_close_mean'])} a day from open "
  f"to close), so it tests the rules in a falling market only. The window starts five weeks after "
  f"the main dataset ends on {day(sm['end'])}: the second vendor's intraday history does not reach further back, and its first 15 "
  f"sessions only warm up the indicators. Results for all strategies are in [Appendix B](#appendix-b-sensitivity-tables).")
w(f"- **Account size matters.** The figures assume a ${sm['account']:,.0f} account. With $5,000 the ${sm['min_fee']:.2f} minimum "
  f"commission turns all three top candidates negative ("
  + "; ".join(f"{n} {pc(acct[n]['acct_5k']['oos_mean_daily'])}" for n in TOP["STOCKS"]) + " a day). With $100,000 they earn "
  + "; ".join(f"{pc(acct[n]['acct_100k']['oos_mean_daily'])}" for n in TOP["STOCKS"]) + " a day.")
w(f"- **The stock bars are a sample of the tape, which flatters stop-based rules.** The dataset carries a median "
  f"{DQ['median_volume_share'] * 100:.0f}% of each day's consolidated volume (one venue), so the true low of a minute is at or below the "
  f"recorded low and some stops that would have triggered are missed. If every stop also triggers when the recorded low comes within "
  f"{sm['stop_stress'] * 1e4:.0f} basis points of it, the top three become " + "; ".join(f"{n} {pc(ssn[n])}" for n in TOP["STOCKS"])
  + f" a day. With {sm['slip_stress'] * 1e4:.0f} basis points of slippage per side instead of {sm['slippage'] * 1e4:.0f}, which is plausible "
  f"for market orders in the first minutes of the session, they become " + "; ".join(f"{pc(sl3[n])}" for n in TOP["STOCKS"])
  + ". An audit that scaled the stop stress to the measured gap between this venue's bars and the full tape, instead of a flat "
  "5 basis points, put Gap-and-go between about +0.04% and +0.09% a day and First pullback to VWAP between about +0.005% and +0.04% "
  "(an estimate from the audit; it is not produced by the code in this repository). The fresh hold-out window uses consolidated bars.")
w(f"- {word(len(early)).capitalize()} early-close sessions ({', '.join(day(d) for d in early)}) have no afternoon and are not traded. They still serve as "
  f"the previous session for the next day's gap, levels and averages.")
w("- The Shariah classification is screening information from Abyan's data provider, not a fatwa, and it is reviewed periodically. "
  "The universe was fixed using today's classification, which a trader in 2025 could not have known.")
w("")
# ----------------------------------------------------------------------------- top three
w("## Top three candidates per market")
w("")
w("\"Candidate\" means best-ranked of what was tested, not proven. Each improvement below was chosen on in-sample data from a short "
  "menu of filters; where no filter helped in-sample, the proposal is a cost change instead. Its out-of-sample figure is a single look "
  "and is not evidence until it is confirmed on fresh data. Every candidate gets an improvement and a test, as requested, but the "
  "first line of each says whether the test is worth running.")
w("")
w("Nine tests side by side make a lucky pass likely. Each test passes a rule with no edge 2% to 5% of the time, so if none of the nine "
  "has an edge the chance that at least one passes is still between about one in six and one in three. A single pass is a reason to "
  "repeat the test on that rule, not to trade it at full size.")
w("")


def prof(mk, name):
    return (RISK["crypto"][mk] if mk != "STOCKS" else RISK["stocks"])[name]["base"]["oos"]


def _raw(mk, name):
    return by_name(mk, name)["raw"]


def verdict_line(mk, name):
    """One sentence on what to do with the candidate. Each sentence is tied to the facts it states."""
    raw = _raw(mk, name)
    i_, o = raw["is_"]["mean_daily"], raw["oos"]["mean_daily"]
    if (mk, name) == ("PAXG", "Weekend dislocation reversion"):
        assert i_ > 0 and abs(o) < 0.00002
        return "Record it, do not trade it. The effect existed before fees but has faded since May 2025, and nothing is left after fees."
    if (mk, name) == ("PAXG", "Donchian channel breakout"):
        assert i_ < 0 < o and raw["alpha"] < 0
        return ("Not worth trading. It lost in-sample, and out-of-sample it earned less than its share of gold's rise. "
                "Scoring it on new data costs nothing, but there is no backtested edge to confirm.")
    if (mk, name) == ("PAXG", "Supertrend flip"):
        assert i_ < 0 and o < 0
        return "Not worth further testing: it lost money in both samples."
    if (mk, name) == ("BTC", "Volatility-scaled dip buy"):
        assert o < 0 and raw["alt"]["bnb_0.075"]["oos_mean_daily"] < 0
        return "Do not trade it at taker fees. The only version worth a small test is the maker-order one described below."
    if (mk, name) == ("BTC", "ADX + DI trend entry"):
        assert i_ < 0 and o < 0 and raw["oos"]["gross_trade"] < 0
        return "Not worth further testing: it lost money in both samples and before costs."
    if (mk, name) == ("BTC", "Donchian channel breakout"):
        assert o < 0 and raw["alt"]["bnb_0.075"]["oos_mean_daily"] < 0
        return "Not worth further testing at Binance's fees: it lost out-of-sample at the standard fee and at the BNB fee."
    if (mk, name) == ("STOCKS", "Gap-and-go"):
        assert i_ > 0.0005 and o > 0.0005 and fresh[name]["mean_daily"] < 0
        return ("Worth a paper forward test, and the only candidate that is. Do not trade it with real money: its result is not "
                "statistically distinguishable from zero and it lost on fresh data.")
    if (mk, name) == ("STOCKS", "First pullback to VWAP in uptrend"):
        assert i_ < 0 < o and fresh[name]["mean_daily"] < 0
        return "Low priority. Score it on paper alongside Gap-and-go, but it lost in-sample and on fresh data."
    if (mk, name) == ("STOCKS", "First-30-minute momentum"):
        assert i_ < 0 < o and fresh[name]["mean_daily"] < 0
        return "Low priority. Score it on paper alongside Gap-and-go, but it lost in-sample and on fresh data, and its out-of-sample gain is small."
    raise KeyError((mk, name))  # a new top-three candidate needs its own verdict


def candidate(mk, idx, name, improvement_text, test_text):
    r = by_name(mk, name)
    raw = r["raw"]
    o, i_ = raw["oos"], raw["is_"]
    w(f"### {mk if mk != 'STOCKS' else 'Stocks'} {idx}. {name}")
    w("")
    w(f"- **What to do.** {verdict_line(mk, name)}")
    w(f"- **Rule.** {r['entry']}. {r['exit']}.")
    if mk == "STOCKS":
        extra = (f" Before costs it earned {pc(raw['alt']['gross']['oos_mean_daily'])} a day. Its beta to the stocks' open-to-close "
                 f"return was {raw['beta']:.2f}, leaving {pc(raw['alpha'])} a day not explained by market direction.")
    else:
        extra = (f" Gross of all costs it made {raw['oos']['gross_trade'] * 1e4:+.0f} basis points per trade. With fees paid in BNB the "
                 f"average would be {pc(raw['alt']['bnb_0.075']['oos_mean_daily'])}; with zero fees {pc(raw['alt']['zero_fee']['oos_mean_daily'])}. "
                 f"Its beta to holding the asset was {raw['beta']:.2f}, leaving {pc(raw['alpha'])} a day not explained by the asset's own move.").replace("-", "−")
    w(f"- **Out-of-sample result.** {pc(o['mean_daily'])} a day over {o['days']} {'sessions' if mk == 'STOCKS' else 'days'}, {o['trades']} trades held {hold(o['avg_hold'])} on average, "
      f"{o['win'] * 100:.0f}% winners, maximum drawdown {dd(o['mdd'])}, t-statistic {num(o['t'], 1)}, evidence grade {r['grade']}. In-sample it averaged "
      f"{pc(i_['mean_daily'])} a day." + extra)
    rp = prof(mk, name)
    stop = (f"The stop sits a median {rp['stop_dist_median'] * 100:.2f}% below entry (90th percentile {rp['stop_dist_p90'] * 100:.2f}%)"
            if rp["has_stop"] else f"There is no fixed stop; 95% of in-sample trades lost less than {rp['no_stop_unit'] * 100:.2f}%, which is used as "
                                   f"the stop distance when sizing")
    w(f"- **Risk profile.** {stop}. At full size the average losing trade cost {-rp['avg_loss'] * 100:.2f}% of the position and the worst "
      f"{-rp['worst_trade'] * 100:.2f}%. Longest losing streak: {rp['max_losing_streak']} trades. At the risk-based size in the guidelines "
      f"(average position {rp['mean_position'] * 100:.0f}% of equity) the worst trade cost {-rp['worst_trade_equity'] * 100:.2f}% of equity.")
    w(f"- **Proposed improvement.** {improvement_text}")
    w(f"- **Test on fresh data.** {test_text}")
    w("")


def crypto_improvement(mk, name):
    v = imp["crypto"][mk][name]
    b, s = v["variants"]["base"], v["variants"][v["best_in_sample"]]
    return v, b, s


def crypto_test(mk, name, trades_per_year):
    o = _raw(mk, name)["oos"]
    sd, mu = o["sd_daily"], o["mean_daily"]
    confirm = (f" Confirming an edge the size of its backtest ({pc(mu)} a day) would take about {days_needed(sd, mu) / 365:,.0f} years." if mu > 0 else
               " Its backtest average is negative, so there is no backtested edge to confirm; the test can only show whether the change turns it positive.")
    return (f"The rule and the change are frozen in `results/frozen_candidates.json`. Fix the test at 365 days from {SINCE} and judge it "
            f"once, at the end. Each month, add the new Binance 1-minute files, rebuild the cache with `prep_data.py binance` and run "
            f"`forward_test.py`: it scores the base rule and the changed rule on the new days only and marks every run before day 365 as "
            f"interim, with no verdict. Pass, on the final run: the changed rule's average daily net return is above zero with t ≥ 1.65 and "
            f"is not below the base rule's. A pass means the rule made money on fresh data, not that it earns 0.2% a day: a year holds about "
            f"{trades_per_year:.0f} trades of the changed rule, and at this strategy's daily volatility one year can only detect a true "
            f"average of about {mde(sd, 365) * 100:.2f}% a day (80% power, 5% one-sided)." + confirm)


def filter_phrase(label):
    if label.startswith("weekdays only"):
        return "Trade on weekdays only (skip Saturday and Sunday entries)"
    return f"Add {'an' if label[0].lower() in 'aeiou' else 'a'} {label}"


def norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def crypto_candidate(mk, k):
    name = TOP[mk][k]
    v, b, s = crypto_improvement(mk, name)
    r = by_name(mk, name)
    warm = f"on the in-sample days after the first {v['warm_days']}, when all filters on the menu are live"
    none_helped = (f"No filter on the menu improved the in-sample result (best: {v['best_in_sample']}, {pc(s['is_common'])} against "
                   f"{pc(b['is_common'])} a day {warm})")
    if v["proposal"] == "filter":
        assert s["is_common"] > b["is_common"]
        verdict = ("The in-sample result stays negative, so this reduces losses rather than creating an edge." if s["is_common"] < 0 else
                   "The out-of-sample result stays negative: the filter trims losses, it does not create an edge." if s["oos"]["mean_daily"] < 0 else
                   "Both samples improve, but the out-of-sample figure is a single look, not a confirmation.")
        text = (f"{filter_phrase(v['best_in_sample'])}. Measured effect {warm}: {pc(b['is_common'])} → {pc(s['is_common'])} a day. "
                f"Out-of-sample: {pc(b['oos']['mean_daily'])} → {pc(s['oos']['mean_daily'])} a day, maximum drawdown {dd(b['oos']['mdd'])} → "
                f"{dd(s['oos']['mdd'])}, {s['oos']['trades']} trades instead of {b['oos']['trades']}. {verdict}")
        test = crypto_test(mk, name, s["oos"]["trades"] / r["days"] * 365)
    elif v["proposal"] == "bnb_fee" and name.startswith("Weekend"):
        rp = prof(mk, name)
        per_year = r["trades"] / r["days"] * 365
        mu_trade = wk["BNB discount 0.075% per side"]["oos_mean_daily"] * r["days"] / r["trades"]
        power = 1 - norm_cdf(1.645 - mu_trade / rp["sd_trade"] * math.sqrt(per_year))
        text = (f"{none_helped}, so the proposal is a cost change instead: pay fees in BNB (0.075% per side {cite(['f_binance_fee'])}). "
                f"Measured effect with the rule re-selected in-sample at that fee: out-of-sample {pc(wk['standard 0.10% per side']['oos_mean_daily'])} → "
                f"{pc(wk['BNB discount 0.075% per side']['oos_mean_daily'])} a day. At 0.05% per side it would be {pc(wk['0.05% per side']['oos_mean_daily'])}, "
                f"and at zero fees {pc(wk['zero fee']['oos_mean_daily'])} (at zero fees a looser trigger is selected, a {wk['zero fee']['params']['x'] * 100:g}% "
                f"dip, which trades {wk['zero fee']['oos_trades']} times). The fee decides whether anything is left, and since May 2025 there has been "
                f"little left even before fees ({pc(za['mean_daily'])} a day at zero fees).")
        test = (f"Record every weekend for 365 days from {SINCE}: the Friday 22:00 UTC price, each trigger, the fill, the quoted spread and the fee "
                f"actually charged. `forward_test.py` scores the rule at the standard fee and at the BNB fee on the new days. Judge once, at the "
                f"end. Pass: average daily net return at the fee actually paid above zero with t ≥ 1.65. The rule trades about "
                f"{per_year:.0f} times a year, so even if the backtested edge at the BNB fee were real the chance of a pass is only about "
                f"{power * 100:.0f}%. The test is mainly a way to see whether the before-fee effect is still there. Stop early if the quoted "
                f"spread at entry averages more than the 0.03% round trip assumed here.")
    elif v["proposal"] == "maker_orders":
        mk_ = RISK["crypto"]["BTC"]["dip_ladder_maker_lever"]
        text = (f"{none_helped}, so the proposal is an execution change: place the entry and the target as resting limit orders on BTC/FDUSD, "
                f"where the maker fee is 0% {cite(['f_binance_promo'])}, and pay the 0.10% taker fee only on stop and time exits. Estimated effect on "
                f"the same trade list: in-sample {pc(mk_['taker']['is_mean_daily'])} → {pc(mk_['maker']['is_mean_daily'])} a day; out-of-sample "
                f"{pc(mk_['taker']['oos_mean_daily'])} → {pc(mk_['maker']['oos_mean_daily'])} a day (t {num(mk_['maker']['oos_t'], 1)}). The estimate "
                f"assumes limit orders fill at the same prices as the market orders in the backtest, which is optimistic, and the result is "
                f"still indistinguishable from zero.")
        rp = prof(mk, name)
        est = mk_["maker"]["oos_mean_daily"] * r["days"] / r["trades"]
        test = (f"Use real orders of the exchange's minimum size on BTC/FDUSD (5 FDUSD {cite(['f_binance_exinfo'])}), because a paper account "
                f"cannot show whether a resting order fills. Fix the test at 100 signals and judge once. At each signal place a limit buy at "
                f"the best bid and cancel it if it has not filled within 5 minutes. Once it fills, place the target and the stop together as "
                f"one OCO order. Record for every signal: filled or not, the fill price, the fees, and the result `forward_test.py` gives the "
                f"same signal with market orders. Pass: at least 80% of signals filled, and the average net return per signal (an unfilled "
                f"signal counts as zero) above zero and above the market-order version's, with t ≥ 1.65 on the paired difference. The rule "
                f"trades about once every {r['days'] / r['trades']:.0f} days, so 100 signals take about {100 * r['days'] / r['trades'] / 30:.0f} "
                f"months. One hundred trades can only confirm an average of about {Z * rp['sd_trade'] / 10 * 100:.1f}% per trade (80% power, 5% "
                f"one-sided); the estimate above is about {est * 100:.2f}% per trade. A fail would therefore say little, and a pass would be a "
                f"reason to keep recording, not to add size.")
    else:
        raw = r["raw"]
        text = (f"{none_helped}, so the proposal is a cost change: pay fees in BNB (0.075% per side {cite(['f_binance_fee'])}). Measured effect on "
                f"the same trades: out-of-sample {pc(raw['oos']['mean_daily'])} → {pc(raw['alt']['bnb_0.075']['oos_mean_daily'])} a day.")
        test = crypto_test(mk, name, r["trades"] / r["days"] * 365)
    candidate(mk, k + 1, name, text, test)


for mk in ("PAXG", "BTC"):
    for k in range(3):
        crypto_candidate(mk, k)

# stocks
fimp = J["top_candidates"]["stocks"]["fresh_improved"]
slot = sm["account"] / sm["slots"]
for k, name in enumerate(TOP["STOCKS"]):
    v = imp["stocks"]["improvements"][name]
    b, s = v["variants"]["base"], v["variants"][v["best_in_sample"]]
    assert v["improves_in_sample"]
    f0, f1 = fimp[name]["base"], fimp[name]["improved"]
    o = _raw("STOCKS", name)["oos"]
    sd, mu = o["sd_daily"], o["mean_daily"]
    assert mu > 0
    d_oos = s["oos"]["mean_daily"] - b["oos"]["mean_daily"]
    d_is = s["is"]["mean_daily"] - b["is"]["mean_daily"]
    less_dd = s["oos"]["mdd"] > b["oos"]["mdd"]
    n_test = s["oos"]["trades"] / o["days"] * 252
    if d_oos > 0:
        verdict = ((f"The in-sample gain that selected the filter is only {pc(d_is)} a day, too small to tell from noise. " if d_is < 0.0001 else "")
                   + "Out-of-sample the average rose a little" + (" and the drawdown fell" if less_dd else "") + "; a single look is not a confirmation.")
    else:
        verdict = ("Out-of-sample the filter lowered the average" + (" while cutting the drawdown: a risk reduction, not a return improvement."
                                                                     if less_dd else ": the in-sample gain did not carry over."))
    candidate("STOCKS", k + 1, name,
              f"{filter_phrase(v['best_in_sample'])}. Measured effect: in-sample {pc(b['is']['mean_daily'])} → {pc(s['is']['mean_daily'])} a day; "
              f"out-of-sample {pc(b['oos']['mean_daily'])} → {pc(s['oos']['mean_daily'])} a day, maximum drawdown {dd(b['oos']['mdd'])} → {dd(s['oos']['mdd'])}, "
              f"{s['oos']['trades']} trades instead of {b['oos']['trades']}. {verdict}",
              f"First fresh test, already run on the {fw['days']}-session hold-out: base rule {pc(f0['mean_daily'], 2)} a day ({f0['trades']} trades), "
              f"with the filter {pc(f1['mean_daily'], 2)} a day ({f1['trades']} trades). That window is too short to decide anything. Next, a fixed "
              f"test of 252 sessions from {SINCE}, on paper at the backtest size (${slot:,.0f} per slot), judged once at the end; the rule and the "
              f"filter are frozen in `results/frozen_candidates.json`. Each week, merge the new 1-minute bars with `prep_data.py yahoo` and run "
              f"`forward_test.py`; runs before session 252 are marked interim and give no verdict. Pass, on the final run: the filtered rule's "
              f"average daily net return is above zero with t ≥ 1.65, it is not below the base rule's, and it is positive on the days the stocks "
              f"fell (the script checks all three). A pass means the rule made money on fresh data, not that it earns 0.2% a day: 252 sessions "
              f"hold about {n_test:.0f} trades of the filtered rule and can only detect a true average of about "
              f"{mde(sd, 252) * 100:.2f}% a day (80% power, 5% one-sided), and confirming an edge the size of the backtest ({pc(mu)} a day) would "
              f"take about {days_needed(sd, mu):,} sessions, roughly {days_needed(sd, mu) / 252:.0f} years. A second, independent check is to run "
              f"the frozen rule on Halal-rated stocks outside the {NS} used here.")

# ----------------------------------------------------------------------------- guidelines
w("## Trading guidelines")
w("")
w("None of the nine candidates has shown a reliable edge, so the first guideline is not to trade them with real money. The forward "
  "tests run on paper at the backtest size and without these limits, so that their results can be compared with the backtests. The "
  "limits below are for real money. They apply only if a rule passes its test and is then traded, and they are ceilings, not targets.")
w("")
P9 = [(mk, n, prof(mk, n)) for mk in ("PAXG", "BTC", "STOCKS") for n in TOP[mk]]
rpt, dll, mas, cap = RISK["risk_per_trade"], RISK["daily_loss_limit"], RISK["monthly_account_stop"], RISK["drawdown_cap"]
wt_stop = [-p["worst_trade_equity"] for _, _, p in P9 if p["has_stop"]]
no_stop = [(n, p) for _, n, p in P9 if not p["has_stop"]]
stk_cost = [_raw("STOCKS", n)["oos_gross_trade"] - _raw("STOCKS", n)["oos"]["avg_trade"] for n in TOP["STOCKS"]]
assert all(0.0004 < c < 0.0015 for c in stk_cost), stk_cost
acted = [(mk, n, p) for mk, n, p in P9 if p["with_limits"]["days_limit_acted"] > 0]
quiet = [(mk, n, p) for mk, n, p in P9 if p["with_limits"]["days_limit_acted"] == 0]
assert all(p["risk_sized"]["worst_day"] > -dll * 1.01 for _, _, p in quiet)
acct_stop = [(mk, n, p["with_limits"]) for mk, n, p in P9 if p["with_limits"]["months_account_stop"] > 0]
others_low = [p["with_limits"]["worst_month_low"] for mk, n, p in P9 if p["with_limits"]["months_account_stop"] == 0]
assert set(TOP["STOCKS"]) == {"Gap-and-go", "First pullback to VWAP in uptrend", "First-30-minute momentum"}
assert "Weekend dislocation reversion" in TOP["PAXG"]


def chance(x):
    """A simulated probability as text; anything under one percent is shown as 'under 1%'."""
    return "under 1%" if x < 0.01 else f"{x * 100:.0f}%"


def sim(p):
    return p["with_limits"]["stop_sim"]


gg = sim(prof("STOCKS", "Gap-and-go"))  # the one candidate worth a forward test
assert gg["half_size"]["p_reach_cap"] < 0.05 < gg["as_measured"]["p_reach_cap"] < gg["zero_mean"]["p_reach_cap"]
cost_rt = {"BTC": 0.0021, "PAXG": 0.0023, "stocks": max(stk_cost)}  # round-trip cost assumed in the backtests
table(["Limit", "Rule", "Why this level"],
      [["Risk per trade", f"Plan each trade to lose no more than {rpt * 100:.1f}% of account equity if it is stopped out, and "
        f"{rpt * 50:.2f}% during the first year a rule is traded. Position size = planned loss ÷ (distance from entry to stop + round-trip "
        f"cost), never more than the cash available (the whole account in crypto, one slot of {100 / sm['slots']:.0f}% in stocks). "
        f"Round-trip cost: {cost_rt['BTC'] * 100:.2f}% for BTC, {cost_rt['PAXG'] * 100:.2f}% for PAXG, about "
        f"{rng(min(stk_cost), max(stk_cost))}% for the stocks at ${slot:,.0f} per trade. Where a rule has no fixed stop "
        f"({names(n for n, _ in no_stop)}), use the loss that 95% of its in-sample trades stayed inside as the distance.",
        f"Sizing by the stop makes losses similar in size. In the out-of-sample backtests the worst single trade at {rpt * 100:.1f}% cost "
        f"{rng(min(wt_stop), max(wt_stop))}% of equity for the rules with a stop, and "
        + names(f"{-p['worst_trade_equity'] * 100:.2f}% for {n}" for n, p in no_stop) + ", which has none. Gaps through the stop explain the excess over "
        f"{rpt * 100:.1f}%. The lower figure for the first year comes from the last two columns of the table below: at {rpt * 100:.1f}% a "
        f"drawdown of {cap * 100:.0f}% within a year is common even for a rule whose backtest is right "
        f"({chance(gg['as_measured']['p_reach_cap'])} for Gap-and-go); at {rpt * 50:.2f}% it is rare ({chance(gg['half_size']['p_reach_cap'])})."],
       ["Daily loss limit", f"When account equity, counting open positions at the current price, is down {dll * 100:.1f}% from the start of the "
        f"day (00:00 UTC for crypto, the open for stocks), sell what is open and take no new entries until the next day.",
        f"Twice the planned loss of one trade. Simulated on 1-minute prices in the table below, it acted on "
        f"{sum(p['with_limits']['days_limit_acted'] for _, _, p in P9)} days across the nine candidates. It keeps a bad day close to "
        f"{dll * 100:.0f}%; it does not improve returns."],
       ["Stop trading a strategy", f"Stop, and do not restart without a new test, when any of these happens: (1) its drawdown from its equity "
        f"peak reaches {cap * 100:.0f}% of the account; (2) it does not pass its fixed-length forward test or, once traded, its average net "
        f"return over any full year is negative; (3) the realised cost per round trip is more than a quarter above the cost assumed here, "
        f"that is above {cost_rt['BTC'] * 125:.2f}% for BTC, {cost_rt['PAXG'] * 125:.2f}% for PAXG or {cost_rt['stocks'] * 125:.2f}% for the "
        f"stocks on a ${slot:,.0f} position.",
        f"The verdict on a rule comes from the fixed-length test, not from a drawdown: the last two columns of the table below show that a "
        f"drawdown of {cap * 100:.0f}% also happens to a rule whose backtest is right. The {cap * 100:.0f}% level protects capital. A rule that "
        f"costs more to trade than assumed, or that loses over a full year, has no evidence left behind it."],
       ["Stop trading the account", f"Once the account is {mas * 100:.0f}% below its month-start equity, close open positions and take no "
        f"entries until the next month. Stop trading these rules altogether, and review, if the account falls {cap * 100:.0f}% below its "
        f"level when trading began.",
        (f"At risk-based size with the daily limit, the monthly stop would have triggered "
         + names(f"{times(w_['months_account_stop'])} for {n} ({dd(w_['worst_month_low']).lstrip('−')} below month-start in {month(w_['worst_month'])})"
                 for _, n, w_ in acct_stop)
         + f" in the out-of-sample backtests. For the other candidates the lowest point in any month was between {dd(max(others_low))} and {dd(min(others_low))}."
         if acct_stop else
         f"At risk-based size with the daily limit, no candidate fell this far below its month-start equity in the out-of-sample backtests "
         f"(lowest: {dd(min(others_low))})."), ],
       ["More than one rule at a time", f"The sizes above assume one rule has the whole account. If several rules share the same cash, divide "
        f"the risk per trade by the number of rules, so that the positions together never exceed the cash. The daily and monthly limits "
        f"apply to the account as a whole.",
        "Spot and cash accounts cannot borrow, so two full-size positions cannot be open together. Every backtest in this report is one "
        "rule at a time; nothing here measures a combined book."],
       ["Size during the forward test", f"Paper only. `forward_test.py` scores each rule at the backtest size (the whole account per trade in "
        f"crypto, ${slot:,.0f} per slot in stocks). One exception: the BTC dip-buy test of resting limit orders needs real orders, at the "
        f"exchange's minimum size.",
        f"Small real stock orders do not have the costs the backtest assumed. With the ${sm['min_fee']:.2f} minimum commission one share "
        f"costs about ${2 * sm['min_fee']:.2f} a round trip, about 3% of a $150 share. Crypto fees are a percentage with no minimum, so a "
        f"minimum-size order pays the same share as a large one."],
       ["Hours", "Enter only inside each rule's tested window. Stocks: Gap-and-go at 09:35 ET; First pullback to VWAP 10:00–14:35 ET; "
        "First-30-minute momentum at 10:00 ET; everything closed by 15:58 ET and nothing held overnight. PAXG weekend rule: entries from "
        "Friday 22:00 to Sunday 21:00 UTC, flat by Monday 00:00 UTC. The other crypto rules have no time restriction.",
        "These are the conditions the backtests were run under. Entries outside them were never tested."]])
w(f"What the limits would have done in the out-of-sample backtests (planned risk {rpt * 100:.1f}% per trade, daily limit {dll * 100:.1f}%). "
  f"Each cell with three figures gives average daily net return / maximum drawdown / worst day. The last two columns resample each "
  f"candidate's out-of-sample days, at risk-based size with the daily limit, into {gg['paths']:,} test periods of "
  f"{sim(P9[0][2])['days']} days (crypto) or {gg['days']} sessions (stocks), in blocks averaging 10 days. They give the share of periods "
  f"in which the {cap * 100:.0f}% drawdown stop is reached: first if the days repeat as measured, then if their average is shifted to zero.")
w("")
rows = []
for mk, name, p in P9:
    fs, rs_, wl, sm_ = p["full_size"], p["risk_sized"], p["with_limits"], sim(p)
    rows.append([mk if mk != "STOCKS" else "Stocks", name, f"{p['mean_position'] * 100:.0f}%", f"{pc(fs['mean_daily'])} / {dd(fs['mdd'])} / {dd(fs['worst_day'])}",
                 f"{pc(rs_['mean_daily'])} / {dd(rs_['mdd'])} / {dd(rs_['worst_day'])}", f"{pc(wl['mean_daily'])} / {dd(wl['mdd'])} / {dd(wl['worst_day'])}",
                 wl["days_limit_acted"], f"{p['worst_trade_equity'] * 100:.2f}%".replace("-", "−"), dd(wl["worst_month_low"]),
                 f"{chance(sm_['as_measured']['p_reach_cap'])} / {chance(sm_['zero_mean']['p_reach_cap'])}",
                 f"{chance(sm_['half_size']['p_reach_cap'])} / {chance(sm_['half_size_zero_mean']['p_reach_cap'])}"])
table(["Market", "Candidate", "Average position at risk-based size (share of account)", "Full size", "Risk-based size", "Risk-based size with the daily limit",
       "Days the daily limit acted", "Worst single trade at risk-based size (share of account)", "Lowest point below month-start equity",
       f"Chance of reaching the {cap * 100:.0f}% drawdown stop within the test length at {rpt * 100:.1f}% risk: backtest repeats / true average zero",
       f"The same at {rpt * 50:.2f}% risk"], rows)
assert all(p["risk_sized"]["mdd"] > p["full_size"]["mdd"] for _, _, p in P9)
more = [n if sum(x == n for _, x, _ in P9) == 1 else f"{mk} {n}" for mk, n, p in P9 if p["risk_sized"]["mean_daily"] > p["full_size"]["mean_daily"] > 0]
best_sized = max(P9, key=lambda x: x[2]["with_limits"]["mean_daily"])
likely = [(n if sum(x == n for _, x, _ in P9) == 1 else f"{mk} {n}", sim(p)["as_measured"]["p_reach_cap"]) for mk, n, p in P9
          if sim(p)["as_measured"]["p_reach_cap"] > 0.5]
w("Reading the table:")
w("")
w("- **Sizing.** Risk-based sizing lowered the drawdown of every candidate. Returns did not change in proportion to the smaller "
  "positions: positions are largest when the stop is tight, so the trades with wide stops, which lost the most, were cut the most. "
  + (f"{names(more)} earned more at the smaller size than at full size; the others earned or lost less. " if more else "")
  + f"The best figure at this size is {pc(best_sized[2]['with_limits']['mean_daily'])} a day ({best_sized[1]}, t {num(best_sized[2]['with_limits']['t'], 1)}), "
  f"{best_sized[2]['with_limits']['mean_daily'] / TARGET * 100:.0f}% of the target. Stock positions are shown as a share of the whole account; "
  f"full size is {100 / sm['slots']:.0f}%, one of {word(sm['slots'])} slots, and commissions are charged on the actual number of shares.")
if acted:
    w("- **Daily limit.** It acted for " + "; ".join(
        f"{mk if mk != 'STOCKS' else 'stocks'} {n} on {p['with_limits']['days_limit_acted']} days (worst day {dd(p['risk_sized']['worst_day'])} → "
        f"{dd(p['with_limits']['worst_day'])}, average {pc(p['risk_sized']['mean_daily'])} → {pc(p['with_limits']['mean_daily'])} a day)" for mk, n, p in acted)
      + f". A day can still end worse than −{dll * 100:.0f}%: the sale happens at the open of the minute after the limit is crossed, and a price that "
      f"falls fast gives a worse fill; the limit also sells into dips that later recover. For the other {word(len(quiet))} candidates the limit never "
      f"acted, because at risk-based size their worst day was no worse than about −{dll * 100:.0f}%.")
w(f"- **Drawdown stop.** A drawdown of {cap * 100:.0f}% does not show that a rule has failed. At {rpt * 100:.1f}% risk Gap-and-go would reach it "
  f"within {gg['days']} sessions in {chance(gg['as_measured']['p_reach_cap'])} of the resampled periods if its backtest days simply repeat, and "
  f"in {chance(gg['zero_mean']['p_reach_cap'])} if its true average is zero. At {rpt * 50:.2f}% risk the figures are "
  f"{chance(gg['half_size']['p_reach_cap'])} and {chance(gg['half_size_zero_mean']['p_reach_cap'])}. This is why the first year is traded at "
  f"{rpt * 50:.2f}%, and why the verdict on a rule comes from the fixed-length test and not from the stop."
  + (f" {names(f'{n} ({chance(x)})' for n, x in likely)} would probably reach the stop at {rpt * 100:.1f}% even if "
     f"{'their backtests repeat' if len(likely) > 1 else 'its backtest repeats'}, one more reason not to trade {'them' if len(likely) > 1 else 'it'}."
     if likely else ""))
w("- **Target.** The 0.2% target is stated on total equity, so it has to be met at whatever size is traded.")
w("")

# ----------------------------------------------------------------------------- conclusion per market
w("## Does the evidence support 0.2% a day?")
w("")
w("0.2% a day compounds to about 107% a year over 365 crypto days and about 65% a year over 252 stock sessions.")
w("")
w("### PAXG: no")
w("")
w(f"- **Own tests.** {rcP['strategies']} strategies on {pm['oos_days']} out-of-sample days, plus two gold-reference strategies. Highest "
  f"average: {pc(bestP['mean'])} a day ({bestP['name']}), {bestP['mean'] / TARGET * 100:.0f}% of the target. After allowing for having picked the "
  f"best of many, the highest true average still compatible with the data for any strategy is {bound(rcP)} a day (95% simultaneous bound; "
  f"the range comes from two ways of estimating the day-to-day error). The target is outside that bound.")
w(f"- **Cost arithmetic.** PAXG's daily volatility is about {bhP['sd_daily'] * 100:.1f}%. A once-a-day strategy "
  f"would have to capture 0.4% gross, about {0.004 / bhP['sd_daily'] * 100:.0f}% of a typical day's whole move, "
  f"every day, long only.")
for s_ in LIT["PAXG"]:
    w(f"- **Published evidence.** {s_[0]} {cite(s_[1])}")
w(f"- **Conclusion.** Not supported. The only repeatable effect found, the weekend dislocation, was worth about "
  f"{wk['zero fee']['oos_mean_daily'] * 100:.2f}% a day before fees over the whole test period, {za['mean_daily'] * 100:.3f}% a day since May 2025, "
  f"and {pc(wk['standard 0.10% per side']['oos_mean_daily'])} after fees.")
w("")
w("### Bitcoin: no")
w("")
w(f"- **Own tests.** {rcB['strategies']} strategies on {bm['oos_days']} out-of-sample days. Best: {pc(bestB['mean'])} a day ({bestB['name']}). "
  f"All {rcB['strategies']} were negative. The highest true average still compatible with the data for any strategy is "
  f"{bound(rcB)} a day (95% simultaneous bound), at most {bound_hi(rcB) / TARGET * 100:.0f}% of the target.")
w(f"- **Cost arithmetic.** At 0.21% per round trip, a strategy trading once a day starts 0.21% behind. The largest gross edge per trade "
  f"among strategies with at least 100 trades was {GB['oos']['gross_trade'] * 1e4:.0f} basis points.")
for s_ in LIT["BTC"]:
    w(f"- **Published evidence.** {s_[0]} {cite(s_[1])}")
w(f"- **A contrary published claim, tested.** The turn-of-the-candle effect reported for 2021 {cite(['shanaev2023'])} averages "
  f"{num(toc['BTC']['oos']['mean_bps'], 2)} basis points out-of-sample on Binance (standard error {toc['BTC']['oos']['se_bps']:.2f}). "
  f"Some venues now list zero trading fees {cite(['f_bitfinex_fee', 'f_binance_promo'])}; the tests above show what would be left "
  f"there: at zero fees the best re-selected strategy earned {pc(max(r['zero_fee_sel']['oos_mean_daily'] for r in J['btc']['results']))} a day.")
w("- **Conclusion.** Not supported. Fees are the first obstacle, and even without fees the tested signals earn no more than a fraction "
  "of the target.")
w("")
w("### Shariah-compliant U.S. stocks: no")
w("")
gf, go = g["full"], g["oos"]
w(f"- **Own tests.** {rcS['strategies']} strategies on {sm['oos_days']} out-of-sample sessions. Best: {pc(bestS['mean'])} a day ({bestS['name']}), "
  f"{bestS['mean'] / TARGET * 100:.0f}% of the target, with t = {num(bestS['t'], 1)} and a reality-check p-value of {rcS['reality_check_p']:.2f}. The sample is too short to "
  f"rule the target out: the 95% simultaneous bound reaches {bound(rcS)} a day, depending on how the day-to-day error is estimated. It is "
  f"equally unable to rule out zero or a loss.")
w(f"- **What the best result is made of.** Over the full {sm['is_days'] + sm['oos_days']} sessions {bestS['name']} averaged {pc(g['full_mean'])} a day "
  f"(t {num(g['full_t'], 1)}), positive in {g['pos_months']} of {g['n_months']} months. One month, {month(gf['best_month'])}, supplied "
  f"{gf['best_month_share'] * 100:.0f}% of the total; without it the average is {pc(gf['mean_without_best_month'])} a day. It earned "
  f"{pc(g['mean_on_up_market_days'], 2)} a day when the stocks rose and lost {loss(g['mean_on_down_market_days'])} a day when they fell "
  f"({pc(go['mean_on_up_market_days'], 2)} and {pc(go['mean_on_down_market_days'], 2)} in the out-of-sample part). Its beta to the stocks' "
  f"open-to-close return was {g['beta']:.2f} over the full sample ({_raw('STOCKS', bestS['name'])['beta']:.2f} in the out-of-sample part "
  f"alone, the figure shown under the candidate) and the part not explained by market direction was {pc(g['alpha_vs_open_to_close'])} a day "
  f"(t {num(g['alpha_t'], 1)}). The test period was a strong rally: the same stocks gained {tot(bhS['total']).lstrip('+')} for a holder.")
w(f"- **Fresh data.** In the {fw['days']}-session window that starts five weeks after the dataset ends, with everything frozen, {bestS['name']} lost "
  f"{loss(fresh[bestS['name']]['mean_daily'])} a day and the other two top candidates also lost.")
w(f"- **Data quality and costs.** The stock bars are a single-venue sample, which under-triggers stops. With a {sm['stop_stress'] * 1e4:.0f} basis-point "
  f"stress on stops the best result falls to {pc(ssn[bestS['name']])} a day (an audit's calibrated version of that stress gave about "
  f"+0.04% to +0.09%), with {sm['slip_stress'] * 1e4:.0f} basis points of slippage per side to "
  f"{pc(sl3[bestS['name']])}, and in a $5,000 account to {pc(acct[bestS['name']]['acct_5k']['oos_mean_daily'])}.")
for s_ in LIT["STOCKS"]:
    w(f"- **Published evidence.** {s_[0]} {cite(s_[1])}")
w(f"- **Conclusion.** Not supported. {bestS['name']} is worth a paper forward test, because its costs are low and its in-sample and out-of-sample "
  f"results agree in sign, but the realistic expectation from the published evidence is a few hundredths of a percent a day at best, "
  f"earned mostly on rising days.")
w("")

# ----------------------------------------------------------------------------- needs testing
w("## Ideas that still need testing")
w("")
w(f"Each market has at least 20 strategies with test results above, so no ranked row had to be left blank. Few of them are fast: only "
  f"{len(FAST['PAXG'])} (PAXG), {len(FAST['BTC'])} (Bitcoin) and {len(FAST['STOCKS'])} (stocks) of all the rules tested hold for under an hour "
  f"on average. The ideas below, most of them faster, could not be tested with the data available (they need order-book, news, funding "
  f"or auction data) and are listed with their metrics blank.")
w("")
for mk, title in (("PAXG", "PAXG"), ("BTC", "Bitcoin"), ("STOCKS", "Shariah-compliant U.S. stocks")):
    w(f"**{title}**")
    w("")
    needs_table(mk)

# ----------------------------------------------------------------------------- method
w("## Method and limitations")
w("")
w("### Data")
w("")
w(f"- **PAXG/USDT and BTC/USDT**: Binance spot 1-minute klines from Binance's public data archive {cite(['d_binance'])}, complete to "
  f"{day(pm['end'])}. Missing minutes are filled with the last price and zero volume.")
w(f"- **Gold reference**: Binance XAUUSDT perpetual 1-minute klines {cite(['d_xau'])}, December 2025 onward, used as a signal only.")
w(f"- **Stocks**: 1-minute regular-session bars from a public dataset {cite(['d_stocks'])}. `data_quality.py` checks them against official "
  f"daily bars from a second vendor {cite(['d_yahoo'])} on {DQ['stock_days']:,} stock-days: the dataset's last price of the session differs from the "
  f"official close by a median {DQ['median_close_diff_bps']:.0f} basis points and is within 25 basis points on {DQ['share_within_25bps'] * 100:.1f}% of "
  f"stock-days. The bars come from a single venue feed that carries a median {DQ['median_volume_share'] * 100:.0f}% of consolidated volume "
  f"({DQ['volume_share_p10'] * 100:.0f}–{DQ['volume_share_p90'] * 100:.0f}% for most stock-days), so highs, lows, volume, VWAP and relative volume "
  f"are approximations of the consolidated market. All {sm['is_days'] + sm['oos_days'] + len(early)} sessions in the dataset are used; the "
  f"{word(len(early))} early-close sessions are not traded but still count as the previous session of the next day.")
w(f"- **Fresh stock window**: 1-minute and 5-minute bars from the second vendor {cite(['d_yahoo'])} for {day(fw['start'])} – {day(fw['end'])}. "
  f"{fw['days_at_1m']} of the {fw['days']} sessions were simulated on true 1-minute bars and {fw['days_at_5m']} on 5-minute bars, because the vendor "
  f"keeps 1-minute history for 30 days only. " + (f"The early-close session of {names(day(d) for d in fw['not_simulated'])} was not traded. " if fw["not_simulated"] else "")
  + f"The vendor's volumes contain impossible prints, such as one minute showing more shares than the stock trades in a day. "
  f"{fw['minute_volumes_corrected']:,} one-minute prints that exceeded the 5-minute bar containing them were cut back to what that bar allows, "
  f"and {fw['volume_bars_capped']:,} further bars showing more than 50 times the usual volume of their minute of the session were set to "
  f"that usual volume. Rules that need 1-minute bars are scored on the {fw['days_at_1m']} one-minute sessions only.")
w("")
w("### Costs")
w("")
w(f"- **Binance spot**: 0.10% per side for a regular user, 0.075% when fees are paid in BNB {cite(['f_binance_fee'])}. BTC/FDUSD has a 0% "
  f"maker fee and USDC pairs a 0.095% taker fee; no promotion was found for BTC/USDT or PAXG pairs {cite(['f_binance_promo'])}.")
w(f"- **Stock commission**: the Abyan connector states $0.0075 per share with a $0.945 minimum after a 50% first-month discount, and "
  f"marks the standard rate (double that) as needing confirmation {cite(['d_sharia'])}. The base case here uses the doubled rate plus 15% VAT: "
  f"${sm['per_share']:.5f} per share, ${sm['min_fee']:.2f} minimum. Derayah's published rate is $0.0199 per share with a $1.99 minimum plus VAT "
  f"{cite(['f_derayah'])}; that scenario is in Appendix B. Please confirm the rate on your own account.")
w(f"- **Cash-account rule**: sale proceeds settle the next business day. Buying with unsettled proceeds and selling that second "
  f"position the same day is what the SEC calls freeriding, and the broker may freeze the account for 90 days, so the account is "
  f"split into slots that each trade once a day {cite(['f_cash'])}. The pattern-day-trader rule only ever applied to margin accounts; "
  f"it was replaced from 4 June 2026, and brokers may phase the change in until 20 October 2027 {cite(['f_pdt'])}.")
w("")
w("### Checks on the backtests")
w("")
w("Two test scripts ship with the code and pass on the final version:")
w("")
w("- **`test_lookahead.py`** re-runs every strategy and parameter set with all prices after a random cut-off replaced, at 60 cut-offs per "
  "data set (a 40-day window of Bitcoin and of PAXG, and 60 sessions of four stocks). No signal, stop or target before a cut-off changed "
  "in any strategy, and the deliberately leaky control rules run through the same test were all caught (5 of 5, 5 of 5 and 2 of 2).")
w("- **`test_engine.py`** checks the fill engine on hand-made cases and, on 300 random cases, against a separately coded bar-by-bar "
  "reference that follows the same fill rules; the daily mark-to-market series on 200 random cases; RSI and the day VWAP; the handling "
  "of stock sessions (previous-session values when a "
  "session is skipped; no entry while a stop is undefined), and the daily-loss-limit simulation against a minute-by-minute reference "
  "on 40 random cases.")
w("")
w("The code and the report were also reviewed by independent automated audits that were asked to find errors, not to confirm results. "
  "What they established:")
w("")
w(f"- **Independent re-implementation.** Auditors rebuilt the stock backtest bar by bar, and the daily equity curves of all "
  f"{len(J['paxg']['results']) + len(J['btc']['results'])} crypto strategies minute by minute, without using the project's simulator. Their "
  f"figures match the final results.")
w("- **Reproducibility.** Re-running the code reproduces every stored result file exactly.")
w("- **Stale prices.** Minutes with no trade carry the last price forward, and some fills land on them. Re-pricing those fills at the "
  "next traded price, or 5 to 10 basis points worse, changed no conclusion; the largest move was one losing PAXG rule going from "
  "−0.062% to −0.080% a day.")
w("- **Corrections made after the audits.** (1) Crypto drawdown, volatility and beta are computed on equity marked to market daily; "
  "before, a multi-day trade was booked on its exit day, which understated drawdowns and market exposure. (2) Day-anchored rules no "
  "longer take a signal on the last bar of a day. (3) RSI is neutral on a flat tape; day VWAP no longer carries rounding noise. "
  "(4) PAXG's higher slippage runs until its tick size changed on 16 May 2025. (5) Early-close stock sessions are not traded but are "
  "kept as the previous session of the next day, and one regular session that a bar-count filter had dropped was restored. (6) A stock "
  "rule can no longer enter while its stop is undefined. (7) Stop-stress and slippage-stress tests were added for the stock data. "
  "(8) In the fresh window, download gaps were filled, impossible volume prints corrected (in two passes) and half-formed bars "
  "dropped. (9) Weekday "
  "filters act on the minute of the fill, and filters are compared with the unfiltered rule on the same in-sample days. (10) Risk-based "
  "sizing includes costs and uses only in-sample information, and the daily loss limit is simulated rather than only stated. "
  "(11) The ranking puts strategies that made money in both samples first. The largest effects were on the reported drawdowns of the "
  "multi-day crypto rules (1) and on the stock table, where two rules that had looked marginally positive out-of-sample turned "
  "negative (5, 6). No conclusion changed.")
w("")
w("### Limitations")
w("")
w(f"- **Stock data is a sample of the tape.** Stops are checked against recorded lows from one venue. Real stops would trigger more "
  f"often, so stop-based stock results are optimistic; Appendix B shows a {sm['stop_stress'] * 1e4:.0f} basis-point stress.")
w("- **Not all crypto rules are scalps.** The trend rules (Donchian, Supertrend) hold for one to three days. They are reported because "
  "they are commonly sold as intraday systems, and their holding times are shown.")
w("- **Rule definitions are specific.** The session opening-range breakout uses a fixed UTC clock every calendar day; the dip buy is a "
  "single entry with a hard stop, not a multi-level grid (which is listed under ideas that still need testing).")
w(f"- **Short stock sample.** {sm['is_days'] + sm['oos_days']} sessions in one market regime. This is the main weakness of the stock results.")
w("- **Universe chosen with hindsight.** The stocks are today's Halal-rated large caps with good data coverage, several of which were "
  "among the period's biggest winners. This flatters long-only stock results.")
w("- **Bar-level fills.** Fills at the next 1-minute open with a fixed slippage allowance ignore queue position and order size. For a "
  f"${sm['account']:,.0f} account in these stocks and for BTC this is realistic; for PAXG before 2025 it is optimistic.")
w(f"- **Many strategies tested.** {len(J['btc']['results'])} to {len(J['paxg']['results']) + len(J['paxg_gold']['results'])} strategies per market "
  f"were tried, with {PSETS['PAXG']} parameter sets for PAXG, {PSETS['BTC']} for Bitcoin and {PSETS['STOCKS']} for stocks. The out-of-sample "
  f"protocol and the reality check guard against this, but the top-ranked positive numbers are still biased upward.")
w("- **Improvements are hypotheses.** Each was picked in-sample from a menu of three to six filters and looked at once out-of-sample. "
  "Two of the nine proposals are cost changes rather than filters.")
w("- **The guideline backtests are also in-sample to this report.** The risk size, the daily limit and the stop levels were set after "
  "seeing the backtests they are measured on.")
w(f"- **Shariah notes.** Under AAOIFI Standard 21, margin and short selling are not permitted and selling a share after the trade is "
  f"complete but before final settlement is permitted; some scholars disagree on same-day resale {cite(['f_aaoifi21'])}. AAOIFI Standard 57 "
  f"requires same-session possession of allocated gold, and no standard-setter ruling specific to PAXG traded against USDT was found "
  f"{cite(['f_aaoifi57'])}. These are notes on published standards, not rulings.")
w("- This report is research, not investment advice.")
w("")

# ----------------------------------------------------------------------------- appendices
w("## Appendix A: strategies ranked below 20")
w("")
for mk, title in (("PAXG", "PAXG"), ("BTC", "Bitcoin"), ("STOCKS", "Shariah-compliant U.S. stocks")):
    if len(ROWS[mk]) > 20:
        w(f"**{title}**")
        w("")
        ranked_table(ROWS[mk], 20, len(ROWS[mk]), top3=False)

w("## Appendix B: sensitivity tables")
w("")
for key, title in (("paxg", "PAXG/USDT"), ("btc", "BTC/USDT")):
    w(f"**{title}: fees.** Out-of-sample average daily net return under different fee levels, in order of the standard-fee result. "
      f"\"Zero fee, re-selected\" picks the parameter set in-sample as if fees were zero.")
    w("")
    rows = []
    for r in sorted(J[key]["results"], key=lambda r: -r["oos"]["mean_daily"]):
        rows.append([r["name"], r["oos"]["trades"], f"{r['oos']['gross_trade'] * 1e4:+.1f}".replace("-", "−"), pc(r["oos"]["mean_daily"]),
                     pc(r["alt"]["bnb_0.075"]["oos_mean_daily"]), pc(r["alt"]["zero_fee"]["oos_mean_daily"]),
                     f"{pc(r['zero_fee_sel']['oos_mean_daily'])} ({r['zero_fee_sel']['oos_trades']} trades)", f"{r['beta']:.2f}",
                     hold(r["oos"]["avg_hold"]) if r["oos"].get("avg_hold") else ""])
    table(["Strategy", "Trades", "Gross per trade (basis points)", "Standard fee 0.10%", "BNB fee 0.075%", "Zero fee, same parameters",
           "Zero fee, re-selected", "Beta to buy and hold", "Average hold"], rows)
w("**Stocks: costs, account size, commission schedule and fresh window.** Out-of-sample average daily net return of the selected "
  "parameter set, in order of the base result.")
w("")
rows = []
for r in sorted(J["stocks"]["results"], key=lambda r: -r["oos"]["mean_daily"]):
    a = r["alt"]
    f_ = fresh[r["name"]]
    rows.append([r["name"], pc(r["oos"]["mean_daily"]), pc(a["gross"]["oos_mean_daily"]), pc(a["stop_stress"]["oos_mean_daily"]),
                 pc(a["slip_3bp"]["oos_mean_daily"]), pc(a["acct_5k"]["oos_mean_daily"]), pc(a["acct_100k"]["oos_mean_daily"]),
                 pc(a["abyan_discount"]["oos_mean_daily"]), pc(a["derayah"]["oos_mean_daily"]), pc(a["one_slot"]["oos_mean_daily"]),
                 pc(a["four_slots"]["oos_mean_daily"]), f"{r['beta']:.2f}", f"{pc(f_['mean_daily'])} ({f_['trades']} trades, {f_['days']} sessions)"])
table(["Strategy", f"Base (${sm['account'] / 1000:.0f}k, {sm['slots']} slots)", "Before costs", f"Stops stressed by {sm['stop_stress'] * 1e4:.0f} basis points",
       f"Slippage {sm['slip_stress'] * 1e4:.0f} basis points per side", "$5k account", "$100k account", "Abyan discounted rate", "Derayah rate", "1 slot",
       "4 slots", "Beta to open-to-close", f"Fresh window ({day(fw['start'])} – {day(fw['end'])})"], rows)
w(f"The Derayah column adds the SEC and FINRA fees on sales that some brokers pass on {cite(['f_regfees'])}. The 1-slot and 4-slot "
  f"columns put the whole account, or a quarter of it, into each trade. In the fresh window, rules that need 1-minute bars are scored "
  f"on {fw['days_at_1m']} sessions and the others on {fw['days']}.")
w("")

w("## Appendix C: reproduce")
w("")
w("All code is in `research/scalping/`. Raw data is not stored in the repository; `prep_data.py` rebuilds the caches from the public "
  "sources. The one exception is `holdout_cache/`, the stock bars of the fresh window: the vendor serves 1-minute bars for the last 30 "
  "days only, so that window could not be downloaded again later.")
w("")
w("```")
w("python prep_data.py binance ZIPS CACHE                  # Binance 1-minute klines -> cache")
w("python prep_data.py stocks PARQUET_DIR CACHE_STOCKS     # stock 1-minute dataset -> cache")
w("python prep_data.py yahoo holdout_cache                 # download and merge recent stock bars (grows the fresh window)")
w("python test_engine.py                                   # simulator, mark-to-market, indicator, session and daily-limit checks")
w("python test_lookahead.py CACHE CACHE_STOCKS             # look-ahead perturbation test")
w("python run_crypto.py PAXG CACHE results/paxg.json")
w("python run_crypto.py BTC  CACHE results/btc.json")
w("python run_paxg_gold.py CACHE XAU_ZIPS results/paxg_gold.json")
w("python run_stocks.py CACHE_STOCKS results/stocks.json")
w("python analyze_top.py CACHE CACHE_STOCKS holdout_cache results/top_candidates.json")
w("python risk_profile.py CACHE CACHE_STOCKS results/risk_profile.json")
w("python reality_check.py CACHE CACHE_STOCKS results/reality_check.json")
w("python data_quality.py CACHE_STOCKS DAILY_DIR results/data_quality.json")
w("python make_report.py > REPORT.md")
w("python make_page.py REPORT.md page/index.html           # the same report as a web page with charts")
w("python forward_test.py freeze 2026-12-08                # once: store the candidates under test and the start date")
w("```")
w("")
w("To continue the forward tests, keep the caches in a permanent folder and do not re-run the backtest scripts above: "
  "`forward_test.py` reads only `results/frozen_candidates.json`, which `freeze` writes once and refuses to overwrite.")
w("")
w("```")
w("python prep_data.py binance ZIPS CACHE                  # monthly, after adding the new Binance kline files to ZIPS")
w("python prep_data.py yahoo holdout_cache                 # weekly; at least every three weeks, or 1-minute bars are lost")
w("python forward_test.py CACHE holdout_cache              # scores the frozen candidates on days from 8 December 2026")
w("```")
w("")

# ----------------------------------------------------------------------------- references
w("## References")
w("")
w("Data sources and facts were opened and checked on 8 December 2026. For papers, \"abstract only\" means the publisher blocked the full "
  "text and only the abstract could be read; \"title only\" means not even the abstract could be read, so the paper is listed as related "
  "work and nothing is taken from it; \"rule origin\" marks a book cited as where a classic rule comes from, not as evidence.")
w("")
for k in _order:
    label, full, url, how = REFS[k]
    tag = {"page": "", "abstract": " (abstract only)", "title": " (title only)", "origin": " (rule origin)", "practice": "",
           "data": "", "fact": ""}[how]
    w(f"{_cited[k]}. {full}{tag}" + (f" <{url}>" if url else ""))
w("")
print("\n".join(out))
