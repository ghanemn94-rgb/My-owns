"""المقطع الممنتج: وين يتغير المشهد، ووين تتجمد الصورة، ووش الضربة اللي انعرضت مرتين.

الإعادة البطيئة مو ضربة جديدة، والصورة المتجمدة مو وقوف منك، والمشهد الثاني ممكن فيه لاعب ثاني.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from ..ingest import frames
from .follow import Person

STILL_S = 0.3           # أقل تجمد نحسبه
SPOT = 0.1              # من طولك: نفس مكان الوقوف. الضربات الحقيقية المختلفة طلعت 0.47 وأكثر
OTHER = 1.15            # فرق لون الملابس (أقصاه 1.41). نفس اللاعب عند ضرباته طلع 1.03 وأقل، والمدرب المرسوم 1.2
SAME = 0.075            # من طولك: متوسط فرق المفاصل. إعادة بطيئة حقيقية طلعت 0.06، وضربتين مختلفتين لنفس اللاعب 0.10 وأكثر


def look(video: Path, fps: float = 15.0) -> dict:
    """{cuts: [ثانية]، still: [[من، إلى]]}"""
    T, D, H, last, hist = [], [], [], None, None
    for t, im in frames(video, fps, 0.0, None):
        s = cv2.resize(im, (96, 54), interpolation=cv2.INTER_AREA)
        g = s.astype(np.int16)
        h = cv2.calcHist([cv2.cvtColor(s, cv2.COLOR_BGR2HSV)], [0, 1], None, [16, 8], [0, 180, 0, 256]).ravel()
        h = np.sqrt(h / h.sum())
        T.append(t)
        D.append(0.0 if last is None else float(np.abs(g - last).mean()))
        H.append(0.0 if hist is None else float(np.linalg.norm(h - hist)))
        last, hist = g, h
    T, D, H = np.array(T), np.array(D), np.array(H)
    if len(T) < 3:
        return dict(cuts=[], still=[])
    cuts = []
    for i in range(1, len(T)):
        near = np.r_[D[max(1, i - 6):i], D[i + 1:i + 7]]
        # قفزة كبيرة في الصورة والألوان مع بعض، وأكبر بكثير من اللي حولها
        if D[i] > 14 and D[i] > 5 * max(float(np.median(near)) if len(near) else 0.0, 0.6) and H[i] > 0.12:
            cuts.append(round(float(T[i]), 3))
    still, a = [], None
    for i in range(1, len(T) + 1):
        if i < len(T) and D[i] < 0.12:
            a = i - 1 if a is None else a
        elif a is not None:
            if T[i - 1] - T[a] >= STILL_S:
                still.append([round(float(T[a]), 3), round(float(T[i - 1]), 3)])
            a = None
    return dict(cuts=cuts, still=still)


def span(cuts: list[float], t: float, end: float) -> tuple[float, float]:
    """المشهد اللي فيه t."""
    E = [0.0, *cuts, end]
    return next(((a, b) for a, b in zip(E, E[1:]) if a <= t < b), (E[-2], end))


def _shape(p: Person, t: float, still: list, scale: float, at: np.ndarray) -> np.ndarray | None:
    """شكل جسمك حول الضربة: مفاصلك من وسط حوضك، مقسومة على طولك. scale: كم مرة أبطأ."""
    clock = lambda x: x - sum(np.clip(x - a, 0, b - a) for a, b in still)       # الوقت بدون التجميد
    c = clock(p.t)
    q = p.kps
    want = clock(np.array([t]))[0] + at * scale
    i = np.array([int(np.abs(c - w).argmin()) for w in want])
    if (np.abs(c[i] - want) > 0.12 * scale).mean() > 0.3:
        return None
    k = q[i][:, 5:, :].copy()
    k[k[..., 2] < 0.4] = np.nan
    s = (k[:, 6:8, :2]).mean(1, keepdims=True)
    h = p.cut(t - 1.5, t + 1.5).tall
    return (k[..., :2] - s) / h if np.isfinite(h) and h >= 40 else None


def same(p: Person, a: float, b: float, still: list) -> float:
    """أقل فرق بين ضربتين مهما اختلفت سرعة العرض. inf إذا ما نقدر نقارن."""
    at, best = np.linspace(-0.45, 0.3, 13), np.inf
    A = _shape(p, a, still, 1.0, at)
    if A is None:
        return best
    for scale in (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0):
        for off in (-0.08, -0.04, 0.0, 0.04, 0.08):
            for x, y, s in ((A, b, scale), (None, a, scale)):
                X = x if x is not None else _shape(p, b, still, 1.0, at)
                Y = _shape(p, y + off * s, still, s, at)
                if X is None or Y is None:
                    continue
                d = np.linalg.norm(X - Y, axis=2)
                if np.isfinite(d).mean() > 0.5:
                    best = min(best, float(np.nanmean(d)))
    return best


def repeats(p: Person, T: list[float], still: list, cuts: list[float], edited: bool = False) -> dict[float, float]:
    """{وقت الإعادة: وقت الأصل}. الأصل هو اللي طلع أول.
    الإعادة لازم يكون قبلها قطع أو تجميد. لاعب يكرر نفس الضربة في تصوير واحد متواصل، هذي ضربات مختلفة.
    وإذا عرفنا إن الفيديو ممنتج (edited) يكفي إنها في نفس النقطة بالضبط: مشهد يذوب في مشهد ما يطلع كقطع.
    بدون هالدليل ما نحذف: اللي يتدرب يكرر ضربته من نفس المكان، وحذف ضربة حقيقية أسوأ من بقاء إعادة."""
    def hip(t: float) -> np.ndarray:
        q = p.cut(t - 0.1, t + 0.1).kps
        return np.nanmedian(q[:, 11:13, :2].mean(1), 0) if len(q) else np.full(2, np.nan)

    def spot(a: float, b: float) -> bool:
        return bool(np.hypot(*(hip(a) - hip(b))) < SPOT * p.cut(a - 1, a + 1).tall)

    out: dict[float, float] = {}
    for i, b in enumerate(sorted(T)):
        for a in sorted(T)[:i]:
            if a not in out and (any(a < c <= b for c in cuts) or any(a < s[1] <= b for s in still) or edited and spot(a, b)) and same(p, a, b, still) < SAME:
                out[b] = a
                break
    return out


def others(D: list, T: np.ndarray, B: np.ndarray, tap: float, times: list[float]) -> list[float]:
    """ضربات ملابس صاحبها غير ملابسك تمامًا: لاعب ثاني أو مدرب مرسوم دخل مكانك بدون قطع. إذا كلها كذا ما نحكم."""
    L = []
    for t, b in zip(T, B):
        d = min(D, key=lambda q: abs(q[0] - t))
        L.append(d[2][int(np.abs(d[1] - b).sum(1).argmin())] if len(d[1]) else np.full(96, np.nan))
    L = np.array(L)
    near = L[(np.abs(T - tap) < 0.5) & np.isfinite(L).all(1)]
    if not len(near):
        return []
    far = np.linalg.norm(L - np.median(near, 0), axis=1)
    out = [t for t in times if np.isfinite(x := far[np.abs(T - t) < 0.5]).any() and np.nanmedian(x) > OTHER]
    return out if len(out) < len(times) else []
