"""من حركة المعصم إلى أوقات ضربات وسرعة سوينق تقديرية."""

from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d

from .base import Reading


def jolts(r: Reading, k: float = 6.0, gap: float = 0.15) -> tuple[np.ndarray, np.ndarray]:
    """الصدمات القصيرة: لمس الكرة أو تصفيقة. (الأوقات، القوة)."""
    a = np.linalg.norm(r.acc, axis=1)
    d = np.abs(np.diff(a, prepend=a[:1]))
    s = 1.48 * np.median(np.abs(d - np.median(d))) + 1e-3
    n = max(3, int(round(2 * gap * r.hz)) | 1)
    pk = (d == maximum_filter1d(d, n)) & (d > k * s) & (d > 0.6)
    return r.t[pk], d[pk]


def detect(r: Reading, min_rot: float = 6.0) -> dict[str, np.ndarray]:
    """ضربة = صدمة وسط دوران سريع للمعصم. التصفيق صدمة بدون دوران."""
    w = np.linalg.norm(r.gyro, axis=1)
    near = maximum_filter1d(w, max(3, int(round(0.3 * r.hz)) | 1))
    t, p = jolts(r)
    rot = near[np.clip(np.searchsorted(r.t, t), 0, len(w) - 1)] if len(t) else np.zeros(0)
    m = rot > min_rot
    t, p, rot = t[m], p[m], rot[m]
    keep: list[int] = []
    for i in np.argsort(-p):       # ما فيه ضربتين لنفس اللاعب بأقل من 0.7 ثانية
        if all(abs(t[i] - t[j]) > 0.7 for j in keep):
            keep.append(int(i))
    keep.sort()
    return dict(t=t[keep], rot=rot[keep], power=p[keep])
