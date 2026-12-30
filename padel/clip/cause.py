"""وش السبب؟ نفرق بين اللي بان وقت الضربة (العرض) واللي صار قبله (السبب).

الترتيب: الموقف، ثم حركتك، ثم اختيارك، والتنفيذ آخر شيء. تصحيح الكتوف ما ينقال أول إذا كان مكانك من الكرة هو اللي خرّب الضربة.
كل سبب معه وقته ودليله، ومعه وش غيره ممكن. وما نجبر غلط: إذا ما فيه دليل نرجع none.
"""

from __future__ import annotations

from .options import FAMILY, ZONE
from .steps import LEAN, WIDE

DRILL = {"no_stop": "gkb.d.volley.split", "late_racket": "gkb.d.volley.chain", "one_reach": "gkb.d.volley.split", "choice": "gkb.d.volley.split"}
CUE = {"no_stop": "split", "late_racket": "racket", "one_reach": "small", "choice": "side", "no_time": "leave"}
SHOULDERS = ("not_side_on", "chest_open", "no_free_hand", "wide_contact")
BODY = ("off_balance", "one_leg", "low_elbow", "low_contact", "above_head", "late_racket", *SHOULDERS)


def find(kind: str, f: dict, m: dict, o: dict, checks: dict) -> dict:
    """{v: found|none|unknown, main, first, symptoms, found: [{key, t, sure, facts}], maybe, faster, earlier, shoulders, cue, drill, after}"""
    if f["v"] != "ok" or m["v"] != "ok" or o["v"] == "unknown":
        return dict(v="unknown", why=f["why"] or m["why"] or o["why"])
    F, S = [], []
    own = FAMILY.get(kind)
    mine = o["all"].get(own) if own else None
    lean, reach = abs(m["lean"]) >= LEAN * 0.9, m["wide"] >= WIDE
    z = ZONE.get(own or "")
    off = bool(z and not (z[0] - 0.05 <= m["foot"] <= z[1] + 0.05))        # الكرة برا مكانها المريح من رجولك
    if lean:
        S.append("lean")
    if off:
        S.append("across" if m["foot"] < z[0] else "wide")
    S += [k for k, c in checks.items() if c["v"] == "issue" and k in BODY and k != "late_racket"]
    if o["v"] == "none":
        F.append(dict(key="no_time", t=f["t0"], sure="medium"))
    if m["stop"] == "no" and m.get("split") != "yes":
        F.append(dict(key="no_stop", t=f["t0"], sure="high" if m["speed"] >= 1.8 else "medium"))
    if m["late"] == "yes":
        F.append(dict(key="late_racket", t=m["up"], sure="medium"))
    if m["planted"] is not None and reach and (lean or off):
        F.append(dict(key="one_reach", t=m["planted"], sure="medium"))
    if own and mine and mine["ease"] != "easy" and o["best"] not in (None, own) and o["all"][o["best"]]["ease"] == "easy" and (off or lean):
        F.append(dict(key="choice", t=f["t"], sure="medium"))
    if not F or not S and not any(x["key"] in ("choice", "no_time") for x in F):
        return dict(v="none", why="", found=F, symptoms=S, faster=None, earlier=None, shoulders=None)
    keys = [x["key"] for x in F]
    first = next(k for k in ("no_time", "no_stop", "late_racket", "one_reach", "choice") if k in keys)
    main = "choice" if "choice" in keys else "one_reach" if "one_reach" in keys else first
    best = o["all"].get(o["best"] or "", {})
    # أسرع؟ لو أسهل خيار يكفيه خطوات هادية، فالسرعة مو المشكلة
    faster = "no" if best.get("ease") == "easy" else "yes" if best.get("ease") == "hurry" else "cannot"
    maybe = ["plan"] + ["read"] * ("choice" in keys) + ["camera"]
    return dict(v="found", why="", main=main, first=first, found=F, symptoms=S, maybe=maybe, faster=faster, earlier="yes" if {"no_stop", "late_racket"} & set(keys) else "no",
                shoulders="no" if off or lean else "unknown", cue="ease" if first == "no_stop" and m.get("split") != "no" else CUE[first], drill=DRILL.get(first), after=[k for k in S if k in checks])
