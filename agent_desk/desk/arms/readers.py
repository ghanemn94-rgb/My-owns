"""أذرع الذكاء: النموذج يعطي توقعات فقط، والاختيار والحجم والخروج هنا بالكود."""
from ..core import cfg, day, sessions_between
from ..halal import why_not
from .market import eligible, monthly_due


def allowed(ctx, rows, reviewed=True):
    """المسموح شراؤه من الأعلى درجة. reviewed: يلزم رد صريح من الناقد بلا نقض، والصمت لا يكفي."""
    seen = {r["symbol"]: r["veto"] for r in ctx.forecasts.get("critic") or []}
    ok = [r for r in rows if not seen.get(r["symbol"], reviewed) and not why_not(r["symbol"], ctx.table, ctx.session)]
    return sorted(ok, key=lambda r: (-r["score"], r["symbol"]))


def leaders_read(ctx):
    """U2: من أقوى 30 يختار القارئ 10 حسب أخبار الشهر."""
    if not monthly_due(ctx):
        return None
    rows = ctx.forecasts.get("monthly")
    if not rows:
        return {"skip": "لا توقع اليوم"}
    a = cfg("arms")["U2"]
    pool = [s for _, s in eligible(ctx)[: a["pool"]]]
    if len(pool) < a["n"]:
        return {"skip": f"المؤهل {len(pool)} فقط، تبقى المراكز كما هي"}
    score = {r["symbol"]: r["score"] for r in rows}
    pick = sorted(pool, key=lambda s: (-score.get(s, 0), pool.index(s)))[: a["n"]]
    return {"targets": {s: 1 / a["n"] for s in pick}, "rebalance": True, "pool": pool, "note": f"{len(score)} سهماً مقروءاً"}


def night_news(ctx):
    """U3: أفضل 5 درجات موجبة. البائع يبيع بعد يوم إلا إذا بقي في الأفضل، وبحد 3 جلسات."""
    a, rows = cfg("arms")["U3"], ctx.forecasts.get("news")
    top = [r["symbol"] for r in allowed(ctx, rows or []) if r["score"] > 0][: a["n"]]
    keep = [s for s, p in ctx.book.pos.items() if s in top and sessions_between(day(p["since"]), ctx.session) < a["max_hold_sessions"]]
    old = [s for s in ctx.book.pos if s not in keep]
    new = [s for s in top if s not in ctx.book.pos][: a["n"] - len(keep)]
    out = {"targets": {s: 1 / a["n"] for s in keep + new}, "note": f"يبقى {len(keep)}، جديد {len(new)}، خروج {len(old)}"}
    return out if rows is not None else {**out, "note": "لا توقع اليوم، الخروج فقط"}


def earnings(ctx):
    """U4: أعلى خُمس من آخر 100 درجة، احتفاظ 40 جلسة، 8 خانات."""
    a = cfg("arms")["U4"]
    keep = [s for s, p in ctx.book.pos.items() if sessions_between(day(p["since"]), ctx.session) < a["hold_sessions"]]
    past = sorted((r["score"] for r in ctx.history.get("earnings", [])[-a["trailing_scores"]:]), reverse=True)
    rows = ctx.forecasts.get("earnings") or []
    new = []
    if len(past) >= 20:
        bar = max(past[max(int(len(past) * a["top_fraction"]) - 1, 0)], 1.0)
        new = [r["symbol"] for r in allowed(ctx, rows) if r["score"] >= bar and r["symbol"] not in ctx.book.pos][: a["slots"] - len(keep)]
    return {"targets": {s: 1 / a["slots"] for s in keep + new}, "note": f"{len(rows)} إعلاناً، {len(new)} دخول"}


def manager(ctx):
    """U5: محفظة أسبوعية يكتبها النموذج، والكود يقص الأوزان على الحدود."""
    if ctx.last and day(ctx.last["session"]).isocalendar()[:2] == ctx.session.isocalendar()[:2]:
        return None
    rows = ctx.forecasts.get("manager")
    if not rows:
        return {"skip": "لا توقع اليوم"}
    a, out = cfg("arms")["U5"], {}
    for r in allowed(ctx, rows, reviewed=False)[: a["max_names"]]:
        w = min(max(float(r["weight"]), 0), a["max_weight"], 1 - sum(out.values()))
        if w > 0:
            out[r["symbol"]] = w
    return {"targets": out, "rebalance": True, "note": f"{len(out)} مراكز"}
