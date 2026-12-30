"""مكتبة حركات المدرب: وصف كل حركة ومصدرها ورخصتها، وفحص يمسك الحركة المكسورة.

الملفات نفسها (GLB) برا المستودع. هنا الوصف بس (library.json)، ونفس الشكل في supabase/migrations/20261230170000_motion_library.sql.
حركة مرسومة بالكود ما تنكتب أبدًا إنها ملتقطة من لاعب، وما فيه حركة «راجعها مدرب» بدون اسم المدرب.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

MADE = ("procedural", "video_pose", "marker_mocap")
# حدود الفحص، من اختيارنا وليست قياس من مدرب: تمسك العيب الواضح للعين بس
SLIDE, SINK, JUMP = 0.03, 0.03, 0.12      # القدم المثبتة تتحرك، القدم تحت الأرض، قفزة مفصل بين لقطتين على 60 لقطة. كلها أمتار
KNEE = (60, 180)


def library() -> dict:
    return json.loads((Path(__file__).parent / "library.json").read_text(encoding="utf-8"))


def missing(lib: dict | None = None) -> dict[str, int]:
    """كم حركة باقي لكل ضربة عشان نوصل الهدف."""
    lib = lib or library()
    have = [a["shot"] for a in lib["assets"]]
    return {k: max(0, n - have.count(k)) for k, n in lib["target"].items()}


def honest(a: dict) -> list[str]:
    """أخطاء وصف الحركة. فاضي يعني سليم."""
    out = []
    if a["made_by"] not in MADE:
        out.append("ما نعرف كيف انصنعت")
    if a["made_by"] != "procedural" and not a.get("source_url") and a["source"] != "own recording":
        out.append("حركة من لاعب بدون مصدر")
    if a["coach_status"] != "pending" and not a.get("coach"):
        out.append("موافقة مدرب بدون اسم")
    if not a.get("licence"):
        out.append("بدون رخصة")
    if a.get("contact_s") is not None and not 0 <= a["contact_s"] <= a["duration_s"]:
        out.append("لحظة الضربة برا الحركة")
    return out


def defects(joints: dict[str, np.ndarray], down: dict[str, np.ndarray], racket: np.ndarray | None = None, ball: np.ndarray | None = None, contact: int | None = None, fps: float = 60) -> dict[str, str]:
    """يفحص حركة قبل الرسم. joints: مكان كل مفصل بالمتر (لقطات، 3) والارتفاع z. down: هل القدم مثبتة في كل لقطة.

    الأسماء: foot.L foot.R knee.L knee.R hip.L hip.R. racket وball لو فيه ضربة. يرجع العيب وسببه.
    """
    bad = {}
    for s in "LR":
        foot, d = joints[f"foot.{s}"], np.asarray(down[f"foot.{s}"], bool)
        i = 0
        while i < len(d):
            j = i
            while j < len(d) and d[j]:
                j += 1
            if j - i > 1:
                far = float(np.linalg.norm(foot[i:j, :2] - foot[i, :2], axis=1).max())
                if far > SLIDE:
                    bad[f"slide.{s}"] = f"القدم تنزلق {far * 100:.0f} سم وهي مثبتة"
            i = max(j, i + 1)
        if foot[:, 2].min() < -SINK:
            bad[f"floor.{s}"] = "القدم تحت الأرض"
        a, b = joints[f"hip.{s}"] - joints[f"knee.{s}"], foot - joints[f"knee.{s}"]
        k = np.degrees(np.arccos(np.clip((a * b).sum(1) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-9), -1, 1)))
        if k.min() < KNEE[0]:
            bad[f"knee.{s}"] = f"الركبة تنثني {k.min():.0f} درجة"
    for n, x in joints.items():
        step = float(np.linalg.norm(np.diff(x, axis=0), axis=1).max()) * fps / 60
        if step > JUMP:
            bad[f"jump.{n}"] = f"المفصل يقفز {step * 100:.0f} سم بين لقطتين"
    if racket is not None and ball is not None and contact is not None:
        far = float(np.linalg.norm(racket[contact] - ball[contact]))
        if far > 0.05:
            bad["contact"] = f"المضرب بعيد عن الكرة {far * 100:.0f} سم وقت الضربة"
    return bad
