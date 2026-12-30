"""كل كلام عن اللعبة لازم معه دليل. قبل التقرير والصوت والفيديو نفحصه هنا، واللي بدون دليل ينرفض.

الأنواع: OBSERVED شفناه أو تتبعناه في المقطع · MEASURED حسبناه بقياس له خطأ معروف · INFERRED استنتاج من اللي شفناه · HYPOTHETICAL شيء ما صار (وش لو).
الخيار المقترح دايم HYPOTHETICAL: يقول وش كان يمديك، وما يقول إنه يكسب النقطة.
"""

from __future__ import annotations

KINDS = ("OBSERVED", "MEASURED", "INFERRED", "HYPOTHETICAL")
FIX = {"no_stop": "split", "late_racket": "racket", "one_reach": "small", "choice": "side", "no_time": "leave"}
BASIS = {"no_stop": ("speed_at_hit", "split"), "late_racket": ("racket_up",), "one_reach": ("reach", "position"), "choice": ("position", "height"), "no_time": ("time",)}


def build(f: dict, m: dict, o: dict, c: dict) -> list[dict]:
    """{id, type, kind, says, seen: [ids], t: [ثواني], source, quality, unsure, other, fix, status, why}"""
    out: list[dict] = []

    def add(type: str, kind: str, says: str, t: list, source: str, quality: str, unsure: str = "one_camera", seen: list | None = None, other: list | None = None, fix: str | None = None) -> None:
        out.append(dict(id=f"c{len(out) + 1:02d}.{type}", type=type, kind=kind, says=says, seen=seen or [], t=[round(float(x), 2) for x in t if x is not None], source=source, quality=quality, unsure=unsure, other=other or [], fix=fix))

    if f["v"] != "ok" or m["v"] != "ok":
        return []
    q = "high" if f.get("fit", 9) < 2 and f.get("sd", [9, 9])[1] < 0.3 else "medium"
    ref = lambda *types: [x["id"] for x in out if x["type"] in types]
    add("time", "MEASURED", str(f["have"]), [f["t0"], f["t"]], "ball_fit", q)
    add("height", "MEASURED", str(m["height"]), [f["t"]], "ball_fit", q)
    add("position", "MEASURED", str(m["foot"]), [f["t"]], "ball_fit+ankles", q)
    add("speed_at_hit", "MEASURED", str(m["speed"]), [f["t0"]], "ankles", "medium")
    if m.get("split") not in (None, "unknown"):
        add("split", "OBSERVED", m["split"], [f["t0"]], "ankles", "medium", "frame_rate")
    if m["late"] != "unknown":
        add("racket_up", "OBSERVED", m["late"], [f["t0"], m["up"] or f["t"]], "wrist", "medium", "racket_not_tracked")
    if m["planted"] is not None:
        add("reach", "MEASURED", str(m["wide"]), [m["planted"]], "ankles", "medium")
    if abs(m["lean"]) >= 18:
        add("lean", "MEASURED", str(m["lean"]), [f["t"]], "shoulders+hips", "medium", "picture_plane")
    for x in c.get("found") or []:
        add(f"cause.{x['key']}", "INFERRED", x["key"], [x["t"]], "rules", x["sure"], "intent_unknown", ref(*BASIS[x["key"]]), c.get("maybe"), FIX[x["key"]])
    for role in ("best", "alt"):
        k = o.get(role)
        if k:
            n = o["all"][k]
            add(f"option.{k}", "HYPOTHETICAL", role, [f["t0"], n.get("t")], "reach_model", "medium", "not_what_happened", ref("time", "position", "height", "speed_at_hit"), [r for r in ("alt", "risk") if o.get(r)], k)
            out[-1]["ease"], out[-1]["gate"] = n["ease"], (o.get("glass") or {}).get("v")
    return [check(x, out) for x in out]


def check(x: dict, every: list[dict]) -> dict:
    """status: ok أو rejected مع السبب."""
    ids, why = {y["id"] for y in every}, ""
    if x["kind"] not in KINDS or not x["t"] or not x["source"]:
        why = "no_evidence"
    elif x["kind"] in ("INFERRED", "HYPOTHETICAL") and (not x["seen"] or not set(x["seen"]) <= ids):
        why = "no_support"
    elif x["type"].startswith("option.") and x.get("ease") not in ("easy", "hurry"):
        why = "not_reachable"
    elif x["type"] == "option.bounce" and x.get("gate") != "supported":
        why = "glass_not_supported"
    return x | dict(status="rejected" if why else "ok", why=why)


def passed(L: list[dict], type: str) -> bool:
    return any(x["type"] == type and x["status"] == "ok" for x in L)


def gate(o: dict, c: dict, L: list[dict]) -> tuple[dict, dict]:
    """يشيل من الخيارات والأسباب أي شيء ما عدى الفحص، قبل ما يوصل للتقرير والمحلل والفيديو."""
    if o.get("v") == "ok":
        o = o | {r: o[r] if passed(L, f"option.{o[r]}") else None for r in ("best", "alt") if o.get(r)}
        if not o.get("best"):
            o |= dict(v="none", why="evidence", alt=None)
    if c.get("v") == "found":
        F = [x for x in c["found"] if passed(L, f"cause.{x['key']}")]
        keys = {x["key"] for x in F}
        if c["first"] not in keys:
            c = c | dict(v="none", why="evidence", found=F, first=None, shoulders=None, faster=None)
        elif c["main"] not in keys:
            c = c | dict(found=F, main=c["first"])
    return o, c
