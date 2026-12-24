"""Live signal + paper ledger for the US leveraged-ETF system. No broker connection, no real orders.

  python -m scalper.live signal          what to hold right now, and why
  python -m scalper.live paper --loop    update the paper account every 30 minutes during the session
  python -m scalper.live replay          exact rules over the last ~45 sessions
"""
import argparse, json, os, time, datetime as dt
import numpy as np
from . import us_core as U, yahoo as Y

PAIRS = {"TQQQ": "SQQQ", "SOXL": "SOXS"}                # long ETF -> inverse ETF used for shorts
COST = {"TQQQ": 2e-4}                                   # paper cost per side, every other ETF 5 bp
STALE = 12                                              # minutes without a new price before the data count as stale
DIP_MINUTE = 3                                          # the dip decision is taken 3 minutes before the bell (15:57, or 12:57 on half days)
LEDGER = os.path.join(os.path.dirname(__file__), "paper_ledger.json")
PROFILES = {"full": (1.0, None), "balanced": (1.0, 0.04), "careful": (0.5, 0.03)}   # (largest size, daily-volatility target of the ETF)


def size(profile, sigma20):
    cap, vt = PROFILES[profile]; return cap if vt is None else min(cap, vt/sigma20)


def match(days, spy):
    """SPY arrays re-ordered to the ETF's days; a day SPY does not have becomes NaN (its close is then never 'weak')"""
    sd, sa, _ = spy; ix = {d: i for i, d in enumerate(sd)}; return {k: np.array([v[ix[d]] if d in ix else np.full(78, np.nan) for d in days]) for k, v in sa.items()}


def weak(x):
    return bool(np.nanmin(x) < U.IBS_MAX) if np.isfinite(x).any() else False


def quote(sym, now, partial=False, then=None):
    """last price with its (day, bar), and today's view of the price at an earlier (day, bar): Yahoo rescales history after a split"""
    days, a, nb = Y.cube(Y.fetch(sym), now, partial); a = U.fill(a); names = [str(d) for d in days]
    old = float(a["c"][names.index(then[0]), then[1]]) if then and then[0] in names else None
    return float(a["c"][-1, nb[-1]-1]), (names[-1], int(nb[-1]-1)), old


def state(sym, profile="full", now=None, dip=None):
    """dip: does this sleeve hold a dip position from the previous session? True/False, or {date: bool} with the decisions you recorded;
    None, or a date that is not in the dict, rebuilds it from that session's bars"""
    now = now or dt.datetime.now(Y.NY); raw, raw_spy = Y.fetch(sym), Y.fetch("SPY"); days, a, nb = Y.cube(raw, now); a = U.fill(a); D = len(days)
    if D < U.VOL_N+2: raise RuntimeError("not enough history")
    spy = match(days, Y.cube(raw_spy, now)); mv = np.abs(a["c"]/a["o"][:, :1]-1); cl = a["c"][:, -1]; mins = now.hour*60+now.minute-570; end = Y.close_minute(now.date()); today = days[-1] == now.date() and mins < end; day = {k: a[k][-1] for k in "ohlcv"}
    y = -2 if today else -1; n = U.session_bars(nb[y])-1; f = U.fill(spy); ib_prev = [U.ibs({k: a[k][y] for k in "hlc"}, n), U.ibs({k: f[k][y] for k in "hlc"}, n)]; dip = weak(ib_prev) if dip is None else bool(dip.get(str(days[y]), weak(ib_prev)) if isinstance(dip, dict) else dip)
    ret = np.array([U.split_adjusted_gap(a["o"][i, 0], cl[i-1])*cl[i]/a["o"][i, 0]-1 for i in range(1, D)]); hist = ret[:-1] if today else ret   # today's unfinished return never enters the volatility
    scale = size(profile, hist[-U.VOL_N:].std())
    out = dict(symbol=sym, time=now.strftime("%Y-%m-%d %H:%M ET"), price=float(cl[-1]), dip_from_yesterday=dip, ibs_prev=[round(float(x), 2) for x in ib_prev], scale=round(float(scale), 2), momentum=0, levels=None, ibs_now=None)
    age = now.timestamp()-raw["timestamp"][-1] if isinstance(raw, dict) else 0; out["stale"] = bool(today and age > STALE*60)
    if today and mins >= 0:
        P, info = U.momentum_path(day, mv[-1-U.LOOK:-1], cl[-2], nb[-1]); k = info[-1]["k"] if info else 0; mom = 0 if dip else int(P[k])
        out.update(momentum=mom, levels=None if dip or not info else info[-1], target=scale*float(1 if dip else mom))
        if mins >= end-DIP_MINUTE:                         # last look: include the bar that is still forming
            pd, pa, pn = Y.cube(raw, now, True); pa = U.fill(pa); ps = U.fill(match(pd, Y.cube(raw_spy, now, True))); m = min(pn[-1], end//5)
            now_ = [U.ibs({k: x[k][-1] for k in "hlc"}, m) for x in (pa, ps)]; out.update(price=float(pa["c"][-1, m-1]), ibs_now=[round(float(x), 2) for x in now_], overnight_target=scale*float(weak(now_)))
    else: out["target"] = scale*float(dip); out["note"] = "market closed: overnight position only"
    return out


def describe(s):
    t = s["target"]; etf = s["symbol"] if t >= 0 else PAIRS[s["symbol"]]; line = f"{s['symbol']:5s} {s['price']:.2f}  ->  " + (f"HOLD {abs(t):.0%} of sleeve in {etf}" if t else "CASH")
    line += f"   [dip position {'yes' if s['dip_from_yesterday'] else 'no'} (range position last session: ETF {s['ibs_prev'][0]}, SPY {s['ibs_prev'][1]}), momentum {s['momentum']:+d}, size {s['scale']}]"
    if s["levels"]: L = s["levels"]; line += f"\n       band {L['lower']:.2f} - {L['upper']:.2f}, VWAP {L['vwap']:.2f}, only {'long' if L['gap'] > 0 else 'short'} today"
    if s.get("stale"): line += "\n       WARNING: no fresh price from Yahoo, do not trade on this line"
    if min(abs(x-U.IBS_MAX) for x in s["ibs_prev"] if x == x) < .03: line += "\n       NOTE: the last session was a close call; if your real position differs from the line above, use --holding"
    if s.get("overnight_target") is not None: line += f"\n       NOW, before the bell: hold {s['overnight_target']:.0%} {s['symbol']} until this time tomorrow (range position: ETF {s['ibs_now'][0]}, SPY {s['ibs_now'][1]})"
    return line


def paper(profile, capital, now=None):
    """mark every sleeve at current prices, then trade only when the rules change the position. Shorts are held and marked as the inverse ETF.
    returns True when prices were stale and nothing was traded"""
    L = json.load(open(LEDGER)) if os.path.exists(LEDGER) else dict(start=capital, equity=capital, sleeves={}, log=[])
    now = now or dt.datetime.now(Y.NY); mins = now.hour*60+now.minute-570; today = str(now.date()); S, bad = {}, False
    for sym in PAIRS:
        p = L["sleeves"].setdefault(sym, dict(eq=capital/len(PAIRS), etf=sym, w=0.0, px=None, at=None, nights={}))      # nights: date -> dip position taken at that bell
        s = S[sym] = state(sym, profile, now, p["nights"]); last = s.get("overnight_target") is not None; print(describe(s)); bad |= s["stale"]
        if p["w"]:                                         # mark to market
            x, at, old = quote(p["etf"], now, last, p["at"]); base = old if old and abs(old/p["px"]-1) > .2 else p["px"]; g = 1+p["w"]*(x/base-1)
            p.update(eq=p["eq"]*g, w=p["w"]*(x/base)/g, px=x, at=at)
    total = sum(p["eq"] for p in L["sleeves"].values()); is_open = 0 <= mins < Y.close_minute(now.date()) and not any("note" in s for s in S.values())
    if is_open and not bad:
        for sym, s in S.items():
            p = L["sleeves"][sym]; last = s.get("overnight_target") is not None; tgt = s["overnight_target"] if last else s["target"]; have = p["w"] if p["etf"] == sym else -p["w"]
            if last: have *= p["eq"]*len(PAIRS)/total; p["eq"] = total/len(PAIRS); p["w"] = abs(have); p["nights"] = {**dict(list(p["nights"].items())[-5:]), today: tgt > 0}     # both sleeves restart at half of the money
            if np.sign(tgt) == np.sign(have) and not (last and abs(tgt-have) > .05): continue
            etf = sym if tgt > 0 else PAIRS[sym] if tgt < 0 else p["etf"]; c = lambda e: COST.get(e, 5e-4)
            p["eq"] *= 1-(abs(tgt-have)*c(etf) if etf == p["etf"] else abs(have)*c(p["etf"])+abs(tgt)*c(etf)); p.update(etf=etf, w=abs(tgt))
            p["px"], p["at"], _ = quote(etf, now, last); L["log"].append(dict(time=s["time"], etf=etf, frm=round(have, 2), to=round(tgt, 2), price=p["px"], sleeve=round(p["eq"], 2)))
    L["equity"] = sum(p["eq"] for p in L["sleeves"].values()); json.dump(L, open(LEDGER, "w"), indent=1)
    print(f"paper equity {L['equity']:.2f} ({L['equity']/L['start']-1:+.2%})  trades {len(L['log'])}" + ("  STALE DATA: nothing traded" if bad else "")); return bad


def replay(profile):
    R = {}; spy = Y.cube(Y.fetch("SPY"))
    for sym in PAIRS:
        d, a, nb = Y.cube(Y.fetch(sym)); x = U.run(a, match(d, spy), n_bars=nb, vol_target=PROFILES[profile][1], cap=PROFILES[profile][0]); R[sym] = dict(zip(d[U.VOL_N:], x["net"][U.VOL_N:]))
    dd = sorted(set.intersection(*(set(r) for r in R.values()))); r = np.array([np.mean([x[d] for x in R.values()]) for d in dd])
    for d, x in zip(dd, r): print(d, f"{100*x:+.2f}%")
    print(f"{len(r)} sessions, mean {100*r.mean():.3f}%/day, total {100*(np.prod(1+r)-1):+.1f}%, worst day {100*r.min():.1f}%  (5-minute bars, a little optimistic; see README)")


def next_run(n):
    """every half hour + 20 s, and one extra run just before the bell for the dip decision"""
    a = (n+dt.timedelta(minutes=30-n.minute % 30)).replace(second=20, microsecond=0); e = 570+Y.close_minute(n.date())-DIP_MINUTE; b = n.replace(hour=e//60, minute=e % 60, second=5, microsecond=0)
    return b if n < b < a else a


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["signal", "paper", "replay"]); ap.add_argument("--profile", choices=list(PROFILES), default="careful"); ap.add_argument("--capital", type=float, default=10000); ap.add_argument("--loop", action="store_true")
    ap.add_argument("--holding", help="signal only: the dip positions you really carried from yesterday, e.g. TQQQ,SOXL or none"); a = ap.parse_args()
    if a.cmd == "replay": return replay(a.profile)
    while True:
        try:
            if a.cmd == "signal": print("\n".join(describe(state(s, a.profile, dip=None if a.holding is None else s in a.holding.upper())) for s in PAIRS)); retry = False
            else: retry = paper(a.profile, a.capital)
        except Exception as e:
            if not a.loop: raise
            print("failed, will retry:", e); retry = True
        if not a.loop: break
        n = dt.datetime.now(Y.NY); left = 570+Y.close_minute(n.date())-n.hour*60-n.minute; wait = (next_run(n)-n).total_seconds()
        time.sleep(max(5, min(wait, 20 if 0 < left <= DIP_MINUTE else 120) if retry else wait))


if __name__ == "__main__": main()
