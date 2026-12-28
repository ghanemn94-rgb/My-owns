"""REVIEW copy of news/audit/mysim.py; only change: optional argument spart in run().
AUDIT of track N. Independent account simulator, written from PROTOCOL.md and the rule text only; it does not import news.lib or news.candidates.
A global minute clock walks through every minute in which something is open; each order is a small state machine (BUY -> HOLD -> SELL -> DONE).
Reads data/news/events.pkl and data/news/bars/*.npz (design files). It has no path to the sealed folder except for synthetic data given as a root."""
import pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2] / "data" / "news"
_cache = {}


def raw(event_id, root=ROOT):
    """dict: minute number -> (close, coin volume, dollar volume), and the sorted minute numbers"""
    k = (str(root), event_id)
    if k not in _cache:
        z = np.load(root / "bars" / f"{event_id}.npz"); t = z["t"].astype(np.int64); a = z["a"]
        assert (np.diff(t) > 0).all()
        _cache[k] = (t, a[:, 3].copy(), a[:, 4].copy(), a[:, 5].copy())
    return _cache[k]


class Tape:
    """price tape of one event: close known at the end of minute m, volume of minute m"""
    def __init__(s, ev, root=ROOT, get=raw):
        s.t, s.c, s.bv, s.qv = get(ev, root); s.last = int(s.t[-1]); s.first = int(s.t[0])
    def at(s, m):
        i = np.searchsorted(s.t, m)
        if i < len(s.t) and s.t[i] == m and s.bv[i] > 0 and s.qv[i] > 0: return s.qv[i] / s.bv[i], s.bv[i], s.qv[i]
        return None
    def close(s, m):
        """last traded close of minutes <= m; None before the first bar"""
        i = np.searchsorted(s.t, m, side="right") - 1
        return None if i < 0 else s.c[i]


def mins(ts): return int(np.datetime64(pd.Timestamp(ts), "s").astype(np.int64) // 60)
def first_full_minute(ts, delay=60):
    s = pd.Timestamp(ts).value if pd.Timestamp(ts).unit == "ns" else pd.Timestamp(ts).as_unit("ns").value
    return -((-(s + delay * 10 ** 9)) // (60 * 10 ** 9))


def broken(tp, ts, factor=3.0):
    """a jump of more than `factor` between two neighbouring known closes (minute over at the stamp)"""
    s = pd.Timestamp(ts).as_unit("ns").value; m = s // (60 * 10 ** 9) - 1            # last minute with end <= ts
    c = tp.c[tp.t <= m]
    if len(c) < 2: return False
    r = c[1:] / c[:-1]; return bool((r > factor).any() or (r < 1 / factor).any())


def run(orders, start="2018-01-01", end="2024-12-31", capital=50_000.0, cost=.002, part=.05, fill=5, root=ROOT, get=raw, spart=None):
    """REVIEW: spart = share of a minute a SALE may take (None: same as part, the frozen rule). orders: list of dict(id, m0 first fill minute, decide = minute number at whose START the sale is decided (first sale minute), hold end minute, trail, extra). -> equity Series, trades DataFrame"""
    lo, hi = mins(start), mins(end) + 1440; Q = sorted([o for o in orders if lo <= o["m0"] < hi], key=lambda o: (o["m0"], o["id"])); n = 0; cash = capital; live = []; done = []; m = lo
    days = pd.date_range(start, end, freq="D"); eod = {mins(d) + 1440: d for d in days}; EQ = {}
    def value(mm):                                                                                            # account value at the start of minute mm: closes of minutes < mm
        v = cash
        for o in live: v += o["res"] + (o["q"] * o["tp"].close(mm - 1) if o["q"] > 0 else 0.0)
        return v
    while True:
        # nothing is open: jump to the next order (all day ends in between have the same value)
        if not live:
            nxt = Q[n]["m0"] if n < len(Q) else hi
            for e in [e for e in eod if m <= e <= nxt]: EQ[eod.pop(e)] = cash
            m = nxt
            if n >= len(Q): break
        if m in eod: EQ[eod.pop(m)] = value(m)
        batch = []
        while n < len(Q) and Q[n]["m0"] == m: batch.append(Q[n]); n += 1
        if batch:
            eq = value(m); tot = eq * len(batch); f = min(1.0, max(cash, 0.0) / tot)
            for o in batch:
                w = eq * f; tp = Tape(o["id"], root, get); o = dict(o); o.update(tp=tp, res=w, left=w / (1 + cost + o["extra"]), q=0.0, paid=0.0, got=0.0, asked=w, state="BUY", tried=0, hi=0.0, k=cost + o["extra"], bought=0.0)
                if w < 1e-6: o["state"] = "nocash"; done.append(o); continue
                cash -= w; live.append(o)
        gain = 0.0                                                                                            # money of minute m is usable from minute m+1 on
        for o in live:
            tp = o["tp"]; p = tp.at(m)
            if o["state"] == "HOLD" and m >= o["sell_from"]: o["state"] = "SELL"
            if o["state"] == "BUY":
                if p and o["left"] > 1e-9:
                    x = min(o["left"], part * p[2]); o["q"] += x / p[0]; o["bought"] += x / p[0]; o["paid"] += x; o["left"] -= x; o["res"] -= x * (1 + o["k"])
                o["tried"] += 1
            elif o["state"] == "SELL" and p:
                x = min(o["q"], (part if spart is None else spart) * p[1]); v = x * p[0] * (1 - o["k"]); o["q"] -= x; o["got"] += v; gain += v; o["lastsale"] = m
                if o["q"] * p[0] < 1e-6: o["q"] = 0.0
            # minute m is over: decisions
            if o["state"] in ("BUY", "HOLD") and o["q"] > 0:
                c = tp.close(m); o["hi"] = max(o["hi"], c); fire = o["trail"] is not None and c <= o["hi"] * (1 - o["trail"])
                if fire or m + 1 >= o["sell_from"]:
                    o["sell_from"] = min(o["sell_from"], m + 1); o["state"] = "SELL"; o["why"] = "trail" if fire else "time"; o["decided"] = m + 1; gain += o["res"]; o["res"] = 0.0; continue
            if o["state"] == "BUY" and (o["tried"] >= fill or o["left"] <= 1e-9):
                gain += o["res"]; o["res"] = 0.0; o["state"] = "HOLD" if o["q"] > 0 else "nofill"
            if m >= tp.last and o["q"] > 0: v = o["q"] * tp.c[-1] * (1 - o["k"]); o["unsold"] = v; o["got"] += v; gain += v; o["q"] = 0.0; o["state"] = "SELL"
        fin = [o for o in live if o["state"] == "nofill" or (o["state"] == "SELL" and o["q"] <= 0)]; live = [o for o in live if o not in fin]; done += fin; cash += gain; m += 1
    E = pd.Series(EQ).sort_index(); D = pd.DataFrame([dict(event_id=o["id"], m0=pd.Timestamp(o["m0"] * 60, unit="s"), state=o["state"], asked=o["asked"], spent=o["paid"] * (1 + o["k"]), got=o["got"], avg_in=o["paid"] / o["bought"] if o["bought"] else np.nan, why=o.get("why"),
        decided=pd.Timestamp(o["decided"] * 60, unit="s") if "decided" in o else pd.NaT, last=pd.Timestamp((o["lastsale"] + 1) * 60, unit="s") if "lastsale" in o else pd.NaT, unsold=o.get("unsold", 0.0), leg=o.get("leg")) for o in done])
    if len(D): D["ok"] = D.spent > 0; D["ret"] = np.where(D.ok, D.got / D.spent.where(D.ok) - 1, np.nan); D["pnl"] = D.got - D.spent
    return E, D


def score(E, D, capital=50_000.0):
    r = E.pct_change().fillna(E.iloc[0] / capital - 1); n = len(E); T = D[D.ok] if len(D) else D; pk = np.maximum(E.cummax(), capital); y = E.groupby(E.index.year).last(); y = 100 * (y / y.shift(1).fillna(capital) - 1)
    return dict(days=n, final=round(E.iloc[-1], 0), day=round(100 * ((E.iloc[-1] / capital) ** (1 / n) - 1), 4), simple=round(100 * r.mean(), 4), dd=round(100 * (E / pk - 1).min(), 2), trades=len(T), avg=round(100 * T.ret.mean(), 2) if len(T) else 0, med=round(100 * T.ret.median(), 2) if len(T) else 0, filled=round((T.spent / T.asked).mean(), 3) if len(T) else 0), y.round(1).to_dict()


# ---------------------------------------------------------------- the two rules, from the text
def events(root=ROOT): E = pd.read_pickle(root / "events.pkl"); return E[E.usable].reset_index(drop=True)


def rule_n1(E, before=30, maxhold=1440, unknown=240, delay=60, root=ROOT, get=raw, stamp=None):
    out = []
    for e in E[(E.exchange == "Binance") & (E.kind == "new_spot") & (E.stamp_late == False)].to_dict("records"):
        ts = e["ts"] if stamp is None else stamp(e); m0 = first_full_minute(ts, delay); op = e["trade_start"] if pd.notna(e["trade_start"]) else pd.Timestamp(ts) + pd.Timedelta(minutes=unknown)
        x = first_full_minute(pd.Timestamp(op) - pd.Timedelta(minutes=before), 0)
        if x <= m0 or broken(Tape(e["event_id"], root, get), ts): continue
        out.append(dict(id=e["event_id"], m0=m0, sell_from=min(x, m0 + maxhold), trail=None, extra=.002 if e["quote"] == "BTC" else 0.0, leg=1))
    return out


def move(tp, ts, delay=60):
    a = pd.Timestamp(ts).as_unit("ns").value // (60 * 10 ** 9) - 1; b = first_full_minute(ts, delay) - 1; x, y = tp.close(a), tp.close(b); return np.nan if x is None else y / x - 1


def rule_leg2(E, lo=.15, hi=.30, hold=60, trail=.10, delay=60, root=ROOT, get=raw):
    out = []; k = E.exchange.isin(["Coinbase", "Upbit", "Bithumb"]) & ((E.kind == "new_spot") | ((E.kind == "new_pair") & (E.subkind == "krw_market"))) & (E.stamp_late == False) & (E.quote == "USD")
    for e in E[k].to_dict("records"):
        tp = Tape(e["event_id"], root, get); g = move(tp, e["ts"], delay)
        if lo <= g < hi and not broken(tp, e["ts"]): m0 = first_full_minute(e["ts"], delay); out.append(dict(id=e["event_id"], m0=m0, sell_from=m0 + hold, trail=trail, extra=0.0, leg=2))
    return out
