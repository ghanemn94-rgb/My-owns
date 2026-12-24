"""تقييم التصوير وتحديد الفئة A–D. كل فيديو مقبول، والفئة تحدد وش نقدر نقيس."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from .court import Court, suggest
from .ingest import Info, sparse_frames

GRADES = {
    "A": dict(name="ممتاز", gives="كل شيء: التمركز، المسافات، الضربات، التكتيك، والمستوى.", missing=""),
    "B": dict(name="جيد", gives="التكنيك والنقاط وتمركز تقريبي.", missing="المسافات تقريبية، لأن الكاميرا مو خلف الملعب."),
    "C": dict(name="محدود", gives="تكنيك ضرباتك وأخطاؤك.", missing="التمركز والمسافات، لأن الكاميرا تتحرك أو الملعب مو كامل."),
    "D": dict(name="مقطع قصير", gives="ملاحظات على التكنيك.", missing="المستوى وأرقام المباراة، لأن الوقت قصير."),
}
MIN_MATCH_S = 180


def _shift(a: np.ndarray, b: np.ndarray, orb, bf) -> tuple[float, float]:
    """(تحرك الخلفية نسبة من العرض، نسبة النقاط المتطابقة)."""
    ka, da = orb.detectAndCompute(a, None)
    kb, db = orb.detectAndCompute(b, None)
    if da is None or db is None or len(ka) < 20 or len(kb) < 20:
        return 0.0, 0.0
    m = bf.match(da, db)
    if len(m) < 12:
        return 1.0, 0.0
    p = np.float32([ka[x.queryIdx].pt for x in m])
    q = np.float32([kb[x.trainIdx].pt for x in m])
    H, inl = cv2.estimateAffinePartial2D(p, q, ransacReprojThreshold=3)
    if H is None:
        return 1.0, 0.0
    h, w = a.shape[:2]
    c = np.float32([[0, 0, 1], [w, 0, 1], [w, h, 1], [0, h, 1]])
    return float(np.median(np.linalg.norm(c @ H.T - c[:, :2], axis=1)) / w), float(inl.mean())


def inspect(video: Path, info: Info, n: int = 24) -> dict:
    ts = np.linspace(info.duration * 0.04, info.duration * 0.96, n).tolist()
    fr = sparse_frames(video, ts)
    if not fr:
        raise ValueError("الفيديو ما فيه لقطات مقروءة")
    s = 640 / fr[0][1].shape[1]
    small = [cv2.cvtColor(cv2.resize(f, None, fx=s, fy=s), cv2.COLOR_BGR2GRAY) for _, f in fr]
    orb, bf = cv2.ORB_create(600), cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    ref = small[len(small) // 2]
    sh = np.array([_shift(ref, g, orb, bf) for i, g in enumerate(small) if i != len(small) // 2] or [(0.0, 1.0)])
    moved = (sh[:, 0] > 0.012) | (sh[:, 1] < 0.2)
    bright = float(np.mean([g.mean() for g in small]))
    sharp = float(np.median([cv2.Laplacian(g, cv2.CV_64F).var() for g in small]))
    # خلفية بدون لاعبين تسهل قراءة الخطوط
    stack = np.stack([cv2.resize(f, None, fx=s, fy=s) for _, f in fr[:: max(1, len(fr) // 15)]])
    fixed = bool(moved.mean() < 0.15)
    bg = np.median(stack, axis=0).astype(np.uint8) if fixed else cv2.resize(fr[len(fr) // 2][1], None, fx=s, fy=s)
    court, conf = suggest(bg)
    if court is not None:
        S = np.diag([s, s, 1.0])
        court = Court(court.H @ S, 0.0, (fr[0][1].shape[1] / 2, fr[0][1].shape[0] / 2), fr[0][1].shape[1] / 2)
    notes = []
    if bright < 55:
        notes.append("الإضاءة ضعيفة، فممكن نفوّت ضربات في الجهة البعيدة.")
    if sharp < 25:
        notes.append("الصورة مو واضحة. نظف العدسة وثبت الفوكس المرة الجاية.")
    if info.height > info.width:
        notes.append("الفيديو بالطول. صوّر بالعرض عشان يطلع الملعب كامل.")
    if info.fps < 25:
        notes.append("عدد اللقطات قليل. صوّر على 30 أو 60 لقطة بالثانية.")
    if not info.has_audio:
        notes.append("ما فيه صوت، والصوت يساعدنا نحدد وقت كل ضربة.")
    return dict(fixed=fixed, moved_pct=round(float(100 * moved.mean()), 1), brightness=round(bright, 1), sharpness=round(sharp, 1),
                court=court.as_dict() if court else None, court_conf=round(conf, 2), notes=notes, size=[fr[0][1].shape[1], fr[0][1].shape[0]])


def grade(duration: float, fixed: bool, court: Court | None, size: tuple[int, int]) -> str:
    if duration < MIN_MATCH_S:
        return "D"
    if not fixed or court is None:
        return "C"
    c = court.to_px(np.array([[0, 0], [10, 0], [10, 20], [0, 20], [0, 16.95], [10, 16.95]], float))
    w, h = size
    behind = abs(c[1, 1] - c[0, 1]) < 0.06 * h and abs(c[5, 1] - c[4, 1]) < 0.10 * h and c[4, 1] > c[0, 1]
    vis = np.mean([(-0.03 * w <= x <= 1.03 * w) and (-0.03 * h <= y <= 1.03 * h) for x, y in c[[0, 1, 4, 5]]])
    return "A" if behind and vis == 1 else "B"
