"""نبرة وحدة من أول الكلام لآخره.

النموذج يسجل كل فقرة لحالها، فممكن وحدة تطلع أنزل أو أعلى من اللي قبلها. هنا نقيس النغمة، ونختار التسجيلات المتقاربة، ونقرّب الباقي.
يشتغل في التطبيق وفي بيئة الاستوديو، وما يحتاج غير numpy وscipy.
"""

from __future__ import annotations

import numpy as np
from scipy.signal import firwin2, oaconvolve, resample_poly

OFF = 1.2                   # نصف درجة موسيقية: أبعد من كذا ونعيد التسجيل
BEND = 0.045                # أكثر شي نغيره في النغمة، وفوقه يبان
LOUD = 0.09                 # علو واحد لكل الفقرات
ROOM = 62.0                 # الهدوء اللي ورا الكلام: أوطى منه بكذا ديسيبل
BANDS = np.array([120, 200, 320, 500, 800, 1250, 2000, 3200, 5000, 8000, 12000])


def notes(x: np.ndarray, rate: int = 48000) -> np.ndarray:
    """نغمة الصوت بالهرتز كل 10 ملي ثانية. nan وين ما فيه نغمة."""
    y = resample_poly(x, 1, rate // 24000)
    h, w = 240, 960
    e = np.sqrt((y[: len(y) // h * h].reshape(-1, h) ** 2).mean(1))
    out = np.full(len(e), np.nan)
    if not e.any():
        return out
    k, win, low = np.arange(75, 320), np.hanning(w), 0.15 * np.percentile(e, 95)
    for i in np.flatnonzero(e[: max(0, len(e) - 4)] >= low):
        c = np.fft.irfft(np.abs(np.fft.rfft(y[i * h: i * h + w] * win, 2048)) ** 2)[:480]
        j = k[c[k].argmax()]
        if c[j] > 0.5 * c[0]:
            out[i] = 24000 / j
    return out


def pitch(x: np.ndarray, rate: int = 48000) -> float:
    n = notes(x, rate)
    return float(np.nanmedian(n)) if np.isfinite(n).any() else float("nan")


def apart(a: float, b: float) -> float:
    """الفرق بين نغمتين بأنصاف الدرجات. اللي ما انقاست ما تأثر."""
    return float(np.nan_to_num(abs(12 * np.log2(a / b))))


def choose(takes: list[list[tuple[float, float]]]) -> tuple[list[int], float]:
    """takes: لكل فقرة تسجيلاتها، وكل تسجيل (غلط النطق، نغمته). يرجع أحسن تسجيل لكل فقرة: واضح وقريب من نغمة الباقي، ومعه النغمة المشتركة."""
    f = [p for t in takes for _, p in t if np.isfinite(p)]
    aim = float(np.median(f)) if f else float("nan")
    for _ in range(3):
        best = [min(range(len(t)), key=lambda i: t[i][0] + apart(t[i][1], aim)) for t in takes]
        f = [t[i][1] for t, i in zip(takes, best) if np.isfinite(t[i][1])]
        aim = float(np.median(f)) if f else aim
    return best, aim


def bend(X: list[np.ndarray], rate: int = 48000) -> list[float]:
    """كم نرفع أو ننزل كل فقرة عشان نغمتها تصير وحدة."""
    f = np.array([pitch(x, rate) for x in X])
    if not np.isfinite(f).any():
        return [1.0] * len(X)
    aim = float(np.exp(np.nanmean(np.log(f))))
    return [float(np.clip(aim / p, 1 - BEND, 1 + BEND)) if np.isfinite(p) else 1.0 for p in f]


def even(x: np.ndarray) -> np.ndarray:
    e = np.abs(x)
    return np.clip(x * (LOUD / np.sqrt((x[e > 0.02 * e.max()] ** 2).mean())), -0.98, 0.98).astype(np.float32) if e.any() else x


def _color(x: np.ndarray, rate: int) -> np.ndarray:
    n = 4096
    F = np.abs(np.array([np.fft.rfft(x[i: i + n] * np.hanning(n)) for i in range(0, max(1, len(x) - n), n // 2)])) ** 2
    e = F.sum(1)
    m, f = F[e > 0.03 * np.percentile(e, 95)].mean(0), np.fft.rfftfreq(n, 1 / rate)
    d = np.array([10 * np.log10(m[(f >= c / 1.3) & (f < c * 1.3)].mean() + 1e-12) for c in BANDS])
    return d - d.mean()


def match(X: list[np.ndarray], rate: int = 48000) -> list[np.ndarray]:
    """لون الصوت وعلوه يصيرون واحد في كل الفقرات."""
    X = [np.pad(x, (0, max(0, 4097 - len(x)))) for x in X]
    if len(X) > 1 and all(x.any() for x in X):
        L = np.array([_color(x, rate) for x in X])
        for i, l in enumerate(L):
            g = np.clip(0.6 * (L.mean(0) - l), -3, 3)
            X[i] = oaconvolve(X[i], firwin2(1025, np.r_[0, BANDS, rate / 2], 10 ** (np.r_[g[0], g, g[-1]] / 20), fs=rate), "same")
    return [even(x) for x in X]


def room(x: np.ndarray, rate: int) -> np.ndarray:
    """هدوء غرفة خفيف وثابت ورا الكلام كله، بدل ما الصوت ينقطع بين الجمل ويرجع."""
    n = np.fft.rfft(np.random.default_rng(1).normal(size=len(x)))
    n = np.fft.irfft(n / np.maximum(np.fft.rfftfreq(len(x), 1 / rate), 60) ** 0.5, len(x))
    return (x + n / n.std() * LOUD * 10 ** (-ROOM / 20)).astype(np.float32)
