"""أذرع القواعد: تعرّض للسوق، بلا أي نموذج."""
import datetime as dt
import statistics

from ..core import DeskError, cfg, day
from ..halal import why_not


def spus(ctx):
    a = cfg("arms")["S"]
    first = not ctx.last
    idle = ctx.book.total_cash / max(ctx.book.nav({s: ctx.view.last(s) for s in ctx.book.pos}), 1)
    return {"targets": {a["symbol"]: 1.0}, "rebalance": first or idle > a["reinvest_above"], "band": 0.0, "note": f"كاش {idle:.1%}"}


def eligible(ctx):
    """الأسهم الحلال السائلة مع زخمها 12-1، من الأقوى للأضعف."""
    u, a, out, tried, bad = cfg("rules")["universe"], cfg("arms")["U1"], [], 0, 0
    for s, r in sorted(ctx.table.items()):
        if why_not(s, ctx.table, ctx.session) or not (r["type"] == "stock" or s == cfg("arms")["G1"]["symbol"]):
            continue
        tried += 1
        try:
            ok = ctx.view.fresh(s)
        except DeskError:
            ok = False
        if not ok:
            bad += 1
            continue
        c = ctx.view.closes(s)
        if len(c) < u["history_days"] or c[-1][3] < u["min_price"]:
            continue
        if statistics.median(x[2] for x in c[-60:]) < u["min_median_dollar_volume"]:
            continue
        out.append((c[-1 - a["skip"]][1] / c[-1 - a["lookback"]][1] - 1, s))
    if bad > max(3, tried * 0.05):
        raise DeskError(f"أسعار ناقصة أو قديمة لـ {bad} من {tried} سهماً")
    return sorted(out, reverse=True)


def monthly_due(ctx):
    return not ctx.last or day(ctx.last["session"]).strftime("%Y%m") != ctx.session.strftime("%Y%m")


def leaders(ctx):
    if not monthly_due(ctx):
        return None
    n, rank = cfg("arms")["U1"]["n"], eligible(ctx)
    if len(rank) < n:
        return {"skip": f"المؤهل {len(rank)} فقط، تبقى المراكز كما هي"}
    pick = [s for _, s in rank[:n]]
    return {"targets": {s: 1 / n for s in pick}, "rebalance": True, "pool": sorted(s for _, s in rank), "note": f"{len(rank)} سهماً مؤهلاً"}


def above_average(closes, n):
    return len(closes) >= n and closes[-1] > sum(closes[-n:]) / n


def gold(ctx):
    a = cfg("arms")["G1"]
    if not ctx.view.fresh(a["symbol"]):
        raise DeskError("سعر الذهب قديم")
    c = [x[3] for x in ctx.view.closes(a["symbol"], a["sma"])]
    on = above_average(c, a["sma"])
    return {"targets": {a["symbol"]: 1.0} if on else {}, "note": f"{c[-1] / (sum(c) / len(c)) - 1:+.1%} عن المتوسط"}


def btc_trend(ctx):
    n = cfg("arms")["C1"]["sma"]
    c = [x[1] for x in ctx.view.btc(n)]
    avg = sum(c) / len(c)
    flip = sum(c[1:]) / (n - 1)          # إغلاق الغد الذي تنقلب عنده الإشارة
    on = above_average(c, n)
    return {"targets": {"BTC": 1.0} if on else {}, "note": f"{c[-1] / avg - 1:+.1%} عن المتوسط", "close": c[-1], "sma": round(avg, 2), "flip": round(flip, 2)}


def btc_cycle(ctx):
    a, px = cfg("arms")["C2"], ctx.view.btc(1)[0][1]
    lots = ctx.book.pos.get("BTC", {"lots": []})["lots"]
    old = [x["qty"] for x in lots if ctx.session - day(x["date"]) >= dt.timedelta(a["hold_days"])]
    if old:
        return {"orders": [{"side": "sell", "symbol": "BTC", "qty": sum(old)}], "note": "انتهت مدة دفعة"}
    m = ctx.view.mvrv()
    if not m or ctx.asof_gap(m[0]) > 4:
        return {"orders": [], "note": "قراءة MVRV غير متاحة"}
    recent = lots and ctx.session - day(lots[-1]["date"]) < dt.timedelta(a["gap_days"])
    if m[1] >= a["mvrv_below"] or len(lots) >= a["tranches"] or recent:
        return {"orders": [], "note": f"MVRV {m[1]:.3f}"}
    left = a["tranches"] - len(lots)
    usd = ctx.book.settled(ctx.session) / left * 0.995
    return {"orders": [{"side": "buy", "symbol": "BTC", "qty": usd / px}], "note": f"MVRV {m[1]:.3f}، دفعة {len(lots) + 1}"}
