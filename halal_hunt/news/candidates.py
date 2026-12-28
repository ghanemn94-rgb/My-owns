"""Track N: the two best DESIGN rules, frozen, as functions the locked run can call unchanged. Neither meets the design gate of ../PROTOCOL.md (0.30% a day); a sealed run is information only.

  from news.candidates import CANDIDATES, run
  run("N1_binance_listing")                                    design period, 2018-01-01 to 2024-12-31
  run("N1_binance_listing", sealed=True, start="2025-01-01", end="2026-12-26")      needs HUNT_UNLOCK=1

A rule returns the order table of news.lib.simulate. It reads only: the event row, the public stamp, the opening time printed in the announcement, and minute bars that are over when the order is sent.
Common to both: allowed coins only (load_events usable=True), spot, whole free cash in one coin, 0.20% a side (0.40% where the coin is only priced against bitcoin), an event whose known bars jump more than 3 times between two minutes is skipped."""
import pandas as pd
from news.lib import load_events, bars_before, first_fill_minute, looks_broken, simulate
M = lambda x: pd.Timedelta(minutes=x)


def _ok(e, sealed): return not looks_broken(e.event_id, e.ts, sealed)


def reaction(event_id, ts, sealed=False):
    """price move that is already visible when the order is sent: last closed minute before the first fill minute / last minute that was over at the stamp - 1"""
    a = bars_before(event_id, ts, sealed); b = bars_before(event_id, first_fill_minute(ts), sealed); return float(b.c.iloc[-1] / a.c.iloc[-1] - 1) if len(a) else float("nan")


def binance_listing(sealed=False, before_open=30, max_hold=1440, unknown_open=240, events=None):
    """Leg 1. First listing on Binance (kind new_spot) of a coin that already trades elsewhere. Buy at the stamp + 60 s on the venue where it trades now. Sell from `before_open` minutes before the
    opening time printed in the announcement (none printed: stamp + `unknown_open` minutes is taken as the opening), at the latest `max_hold` minutes after the buy. No trade when that sale time is not after the first fill minute."""
    E = load_events(sealed) if events is None else events; out = []
    for e in E[(E.exchange == "Binance") & (E.kind == "new_spot") & ~E.stamp_late].itertuples():
        x = (e.trade_start if pd.notna(e.trade_start) else e.ts + M(unknown_open)) - M(before_open)
        if x > first_fill_minute(e.ts) and _ok(e, sealed): out.append(dict(event_id=e.event_id, ts=e.ts, weight=1.0, hold=max_hold, exit_time=x, trail=None, extra_cost=.002 if e.quote == "BTC" else 0.0, leg="1 Binance listing"))
    return pd.DataFrame(out)


def strong_reaction(sealed=False, lo=.15, hi=.30, hold=60, trail=.10, events=None):
    """Leg 2. First spot listing or first won market on Coinbase, Upbit or Bithumb, only if the coin is already up by lo..hi when the order is sent. Sell after `hold` minutes, or earlier when a minute closes `trail` below the highest close since the buy."""
    E = load_events(sealed) if events is None else events; out = []
    k = E.exchange.isin(["Coinbase", "Upbit", "Bithumb"]) & ((E.kind == "new_spot") | ((E.kind == "new_pair") & (E.subkind == "krw_market"))) & ~E.stamp_late & (E.quote == "USD")
    for e in E[k].itertuples():
        if lo <= reaction(e.event_id, e.ts, sealed) < hi and _ok(e, sealed): out.append(dict(event_id=e.event_id, ts=e.ts, weight=1.0, hold=hold, exit_time=pd.NaT, trail=trail, extra_cost=0.0, leg="2 strong reaction"))
    return pd.DataFrame(out)


def n1(sealed=False, **k):
    t = binance_listing(sealed, **k); return t if len(t) else pd.DataFrame(columns=["event_id", "ts", "weight", "hold"])


def n2(sealed=False, before_open=30, max_hold=1440, lo=.15, hi=.30, hold=60, trail=.10):
    t = [x for x in (binance_listing(sealed, before_open, max_hold), strong_reaction(sealed, lo, hi, hold, trail)) if len(x)]; return pd.concat(t, ignore_index=True) if t else pd.DataFrame(columns=["event_id", "ts", "weight", "hold"])


CANDIDATES = {"N1_binance_listing": n1, "N2_listing_plus_strong_reaction": n2}


def run(name, sealed=False, start="2018-01-01", end="2024-12-31", **sim): return simulate(CANDIDATES[name](sealed), start=start, end=end, sealed=sealed, **sim)
