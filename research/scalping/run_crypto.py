"""Run the crypto strategy library on real Binance spot 1-minute data.

  python run_crypto.py BTC|PAXG CACHE_DIR OUT_JSON [--procs N]

Protocol: every parameter set is simulated over the full history; the set with the highest
IN-SAMPLE mean daily net return is selected, and only that set's OUT-OF-SAMPLE numbers are
reported as the strategy's result. Daily returns include every calendar day (zeros when flat).
"""
import json
import sys
import time
from multiprocessing import Pool

import numpy as np

from engine import Market, daily_mtm, simulate, stats
from strategies_crypto import PAXG_ONLY, STRATEGIES

# PAXG/USDT was quoted in whole dollars (about 3-5 bps of price) until 16 May 2025, then in cents.
T_TICK = int(np.datetime64("2025-05-16", "s").astype(np.int64))

CFG = {
    # fee: Binance spot VIP0 taker/maker 0.10% per side (no BNB discount)
    # slip: half-spread + slippage per side, from trade-level spread estimates (see REPORT.md)
    "BTC": dict(file="BTCUSDT.npz", start="2020-01-02", split="2024-01-01", fee=0.0010,
                slip=lambda ts: np.full(len(ts), 0.00005)),
    "PAXG": dict(file="PAXGUSDT.npz", start="2021-01-01", split="2024-07-01", fee=0.0010,
                 slip=lambda ts: np.where(ts < T_TICK, 0.0003, 0.00015)),
}
_M = {}


def load(market, cache):
    if market not in _M:
        cfg = CFG[market]
        m = Market(f"{cache}/{cfg['file']}", start=cfg["start"])
        m.split_day = int((np.datetime64(cfg["split"], "s").astype(np.int64) - m.ts[0]) // 86400)
        _M[market] = m
    return _M[market]


def evaluate(m, cfg, tr, fee=None):
    """IS / OOS statistics of one trade list under a given per-side fee.

    Daily returns are marked to market at each UTC day's last close (see engine.daily_mtm), so a
    position held across midnight shows its gains and losses on the days they happened. Trade
    counts and per-trade statistics are attributed to the segment of the exit day."""
    fee = cfg["fee"] if fee is None else fee
    if len(tr["ent"]) == 0:
        z = np.zeros(0)
        r = g = cost = z
        day = z.astype(int)
    else:
        cost = fee + cfg["slip"](m.ts[tr["ent"]])
        r = tr["xpx"] * (1 - cost) / (tr["epx"] * (1 + cost)) - 1
        g = tr["xpx"] / tr["epx"] - 1
        day = m.day[tr["ext"]]
    net = daily_mtm(tr, cost, cost, m.day_close, m.day, m.n_days)
    gross = daily_mtm(tr, 0.0, 0.0, m.day_close, m.day, m.n_days)
    out = {}
    for name, sel, seg in (("is", day < m.split_day, slice(0, m.split_day)),
                           ("oos", day >= m.split_day, slice(m.split_day, m.n_days))):
        daily = net[seg]
        s = stats(daily, r[sel], (tr["ext"] - tr["ent"])[sel] if len(r) else None)
        s["gross_trade"] = float(g[sel].mean()) if sel.any() else 0.0
        s["gross_daily"] = float(gross[seg].mean())
        if name == "oos":
            s["daily"] = daily
        out[name] = s
    return out


def periods(m, market, daily, tr):
    """Out-of-sample mean daily return by calendar year (a year the sample only partly covers is
    reported as it is, with its first and last day) and, for PAXG, before and after the tick-size
    change of 16 May 2025. Trades are counted in the period of their exit day."""
    days = (m.ts[0] // 86400 + m.split_day + np.arange(len(daily))).astype("datetime64[D]")
    xday = m.day[tr["ext"]] - m.split_day if len(tr["ent"]) else np.zeros(0, int)

    def seg(mask):
        x, idx = daily[mask], np.flatnonzero(mask)
        sd = x.std(ddof=1) if len(x) > 1 else 0.0
        return dict(mean_daily=float(x.mean()), t=float(x.mean() / sd * np.sqrt(len(x))) if sd > 0 else 0.0, days=int(len(x)),
                    trades=int(np.isin(xday, idx).sum()), first=str(days[idx[0]]), last=str(days[idx[-1]]))

    years = days.astype("datetime64[Y]").astype(int) + 1970
    out = dict(by_year={int(y): seg(years == y) for y in np.unique(years)})
    if market == "PAXG":
        cut = np.datetime64(int(T_TICK), "s").astype("datetime64[D]")
        out["tick_change"] = dict(before=seg(days < cut), after=seg(days >= cut))
    return out


def run_one(args):
    market, cache, name = args
    m, cfg = load(market, cache), CFG[market]
    fn, params, tf_label = {**STRATEGIES, **PAXG_ONLY}[name]
    t0 = time.time()
    rows = []
    for p in params:
        sp = fn(m, **p)
        tr = simulate(m.o, m.h, m.l, m.c, sp["entry"], sp["stop"], sp["target"], sp["max_hold"],
                      sp["exit"], sp["last_bar"], sp["next_ok"])
        ev = evaluate(m, cfg, tr)
        rows.append((p, tr, ev))
    best = max(range(len(rows)), key=lambda i: rows[i][2]["is"]["mean_daily"])
    p, tr, ev = rows[best]
    daily = ev["oos"].pop("daily")
    # yearly breakdown of the out-of-sample daily series
    days = (m.ts[0] // 86400 + m.split_day + np.arange(len(daily))).astype("datetime64[D]")
    years = days.astype("datetime64[Y]").astype(int) + 1970
    by_year = {int(y): float(daily[years == y].mean()) for y in np.unique(years)}
    alt = {}
    for label, fee in (("bnb_0.075", 0.00075), ("zero_fee", 0.0)):
        e2 = evaluate(m, cfg, tr, fee)
        alt[label] = dict(oos_mean_daily=e2["oos"]["mean_daily"], is_mean_daily=e2["is"]["mean_daily"],
                          oos_mdd=e2["oos"]["mdd"])
    for r in rows:
        r[2]["oos"].pop("daily", None)
    hindsight = max(range(len(rows)), key=lambda i: rows[i][2]["oos"]["mean_daily"])
    # what if fees were zero? re-select the parameter set in-sample under zero fees
    zf = [evaluate(m, cfg, r[1], 0.0) for r in rows]
    zbest = max(range(len(rows)), key=lambda i: zf[i]["is"]["mean_daily"])
    zero_fee_sel = dict(params=rows[zbest][0], is_mean_daily=zf[zbest]["is"]["mean_daily"],
                        oos_mean_daily=zf[zbest]["oos"]["mean_daily"], oos_trades=zf[zbest]["oos"].get("trades", 0),
                        oos_mdd=zf[zbest]["oos"]["mdd"], oos_t=zf[zbest]["oos"]["t"],
                        oos_periods=periods(m, market, zf[zbest]["oos"]["daily"], rows[zbest][1]))
    # exposure to simply holding the asset: beta and alpha of the OOS daily series vs buy & hold
    bh = bench_daily(m)[m.split_day:]
    beta = float(np.cov(daily, bh)[0, 1] / bh.var(ddof=1)) if daily.std() > 0 else 0.0
    alpha = float(daily.mean() - beta * bh.mean())
    in_mkt = float((tr["ext"] - tr["ent"])[m.day[tr["ext"]] >= m.split_day].sum() / max(1, (m.n_days - m.split_day) * 1440)) if len(tr["ent"]) else 0.0
    res = dict(name=name, tf=tf_label, n_params=len(params), chosen=p, is_=ev["is"], oos=ev["oos"],
               oos_by_year=by_year, oos_periods=periods(m, market, daily, tr), alt=alt, zero_fee_sel=zero_fee_sel, beta=beta,
               alpha=alpha, time_in_market=in_mkt,
               hindsight=dict(params=rows[hindsight][0], oos_mean_daily=rows[hindsight][2]["oos"]["mean_daily"],
                              is_mean_daily=rows[hindsight][2]["is"]["mean_daily"]),
               all=[dict(params=r[0], is_mean=r[2]["is"]["mean_daily"], oos_mean=r[2]["oos"]["mean_daily"],
                         is_trades=r[2]["is"].get("trades", 0), oos_trades=r[2]["oos"].get("trades", 0),
                         oos_gross_trade=r[2]["oos"]["gross_trade"]) for r in rows],
               secs=round(time.time() - t0, 1))
    np.save(f"{cache}/daily_{market}_{name.replace('/', '-').replace(' ', '_')}.npy", daily)
    print(f"{market} {name}: OOS {ev['oos']['mean_daily'] * 100:+.4f}%/d trades {ev['oos'].get('trades', 0)} "
          f"(IS {ev['is']['mean_daily'] * 100:+.4f}%/d) {res['secs']}s", flush=True)
    return res


def bench_daily(m):
    c = m.c.reshape(m.n_days, 1440)[:, -1]
    return np.diff(c, prepend=m.o[0]) / np.concatenate([[m.o[0]], c[:-1]])


def benchmark(m):
    d = bench_daily(m)
    return dict(is_=stats(d[: m.split_day]), oos=stats(d[m.split_day:]))


if __name__ == "__main__":
    market, cache, out = sys.argv[1:4]
    procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else 4
    names = list(STRATEGIES) + (list(PAXG_ONLY) if market == "PAXG" else [])
    with Pool(procs) as pool:
        results = pool.map(run_one, [(market, cache, n) for n in names], chunksize=1)
    m = load(market, cache)
    yr = m.ts.astype("datetime64[s]").astype("datetime64[Y]").astype(int) + 1970
    meta = dict(market=market, start=str(np.datetime64(int(m.ts[0]), "s")), end=str(np.datetime64(int(m.ts[-1]), "s")),
                split=CFG[market]["split"], is_days=m.split_day, oos_days=m.n_days - m.split_day,
                fee_per_side=CFG[market]["fee"], benchmark_buy_hold=benchmark(m),
                no_trade_minute_share={int(y): float((m.v[yr == y] == 0).mean()) for y in np.unique(yr)})
    json.dump(dict(meta=meta, results=results), open(out, "w"), indent=1, default=float)
    print("saved", out)
