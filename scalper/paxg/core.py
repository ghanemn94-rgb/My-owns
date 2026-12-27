"""PAXG and nothing else: hold PAXG, sell it with a resting limit order when it is dear against world gold, buy it back at fair value.

fair value = last gold price * exp(slow premium). slow premium = average of ln(PAXG / gold) over about the last trading days (exponential, half-life 1440 minutes),
updated once a minute, only while gold is open and PAXG traded in that minute. While gold is closed its last price stays in force and the orders stay on.
holding PAXG: one sell limit at fair + 0.60 %.  holding cash: one buy limit at fair.  long or cash, own money only, no short sale, no stop.

The same classes run the back test (backtest.py) and the live paper account (live.py)."""
import math, datetime as dt
from zoneinfo import ZoneInfo

SELL, BUY, HALF, WARM = 60.0, 0.0, 1440, 3000      # bp above fair, bp above fair, minutes, minutes needed before the first order
CENTRAL = dict(share=.6, fee=7.5e-4)               # fills calibrated on every single trade of 2020-09..2025-06 (research/paxg/NOTES.md)
HARSH = dict(share=.15, fee=10e-4)
LAG = 2                                            # the order of minute i uses the fair value known at the end of minute i-2
NY = ZoneInfo("America/New_York")


class Premium:
    """exponential average with start-up correction"""
    def __init__(s, half=HALF, state=None):
        s.a = 1 - .5 ** (1 / half); s.s, s.k, s.n = state or (0., 0., 0)

    def add(s, x):
        s.k = s.k * (1 - s.a) + s.a; s.s += (x - s.s) * s.a / s.k; s.n += 1

    def fair(s, gold):
        return gold * math.exp(s.s) if s.n >= WARM and gold else None

    def state(s): return s.s, s.k, s.n


def quotes(fair, tick, sell=SELL, buy=BUY):
    """prices of the sell and of the buy limit, rounded away from the market"""
    return math.ceil(fair * (1 + sell / 1e4) / tick - 1e-9) * tick, math.floor(fair * (1 + buy / 1e4) / tick + 1e-9) * tick


class Account:
    """cash and ounces. a limit fills only when the price trades THROUGH it, and only a share of the volume that came the right way"""
    def __init__(s, usd=0., oz=0., share=.6, fee=7.5e-4):
        s.usd, s.oz, s.share, s.fee, s.fills = usd, oz, share, fee, []

    def value(s, price): return s.usd + s.oz * price

    def minute(s, t, high, low, qv, tbq, fair, tick, last, sell=SELL, buy=BUY):
        """high, low, qv (USD volume), tbq (USD volume of taker buys) of one traded minute; `last` = PAXG price before it; `fair` = value known LAG minutes earlier"""
        S, B = quotes(fair, tick, sell, buy); rng = max(high - low, tick)
        if s.oz * last > 1 and high >= S + tick - 1e-9:
            x = min(s.oz, s.share * tbq * min(1., (high - S) / rng) / S)
            if x > 0: s.oz -= x; s.usd += x * S * (1 - s.fee); s.fills.append((t, "SELL", S, x)); return
        if s.usd > 1 and low <= B - tick + 1e-9:
            u = min(s.usd, s.share * (qv - tbq) * min(1., (B - low) / rng))
            if u > 0: s.usd -= u; s.oz += u / B * (1 - s.fee); s.fills.append((t, "BUY", B, u / B))


def good_friday(y):
    a, b, c = y % 19, y // 100, y % 100; h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7; m = (a + 11 * h + 22 * l) // 451; q = h + l - 7 * m + 114
    return dt.date(y, q // 31, q % 31 + 1) - dt.timedelta(2)


def gold_open(ms):
    """world gold trades Sunday 18:00 to Friday 17:00 New York, with a break 17:00-18:00 every day; closed on Good Friday, 25 December, 1 January"""
    z = dt.datetime.fromtimestamp(ms / 1000, NY)
    if z.hour == 17: return False
    d = (z + dt.timedelta(hours=6)).date() if z.hour >= 18 else z.date()
    return d.weekday() < 5 and (d.month, d.day) not in ((12, 25), (1, 1)) and d != good_friday(d.year)
