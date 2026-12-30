"""نتبع شخص واحد: اللي ضغط على نفسه. نكشف كل الناس أول، ثم نربط صناديقه قدام وورا، ثم نرسم مفاصله هو بس."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from ..ingest import frames
from ..players import Vision, _iou
from ..tracks import I, body_height_px, fill_gaps

DET_FPS = 10.0
BASE_FPS = 15.0         # المقطع كله
FAST_FPS = 60.0         # حول الضربة
TORSO = 0.30            # الجذع من الكتف للورك، نسبة من الطول
LOST_S = 1.5            # بعدها ما نرجع نلقطه إلا بلون ملابس مطابق


@dataclass
class Person:
    """مفاصل شخص واحد. NaN يعني ما شفناه."""

    t: np.ndarray       # (T,)
    kps: np.ndarray     # (T,17,3)

    @property
    def fps(self) -> float:
        return float(1 / np.median(np.diff(self.t))) if len(self.t) > 1 else 0.0

    @property
    def tall(self) -> float:
        """طولك بالبكسل. إذا رجولك برا الصورة نقدّره من الجذع بس."""
        if not len(self.t):
            return float("nan")
        see = lambda *n: (self.kps[:, [I[x] for x in n], 2] > 0.4).all(1)
        h = body_height_px(self.kps)
        body = see("left_shoulder", "right_shoulder", "left_hip", "right_hip")
        legs = body & see("left_knee", "right_knee", "left_ankle", "right_ankle")
        if legs.sum() >= 0.3 * max(body.sum(), 1) and legs.any():
            return float(np.nanmedian(h[legs]))
        if not body.any():
            return float("nan")
        K = self.kps[body, :, :2]
        d = lambda a, b: np.linalg.norm(K[:, I[a]] - K[:, I[b]], axis=1)
        return float(np.nanmedian(d("left_shoulder", "left_hip") + d("right_shoulder", "right_hip")) / 2 / TORSO)

    def cut(self, a: float, b: float) -> "Person":
        m = (self.t >= a) & (self.t <= b)
        return Person(self.t[m], self.kps[m])

    def save(self, path: Path) -> None:
        np.savez_compressed(path, t=self.t, kps=self.kps.astype(np.float32))

    @classmethod
    def load(cls, path: Path) -> "Person":
        d = np.load(path)
        return cls(d["t"].astype(float), d["kps"].astype(float))


def _look(im: np.ndarray, b: np.ndarray) -> np.ndarray:
    """لون الملابس من وسط الصندوق."""
    x0, y0, x1, y1 = b
    w, h = x1 - x0, y1 - y0
    H, W = im.shape[:2]
    a = im[int(np.clip(y0 + 0.2 * h, 0, H - 1)):int(np.clip(y0 + 0.55 * h, 1, H)), int(np.clip(x0 + 0.3 * w, 0, W - 1)):int(np.clip(x0 + 0.7 * w, 1, W))]
    if a.size < 60:
        return np.full(96, np.nan)
    v = cv2.calcHist([cv2.cvtColor(a, cv2.COLOR_BGR2HSV)], [0, 1, 2], None, [8, 4, 3], [0, 180, 0, 256, 0, 256]).ravel()
    return np.sqrt(v / v.sum())


def people(video: Path, vis: Vision, t0: float, t1: float, tick: Callable[[float], None] = lambda p: None) -> list[tuple[float, np.ndarray, np.ndarray]]:
    """[(الوقت، الصناديق، ألوانها)]"""
    out = []
    for t, im in frames(video, DET_FPS, t0, t1):
        b = vis.detect(im)
        out.append((t, b, np.array([_look(im, q) for q in b]).reshape(len(b), 96)))
        tick((t - t0) / max(t1 - t0, 1e-3))
    return out


def _size(b: np.ndarray) -> float:
    return float(b[3] - b[1])


def _match(rest: list[tuple[np.ndarray, float]], B: np.ndarray, t: float) -> dict[int, tuple[int, float]]:
    """{رقم الصندوق: (رقم الشخص من rest، كم يبعد عنه)}. كل واحد مع أقرب واحد له، الأقرب أول."""
    P = []
    for k, (q, s) in enumerate(rest):
        for j, b in enumerate(B):
            far = float(np.linalg.norm((b[:2] + b[2:] - q[:2] - q[2:]) / 2)) / max(_size(q), 1)
            if far < 0.35 + 2.5 * min(abs(t - s), LOST_S) and abs(np.log(max(_size(b), 1) / max(_size(q), 1))) < 0.5:
                P.append((far, j, k))
    out: dict[int, tuple[int, float]] = {}
    for far, j, k in sorted(P):
        if j not in out and all(k != q for q, _ in out.values()):
            out[j] = (k, far)
    return out


def _late(rest: list, found: set[int], t: float) -> list:
    """اللي ما لقيناهم في هاللقطة نتذكر مكانهم شوي."""
    return [r for k, r in enumerate(rest) if k not in found and abs(t - r[1]) <= LOST_S]


def _walk(D: list, i0: int, j0: int, step: int, tall: float = np.inf) -> dict[int, tuple[np.ndarray, bool]]:
    """نمشي من لقطة الضغطة. يرجع {اللقطة: (الصندوق، متأكدين)}."""
    last, ref, seen = D[i0][1][j0], D[i0][2][j0], D[i0][0]
    full = _size(last)              # طولك آخر مرة كنت كامل في الصورة، نقيس فيه كم تحركت
    out = {i0: (last, True)}
    # الباقين نتبعهم بعد: اللي كان باين معك في نفس اللقطة مستحيل يكون أنت لما تطلع من الصورة
    rest = [(b, D[i0][0]) for j, b in enumerate(D[i0][1]) if j != j0]
    i = i0 + step
    while 0 <= i < len(D):
        t, B, C = D[i]
        gap = abs(t - seen)
        taken = _match(rest, B, t)
        cut = lambda b: b[3] > 0.985 * tall            # رجوله تحت الصورة، فطول صندوقه مو طوله
        score = []
        for j, (b, c) in enumerate(zip(B, C)):
            far = float(np.linalg.norm((b[:2] + b[2:] - last[:2] - last[2:]) / 2)) / max(full if cut(last) else _size(last), 1)
            look = float(np.linalg.norm(c - ref)) if np.isfinite(c).all() and np.isfinite(ref).all() else 0.7
            size = abs(np.log(max(_size(b), 1) / max(_size(last), 1)))
            # الشخص ما يقطع أكثر من طوله ونص تقريبًا في نص ثانية
            if cut(b) or cut(last):
                size *= 0.4
            ok = not (j in taken and taken[j][1] < far) and far < 0.35 + 2.5 * min(gap, LOST_S) and size < 0.5 and (gap <= LOST_S or look < 0.45)
            score.append(far + 0.8 * look + 0.5 * size - 0.6 * _iou(b, last) if ok else np.inf)
        if score and np.isfinite(min(score)):
            o = np.argsort(score)
            sure = len(o) < 2 or score[o[1]] - score[o[0]] > 0.15
            last, seen = B[o[0]], t
            full = full if cut(last) else _size(last)
            out[i] = (last, sure)
            rest = [(b, t) for j, b in enumerate(B) if j != o[0]] + _late(rest, {k for j, (k, _) in taken.items() if j != o[0]}, t)
        else:
            rest = [(B[j], t) for j in taken] + _late(rest, {k for k, _ in taken.values()}, t)
        i += step
    return out


def follow(D: list, tap: dict, size: tuple[int, int]) -> tuple[np.ndarray, np.ndarray, float] | None:
    """tap: {t,x,y} نسبة من الصورة. يرجع (أوقات، صناديق، نسبة اللقطات اللي ممكن نكون خلطنا فيها) أو None."""
    if not D:
        return None
    p = np.array([tap["x"] * size[0], tap["y"] * size[1]])
    order = np.argsort([abs(d[0] - tap["t"]) for d in D])
    for i in order[:4]:         # لو ما كشفناه في نفس اللقطة نجرب اللي جنبها
        B = D[i][1]
        if not len(B):
            continue
        pad = 0.12 * (B[:, 3] - B[:, 1])
        inside = (p[0] >= B[:, 0] - pad) & (p[0] <= B[:, 2] + pad) & (p[1] >= B[:, 1] - pad) & (p[1] <= B[:, 3] + pad)
        if inside.any():
            c = np.linalg.norm((B[:, :2] + B[:, 2:]) / 2 - p, axis=1) / (B[:, 3] - B[:, 1])
            j = int(np.argmin(np.where(inside, c, np.inf)))
            got = _walk(D, int(i), j, 1, size[1]) | _walk(D, int(i), j, -1, size[1])
            ks = sorted(got)
            return np.array([D[k][0] for k in ks]), np.array([got[k][0] for k in ks]), float(np.mean([not got[k][1] for k in ks]))
    return None


def follow_all(D: list, tap: dict, size: tuple[int, int], cuts: list[float]) -> tuple[np.ndarray, np.ndarray, float, list] | None:
    """نفس follow، بس المقطع الممنتج نبدأ فيه من جديد مع كل مشهد: نكمل عليك إذا ملابسك نفسها، وإلا نترك المشهد.
    الرابع: المشاهد اللي ما لقيناك فيها."""
    if not cuts:
        got = follow(D, tap, size)
        return None if got is None else (*got, [])
    E = [-1.0, *cuts, np.inf]
    parts = [[d for d in D if a <= d[0] < b - 0.02] for a, b in zip(E, E[1:])]
    home = next((i for i, (a, b) in enumerate(zip(E, E[1:])) if a <= tap["t"] < b), 0)
    first = follow(parts[home], tap, size)
    if first is None:
        return None
    C = []
    for t, B, L in parts[home]:         # لون ملابسك من مشهدك
        k = np.abs(first[0] - t).argmin()
        if abs(first[0][k] - t) < 1e-6 and len(B):
            j = int(np.abs(B - first[1][k]).sum(1).argmin())
            if np.isfinite(L[j]).all():
                C.append(L[j])
    ref = np.median(C, 0) if C else None
    out, lost = [first], []
    for i, P in enumerate(parts):
        if i == home or not P:
            continue
        best, times = None, 0
        for t, B, L in P if ref is not None else []:
            d = np.where(np.isfinite(L).all(1), np.linalg.norm(L - ref, axis=1), np.inf) if len(L) else np.zeros(0)
            if not len(d) or d.min() > 0.62:
                continue
            o = np.argsort(d)
            clear = d[o[1]] - d[o[0]] if len(o) > 1 else 0.2        # الإضاءة تغيّر اللون بين المشاهد: نقبل فرق أكبر إذا الباقين أبعد بكثير
            if clear <= (0.1 if d[o[0]] <= 0.45 else 0.3):
                continue
            times += 1
            if (best is None or d[o[0]] < best[0]):
                b = B[o[0]]
                best = (d[o[0]], dict(t=t, x=float((b[0] + b[2]) / 2 / size[0]), y=float((b[1] + b[3]) / 2 / size[1])))
        # لقطة وحدة تشبهك ممكن تكون لغيرك. نبي الشبه يتكرر في عُشر المشهد على الأقل
        got = follow(P, best[1], size) if best and times >= max(2, 0.1 * len(P)) else None
        if got is None:
            lost.append([round(float(P[0][0]), 2), round(float(P[-1][0]), 2)])
        else:
            out.append(got)
    o = np.argsort(np.concatenate([g[0] for g in out]))
    return np.concatenate([g[0] for g in out])[o], np.concatenate([g[1] for g in out])[o], float(np.average([g[2] for g in out], weights=[len(g[0]) for g in out])), lost


def poses(video: Path, vis: Vision, T: np.ndarray, B: np.ndarray, a: float, b: float, fps: float, tick: Callable[[float], None] = lambda p: None) -> Person:
    """مفاصله بين a وb. الصندوق بين كشفين نقدّره، وإذا اختفى أكثر من نص ثانية نتركه فاضي."""
    ts, K = [], []
    for t, im in frames(video, fps, a, b):
        ts.append(t)
        k = np.full((17, 3), np.nan)
        if np.abs(T - t).min() <= 0.5:
            q = np.array([np.interp(t, T, B[:, c]) for c in range(4)])
            pad = 0.08 * (q[3] - q[1])
            k = vis.pose(im, (q + [-pad, -pad, pad, pad])[None])[0]
            if (k[:, 2] > 0.3).sum() < 8:
                k = np.full((17, 3), np.nan)
        K.append(k)
        tick((t - a) / max(b - a, 1e-3))
    if not ts:
        return Person(np.zeros(0), np.zeros((0, 17, 3)))
    K = np.array(K)
    K[..., :2] = fill_gaps(K[..., :2], max(1, int(fps * 0.15)))
    return Person(np.array(ts), K)


def merge(base: Person, fast: list[Person]) -> Person:
    """المقطع كله على مهل، وحول الضربات بكل اللقطات."""
    t, k = base.t, base.kps
    for f in fast:
        if len(f.t):
            m = (t < f.t[0]) | (t > f.t[-1])
            t, k = np.r_[t[m], f.t], np.concatenate([k[m], f.kps])
    o = np.argsort(t)
    return Person(t[o], k[o])
