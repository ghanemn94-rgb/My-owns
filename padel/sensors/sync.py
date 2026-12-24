"""مزامنة الساعة مع الفيديو: التصفيقات تعطي الفرق، وأصوات الضربات تأكده وتصحح انحراف الساعتين."""

from __future__ import annotations

import numpy as np

from ..audio import claps


def _near(q: np.ndarray, ref: np.ndarray) -> np.ndarray:
    if len(ref) == 0:
        return np.full(len(q), np.inf)
    j = np.clip(np.searchsorted(ref, q), 1, max(1, len(ref) - 1))
    return np.minimum(np.abs(q - ref[np.minimum(j, len(ref) - 1)]), np.abs(q - ref[j - 1]))


def fit(jolt_t: np.ndarray, stroke_t: np.ndarray, sound_t: np.ndarray, duration: float) -> dict:
    """وقت الفيديو = a × وقت الساعة + b. يرجع {a, b, match, how} أو يرفض إذا ما فيه تطابق واضح."""
    sound = np.sort(sound_t)
    cand = [(v - w, "claps") for v in claps(sound) for w in claps(jolt_t)]
    if len(stroke_t) >= 15 and len(sound) >= 15:       # بدون تصفيق: كل الفروق الممكنة
        lo, hi = -float(stroke_t[-1]), duration
        h, e = np.histogram((sound[None] - stroke_t[:, None]).ravel(), bins=np.arange(lo, hi, 0.05))
        h = np.convolve(h, [1, 1, 1], "same")
        cand += [(float(e[i] + 0.025), "hits") for i in np.argsort(-h)[:5]]
    if not cand:
        raise ValueError("ما لقينا الخمس تصفيقات في الصوت أو في الساعة، وعدد الضربات قليل للمطابقة.")

    def score(b: float, a: float = 1.0) -> tuple[float, float]:
        q = a * stroke_t + b
        q = q[(q >= 0) & (q <= duration)]
        if len(q) < 5:
            return 0.0, 0.0
        chance = float(np.mean([(_near(q + s, sound) < 0.08).mean() for s in (-3.1, -2.3, -1.7, 1.3, 2.1, 2.9)]))
        m = float((_near(q, sound) < 0.08).mean())
        return m, (m - chance) / (1 - chance + 1e-6)

    fine = [(score(b + d)[1], b + d, how) for b, how in cand for d in np.arange(-0.12, 0.121, 0.02)]
    best = max(fine)
    a, b = 1.0, best[1]
    for tol in (0.15, 0.08, 0.06):      # انحراف الساعتين: كسور من الثانية في الساعة
        q = a * stroke_t + b
        m = (_near(q, sound) < tol) & (q >= 0) & (q <= duration)
        if m.sum() < 12 or np.ptp(stroke_t[m]) < 240:
            break
        ref = sound[np.abs(sound[None] - q[m][:, None]).argmin(1)]
        A = np.polyfit(stroke_t[m], ref, 1)
        if abs(A[0] - 1) > 5e-4:
            break
        a, b = float(A[0]), float(A[1])
    m, rel = score(b, a)
    by_claps = best[2] == "claps"
    if rel < (0.2 if by_claps else 0.35):
        raise ValueError("ما قدرنا نطابق الساعة مع الفيديو. تأكد إن الملف لنفس المباراة، وصفّق 5 مرات قدام الكاميرا المرة الجاية.")
    return dict(a=a, b=round(b, 3), match=round(m, 2), how=best[2])
