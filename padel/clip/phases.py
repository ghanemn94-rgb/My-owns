"""مراحل الضربة من حركة الجسم: متى تحركت، ومتى جهزت، ومتى ثنيت ركبك، ومتى سرّعت يدك، ومتى خلصت ورجعت.

المرحلة اللي ما بانت ما تطلع. الحدود هنا نسب من سرعتك أنت، مو أرقام ثابتة لكل الناس.
"""

from __future__ import annotations

import numpy as np

from ..shots import _angle
from ..tracks import I
from .follow import Person
from .moment import hand_speed

ORDER = ("ready", "move", "prepare", "load", "swing", "contact", "finish", "recover")
STEP = 0.45             # طول/ث لوسط جسمك. أقل منها وقوف


def split(p: Person, t: float, hand: str) -> dict[str, list[float]]:
    """{المرحلة: [من، إلى]} بالثواني."""
    q = p.cut(t - 1.6, t + 1.6)
    h = q.tall
    if len(q.t) < 12 or not np.isfinite(h) or h < 40:
        return {}
    out: dict[str, list[float]] = {}
    v = np.nan_to_num(hand_speed(q, hand), nan=0.0)
    near = np.abs(q.t - t) < 0.2
    top = float(v[near].max()) if near.any() else 0.0
    if top <= 0:
        return {}
    i = int(np.abs(q.t - t).argmin())
    a = i
    while a > 0 and q.t[i] - q.t[a] < 0.45 and v[a - 1:a + 1].max() > 0.4 * top:
        a -= 1
    b = i
    while b < len(v) - 1 and q.t[b] - q.t[i] < 0.7 and v[b:b + 2].max() > 0.3 * top:
        b += 1
    a = min(a, i - 1) if i else 0
    out["swing"], out["contact"], out["finish"] = [q.t[a], t], [t, t], [t, q.t[b]]
    # أخفض نقطة لركبك قبل ما تسرّع يدك
    legs = [[I[f"{s}_{n}"] for n in ("hip", "knee", "ankle")] for s in ("left", "right")]
    m = (q.t > t - 0.9) & (q.t <= q.t[a]) & (q.kps[:, sum(legs, []), 2] > 0.5).all(1)
    start = q.t[a]
    if m.sum() >= 4:
        k = np.array([min(_angle(*(x[j, :2] for j in L)) for L in legs) for x in q.kps[m]])
        j = int(k.argmin())
        if k[j] < 155 and q.t[m][j] < q.t[a]:
            start = q.t[m][j]
            out["load"] = [start, q.t[a]]
    # رفعة يد المضرب اللي بقت لين الضربة
    S = [I["left_shoulder"], I["right_shoulder"], I["left_hip"], I["right_hip"]]
    up = q.kps[:, I[f"{hand}_wrist"], 1] < q.kps[:, S, 1].mean(1)
    j = int(np.abs(q.t - q.t[a]).argmin())
    while j > 0 and up[j - 1]:
        j -= 1
    if q.t[j] < start - 0.05:
        out["prepare"] = [q.t[j], start]
    # حركة وسط الجسم
    mid = q.kps[:, [I["left_hip"], I["right_hip"]], :2].mean(1)
    n = max(1, int(round(0.2 * q.fps)))
    sp = np.full(len(q.t), np.nan)
    sp[n:-n] = np.linalg.norm(mid[2 * n:] - mid[:-2 * n], axis=1) / (q.t[2 * n:] - q.t[:-2 * n]) / h if len(q.t) > 2 * n else np.nan
    go = np.nan_to_num(sp) > STEP
    before, after = go & (q.t < t - 0.15), go & (q.t > q.t[b])
    if before.any():
        x = float(q.t[before][0])
        if x - q.t[0] > 0.25:
            out["ready"] = [float(q.t[0]), x]
        out["move"] = [x, float(q.t[before][-1])]
    if after.any():
        out["recover"] = [float(q.t[after][0]), float(q.t[after][-1])]
    return {k: [round(float(x), 3) for x in out[k]] for k in ORDER if k in out}
