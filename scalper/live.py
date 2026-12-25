"""Live signal + paper account: TQQQ/SOXL after a weak close and, only with --stocks, stocks overnight when neither fund is bought. No broker connection, no real orders.

  python -m scalper.live signal          what to hold, and when to decide next
  python -m scalper.live paper --loop    paper account: one decision a day, three minutes before the bell
  python -m scalper.live replay          the fund rule over the last ~40 sessions
  python -m scalper.night names          renew the list of stock candidates, about once a month
"""
import argparse, json, os, time, datetime as dt
import numpy as np
from . import night as N, us_core as U, yahoo as Y

COST = {"TQQQ": 2e-4, "SOXL": 5e-4}                     # half of the money for each; paper cost per side
EARLY = 3                                               # the decision is taken 3 minutes before the bell (15:57, or 12:57 on half days)
STALE = 8                                               # a decision needs a price of the ETF and of SPY from a bar that started less than 8 minutes ago
KEEP = .05                                              # a position that is off by less than 5 % of its half is left alone
PROFILES = {"full": 1.0, "balanced": 0.75, "careful": 0.5}      # one system, three sizes
HERE = os.path.dirname(__file__); LEDGER = os.path.join(HERE, "paper_ledger.json"); DECISIONS = os.path.join(HERE, "decisions.json")


def read(path, default):
    return json.load(open(path)) if os.path.exists(path) else default


def saved():
    """decisions taken so far. Without them the rule can be computed again, so a damaged file is only reported (a damaged account file stops the program)"""
    try: return read(DECISIONS, {})
    except ValueError: print(f"NOTE: {DECISIONS} cannot be read, starting a new one"); return {}


def write(path, x):
    """all or nothing: a program that is stopped here leaves the old file intact"""
    new = f"{path}.{os.getpid()}.new"
    with open(new, "w") as f: json.dump(x, f, indent=1); f.flush(); os.fsync(f.fileno())
    os.replace(new, path)


def match(days, spy):
    """SPY arrays re-ordered to the ETF's days; a day SPY does not have becomes NaN (its close is then never 'weak')"""
    sd, sa, _ = spy; ix = {d: i for i, d in enumerate(sd)}; return {k: np.array([v[ix[d]] if d in ix else np.full(78, np.nan) for d in days]) for k, v in sa.items()}


def next_decision(now):
    """time of the first decision after `now`: 15:57 New York time, 12:57 on half days, sessions only"""
    for i in range(12):
        d = now+dt.timedelta(days=i); m = 570+Y.close_minute(d.date())-EARLY; t = d.replace(hour=m//60, minute=m % 60, second=0, microsecond=0)
        if t > now and Y.is_session(d.date()): return t


def state(sym, profile="full", now=None):
    """the latest decision for one ETF. phase: 'decide' (the last minutes before the bell: act now), 'wait' (nothing to do before the bell), 'closed' (no session now).
    weight: share of this ETF's half, decided at the bell of `decided`. The first decision of a day is kept in DECISIONS, so later calls repeat it.
    stale: no decision can be computed now. kept: the weight comes from DECISIONS, otherwise it is an estimate from the last finished bars"""
    now = now or dt.datetime.now(Y.NY); raw, raw_spy, end, mins = Y.fetch(sym), Y.fetch("SPY"), Y.close_minute(now.date()), now.hour*60+now.minute-570
    phase = "closed" if not (Y.is_session(now.date()) and 0 <= mins < end) else "decide" if mins >= end-EARLY else "wait"; live = phase == "decide"
    days, a, nb = Y.cube(raw, now, live); a = U.fill(a); spy = U.fill(match(days, Y.cube(raw_spy, now, live))); today = days[-1] == now.date(); D = len(days); n = U.decision_bars(nb); d = D-2 if phase == "wait" and today else D-1
    if D < U.VOL_N+3: raise RuntimeError("not enough history")
    if live and today: n[d] = nb[-1]                       # the bar that is still forming counts
    pos = [float(U.range_position(x, d, n[d])) for x in (a, spy)]; new = [U.weight(*pos, U.returns(a, n)[1][:d+1]), *pos]
    stale = live and (not today or now.timestamp()-min(Y.newest(raw, now), Y.newest(raw_spy, now)) > STALE*60 or not np.isfinite(pos).all())
    book = saved(); key = str(now.date() if live else days[d]); kept = sym in book.get(key, {})
    if live and not stale and not kept: book.setdefault(key, {})[sym] = new; write(DECISIONS, dict(sorted(book.items())[-10:])); kept = True
    w, *pos = book[key][sym] if kept else new
    return dict(symbol=sym, time=now.strftime("%Y-%m-%d %H:%M ET"), price=float(a["c"][-1, nb[-1]-1]), phase=phase, decided=key, position=[round(x, 2) for x in pos], weight=PROFILES[profile]*w, profile=profile, stale=stale, kept=kept,
                next=next_decision(now.replace(hour=16) if live else now).strftime("%a %d %b %H:%M"))


def say(s): return f"{s['weight']:.0%} of this half in {s['symbol']} (size '{s['profile']}' = {PROFILES[s['profile']]:.0%} of the rule)" if s["weight"] else "CASH"


def describe(s):
    head = f"{s['symbol']:5s} {s['price']:.2f}  "; why = f"(range position: {s['symbol']} {s['position'][0]}, SPY {s['position'][1]}; below {U.IBS_MAX} = weak close)"
    if s["phase"] == "decide":
        if not s["kept"]: return head+"NO DECISION: Yahoo has no fresh or complete prices for this fund or for SPY. Try again before the bell"
        return head+f"NOW, before the bell: hold {say(s)} until {s['next']} New York time  {why}"+("\n       this is the first decision of today; the price shown here is old" if s["stale"] else "")
    kind = f"decision of {s['decided']}" if s["kept"] else f"ESTIMATE for {s['decided']} (nothing was run at that bell, so this uses a slightly earlier price)"
    return head+f"{kind}: {say(s)}  {why}\n       nothing to do before {s['next']} New York time, run this again then."+(" If you missed that purchase, do not buy late: wait for the next decision." if s["weight"] else "")


def quote(sym, now, live, then=None):
    """last price, its (day, bar), and the split factor since the earlier (day, bar) `then` with its price: new price = old price x factor x real move.
    Yahoo rescales its history after a split; when it is late with that, the opening gap shows the split"""
    days, a, nb = Y.cube(Y.fetch(sym), now, live); a = U.fill(a); names = [str(d) for d in days]; k = 1.
    if then and then[0][0] in names:
        (day, bar), px = then; i = names.index(day); g = a["c"][i, bar]/px; k = g/U.split_adjusted_gap(g, 1.)
        for j in range(i+1, len(days)): o, c = a["o"][j, 0], a["c"][j-1, -1]; k *= o/c/U.split_adjusted_gap(o, c)
    return float(a["c"][-1, nb[-1]-1]), (names[-1], int(nb[-1]-1)), k


def stocks(S, now, capital, plan):
    """tonight's stocks, only when both funds stay in cash: [[symbol, share of the money, price, bar], ...]. The first list of a day is kept. S: state() of both funds in the last minutes before the bell.
    plan: the commission (dollars a share, minimum an order, percent) or None for an account without stocks"""
    if plan is None or any(s["weight"] or not s["kept"] for s in S): return []
    book = saved(); d = book.setdefault(str(now.date()), {})
    if "stocks" not in d: d["stocks"] = [list(x) for x in N.picks(now, capital, plan)]; write(DECISIONS, dict(sorted(book.items())[-10:]))
    return d["stocks"]


def sell_stocks(L, now, plan):
    """paper account: the stocks of the last bell were sold at the first trade of the next session"""
    own = L.get("stocks"); minute = now.hour*60+now.minute-570
    if not own or str(now.date()) < own["after"] or str(now.date()) == own["after"] and minute < 10: return
    got = {s: N.first_trade(s, (own["day"], px), now) for s, w, px, _ in own["list"]}; none = [s for s, x in got.items() if x is None]
    if len(none) == len(got): raise RuntimeError("no opening prices yet for the stocks")
    if none: print("NOTE: no opening price for", *none, "- counted as unchanged")
    gain = sum(w*((got[s] or 1)*(1-N.SPREAD[1])-1)-N.fee(w*L["equity"], px, plan or (0, 0, 0))/L["equity"] for s, w, px, _ in own["list"]); L["log"].append(dict(time=now.strftime("%Y-%m-%d %H:%M ET"), etf="stocks", frm=round(sum(x[1] for x in own["list"]), 2), to=0, result=round(gain, 5))); L["stocks"] = None
    for p in L["sleeves"].values(): p["eq"] *= 1+gain
    print(f"the stocks bought on {own['day']} were sold at the opening: {gain:+.2%}")


def paper(profile, capital, now=None, plan=None):
    """mark both halves at current prices; in the last minutes before the bell, bring them to the decision. returns True when it should be tried again soon"""
    L = read(LEDGER, dict(start=capital, equity=capital, sleeves={}, log=[])); now = now or dt.datetime.now(Y.NY); S = {s: state(s, profile, now) for s in COST}; live = all(s["phase"] == "decide" for s in S.values()); bad = any(s["stale"] for s in S.values()); P = L["sleeves"]; sell_stocks(L, now, plan)
    for sym, s in S.items():
        print(describe(s)); p = P.setdefault(sym, dict(eq=capital/len(COST), etf=sym, w=0.0, px=None, at=None))
        if p["w"]:                                         # mark to market
            x, at, split = quote(p["etf"], now, live, (p["at"], p["px"])); r = x/(p["px"]*split); g = 1+p["w"]*(r-1); p.update(eq=p["eq"]*g, w=p["w"]*r/g, px=x, at=at)
    if live and not bad:
        tonight = [] if L.get("stocks") else [[a, w*PROFILES[profile], px, bar] for a, w, px, bar in stocks(S.values(), now, L["equity"]*PROFILES[profile], plan)]          # asked first: when it fails nothing has changed yet
        total = sum(p["eq"] for p in P.values()); L["decided"] = str(now.date())
        for sym, s in S.items():
            p = P[sym]; have = p["w"]*p["eq"]*len(COST)/total; w = s["weight"]; same = p["etf"] == sym; p.update(eq=total/len(COST), w=have)          # both halves restart equal
            if not (w or have) or same and w and have and abs(w-have) <= KEEP: continue
            p["eq"] *= 1-(abs(w-have) if same else have+w)*COST[sym]; p.update(etf=sym, w=w); p["px"], p["at"], _ = quote(sym, now, True); L["log"].append(dict(time=s["time"], etf=sym, frm=round(have, 2), to=round(w, 2), price=p["px"], sleeve=round(p["eq"], 2)))
        if tonight:
            share = sum(x[1] for x in tonight); L["stocks"] = dict(day=str(now.date()), after=str(next_decision(now.replace(hour=16)).date()), list=tonight); L["log"].append(dict(time=now.strftime("%Y-%m-%d %H:%M ET"), etf="stocks", frm=0, to=round(share, 2), names=[x[0] for x in tonight])); print(listing(tonight, total))
            cost = share*N.SPREAD[0]+sum(N.fee(w*total, px, plan)/total for _, w, px, _ in tonight)
            for p in P.values(): p["eq"] *= 1-cost
    elif not live and L.get("decided", "9") < max(s["decided"] for s in S.values()): print(f"NOTE: no decision was taken since {L['decided']}: the account kept its old position")
    L["equity"] = sum(p["eq"] for p in P.values()); write(LEDGER, L); print(f"paper equity {L['equity']:.2f} ({L['equity']/L['start']-1:+.2%})  trades {len(L['log'])}"); return bad


def listing(own, money):
    """the shopping list"""
    return "\n".join(f"       {s:6s} {w:5.1%}  {px:9.2f}  {int(money*w/px):5d} shares" for s, w, px, *_ in own)


def signal(profile, capital=10000, plan=None):
    """print the decision for both funds and, when both are in cash, tonight's stocks. returns True when it should be tried again soon"""
    now = dt.datetime.now(Y.NY); S = [state(s, profile, now) for s in COST]; print("\n".join(describe(s) for s in S)); size = PROFILES[profile]; minute = now.hour*60+now.minute-570; phase = S[0]["phase"]
    if any(s["phase"] == "decide" and not s["kept"] for s in S): return True
    if plan is None: return False
    try:
        if minute < 0 and Y.is_session(now.date()) and saved().get(S[0]["decided"], {}).get("stocks"): print("STOCKS  sell the stocks of the last bell in this opening auction (market order sent before 09:28)")
        elif phase == "decide" and not any(s["weight"] for s in S) or phase == "wait" and minute >= N.READY:
            own = [[a, w*size, *x] for a, w, *x in (stocks(S, now, capital*size, plan) if phase == "decide" else N.picks(now, capital*size, plan))]
            if not own: print("STOCKS  none tonight: half day, or this commission costs more than the stocks are expected to earn")
            else: print(f"STOCKS  {'NOW, before the bell: buy' if phase == 'decide' else 'PREPARE: if both funds say CASH at 15:57, buy'} these {len(own)} for {capital:.0f} USD, sell all of them in the next opening auction (market order sent before 09:28)\n{listing(own, capital)}")
    except Exception as e: print("STOCKS  no list yet, try again:", e); return True
    return False


def replay(profile):
    R = {}; spy = Y.cube(Y.fetch("SPY"))
    for sym in COST:
        d, a, nb = Y.cube(Y.fetch(sym)); x = U.run(a, match(d, spy), cost=COST[sym], n_bars=nb, size=PROFILES[profile]); R[sym] = dict(zip(d[U.VOL_N+1:], x["net"][U.VOL_N+1:]))
    dd = sorted(set.intersection(*(set(r) for r in R.values()))); r = np.array([np.mean([x[d] for x in R.values()]) for d in dd])
    for d, x in zip(dd, r): print(d, f"{100*x:+.2f}%")
    print(f"{len(r)} sessions, mean {100*r.mean():.3f}%/day, total {100*(np.prod(1+r)-1):+.1f}%, worst day {100*r.min():.1f}%  (funds only, decision at 15:55 on 5-minute bars)")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["signal", "paper", "replay"]); ap.add_argument("--profile", choices=list(PROFILES), default="careful"); ap.add_argument("--capital", type=float, default=10000); ap.add_argument("--loop", action="store_true")
    ap.add_argument("--stocks", nargs=3, type=float, metavar=("PER_SHARE", "MINIMUM", "PERCENT"), help="also trade stocks overnight when both funds are in cash. Your commission: dollars a share, minimum dollars an order, percent of the amount. Example: 0.0035 0.35 0"); a = ap.parse_args()
    if a.cmd == "replay": return replay(a.profile)
    clock = lambda: dt.datetime.now(Y.NY)
    while True:
        t = next_decision(clock())+dt.timedelta(seconds=5)          # taken before the run: a slow run cannot skip a bell
        if a.cmd == "signal" and a.stocks and (early := t-dt.timedelta(minutes=960-EARLY-570-N.READY)) > clock(): t = early          # the list of stocks at 15:46
        try: retry = paper(a.profile, a.capital, plan=a.stocks) if a.cmd == "paper" else signal(a.profile, a.capital, a.stocks)
        except Exception as e:
            if not a.loop: raise
            print("failed, will retry:", e); retry = True
        if not a.loop: break
        n = clock()
        if retry: t = min(t, n+dt.timedelta(seconds=20 if 0 < 570+Y.close_minute(n.date())-n.hour*60-n.minute <= EARLY else 300))
        while (s := (t-clock()).total_seconds()) > 0: time.sleep(min(s, 60))          # short naps: a laptop that slept wakes up on time


if __name__ == "__main__": main()
