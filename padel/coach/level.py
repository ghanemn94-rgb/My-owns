"""المستوى من 0 إلى 7 كنطاق مع ثقة. الكود يحسبه من المعايير، والوزن والعمر ما يدخلون.

المقياس نفس مدى Playtomic: من 0 إلى 7، والهواة لين 5.5، و6 إلى 7 للمحترفين (عرض مدربي Playtomic الرسمي، 2026-12).
رقمنا تقدير من فيديو، مو رقم Playtomic: رقمهم يطلع من نتايج المباريات التنافسية.

جداول التحويل تحت من تقديرنا (ما لقينا أرقام منشورة لكل مستوى هواة)، ونعايرها بلاعبين معروف مستواهم.
"""

from __future__ import annotations

import numpy as np

QUALITY = ([1, 2, 3, 4, 5], [1.5, 2.5, 3.5, 5.0, 6.5])
ERRORS = ([0.03, 0.05, 0.08, 0.12, 0.18, 0.25], [6.5, 5.5, 4.5, 3.5, 2.5, 1.5])      # أخطاء مباشرة لكل ضربة
CHOICES = ([0.04, 0.08, 0.15, 0.25, 0.35, 0.5], [6.5, 5.5, 4.5, 3.5, 2.5, 1.5])      # قرارات كان لها حل أفضل
AXES = {"consistency": ("الثبات", 0.25), "decision": ("القرار", 0.20), "glass": ("الزجاج", 0.15), "net": ("الشبكة", 0.15),
        "overhead": ("فوق الراس", 0.15), "lob": ("اللوب", 0.10)}
MIN_SHOTS = 25
AMATEUR = 5.5       # فوقه للمحترفين في مقياس Playtomic، وما نعطيه من فيديو


def estimate(analysis: dict, T: dict | None) -> dict:
    if T is None:
        return dict(ok=False, why="المستوى يحتاج المحلل الذكي، وهو مو مشغّل في هذا التقرير.", axes=[])
    if analysis["grade"] == "D":
        return dict(ok=False, why="المقطع قصير وما يكفي لتحديد مستوى.", axes=[])
    if T["sure"] < MIN_SHOTS:
        return dict(ok=False, why="عدد الضربات الواضحة قليل وما يكفي لتحديد مستوى.", axes=[])
    q = lambda g, n: float(np.interp(T["groups"][g]["quality"], *QUALITY)) if T["groups"].get(g, {}).get("n", 0) >= n else None
    v: dict[str, float | None] = dict(glass=q("glass", 4), overhead=q("overhead", 4), lob=q("lob", 3), net=q("volley", 4))
    if T["known"] >= 10:
        v["consistency"] = float(np.interp(len(T["my_unforced"]) / max(T["shots"], 1), *ERRORS))
    v["decision"] = float(np.interp(sum(map(len, T["better"].values())) / T["sure"], *CHOICES))
    have = {k: x for k, x in v.items() if x is not None}
    axes = [dict(key=k, name=n, value=round(have[k], 1) if k in have else None) for k, (n, _) in AXES.items()]
    if len(have) < 3:
        return dict(ok=False, why="ما شفنا أنواع ضربات كافية لتحديد مستوى.", axes=axes)
    w = np.array([AXES[k][1] for k in have])
    mid = float(np.average(list(have.values()), weights=w))
    half = 0.25 + 0.5 * (1 - w.sum()) + 0.25 * float(np.sqrt(MIN_SHOTS / T["sure"])) + {"A": 0.0, "B": 0.1}.get(analysis["grade"], 0.25)
    r = lambda x: np.floor(2 * x + 0.5).item() / 2       # لأقرب نص مستوى. النطاق دايم أوسع من نص، فما ينطبق طرفيه
    conf = int(round(100 * float(np.clip(1.05 - 0.6 * half, 0.3, 0.85)) / 5) * 5)
    return dict(ok=True, low=min(AMATEUR - 0.5, max(0.0, r(mid - half))), high=min(AMATEUR, r(mid + half)), mid=round(min(mid, AMATEUR), 2), confidence=conf, axes=axes,
                note="تقدير أولي. يصير أدق لما نعايره بمباريات لاعبين معروف مستواهم.")
