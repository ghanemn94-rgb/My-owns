"""مخطط المهارات: كل محور نسبة من أشياء انقاست فعلًا في ضربات اللاعب، ومعها كم ضربة وراها.

- مو مستوى ولا مقارنة بغيره. المستوى رقم Playtomic بس (padel/coach/level.py).
- محاور التنفيذ: من العلامات اللي انقاست، كم وحدة طلعت سليمة. اللي ما بان ما يدخل في الحساب.
- الهجوم والدفاع: من الضربات اللي عرفنا مكانه فيها، كم مرة اختار ضربة تناسب موقفه (clip/tactics.py). نفس الضربة، سؤال ثاني.
- محور ما وصل الحد الأدنى ما له رقم، ونقول كم باقي.
"""

from __future__ import annotations

import math

from .clip.measure import INDICATORS

MIN_SHOTS = 5       # أقل من كذا ضربة وحدة تقلب النسبة. حد اخترناه حنا، مو من دراسة
MIN_CHECKS = 2      # محور من علامة وحدة ما يمثل الضربة
SURE_SHOTS = 15     # تحتها نكتب (رقم أولي)
LAST = 30           # آخر 30 ضربة لكل محور، عشان الرقم يتغير مع اللاعب

BALANCE = ("moving_back", "one_leg", "off_balance", "no_recovery")
PREP = tuple(k for k, d in INDICATORS.items() if d["phase"] == "prep")
CONTACT = tuple(k for k, d in INDICATORS.items() if d["phase"] == "contact" and k not in BALANCE)
# بترتيب الرسم مع عقارب الساعة من فوق: بانديخا فوق، دفاع يمين، سماش تحت، هجوم يسار (طلب غانم)
AXES: dict[str, dict] = {
    "bandeja": dict(kind="bandeja"), "prep": dict(keys=PREP), "defence": dict(zone=("back",)), "balance": dict(keys=BALANCE),
    "smash": dict(kind="smash"), "contact": dict(keys=CONTACT), "attack": dict(zone=("near", "mid")), "volley": dict(kind="volley"),
}


def rows(A: dict) -> list[dict]:
    """سطر صغير لكل ضربة من clip.json، ينحفظ مع ملخص المقطع. kind فاضي إذا ما تأكدنا من النوع."""
    out = []
    for s in A["shots"]:
        kind, c = s.get("kind") or A["shot"], s.get("choice") or {}
        # الفولي ما نتأكد منه من الحركة لحالها، فنقبله إذا كان عند الشبكة
        near = any(e["key"] == "near_net" and e["says"] == "volley" for e in (s.get("who") or {}).get("signs", []))
        sure = s.get("sure", True) or kind == "volley" and near
        out.append(dict(kind=kind if sure else "", ok=[k for k, x in s["checks"].items() if x["v"] == "ok"], bad=[k for k, x in s["checks"].items() if x["v"] == "issue"],
                        zone=c.get("zone") if sure and s.get("touch") != "unknown" and c.get("v") in ("same", "other", "risky") else None, v=c.get("v")))      # depends: على الحد، فما نحسبها له ولا عليه
    return out


def _axis(key: str, S: list[dict]) -> dict:
    d = AXES[key]
    if "zone" in d:
        hit = [s for s in S if s["zone"] in d["zone"]][-LAST:]
        good, of, worst, kinds = sum(s["v"] != "risky" for s in hit), len(hit), None, MIN_CHECKS
    else:
        use = lambda s, v: [k for k in s[v] if "keys" not in d or k in d["keys"]]
        hit = [s for s in S if ("kind" not in d or s["kind"] == d["kind"]) and (use(s, "ok") or use(s, "bad"))][-LAST:]
        ok, bad = [k for s in hit for k in use(s, "ok")], [k for s in hit for k in use(s, "bad")]
        good, of, kinds = len(ok), len(ok) + len(bad), len({*ok, *bad})
        worst = max(sorted(set(bad)), key=lambda k: (bad.count(k) / (bad.count(k) + ok.count(k)), bad.count(k)), default=None)
        worst = worst and dict(key=worst, bad=bad.count(worst), of=bad.count(worst) + ok.count(worst))
    n = len(hit)
    ready = n >= MIN_SHOTS and kinds >= MIN_CHECKS
    return dict(key=key, choice="zone" in d, pct=round(100 * good / of) if ready else None, good=good, of=of, shots=n, need=max(0, MIN_SHOTS - n), early=ready and n < SURE_SHOTS, worst=worst if ready else None)


def build(shots: list[dict]) -> dict:
    """shots: أسطر rows من الأقدم للأحدث."""
    A = [_axis(k, shots) for k in AXES]
    K = [a for a in A if a["pct"] is not None]
    low = min(K, key=lambda a: a["pct"], default=None)
    return dict(axes=A, ready=len(K), shots=len(shots), low=low["key"] if low and len(K) >= 2 and low["pct"] < max(a["pct"] for a in K) else None)


def shape(K: dict, cx: float = 220, cy: float = 200, r: float = 132) -> dict:
    """إحداثيات الرسم. نوصل بين محورين جنب بعض إذا الثنين لهم رقم، وما نمد خط فوق محور ناقص."""
    n = len(K["axes"])
    at = lambda i, d: (round(cx + d * math.sin(2 * math.pi * i / n), 1), round(cy - d * math.cos(2 * math.pi * i / n), 1))
    P = [dict(a, end=at(i, r), at=at(i, r * a["pct"] / 100) if a["pct"] is not None else None, text=(at(i, r + 44)[0], round(at(i, r + 32)[1] - 4, 1))) for i, a in enumerate(K["axes"])]
    edges = [(p["at"], q["at"]) for p, q in zip(P, P[1:] + P[:1]) if p["at"] and q["at"]]
    return dict(points=P, edges=edges, center=(cx, cy), rings=[dict(v=v, r=r * v / 100) for v in (25, 50, 75, 100)])
