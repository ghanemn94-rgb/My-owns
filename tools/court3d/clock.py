"""البث الأصلي 25 لقطة، وفيه لقطة مكررة كل 6 تقريبًا. نلقى المكرر ونرجع التوقيت الصحيح."""

import numpy as np
from scipy.interpolate import PchipInterpolator


def clock(kps, ball):
    """kps (T,4,17,2)، ball (T,2). يرجع الوقت الحقيقي لكل لقطة (بوحدة لقطة)، وأي لقطة مكررة."""
    T = len(kps)
    med = lambda x, n=9: np.array([np.nanmedian(x[max(0, i - n) : i + n + 1]) for i in range(len(x))])
    d = np.nanmedian(np.linalg.norm(np.diff(kps, axis=0), axis=-1), axis=(1, 2))
    b = np.linalg.norm(np.diff(ball, axis=0), axis=1)
    s = np.zeros(T)
    s[1:] += np.nan_to_num(np.log((d + 0.15) / (med(d) + 0.15)), nan=0)
    r = np.log((b + 0.4) / (med(b) + 0.4))
    s[1:] += 1.6 * np.nan_to_num(np.clip(r, -3, 1), nan=0)
    best = np.full(T, np.inf)
    prev = np.full(T, -1)
    for f in range(1, T):
        if f < 7:
            best[f] = s[f]
        for g, p in ((5, 2.0), (6, 0.0), (7, 1.2)):
            if f - g >= 1 and best[f - g] + s[f] + p < best[f]:
                best[f], prev[f] = best[f - g] + s[f] + p, f - g
    e = T - 7 + int(np.argmin(best[T - 7 :]))
    dup = np.zeros(T, bool)
    while e > 0:
        dup[e] = True
        e = prev[e]
    n = np.cumsum(~dup) - 1
    t = n * 1.2
    t = t + np.mean(np.arange(T) - t)
    return t, dup, s


def even(x, t, dup):
    """نفس الحركة على توقيت متساوي."""
    T = len(x)
    k = ~dup
    u, v = t[k], x[k]
    o = np.full_like(x, np.nan, dtype=float)
    g = np.arange(T)
    flat = v.reshape(len(v), -1)
    O = o.reshape(T, -1)
    for j in range(flat.shape[1]):
        ok = np.isfinite(flat[:, j])
        if ok.sum() > 3:
            O[:, j] = PchipInterpolator(u[ok], flat[ok, j], extrapolate=False)(np.clip(g, u[ok][0], u[ok][-1]))
    # وين البيانات ناقصة تبقى ناقصة
    for j in range(flat.shape[1]):
        ok = np.isfinite(flat[:, j])
        near = np.abs(g[:, None] - u[ok][None]).min(1) if ok.any() else np.full(T, 99)
        O[near > 1.7, j] = np.nan
    return o
