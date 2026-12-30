"""وش كان المفروض تلعب؟ من مكانك وتوازنك ومكان الباقين قبل الضربة، والخيارات من مواقف المرجع.

- نحكم من اللي كان قدامك قبل الضربة، مو من نتيجة النقطة ولا من جودة التنفيذ.
- ارتفاع اللوب وعمقه ما ينقاس من كاميرا وحدة، فكل جواب معه وش يغيّره.
- حدود المناطق من اختيارنا، حول وصف المرجع (قريب من الشبكة، عند خط الإرسال، ورا). مو من دراسة، والقريب منها جوابه (على الحد). وما نطلع نسبة نجاح.
- وضع (اختر أول) مستقبلًا: decide ما تحتاج ضربتك إلا في verdict، فتنعرض الخيارات قبل ما ينكشف المقترح.
"""

from __future__ import annotations

from ..court import NET, W

NEAR, BACK = 4.0, 7.5       # متر عن الشبكة: قبلها قريب، وبعدها ورا
SOFT = 0.7                  # خطأ المكان وحدود المناطق: داخله ما نجزم
RUN = 0.6                   # متر لورا في آخر نص ثانية: للحين ترجع
# الخيار: (نوع الضربة، رقم الخيار في المرجع)
PICK = {
    "bandeja": ("bandeja", "gkb.o.bandeja.medium_lob.1"), "slow": ("bandeja", "gkb.o.bandeja.off_balance.1"), "safe": ("bandeja", "gkb.o.smash.short_lob.2"), "behind": ("bandeja", "gkb.o.smash.deep_lob.2"),
    "smash": ("smash", "gkb.o.smash.short_lob.1"), "placed": ("smash", "gkb.o.smash.middle_court.2"), "glass": ("glass", "gkb.o.bandeja.medium_lob.3"), "pass": ("glass", "gkb.o.bandeja.off_balance.2"), "leave": ("glass", "gkb.o.smash.deep_lob.1"),
}
VOLLEY = "gkb.o.volley.slow_high.2"
# (المنطقة، ثابت؟): (الموقف في المرجع، المقترح، البديل، الأخطر)
OFF = ("gkb.s.bandeja.off_balance", "slow", "pass", "placed")
PLAN = {("near", True): ("gkb.s.smash.short_lob", "smash", "safe", None), ("mid", True): ("gkb.s.bandeja.medium_lob", "bandeja", None, "placed"),         # الزجاج وراك 2.5 إلى 6 متر، وعمق اللوب ما نعرفه هنا، فما نقترحه
        ("near", False): (OFF[0], OFF[1], None, OFF[3]), ("mid", False): OFF, ("back", True): (DEEP := ("gkb.s.smash.deep_lob", "leave", "behind", "placed")), ("back", False): DEEP}


def _zone(d: float) -> str:
    return "near" if d < NEAR else "mid" if d <= BACK else "back"


def _side(rivals: list) -> float:
    """الجهة العميقة الأبعد عن أقرب خصم. رسم اقتراح، مو قياس."""
    room = lambda x: min((abs(r[0] - x) for r in rivals), default=0.0)
    return 1.6 if room(1.6) >= room(W - 1.6) else W - 1.6


def verdict(kind: str, plan: tuple) -> str:
    """ضربتك مقابل خيارات الموقف."""
    k = "bandeja" if kind == "vibora" else kind         # المرجع ما يفرق بينهم في القرار
    return "same" if k == PICK[plan[1]][0] else "other" if plan[2] and k == PICK[plan[2]][0] else "risky"


def decide(kind: str, sure: bool, place: dict | None, checks: dict) -> dict:
    """{v: same|other|risky|depends|unknown، why، zone، dist، steady، scenario، best، alt، risk، seen، missing، sure}"""
    if kind not in ("smash", "bandeja", "vibora"):
        return dict(v="unknown", why="kind")
    if not place or place["v"] != "ok":
        return dict(v="unknown", why=(place or {}).get("why") or "court")
    d, late = place["hit"][1] - NET, place.get("late")
    steady = not (late is not None and late >= RUN or (checks.get("moving_back") or {}).get("v") == "issue")
    plan = PLAN[_zone(d), steady]
    v = verdict(kind, plan)
    other = next((p for p in (PLAN[_zone(d - SOFT), steady], PLAN[_zone(d + SOFT), steady]) if p is not plan and p[1] != plan[1]), None)
    if other:                   # على الحد بين منطقتين: الثنين معقولة، وعمق اللوب يحسم
        plan = (plan[0], plan[1], other[1], plan[3] if plan[3] == other[3] else None)
        v = v if v == verdict(kind, other) else "depends"
    x = _side(place["rivals"])
    aim = dict(bandeja=[x, 1.5], smash=[W - x, 3.5], glass=None)
    opt = lambda k: dict(key=k, kind=PICK[k][0], id=PICK[k][1], aim=aim[PICK[k][0]]) if k else None
    R = place["rivals"]
    return dict(v=v, why="", zone=_zone(d), dist=round(d * 2) / 2, steady=steady, edge=bool(other), scenario=plan[0], best=opt(plan[1]), alt=opt(plan[2]), risk=opt(plan[3]), sure=sure,
                me=place["hit"], mate=place["mate"], rivals=R, seen=["me", "steady"] + ["mate"] * bool(place["mate"]) + ["rivals"] * (len(R) == 2),
                missing=["lob"] + ["mate"] * (not place["mate"]) + ["rivals"] * (len(R) != 2) + ["score"])


def reach(c: dict, o: dict, kind: str) -> dict:
    """نعدل المقترح باللي كان يمديك فعلًا. إذا الضربة العالية كانت مريحة، يبقى جواب المكان مثل ما هو."""
    if c["v"] == "unknown" or o["v"] != "ok" or o["all"]["overhead"]["ease"] == "easy":
        return c
    R = sorted(r[0] for r in c["rivals"])
    x = sum(R) / 2 if len(R) == 2 and R[1] - R[0] >= 3 else _side(c["rivals"])         # بين الخصمين إذا فيه مساحة، مثل ما يقول المرجع
    high = c["best"]["key"] if c["best"]["kind"] != "glass" else "behind"
    key = lambda k: "leave" if k == "bounce" else high if k == "overhead" else k
    opt = lambda k: dict(key=key(k), kind="glass" if k == "bounce" else "ground" if k == "ground" else "bandeja" if k == "gancho" else PICK[high][0] if k == "overhead" else "volley", id=VOLLEY if k not in ("bounce", "overhead") else PICK[key(k)][1], aim=None if k == "bounce" else [round(x, 1), 2.5], need=o["all"][k]) if k else None
    v = "risky" if o["all"][o["best"]]["ease"] == "easy" and o["best"] != "overhead" else c["v"]
    return c | dict(v=v, reach=True, best=opt(o["best"]), alt=opt(o["alt"]), risk=opt(o["risk"]), missing=[m for m in c["missing"] if m != "lob"])


def rivals_are(R: list) -> str | None:
    """وين الخصمين: back قدام زجاجهم، net عند الشبكة، split واحد هنا وواحد هناك، mid. None إذا ما شفنا الاثنين."""
    if len(R) != 2:
        return None
    y = [r[1] for r in R]
    return "back" if max(y) < 5.5 else "net" if min(y) > NET - 4 else "split" if max(y) - min(y) > 3 else "mid"
