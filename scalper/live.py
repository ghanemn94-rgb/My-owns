"""Live signal + paper ledger for the US leveraged-ETF system. No broker connection, no real orders.

  python -m scalper.live signal          what to hold right now, and why
  python -m scalper.live paper --loop    update the paper account every 30 minutes during the session
  python -m scalper.live replay          the rules over the last ~40 sessions
"""
import argparse, json, os, time, datetime as dt
import numpy as np
from . import us_core as U, yahoo as Y, events as V

PAIRS = {"TQQQ": "SQQQ", "SOXL": "SOXS"}                # long ETF -> inverse ETF used for shorts
COST = {"TQQQ": 2e-4}                                   # paper cost per side, every other ETF 5 bp
STALE = 12                                              # minutes without a new price before the data count as stale
DIP_MINUTE = 3                                          # the dip decision is taken 3 minutes before the bell (15:57, or 12:57 on half days)
LEDGER = os.path.join(os.path.dirname(__file__), "paper_ledger.json")
PROFILES = {"full": 1.0, "balanced": 0.75, "careful": 0.5}      # one system, three sizes
IDLE = "UPRO"                                           # what idle money holds into a holiday or a Fed day
FOMC_OUT = 265                                          # minutes after the open: 13:55, five minutes before the statement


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
    """what one sleeve should hold now: target = (fund, share of the sleeve). dip: does this sleeve hold a dip position from the previous session?
    True/False, or {date: bool} with the decisions you recorded; None, or a date that is not in the dict, rebuilds it from that session's bars"""
    now = now or dt.datetime.now(Y.NY); f = PROFILES[profile]; raw, raw_spy = Y.fetch(sym), Y.fetch("SPY"); days, a, nb = Y.cube(raw, now); a = U.fill(a); D = len(days)
    if D < U.VOL_N+3: raise RuntimeError("not enough history")
    spy = match(days, Y.cube(raw_spy, now)); mv = np.abs(a["c"]/a["o"][:, :1]-1); cl = a["c"][:, -1]; mins = now.hour*60+now.minute-570; end = Y.close_minute(now.date()); today = days[-1] == now.date() and mins < end
    y = D-2 if today else D-1; n = np.array([U.session_bars(x)-1 for x in nb]); px = a["c"][np.arange(D), n-1]; g = np.r_[1., [U.split_adjusted_gap(a["o"][i, 0], cl[i-1]) for i in range(1, D)]]
    d2d = np.r_[np.nan, cl[:-1]/px[:-1]*g[1:]*px[1:]/a["o"][1:, 0]-1]; full = g*cl/a["o"][:, 0]-1                                  # decision to decision, close to close
    fs = U.fill(spy); ib_prev = [U.ibs({k: x[k][y] for k in "hlc"}, n[y]) for x in (a, fs)]; dip = weak(ib_prev) if dip is None else bool(dip.get(str(days[y]), weak(ib_prev)) if isinstance(dip, dict) else dip)
    day = days[-1] if today else V.next_session(max(days[-1], now.date()) if mins >= end and V.is_session(now.date()) else days[-1]); ev = V.kind(day); w = f*U.dip_size(d2d[:y+1]); sigma = full[y+1-U.VOL_N:y+1].std()
    age = now.timestamp()-raw["timestamp"][-1] if isinstance(raw, dict) else 0
    out = dict(symbol=sym, time=now.strftime("%Y-%m-%d %H:%M ET"), price=float(cl[-1]), dip_from_yesterday=dip, ibs_prev=[round(float(x), 2) for x in ib_prev], momentum=0, levels=None, ibs_now=None, event=ev, stopped=False,
               stop=float(cl[y]*(1-U.STOP*sigma)*(cl[-1]/(cl[y]*(1+full[-1])) if today else 1)) if dip else None, stale=bool(today and age > STALE*60))
    if not (today and mins >= 0): return {**out, "target": (sym, w) if dip else (IDLE, f) if ev else (None, 0.), "note": "market closed: overnight position only"}
    if dip:
        out["stopped"] = U.stop_bar(g[-1]*a["c"][-1]/a["o"][-1, 0], sigma, nb[-1], end//5-1) is not None; out["target"] = (None, 0.) if out["stopped"] else (sym, w)
    else:
        P, info = U.momentum_path({k: a[k][-1] for k in "ohlcv"}, mv[-1-U.LOOK:-1], cl[-2], min(nb[-1], end//5-1)); k = info[-1]["k"] if info else 0; m = int(P[k]); idle = ev and not P[:k+1].any() and not (ev == "fomc" and mins >= FOMC_OUT)
        out.update(momentum=m, levels=info[-1] if info else None, target=(sym if m > 0 else PAIRS[sym], f) if m else (IDLE, f) if idle else (None, 0.))
    if mins >= end-DIP_MINUTE:                             # last look: include the bar that is still forming
        pd, pa, pn = Y.cube(raw, now, True); pa = U.fill(pa); ps = U.fill(match(pd, Y.cube(raw_spy, now, True))); m = min(pn[-1], end//5); now_ = [U.ibs({k: x[k][-1] for k in "hlc"}, m) for x in (pa, ps)]; last = float(pa["c"][-1, m-1])
        r = np.r_[d2d[:-1], cl[-2]/px[-2]*g[-1]*last/a["o"][-1, 0]-1]; nxt = V.kind(V.next_session(now.date()))
        out.update(price=last, ibs_now=[round(float(x), 2) for x in now_], next_event=nxt, overnight=(sym, f*U.dip_size(r)) if weak(now_) else (IDLE, f) if nxt else (None, 0.), next_stop=last*(1-U.STOP*np.r_[full[:-1], g[-1]*last/a["o"][-1, 0]-1][-U.VOL_N:].std()))
    return out


def say(t): return f"{t[1]:.0%} of the sleeve in {t[0]}" if t[1] else "CASH"


WHY = {"holiday": "last session before a holiday", "fomc": "Fed statement day, sell at 13:55"}


def describe(s):
    line = f"{s['symbol']:5s} {s['price']:.2f}  ->  HOLD {say(s['target'])}"
    line += f"   [dip position {'yes' if s['dip_from_yesterday'] else 'no'} (range position last session: ETF {s['ibs_prev'][0]}, SPY {s['ibs_prev'][1]}), momentum {s['momentum']:+d}]"
    if s["stop"]: line += "\n       STOPPED OUT today: stay in cash until the last look before the bell" if s["stopped"] else f"\n       stop {s['stop']:.2f}: checked every half hour from 10:00, sell if the price is below it"
    if s["target"][0] == IDLE: line += f"\n       {IDLE}: {WHY[s['event']]}; sold earlier if a momentum trade starts"
    if s["levels"]: L = s["levels"]; line += f"\n       band {L['lower']:.2f} - {L['upper']:.2f}, VWAP {L['vwap']:.2f}, only {'long' if L['gap'] > 0 else 'short'} today"
    if s.get("stale"): line += "\n       WARNING: no fresh price from Yahoo, do not trade on this line"
    if min(abs(x-U.IBS_MAX) for x in s["ibs_prev"] if x == x) < .03: line += "\n       NOTE: the last session was a close call; if your real position differs from the line above, use --holding"
    if s.get("overnight"): line += f"\n       NOW, before the bell: hold {say(s['overnight'])} until this time tomorrow (range position: ETF {s['ibs_now'][0]}, SPY {s['ibs_now'][1]})" + (f", stop {s['next_stop']:.2f}" if s["overnight"][0] == s["symbol"] else f": {WHY[s['next_event']]}" if s["overnight"][1] else "")
    return line


def paper(profile, capital, now=None):
    """mark every sleeve at current prices, then trade only when the rules change the position. Shorts are held and marked as the inverse ETF.
    returns True when prices were stale and nothing was traded"""
    L = json.load(open(LEDGER)) if os.path.exists(LEDGER) else dict(start=capital, equity=capital, sleeves={}, log=[])
    now = now or dt.datetime.now(Y.NY); mins = now.hour*60+now.minute-570; today = str(now.date()); S, bad = {}, False; cost = lambda e: COST.get(e, 5e-4)
    if V.outdated(now.date()): print("NOTE: the list of Fed days in events.py ends soon, add the new dates from federalreserve.gov")
    for sym in PAIRS:
        p = L["sleeves"].setdefault(sym, dict(eq=capital/len(PAIRS), etf=sym, w=0.0, px=None, at=None, nights={}))      # nights: date -> dip position taken at that bell
        s = S[sym] = state(sym, profile, now, p["nights"]); last = "overnight" in s; print(describe(s)); bad |= s["stale"]
        if p["w"]:                                         # mark to market
            x, at, old = quote(p["etf"], now, last, p["at"]); base = old if old and abs(old/p["px"]-1) > .2 else p["px"]; g = 1+p["w"]*(x/base-1)
            p.update(eq=p["eq"]*g, w=p["w"]*(x/base)/g, px=x, at=at)
    total = sum(p["eq"] for p in L["sleeves"].values()); is_open = 0 <= mins < Y.close_minute(now.date()) and not any("note" in s for s in S.values())
    if is_open and not bad:
        for sym, s in S.items():
            p = L["sleeves"][sym]; last = "overnight" in s; etf, w = s["overnight"] if last else s["target"]
            if last: p["w"] *= p["eq"]*len(PAIRS)/total; p["eq"] = total/len(PAIRS); p["nights"] = {**dict(list(p["nights"].items())[-5:]), today: etf == sym}     # both sleeves restart at half of the money
            if etf == IDLE and p["etf"] != IDLE and not last: etf, w = None, 0.                                           # the idle fund is bought at the bell only
            have = p["w"]; same = etf == p["etf"]
            if not w and not have or same and w and have and not (last and abs(w-have) > .05): continue
            L["log"].append(dict(time=s["time"], frm=[p["etf"], round(have, 2)], to=[etf, round(w, 2)])); p["eq"] *= 1-(abs(w-have)*cost(etf) if same else have*cost(p["etf"])+w*cost(etf)); p.update(etf=etf or p["etf"], w=w)
            p["px"], p["at"], _ = quote(p["etf"], now, last); L["log"][-1].update(price=p["px"], sleeve=round(p["eq"], 2))
    L["equity"] = sum(p["eq"] for p in L["sleeves"].values()); json.dump(L, open(LEDGER, "w"), indent=1)
    print(f"paper equity {L['equity']:.2f} ({L['equity']/L['start']-1:+.2%})  trades {len(L['log'])}" + ("  STALE DATA: nothing traded" if bad else "")); return bad


def replay(profile):
    R = {}; spy = Y.cube(Y.fetch("SPY"))
    for sym in PAIRS:
        d, a, nb = Y.cube(Y.fetch(sym)); x = U.run(a, match(d, spy), cost=COST.get(sym, 5e-4), n_bars=nb, size=PROFILES[profile], event=[V.kind(i) for i in d]); R[sym] = dict(zip(d[U.VOL_N+1:], x["net"][U.VOL_N+1:]))
    dd = sorted(set.intersection(*(set(r) for r in R.values()))); r = np.array([np.mean([x[d] for x in R.values()]) for d in dd])
    for d, x in zip(dd, r): print(d, f"{100*x:+.2f}%")
    print(f"{len(r)} sessions, mean {100*r.mean():.3f}%/day, total {100*(np.prod(1+r)-1):+.1f}%, worst day {100*r.min():.1f}%  (5-minute bars, a little optimistic; see README)")


def next_run(n):
    """every half hour + 20 s, one extra run just before the bell for the dip decision, and one at 13:55 on Fed days"""
    at = lambda m, s: n.replace(hour=(570+m)//60, minute=(570+m) % 60, second=s, microsecond=0); half = (n+dt.timedelta(minutes=30-n.minute % 30)).replace(second=20, microsecond=0)
    return min(t for t in [half, at(Y.close_minute(n.date())-DIP_MINUTE, 5)]+([at(FOMC_OUT, 5)] if V.kind(n.date()) == "fomc" else []) if t > n)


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
