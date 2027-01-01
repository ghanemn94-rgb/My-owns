"""أرقام ملف اللاعب، في عرضين منفصلين (طلب غانم: الضربات شيء، واللعب في الملعب شيء).

1. جودة الضربات (strokes): كل محور ضربة، ونسبتها من العلامات اللي انقاست وطلعت سليمة. التجهيز ولحظة الضربة والتوازن تفصيل تحت الضربة، مو محاور جنبها.
2. اللعب في الملعب (play): خريطة حرارية لمكانه، والهجوم والدفاع: هل اختار ضربة تناسب موقفه (clip/tactics.py)، وكيف نفذها.

- مو مستوى ولا مقارنة بغيره. المستوى رقم Playtomic بس (padel/coach/level.py).
- اللي ما وصل الحد الأدنى ما له رقم، ونقول كم باقي.
"""

from __future__ import annotations

import math

import numpy as np

from .clip.basic import CHECKS
from .clip.measure import INDICATORS
from .clip.tactics import BACK
from .court import NET

MIN_SHOTS = 5       # أقل من كذا ضربة وحدة تقلب النسبة. حد اخترناه حنا، مو من دراسة
MIN_CHECKS = 2      # نسبة ضربة من علامة وحدة ما تمثلها
SURE_SHOTS = 15     # تحتها نكتب (رقم أولي)
LAST = 30           # آخر 30 ضربة لكل رقم، عشان يتغير مع اللاعب
MATCHES = 5         # الخريطة من آخر 5 مباريات

BALANCE = ("moving_back", "one_leg", "off_balance", "no_recovery")
USES = {k: d["shots"] for k, d in INDICATORS.items()} | {k: s for k, (s, _) in CHECKS.items()}        # العلامة: لأي ضربة
_part = {k: "balance" if k in BALANCE else d["phase"] for k, d in INDICATORS.items()} | {k: part for k, (_, part) in CHECKS.items()}
PARTS = {p: tuple(k for k, x in _part.items() if x == p) for p in ("prep", "contact", "balance")}
# مع عقارب الساعة من فوق. اللي نقيسها جنب بعض عشان يتصل الرسم، وبعدها اللي ما نقدر نقيسها
STROKES = ("bandeja", "smash", "volley", "forehand", "backhand", "serve", "lob", "glass", "vibora")
BLIND = ("lob", "glass")        # ما نتعرف عليها للحين: تحتاج مسار الكرة ونطتها على الأرض والزجاج
AREAS = ("attack", "defence")


def rows(A: dict) -> list[dict]:
    """سطر صغير لكل ضربة من clip.json، ينحفظ مع ملخص المقطع. kind فاضي إذا ما تأكدنا من النوع، وat مكانه بالمتر (الشبكة عند 10، وآخر ملعبه 20)."""
    out = []
    for s in A["shots"]:
        kind, c, p = s.get("kind") or A["shot"], s.get("choice") or {}, s.get("place") or {}
        # الفولي ما نتأكد منه من الحركة لحالها، فنقبله إذا كان عند الشبكة
        near = any(e["key"] == "near_net" and e["says"] == "volley" for e in (s.get("who") or {}).get("signs", []))
        sure, hit, checks = s.get("sure", True) or kind == "volley" and near, s.get("touch") != "unknown", s["checks"]
        if x := s.get("basic"):         # إرسال أو فورهاند أو باكهاند
            kind, sure, checks = x["kind"], x["sure"], x["checks"]
        out.append(dict(kind=kind if sure else "", ok=[k for k, x in checks.items() if x["v"] == "ok"], bad=[k for k, x in checks.items() if x["v"] == "issue"],
                        v=c["v"] if sure and hit and c.get("v") in ("same", "other", "risky") else None, at=p["hit"] if hit and p.get("v") == "ok" else None))      # depends: على الحد، فما نحسبها له ولا عليه
    return out


def _quality(S: list[dict], keys=None, checks: int = MIN_CHECKS) -> dict:
    """كم علامة سليمة من اللي انقاست. keys: جزء من الضربة بس."""
    use = lambda s, v: [k for k in s[v] if keys is None or k in keys]
    S = [s for s in S if use(s, "ok") or use(s, "bad")][-LAST:]
    ok, bad = [k for s in S for k in use(s, "ok")], [k for s in S for k in use(s, "bad")]
    worst = max(sorted(set(bad)), key=lambda k: (bad.count(k) / (bad.count(k) + ok.count(k)), bad.count(k)), default=None)
    r = _number(len(ok), len(ok) + len(bad), len(S), len({*ok, *bad}) >= checks)
    return r | dict(worst=dict(key=worst, bad=bad.count(worst), of=bad.count(worst) + ok.count(worst)) if worst and r["pct"] is not None else None)


def _number(good: int, of: int, n: int, enough: bool = True) -> dict:
    ready = n >= MIN_SHOTS and enough
    return dict(pct=round(100 * good / of) if ready else None, good=good, of=of, shots=n, need=max(0, MIN_SHOTS - n), early=ready and n < SURE_SHOTS)


def strokes(S: list[dict]) -> dict:
    """S: أسطر rows من الأقدم للأحدث."""
    A = []
    for k in STROKES:
        mine = [s for s in S if s["kind"] == k]
        parts = [dict(key=p, **_quality(mine, keys, 1)) for p, keys in PARTS.items() if any(k in USES[x] for x in keys)]
        A.append(dict(key=k, **_quality(mine), parts=parts, blind=k in BLIND, seen=len(mine)))
    K = [a for a in A if a["pct"] is not None]
    low = min(K, key=lambda a: a["pct"], default=None)
    return dict(axes=A, ready=len(K), low=low["key"] if low and len(K) >= 2 and low["pct"] < max(a["pct"] for a in K) else None)


def play(S: list[dict], matches: list[dict]) -> dict:
    """matches: [{heat: خريطة 10×10 من تقرير المباراة أو فاضي, zones: {net_pct, mid_pct, back_pct}}] من الأقدم للأحدث.

    الخريطة من وقوفه في المباريات. إذا ما عنده مباراة، من أماكن ضرباته في المقاطع، ونقول وش هي."""
    M = [m for m in matches if m["heat"]][-MATCHES:]
    spots = [s["at"] for s in S if s["at"]][-LAST:]
    heat, src = [], None
    if M:
        heat, src = np.mean([m["heat"] for m in M], 0), "match"
    elif len(spots) >= MIN_SHOTS:
        heat, src = np.histogram2d([p[1] - NET for p in spots], [p[0] for p in spots], bins=(10, 10), range=((0, 10), (0, 10)))[0], "clip"
    if src:
        heat = (heat / max(float(np.max(heat)), 1e-9)).round(3).tolist()
    Z = [m["zones"] for m in M if len(m["zones"]) == 3]
    back = lambda s: s["at"][1] - NET > BACK
    area = dict(attack=[s for s in S if s["at"] and not back(s)], defence=[s for s in S if s["at"] and back(s)])
    out = []
    for k in AREAS:
        c = [s for s in area[k] if s["v"]][-LAST:]
        out.append(dict(key=k, choice=_number(sum(s["v"] != "risky" for s in c), len(c), len(c)), doing=_quality(area[k])))
    return dict(heat=heat, src=src, matches=len(M), spots=[[round(p[0], 1), round(p[1] - NET, 1)] for p in spots] if src == "clip" else [], n=len(spots), need=max(0, MIN_SHOTS - len(spots)),
                zones={k: round(float(np.mean([z[k] for z in Z]))) for k in ("net_pct", "mid_pct", "back_pct")} if Z else {}, areas=out)


def shape(K: dict, cx: float = 220, cy: float = 200, r: float = 132) -> dict:
    """إحداثيات الرسم. نوصل بين محورين جنب بعض إذا الثنين لهم رقم، وما نمد خط فوق محور ناقص."""
    n = len(K["axes"])
    at = lambda i, d: (round(cx + d * math.sin(2 * math.pi * i / n), 1), round(cy - d * math.cos(2 * math.pi * i / n), 1))
    P = [dict(a, end=at(i, r), at=at(i, r * a["pct"] / 100) if a["pct"] is not None else None, text=(at(i, r + 44)[0], round(at(i, r + 32)[1] - 4, 1))) for i, a in enumerate(K["axes"])]
    edges = [(p["at"], q["at"]) for p, q in zip(P, P[1:] + P[:1]) if p["at"] and q["at"]]
    return dict(points=P, edges=edges, center=(cx, cy), rings=[dict(v=v, r=r * v / 100) for v in (25, 50, 75, 100)])
