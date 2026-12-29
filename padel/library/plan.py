"""حصة من 10 إلى 60 دقيقة، وأسبوع، و4 و6 أسابيع. القالب من المكتبة، والتمارين من ضعف اللاعب أو من ضربة يختارها."""

from __future__ import annotations

from ..training import LEVEL, level
from .coach import drills_for, fits, safe
from .store import Store

GAMES = ("gkb.d.lob.start", "gkb.d.point.no_winners", "gkb.d.volley.only", "gkb.d.ground.cards", "gkb.d.match.half_power", "gkb.d.match.net_advance")
FEET = ("gkb.d.move.split", "gkb.d.move.shuffle", "gkb.d.move.six", "gkb.d.overhead.cross_step", "gkb.d.match.shadow_prep", "gkb.d.match.chair_touch")
PART = {
    "warm": dict(ar="إحماء: حركة خفيفة ومضرب بدون كورة", en="Warm-up: light movement and slow swings"), "feet": dict(ar="حركة", en="Movement"), "main": dict(ar="الضعف الأول", en="First weakness"),
    "second": dict(ar="الضعف الثاني", en="Second weakness"), "game": dict(ar="لعب بشروط", en="Play with a rule"), "test": dict(ar="صوّر 3 ضربات من نفس المكان ونقارنها", en="Film three shots from the same place and we compare"),
}
WEEK = {"learn": dict(ar="تعلم ببطء", en="Learn it slowly"), "points": dict(ar="استخدمها في نقاط", en="Use it in points"), "test": dict(ar="خفف وصوّر من جديد", en="Go lighter and film again")}


def pools(store: Store, profile: dict, weak: list[str], shot: str | None) -> list[list[dict]]:
    """قائمة تمارين لكل ضعف. بدون ضعف مسجل نستخدم الضربة اللي اختارها."""
    out = [p for m in weak if (p := drills_for(store, m, profile))]
    if shot:
        mine = level(profile)
        d = [x for x in store.near(shot, "trains", back=True) if safe(x, profile) and fits(x, profile)]
        out.append(sorted(d, key=lambda x: (abs(LEVEL.get(x["level"] or "beginner", 0) - mine), x["id"])))
    return [p for p in out if p][:2]


def session(store: Store, profile: dict, weak: list[str], tpl: str, shot: str | None = None, turn: int = 0) -> list[dict]:
    """أجزاء الحصة. اللي ما نلقى له تمرين مناسب ينضاف وقته للضعف الأول، والمجموع يبقى نفسه."""
    parts = dict(store.get(tpl)["body"]["parts"])
    P = pools(store, profile, weak, shot)
    if not P or profile.get("pain_now"):
        return []
    ok = lambda i: (d := store.get(i)) and safe(d, profile) and fits(d, profile) and d
    out, used, spare = [], set(), 0
    for k, m in parts.items():
        if k in ("warm", "test"):
            out.append(dict(part=k, minutes=m, drill=None))
            continue
        pool = P[0] if k == "main" else (P[1] if len(P) > 1 else P[0]) if k == "second" else [d for i in (GAMES if k == "game" else FEET) if (d := ok(i))]
        pool = [d for d in pool if d["id"] not in used]
        if not pool:
            spare += m
            continue
        d = pool[turn % len(pool)]
        used.add(d["id"])
        out.append(dict(part=k, minutes=m, drill=d))
    main = next((x for x in out if x["part"] == "main"), None)
    if not main:
        return []
    main["minutes"] += spare
    return out


def block(store: Store, profile: dict, weak: list[str], tpl: str, shot: str | None = None) -> list[dict]:
    """أسبوع أو أكثر. كل أسبوع له هدف، والتمرين يدور داخل نفس الضعف."""
    b = store.get(tpl)["body"]
    goals = b.get("weeks") or ["learn"]
    out, n = [], 0
    for w, g in enumerate(goals, 1):
        days = []
        for s in b["sessions"][: 2 if g == "test" else None]:
            order = weak[1:] + weak[:1] if w > 3 and len(weak) > 1 else weak
            if x := session(store, profile, order, "gkb.p." + s, shot, n):
                days.append(dict(tpl=s, parts=x))
            n += 1
        if days:
            out.append(dict(week=w, goal=WEEK[g], days=days))
    return out
