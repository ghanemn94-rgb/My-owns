"""Live signal + paper ledger for the US leveraged-ETF scalper. No broker connection, no real orders.

  python -m scalper.live signal          what to hold right now, and why
  python -m scalper.live paper --loop    update the paper account every 30 minutes during the session
  python -m scalper.live replay          exact rules over the last ~45 sessions
"""
import argparse, json, os, time, datetime as dt
import numpy as np
from . import us_core as U, yahoo as Y

PAIRS = {"TQQQ": "SQQQ", "SOXL": "SOXS"}                # long ETF -> inverse ETF used for shorts
LEDGER = os.path.join(os.path.dirname(__file__), "paper_ledger.json")
PROFILES = {"full": (1.0, None), "balanced": (1.0, 0.04), "careful": (0.5, 0.03)}   # (largest size, daily-volatility target of the ETF)


def size(profile, sigma20):
    cap, vt = PROFILES[profile]; return cap if vt is None else min(cap, vt/sigma20)


def close_minute(d):
    """minutes from 09:30 to the closing bell: 210 on the usual NYSE half days, else 390"""
    thanksgiving_friday = d.month == 11 and d.weekday() == 4 and 23 <= d.day <= 29
    eve = (d.month, d.day) == (12, 24) and d.weekday() < 5 or (d.month, d.day) == (7, 3) and d.weekday() < 4
    return 210 if thanksgiving_friday or eve else 390


def state(sym, profile="full", now=None):
    now = now or dt.datetime.now(Y.NY); days, a, nb = Y.cube(Y.fetch(sym), now); a = U.fill(a); D = len(days)
    if D < U.VOL_N+2: raise RuntimeError("not enough history")
    mv = np.abs(a["c"]/a["o"][:, :1]-1); cl = a["c"][:, -1]; mins = now.hour*60+now.minute-570; end = close_minute(now.date()); today = days[-1] == now.date() and mins < end; day = {k: a[k][-1] for k in "ohlcv"}
    done = lambda i: {k: a[k][i] for k in "ohlcv"}
    y = -2 if today else -1; ib_prev = U.ibs_1550(done(y), U.session_bars(nb[y])); dip = ib_prev < U.IBS_MAX
    ret = np.array([U.split_adjusted_gap(a["o"][i, 0], cl[i-1])*cl[i]/a["o"][i, 0]-1 for i in range(1, D)]); hist = ret[:-1] if today else ret   # today's unfinished return never enters the volatility
    scale = size(profile, hist[-U.VOL_N:].std())
    out = dict(symbol=sym, time=now.strftime("%Y-%m-%d %H:%M ET"), price=float(cl[-1]), dip_from_yesterday=bool(dip), ibs_prev=round(float(ib_prev), 2), scale=round(float(scale), 2), momentum=0, levels=None, ibs_now=None)
    if today and mins >= 0:
        P, info = U.momentum_path(day, mv[-1-U.LOOK:-1], cl[-2], nb[-1]); out["momentum"] = int(info[-1]["pos"]) if info else 0; out["levels"] = info[-1] if info else None
        k = info[-1]["k"] if info else 0; want = np.clip(P+dip, -1, 1); held = U.cash_rule(want, float(dip))
        out["target"] = scale*float(held[k]); out["blocked"] = bool(held[k] != want[k])
        if nb[-1] >= end//5-2: out["ibs_now"] = round(float(U.ibs_1550(day, end//5)), 2); out["overnight_target"] = scale*float(out["ibs_now"] < U.IBS_MAX)
    else: out["target"] = scale*float(dip); out["note"] = "market closed: overnight position only"
    return out


def describe(s):
    t = s["target"]; etf = s["symbol"] if t >= 0 else PAIRS[s["symbol"]]; line = f"{s['symbol']:5s} {s['price']:.2f}  ->  " + (f"HOLD {abs(t):.0%} of sleeve in {etf}" if t else "CASH")
    line += f"   [momentum {s['momentum']:+d}, dip {'yes' if s['dip_from_yesterday'] else 'no'} (IBS {s['ibs_prev']}), scale {s['scale']}]"
    if s.get("blocked"): line += "\n       no new position today: this sleeve already sold once, its cash is unsettled"
    if s["levels"]: L = s["levels"]; line += f"\n       band {L['lower']:.2f} - {L['upper']:.2f}, VWAP {L['vwap']:.2f}"
    if s.get("overnight_target") is not None: line += f"\n       at the 16:00 close hold {s['overnight_target']:.0%} {s['symbol']} overnight (IBS now {s['ibs_now']})"
    return line


def paper(profile, capital, cost_bps=5.0):
    """mark the ledger to current prices, then move to the current targets at the last price +- cost"""
    L = json.load(open(LEDGER)) if os.path.exists(LEDGER) else dict(equity=capital, start=capital, pos={}, log=[])
    now = dt.datetime.now(Y.NY); mins = now.hour*60+now.minute-570; end = close_minute(now.date())
    for sym in PAIRS:
        s = state(sym, profile, now); open_now = "note" not in s; p = L["pos"].get(sym, dict(w=0.0, px=s["price"], eq=L["equity"]/len(PAIRS)))
        p["eq"] *= 1+p["w"]*(s["price"]/p["px"]-1); p["w"] = p["w"]*(s["price"]/p["px"])/(1+p["w"]*(s["price"]/p["px"]-1)); p["px"] = s["price"]
        tgt = s.get("overnight_target", s["target"]) if mins >= end-5 else s["target"]
        if open_now and 0 <= mins < end and abs(tgt-p["w"]) > .05:
            p["eq"] *= 1-abs(tgt-p["w"])*cost_bps/1e4; L["log"].append(dict(time=s["time"], symbol=sym, frm=round(p["w"], 2), to=tgt, price=s["price"], sleeve=round(p["eq"], 2))); p["w"] = tgt
        L["pos"][sym] = p; print(describe(s))
    L["equity"] = sum(p["eq"] for p in L["pos"].values()); json.dump(L, open(LEDGER, "w"), indent=1); print(f"paper equity {L['equity']:.2f} ({L['equity']/L['start']-1:+.2%})  trades {len(L['log'])}")


def replay(profile):
    R = []; dd = None
    for sym in PAIRS:
        d, a, nb = Y.cube(Y.fetch(sym)); x = U.run(a, n_bars=nb, vol_target=PROFILES[profile][1], cap=PROFILES[profile][0]); R.append(x["net"]); dd = d
    r = np.mean(R, 0)[U.VOL_N:]; dd = dd[U.VOL_N:]
    for d, x in zip(dd, r): print(d, f"{100*x:+.2f}%")
    print(f"{len(r)} sessions, mean {100*r.mean():.3f}%/day, total {100*(np.prod(1+r)-1):+.1f}%, worst day {100*r.min():.1f}%")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["signal", "paper", "replay"]); ap.add_argument("--profile", choices=list(PROFILES), default="careful"); ap.add_argument("--capital", type=float, default=10000); ap.add_argument("--loop", action="store_true"); a = ap.parse_args()
    if a.cmd == "replay": return replay(a.profile)
    while True:
        if a.cmd == "signal": print("\n".join(describe(state(s, a.profile)) for s in PAIRS))
        else: paper(a.profile, a.capital)
        if not a.loop: break
        n = dt.datetime.now(Y.NY); nxt = (n+dt.timedelta(minutes=30-n.minute % 30)).replace(second=20, microsecond=0)
        e = 570+close_minute(n.date())-4; alt = n.replace(hour=e//60, minute=e % 60, second=0, microsecond=0)          # extra run just before the close for the overnight leg
        time.sleep(max(5, ((alt if n < alt < nxt else nxt)-n).total_seconds()))


if __name__ == "__main__": main()
