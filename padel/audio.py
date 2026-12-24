"""أصوات الضربات. ما نعتمد عليها لحالها لأن الملاعب المجاورة تطلع نفس الصوت."""

from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d, percentile_filter
from scipy.signal import stft

SR = 22050


def onsets(x: np.ndarray, sr: int = SR, k: float = 3.0) -> tuple[np.ndarray, np.ndarray]:
    """(الأوقات، القوة). طقة قصيرة عريضة النطاق فوق ضجيج المكان."""
    if len(x) < sr:
        return np.zeros(0), np.zeros(0)
    hop = 256
    ts, fl = [], []
    chunk, pad = sr * 120, sr
    for a in range(0, len(x), chunk):
        s0 = max(0, a - pad)
        f, t, Z = stft(x[s0:a + chunk + pad], sr, nperseg=1024, noverlap=1024 - hop, boundary=None, padded=False)
        if Z.shape[1] < 3:
            continue
        M = np.log1p(200 * np.abs(Z[(f > 900) & (f < 9000)]))
        d = np.maximum(0, M[:, 2:] - M[:, :-2]).mean(0)
        tt = t[1:-1] + s0 / sr
        m = (tt >= a / sr) & (tt < (a + chunk) / sr)
        ts.append(tt[m])
        fl.append(d[m])
    if not ts:
        return np.zeros(0), np.zeros(0)
    t, d = np.concatenate(ts), np.concatenate(fl)
    n = max(3, int(4 * sr / hop))
    base = percentile_filter(d, 50, size=n)
    spread = percentile_filter(np.abs(d - base), 50, size=n) * 1.48 + 1e-4
    z = (d - base) / spread
    pk = (d == maximum_filter1d(d, max(3, int(0.12 * sr / hop)))) & (z > k) & (d > 0.02)
    return t[pk], z[pk]


def claps(t: np.ndarray, count: int = 5) -> list[float]:
    """بداية كل مجموعة تصفيقات متساوية الفواصل (0.25 إلى 1.2 ثانية)، حتى لو بينها أصوات ثانية."""
    t = np.sort(np.asarray(t, float))
    out: list[float] = []
    for i, a in enumerate(t):
        if out and a - out[-1] < 8:
            continue
        for b in t[i + 1:]:
            g = b - a
            if g < 0.25:
                continue
            if g > 1.2:
                break
            if all(np.abs(t - (a + g * k)).min() < 0.10 * g + 0.02 * k for k in range(2, count)):
                out.append(float(a))
                break
    return out
