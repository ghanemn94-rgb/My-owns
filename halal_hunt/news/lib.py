"""Track N (exchange-listing news): loaders and the ONE account simulator every design must use. Rules: ../PROTOCOL.md

  from news.lib import load_events, load_minutes, load_btc, load_seconds, load_newcoin, bars_before, looks_broken, first_fill_minute, simulate
  python3 news/lib.py            runs the self-test with hand-made bars

Time stamps are UTC without a zone. A bar is labelled by the START of its minute and is known only when the minute is over.
sealed=True opens data from 2025-01-01 on and needs the environment variable HUNT_UNLOCK=1 (final test only)."""
import heapq, json, os, pathlib
from functools import lru_cache
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parent.parent / "data" / "news"
COL = ["o", "h", "l", "c", "bv", "qv"]; MIN = pd.Timedelta(minutes=1); DESIGN_END = pd.Timestamp("2025-01-01")
CAPITAL, COST, PART, FILL_MIN, DELAY_S = 50_000.0, 0.0020, 0.05, 5, 60


def _dir(sealed):
    if not sealed: return ROOT
    if os.environ.get("HUNT_UNLOCK") != "1": raise PermissionError("sealed period (2025-01-01 on): set HUNT_UNLOCK=1, final test only")
    return ROOT / "_sealed"


# ------------------------------------------------------------------ loaders
def load_events(sealed=False, usable=True):
    """One row per (announcement, coin), sorted by ts. usable=True: allowed coins that already traded somewhere before the stamp (these have minute bars).
    usable=False: every event, also excluded coins (halal=False) and coins without an earlier market."""
    E = pd.read_pickle(_dir(sealed) / "events.pkl"); return E[E.usable].reset_index(drop=True) if usable else E


def _grid(t, a):
    """minute numbers + bars -> full minute grid; minutes without a trade keep the last close and have zero volume and no VWAP"""
    n = int(t[-1] - t[0]) + 1; A = np.full((n, 6), np.nan); A[t - t[0]] = a; c = pd.Series(A[:, 3]).ffill().to_numpy(); gap = np.isnan(A[:, 3])
    for k in range(4): A[gap, k] = c[gap]
    A[gap, 4:] = 0.0; d = pd.DataFrame(A, columns=COL, index=pd.to_datetime(np.arange(t[0], t[0] + n, dtype=np.int64) * 60, unit="s")); d.index = d.index.as_unit("s")
    with np.errstate(divide="ignore", invalid="ignore"): d["vwap"] = np.where((d.bv > 0) & (d.qv > 0), d.qv / d.bv, np.nan)
    return d


@lru_cache(4096)
def _bars(path): z = np.load(path); return _grid(z["t"].astype(np.int64), z["a"]) if len(z["t"]) else None


def load_minutes(event_id, sealed=False):
    """1-minute bars from 3 days before to 10 days after the event, in dollars: o h l c, bv (coins), qv (dollars), vwap. The venue is in load_events().venue. Do not change the frame in place."""
    d = _bars(str(_dir(sealed) / "bars" / f"{event_id}.npz"))
    if d is None: raise KeyError(event_id + " has no bars")
    return d


def load_newcoin(event_id, sealed=False):
    """first 30 days of 1-minute bars on Binance from the coin's first trade there (events with has_newcoin=True)"""
    d = _bars(str(_dir(sealed) / "newcoin" / f"{event_id}.npz"))
    if d is None: raise KeyError(event_id)
    return d


@lru_cache(2)
def load_btc(sealed=False): return _bars(str(_dir(sealed) / "btcusdt_1m.npz"))


def load_seconds(event_id, sealed=False):
    """1-second Binance bars of the hour around the stamp (information only; events with has_seconds=True). Index = start of the second; seconds without a trade are missing."""
    z = np.load(_dir(sealed) / "sec" / f"{event_id}.npz"); d = pd.DataFrame(z["a"], columns=COL, index=pd.to_datetime(z["t"], unit="s")); d.index = d.index.as_unit("s"); return d


def bars_before(event_id, when, sealed=False, newcoin=False):
    """what is known at time `when`: only minutes that are over"""
    d = (load_newcoin if newcoin else load_minutes)(event_id, sealed); return d[d.index + MIN <= pd.Timestamp(when)]


def looks_broken(event_id, when, sealed=False, factor=3.0):
    """True if the bars known at `when` contain a jump of more than `factor` between two neighbouring closes: another coin with the same ticker, or a change of unit.
    Design series were checked by hand for this (APT, KEEP, DOT fixed); sealed series were NOT looked at, so a final design should skip an event that is broken before its entry."""
    c = bars_before(event_id, when, sealed).c.to_numpy(); r = c[1:] / c[:-1]; return bool(((r > factor) | (r < 1 / factor)).any())


def first_fill_minute(ts, delay_s=DELAY_S):
    """start of the first full minute that begins at least delay_s after the stamp"""
    return (pd.Timestamp(ts) + pd.Timedelta(seconds=delay_s)).ceil("min")


# ------------------------------------------------------------------ the account
def _minute(t): return int(pd.Timestamp(t).timestamp() // 60)


def _hit(first, a, b, avg, c, stop, take, trail):
    """first closed minute in a..b at which a price rule fires, or None. The trail looks at the highest close since `first`."""
    if a > b or (stop is None and take is None and trail is None): return None
    x = c[a:b + 1]; h = np.zeros(len(x), bool)
    if stop is not None: h |= x <= avg * (1 - stop)
    if take is not None: h |= x >= avg * (1 + take)
    if trail is not None: h |= x <= np.maximum.accumulate(c[first:b + 1])[a - first:] * (1 - trail)
    w = np.flatnonzero(h); return a + int(w[0]) if len(w) else None


def _order(d, i, w, hold, stop, take, trail, forced, cost, part, fill_minutes):
    """the life of one order that may spend w dollars from bar i on. -> (status, flows, info). A flow is (minute index after which it is known, coins, dollars)."""
    bv, qv, vw, c = (d[x].to_numpy() for x in ("bv", "qv", "vwap", "c")); n = len(c); F = []; left = w / (1 + cost); q = paid = 0.0; first = out = None; why = "time"; j = i
    while j < min(i + fill_minutes, n - 1) and left > 1e-9:                                                    # ---- buying
        if bv[j] > 0 and np.isfinite(vw[j]):
            x = min(left, part * qv[j]); q += x / vw[j]; paid += x; left -= x; F.append((j + 1, x / vw[j], -x * (1 + cost))); first = j if first is None else first
        if first is not None:                                                                               # minute j is over: does an exit rule fire already?
            if _hit(first, j, j, paid / q, c, stop, take, trail) is not None: out, why = j, "rule"
            elif j >= forced: out = j
        j += 1
        if out is not None: break
    if q == 0: return "no fill", [], dict(release=j, spent=0.0)
    avg = paid / q
    if out is None:                                                                                          # ---- holding
        out = _hit(first, j, forced, avg, c, stop, take, trail)
        if out is None: out = max(forced, j - 1)
        else: why = "rule"
    m, r, got = out + 1, q, 0.0
    while m < n and r > 0:                                                                                   # ---- selling
        if bv[m] > 0 and np.isfinite(vw[m]):
            x = min(r, part * bv[m]); r -= x; v = x * vw[m] * (1 - cost); got += v
            if r * vw[m] < 1e-6: x += r; r = 0.0
            F.append((m + 1, -x, v))
        m += 1
    rest = r * c[-1]
    if r > 0: v = rest * (1 - cost); got += v; F.append((n, -r, v))                                            # data ended first: reported as unsold_usd
    spent = paid * (1 + cost); return "ok", F, dict(release=j, spent=spent, avg_in=avg, out=out, why=why, last=F[-1][0], got=got, avg_out=got / (1 - cost) / q, unsold_usd=rest)


def simulate(trades, start="2018-01-01", end="2024-12-31", capital=CAPITAL, cost=COST, part=PART, fill_minutes=FILL_MIN, delay_s=DELAY_S, sealed=False, _get=None):
    """One account of `capital` dollars, shared cash, spot long only, no borrowing, idle cash earns nothing.

    trades: DataFrame, one row per order, with
      event_id, ts          event and its public stamp (from load_events)
      weight                share of the account's value at the decision (0..1); money that is not there is not used
      hold                  minutes: the time exit is decided `hold` minutes after the start of the first fill minute (sold from the next minute on)
      stop, take, trail     optional fractions, checked on minute CLOSES against the average buy price (trail: against the highest close since the first fill)
      entry_time            optional: a later decision time (never before ts); the order starts with the first full minute after it, never earlier than the normal entry minute
      exit_time             optional: decision time of a rule of your own; sold from the first full minute after it. The earliest of all exits counts
      extra_cost            optional: more cost per side for this order, e.g. 0.002 for events with quote == "BTC" (coins to bitcoin to dollars are two trades)
      newcoin               optional bool: trade the Binance new-coin bars of the event (load_newcoin)
    Fills: buys at the VWAP of the first full minute that starts at least delay_s after ts, at most part x dollar volume of the minute, the rest tried in the next minutes up to
    fill_minutes in all, then it stays cash. Sales at the VWAP of the minutes after the decision, same cap, until all is sold. A minute without trades gives no fill.
    cost is paid on each side. Orders of the same minute share the free cash in proportion. Money from a sale of minute m can be used from minute m+1 on.
    -> dict(equity=account value at 24:00 UTC of every calendar day, trades=one row per order, stats=summary)."""
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize(); T = trades.reset_index(drop=True).copy(); opt = lambda r, k: None if r.get(k) is None or pd.isna(r.get(k)) else r[k]
    get = _get or (lambda r: (load_newcoin if opt(r, "newcoin") else load_minutes)(r["event_id"], sealed)); m0 = []
    if len(T) and T.duplicated(["event_id"] + [c for c in ("entry_time", "newcoin") if c in T]).any(): raise ValueError("the same event twice")
    for r in T.to_dict("records"):
        f = first_fill_minute(r["ts"], delay_s); e = opt(r, "entry_time")
        if e is not None:
            if pd.Timestamp(e) < pd.Timestamp(r["ts"]): raise ValueError("entry_time before the public stamp: " + str(r["event_id"]))
            f = max(f, pd.Timestamp(e).ceil("min"))
        m0.append(f)
    T["m0"] = pd.to_datetime(m0); T = T[(T.m0 >= start) & (T.m0 < end + pd.Timedelta("1D"))].sort_values(["m0", "event_id"]).reset_index(drop=True)
    cash, realised, inflow, book, keep, res = float(capital), 0.0, [], [], [], []                              # inflow: heap of (minute from which the money is free, dollars)
    for m, g in T.groupby("m0", sort=True):
        k = _minute(m); live = []; eq = float(capital)
        while inflow and inflow[0][0] <= k: cash += heapq.heappop(inflow)[1]
        for b in book:                                                                                       # account value now: known money flows + coins at the last close
            if b["t"][-1] <= k: realised += b["v"].sum()
            else: live.append(b); p = b["t"] <= k; eq += b["v"][p].sum() + b["q"][p].sum() * b["c"][min(max(k - 1 - b["t0"], 0), len(b["c"]) - 1)]
        book = live; eq += realised; G = g.to_dict("records"); want = np.array([max(0.0, float(r["weight"])) * eq for r in G]); tot = want.sum(); want = want * (min(1.0, max(cash, 0.0) / tot) if tot > 0 else 0.0)
        for r, w in zip(G, want):
            row = dict(event_id=r["event_id"], ts=r["ts"], entry=m, asked=float(w)); d = get(r); t0 = _minute(d.index[0]); i = k - t0; n = len(d)
            if w <= 1e-6 or i < 0 or i >= n - 1: res.append({**row, "status": "no cash" if w <= 1e-6 else "no bars"}); continue
            forced = i + max(1, int(r["hold"])) - 1; xt = opt(r, "exit_time")
            if xt is not None: forced = min(forced, max(i, _minute(pd.Timestamp(xt).ceil("min")) - t0 - 1))
            st, F, x = _order(d, i, w, None, opt(r, "stop"), opt(r, "take"), opt(r, "trail"), min(forced, n - 2), cost + (opt(r, "extra_cost") or 0.0), part, fill_minutes)
            cash -= w; back = w - x["spent"]
            if back > 0: heapq.heappush(inflow, (t0 + x["release"], back))
            if st != "ok": res.append({**row, "status": st}); continue
            for t, _, v in F:
                if v > 0: heapq.heappush(inflow, (t0 + t, v))
            b = dict(t=np.array([f[0] for f in F]) + t0, q=np.array([f[1] for f in F]), v=np.array([f[2] for f in F]), c=d["c"].to_numpy(), t0=t0); book.append(b); keep.append(b)
            res.append({**row, "status": "ok", "spent": x["spent"], "filled": x["spent"] / w, "avg_in": x["avg_in"], "exit_decided": d.index[x["out"]] + MIN, "why": x["why"], "last_sale": pd.Timestamp((t0 + x["last"]) * 60, unit="s"), "avg_out": x["avg_out"], "got": x["got"],
                        "pnl": x["got"] - x["spent"], "ret": x["got"] / x["spent"] - 1, "unsold_usd": x["unsold_usd"]})
    R = pd.DataFrame(res) if res else pd.DataFrame(columns=["event_id", "status"]); days = pd.date_range(start, end, freq="D"); K = (days + pd.Timedelta("1D")).as_unit("s").astype(np.int64).to_numpy() // 60; V = np.full(len(days), float(capital))
    for b in keep:                                                                                           # value at the end of every calendar day, the same bookkeeping as above
        a, z = np.searchsorted(K, b["t"][0]), np.searchsorted(K, b["t"][-1])
        for x in range(a, min(z, len(K))): p = b["t"] <= K[x]; V[x] += b["v"][p].sum() + b["q"][p].sum() * b["c"][min(max(K[x] - 1 - b["t0"], 0), len(b["c"]) - 1)]
        V[z:] += b["v"].sum()
    E = pd.Series(V, index=days, name="equity"); return dict(equity=E, trades=R, stats=stats(E, R, capital))


def stats(eq, R, capital=CAPITAL):
    r = eq.pct_change().fillna(eq.iloc[0] / capital - 1); n = len(eq); tot = eq.iloc[-1] / capital; mon = eq.resample("ME").last(); mr = mon.pct_change().fillna(mon.iloc[0] / capital - 1); ok = R[R.status == "ok"] if len(R) else R
    dd = float((eq / np.maximum(eq.cummax(), capital) - 1).min()); sd = float(r.std())
    return dict(days=n, final=float(eq.iloc[-1]), total_pct=100 * (tot - 1), per_day_pct=100 * (max(tot, 1e-12) ** (1 / n) - 1), per_year_pct=100 * (max(tot, 1e-12) ** (365.25 / n) - 1), max_drawdown_pct=100 * dd, worst_day_pct=100 * float(r.min()), months=len(mr), months_positive=int((mr > 0).sum()),
                sharpe=float(r.mean() / sd * np.sqrt(365)) if sd > 0 else 0.0, orders=len(R), trades=len(ok), filled_share=float(ok.filled.mean()) if len(ok) else 0.0, mean_ret_pct=100 * float(ok.ret.mean()) if len(ok) else 0.0, median_ret_pct=100 * float(ok.ret.median()) if len(ok) else 0.0,
                win_share=float((ok.ret > 0).mean()) if len(ok) else 0.0, turnover=float(ok.spent.sum() / capital) if len(ok) else 0.0)


# ------------------------------------------------------------------ self-test with hand-made bars
def _selftest():
    def bars(t0, rows): return _grid(np.arange(_minute(t0), _minute(t0) + len(rows)), np.array(rows, float))
    flat = lambda n, p, usd: [[p, p, p, p, usd / p, usd]] * n; near = lambda a, b, e=1e-6: abs(a - b) <= e * max(1, abs(b)); ts = pd.Timestamp("2020-01-01 10:02:41"); one = lambda **k: pd.DataFrame([{"event_id": "A", "ts": ts, "weight": 1.0, "hold": 60, **k}])
    assert first_fill_minute(ts) == pd.Timestamp("2020-01-01 10:04") and first_fill_minute("2020-01-01 10:00:00") == pd.Timestamp("2020-01-01 10:01") and first_fill_minute("2020-01-01 10:00:01") == pd.Timestamp("2020-01-01 10:02")
    # 1 big market, price 1.00 before and 1.10 from 10:30 on: entry 10:04 at 1.00, decision after 60 minutes, sale 11:04 at 1.10
    d = bars("2020-01-01 09:00", flat(90, 1.0, 1e9) + flat(200, 1.1, 1e9)); G = lambda x: (lambda r: x); q = 50000 / 1.002; o = simulate(one(), "2020-01-01", "2020-01-03", _get=G(d)); r = o["trades"].iloc[0]
    assert r.entry == pd.Timestamp("2020-01-01 10:04") and r.exit_decided == pd.Timestamp("2020-01-01 11:04") and r.last_sale == pd.Timestamp("2020-01-01 11:05") and near(r.got, q * 1.1 * .998) and near(o["equity"].iloc[-1], q * 1.1 * .998) and len(o["equity"]) == 3
    # 2 the pre-stamp bars and the bar of the stamp itself never matter: poison them
    p = d.copy(); p.loc[:"2020-01-01 10:03", COL + ["vwap"]] = 1e-9; assert near(simulate(one(), "2020-01-01", "2020-01-03", _get=G(p))["equity"].iloc[-1], o["equity"].iloc[-1])
    # 3 thin market: 100,000 dollars a minute -> 5,000 a minute, five minutes, half of the money stays cash; sale takes as long
    d = bars("2020-01-01 09:00", flat(400, 2.0, 1e5)); o = simulate(one(), "2020-01-01", "2020-01-02", _get=G(d)); r = o["trades"].iloc[0]
    assert near(r.spent, 25000 * 1.002) and near(r.filled, 25000 * 1.002 / 50000) and near(r.pnl, -25000 * .004) and r.last_sale == pd.Timestamp("2020-01-01 11:09") and near(o["equity"].iloc[-1], 49900)
    # 4 stop: close 0.90 in the minute 10:20, sale at the VWAP of 10:21 (0.80), not at the stop price
    x = flat(80, 1.0, 1e9) + flat(1, .9, 1e9) + flat(1, .8, 1e9) + flat(200, .5, 1e9); d = bars("2020-01-01 09:00", x); r = simulate(one(stop=.05), "2020-01-01", "2020-01-01", _get=G(d))["trades"].iloc[0]; assert r.why == "rule" and near(r.avg_out, .8) and r.exit_decided == pd.Timestamp("2020-01-01 10:21")
    # 5 take and trail
    x = flat(80, 1.0, 1e9) + flat(10, 1.2, 1e9) + flat(10, 1.1, 1e9) + flat(200, 1.0, 1e9); d = bars("2020-01-01 09:00", x); r = simulate(one(take=.15), "2020-01-01", "2020-01-01", _get=G(d))["trades"].iloc[0]; assert near(r.avg_out, 1.2) and r.exit_decided == pd.Timestamp("2020-01-01 10:21")
    r = simulate(one(trail=.05), "2020-01-01", "2020-01-01", _get=G(d))["trades"].iloc[0]; assert near(r.avg_out, 1.1) and r.exit_decided == pd.Timestamp("2020-01-01 10:31")
    # 6 shared cash: two events in the same minute asking for 80% each get 50% each; a third one a minute later finds nothing; after the sales money is there again
    d = bars("2020-01-01 09:00", flat(600, 1.0, 1e9)); T = pd.DataFrame([dict(event_id=e, ts=ts + pd.Timedelta(minutes=k), weight=.8, hold=60) for e, k in (("A", 0), ("B", 0), ("C", 1), ("D", 61), ("E", 62))]); o = simulate(T, "2020-01-01", "2020-01-01", _get=G(d)); R = o["trades"].set_index("event_id")
    assert near(R.spent["A"], 25000) and near(R.spent["B"], 25000) and R.status["C"] == "no cash" and R.status["D"] == "ok" and R.entry["D"] == pd.Timestamp("2020-01-01 11:05") and near(R.asked["D"], .8 * 50000 * .998 / 1.002) and R.status["E"] == "ok" and near(R.asked["E"] + R.asked["D"], 50000 * .998 / 1.002, 2e-3)
    # 7 day value at midnight while the position is open, and calendar days without trades
    d = bars("2020-01-01 09:00", flat(600, 1.0, 1e9) + flat(3000, 1.5, 1e9)); o = simulate(one(hold=1440), "2019-12-30", "2020-01-04", _get=G(d)); e = o["equity"]; assert e.iloc[0] == e.iloc[1] == 50000 and near(e.iloc[2], q * 1.5) and near(e.iloc[3], q * 1.5 * .998) and e.iloc[5] == e.iloc[3] and o["stats"]["days"] == 6
    # 8 minutes without trades: no fill for five minutes -> stays cash; gap filled bars carry the last close
    t = np.arange(_minute("2020-01-01 09:00"), _minute("2020-01-01 09:00") + 400); a = np.array(flat(400, 1.0, 1e9)); k = (t < _minute("2020-01-01 10:04")) | (t >= _minute("2020-01-01 10:09")); d = _grid(t[k], a[k]); o = simulate(one(), "2020-01-01", "2020-01-01", _get=G(d)); assert o["trades"].status[0] == "no fill" and o["equity"].iloc[-1] == 50000 and d.loc["2020-01-01 10:05"].bv == 0 and d.loc["2020-01-01 10:05"].c == 1
    # 9 data end before everything is sold: reported, not hidden
    d = bars("2020-01-01 09:00", flat(100, 1.0, 1e9) + flat(5, 1.0, 1e3)); r = simulate(one(), "2020-01-01", "2020-01-01", _get=G(d))["trades"].iloc[0]; assert r.unsold_usd > 49000
    # 10 a decision before the stamp is refused; the seal holds
    for f in (lambda: simulate(one(entry_time=ts - MIN), "2020-01-01", "2020-01-01", _get=G(d)), lambda: load_events(sealed=True)):
        old = os.environ.pop("HUNT_UNLOCK", None)
        try: f(); ok = False
        except (ValueError, PermissionError): ok = True
        if old is not None: os.environ["HUNT_UNLOCK"] = old
        assert ok
    print("self-test passed (10 groups)")


if __name__ == "__main__": _selftest()
