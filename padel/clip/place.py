"""وين كنت في الملعب، ووين الباقين؟ من مقطع قصير، كاميرا ثابتة ورا الملعب وخطوطه باينة.

كاميرات النوادي عدستها واسعة وتقوّس الخطوط. نجرب نعدل التقويس، ونسأل findcourt يلقى الملعب في كل محاولة، وناخذ اللي يثق فيها.
إذا ما وثقنا نرجع None: ما نقول مكان من خطوط مو متأكدين منها.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from .. import config
from ..court import NET, L, W, Court
from ..findcourt import apart, suggest, suggest_bent, trust, trust_bent
from ..ingest import sparse_frames
from ..tracks import I
from .follow import Person

BENDS = (0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5)
AGREE, NEAR_M = 4, 0.5      # كم محاولة لازم تطلع بنفس الملعب، وأبعد فرق بينها بالمتر
SURE = 0.5


def unbend(im: np.ndarray, k1: float) -> np.ndarray:
    """الصورة كأن العدسة ما تقوّس. نفس معادلة Court.undistort."""
    if not k1:
        return im
    h, w = im.shape[:2]
    c = Court(np.eye(3), k1, (w / 2, h / 2), w / 2)
    x, y = np.meshgrid(np.arange(w, dtype=float), np.arange(h, dtype=float))
    p = c.to_px(np.stack([x.ravel(), y.ravel()], 1)).astype(np.float32).reshape(h, w, 2)
    return cv2.remap(im, p[..., 0], p[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def find(im: np.ndarray) -> tuple[Court | None, float]:
    """(الملعب، الثقة) من صورة بدون لاعبين.

    الثقة في محاولة وحدة تتغير كثير من صورة لصورة. اللي نصدقه: محاولات بتقويس مختلف تطلع كلها بنفس الملعب.
    """
    if config.COURT_AI:
        from .. import courtai
        c, conf = courtai.find(im)
        return (c if conf >= courtai.SURE else None), conf
    h, w = im.shape[:2]
    wrap = lambda c, k: Court(c.H, k, (w / 2, h / 2), w / 2)
    c, conf = suggest(im)
    if c is not None and conf >= 0.8:           # عدسة عادية
        return wrap(c, 0.0), conf
    R = suggest_bent(im)                        # عدسة واسعة: نلقى التقويس مع الملعب
    if trust_bent(R) >= SURE:
        return R[0]["court"], trust_bent(R)
    C = []
    for k in BENDS:
        c, _, d = (*suggest(unbend(im, k), debug=True), None)[:3]
        if c is not None and d:
            C.append((wrap(c, k), trust(d["sup"], float(d["c"][0]), None), float(d["c"][0])))
    return _agree(C)


def _agree(C: list[tuple[Court, float, float]]) -> tuple[Court | None, float]:
    """نصدق إذا محاولات مختلفة طلعت بنفس الملعب."""
    if len(C) < AGREE:
        return None, 0.0
    A = np.array([[apart(a[0], b[0]) for b in C] for a in C])
    A = np.where(np.isfinite(A), A, 99.0) < NEAR_M
    n = (A & A.T).sum(1)
    i = max((i for i in range(len(C)) if n[i] == n.max()), key=lambda i: (C[i][1], -C[i][2]))
    group = [c for c, ok in zip(C, A[i] & A[:, i]) if ok]
    conf = max(c[1] for c in group)
    return (max(group, key=lambda c: c[1])[0], round(conf, 3)) if n[i] >= AGREE and conf >= SURE else (None, round(conf * n[i] / len(C), 3))


def still(video: Path, a: float, b: float, n: int = 21) -> np.ndarray | None:
    """الملعب بدون لاعبين."""
    ts = np.linspace(a + 0.03 * (b - a), b - 0.03 * (b - a), n).tolist()
    F = [f for _, f in sparse_frames(video, ts)]
    return np.median(np.stack(F), 0).astype(np.uint8) if len(F) >= 5 else None


def court_of(video: Path, a: float, b: float, n: int = 21) -> tuple[Court | None, float]:
    """الملعب في المشهد من a إلى b. None إذا ما وثقنا."""
    bg = still(video, a, b, n)
    return find(bg) if bg is not None else (None, 0.0)


def _spots(court: Court, B: np.ndarray, far_side: bool) -> np.ndarray:
    """مكان رجول كل شخص بالمتر، وأنت دايم في النص اللي تحت (y أكبر من 10)."""
    m = court.to_m(np.stack([(B[:, 0] + B[:, 2]) / 2, B[:, 3]], 1)) if len(B) else np.zeros((0, 2))
    return np.array([W, L]) - m if far_side else m


def where(court: Court, D: list, T: np.ndarray, me: np.ndarray, p: Person, t: float, net: str) -> dict:
    """T وme: وقت صندوقك ومكانه، وp مفاصلك (المكان من كعوبك، أدق من الصندوق). يرجع مكانك ومكان الباقين قبل الضربة وعندها، وكم تحركت لورا.

    now: لحظة القرار (قبل الضربة بشوي)، عشان ما نحكم بشيء ما كنت تعرفه.
    """
    far_side = net == "down"
    if net in ("left", "right"):
        return dict(v="unknown", why="side")
    q = p.cut(t - 1.3, t + 0.1)
    A = q.kps[:, [I["left_ankle"], I["right_ankle"]]] if len(q.t) else np.zeros((0, 2, 3))
    ok = (A[..., 2] > 0.4).all(1)
    if ok.sum() < 5 or not np.isfinite(q.tall):
        return dict(v="unknown", why="feet")
    foot = np.c_[A[ok, :, 0].mean(1), A[ok, :, 1].max(1) + 0.04 * q.tall]        # الكعب أعلى من الأرض بشوي
    path, when = _spots(court, np.c_[foot, foot], far_side), q.t[ok] - t
    at = lambda a, b: np.median(path[(when >= a) & (when <= b)], 0) if ((when >= a) & (when <= b)).sum() >= 2 else np.full(2, np.nan)
    hit, now, before = at(-0.3, -0.04), at(-0.6, -0.3), at(-1.25, -1.0)        # قبل النطة
    if not np.isfinite(hit).all() or not (-0.8 < hit[0] < W + 0.8 and NET - 0.3 < hit[1] < L + 0.8):
        return dict(v="unknown", why="feet")
    others: list[list[list[float]]] = []
    for s, B, _ in D:
        if t - 0.65 <= s <= t - 0.25 and len(B):
            k = int(np.abs(T - s).argmin())
            mine = int(np.abs(B - me[k]).sum(1).argmin()) if abs(T[k] - s) < 0.02 else -1
            m = _spots(court, B, far_side)
            others.append([q.tolist() for j, q in enumerate(m) if j != mine and -0.5 < q[0] < W + 0.5 and -0.5 < q[1] < L + 0.5])
    mate, op = _groups(others)
    r = lambda q: [round(float(v), 1) for v in q]
    return dict(v="ok", why="", hit=r(hit), now=r(now) if np.isfinite(now).all() else None, back=round(float(hit[1] - before[1]), 1) if np.isfinite(before).all() else None,
                late=round(float(hit[1] - now[1]), 1) if np.isfinite(now).all() else None, mate=r(mate[0]) if mate else None, rivals=[r(q) for q in op])


def _groups(F: list) -> tuple[list, list]:
    """الناس عبر اللقطات: خويك في نصك، والخصمين في النص الثاني. اللي ما يبقى في نص اللقطات ما نحسبه."""
    out = []
    for near, most in ((True, 1), (False, 2)):
        G: list[list] = []
        for f in F:
            for q in f:
                if (q[1] > NET) != near:
                    continue
                g = min(G, key=lambda g: np.hypot(*(np.median(g, 0) - q)), default=None)
                if g is not None and np.hypot(*(np.median(g, 0) - q)) < 1.2:
                    g.append(q)
                else:
                    G.append([q])
        G = sorted((g for g in G if len(g) >= max(2, 0.5 * len(F))), key=len, reverse=True)[:most]
        out.append([np.median(g, 0) for g in G])
    return out[0], out[1]
