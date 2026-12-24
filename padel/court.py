"""هندسة الملعب: تحويل الصورة إلى أمتار، واقتراح تلقائي للخطوط.

الإحداثيات: x من 0 إلى 10 (يسار ← يمين من جهة الكاميرا)، y من 0 (الجدار البعيد) إلى 20 (القريب). الشبكة عند y=10.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from scipy.optimize import minimize

W, L, NET = 10.0, 20.0, 10.0
SERVICE = 6.95  # بُعد خط الإرسال عن الشبكة

# النقاط اللي يقدر المستخدم يحددها على الصورة
POINTS: dict[str, tuple[float, float]] = {
    "far_left": (0, 0), "far_right": (W, 0), "near_right": (W, L), "near_left": (0, L),
    "net_left": (0, NET), "net_right": (W, NET),
    "far_service_left": (0, NET - SERVICE), "far_service_mid": (W / 2, NET - SERVICE), "far_service_right": (W, NET - SERVICE),
    "near_service_left": (0, NET + SERVICE), "near_service_mid": (W / 2, NET + SERVICE), "near_service_right": (W, NET + SERVICE),
}
POINT_LABELS = {
    "far_left": "الزاوية البعيدة يسار", "far_right": "الزاوية البعيدة يمين",
    "near_right": "الزاوية القريبة يمين", "near_left": "الزاوية القريبة يسار",
    "net_left": "أسفل الشبكة يسار", "net_right": "أسفل الشبكة يمين",
    "far_service_left": "خط الإرسال البعيد يسار", "far_service_mid": "خط الإرسال البعيد بالنص", "far_service_right": "خط الإرسال البعيد يمين",
    "near_service_left": "خط الإرسال القريب يسار", "near_service_mid": "خط الإرسال القريب بالنص", "near_service_right": "خط الإرسال القريب يمين",
}
LINES = [
    ((0, NET - SERVICE), (W, NET - SERVICE)), ((0, NET + SERVICE), (W, NET + SERVICE)),
    ((W / 2, NET - SERVICE), (W / 2, NET + SERVICE)),
]
EDGES = [((0, 0), (W, 0)), ((0, L), (W, L)), ((0, 0), (0, L)), ((W, 0), (W, L)), ((0, NET), (W, NET))]


@dataclass
class Court:
    """H يحول من بكسل إلى متر. k1 تشوه العدسة الواسعة حول center بوحدة نصف العرض."""

    H: np.ndarray
    k1: float = 0.0
    center: tuple[float, float] = (0.0, 0.0)
    scale: float = 1.0
    error_m: float | None = None

    def undistort(self, px: np.ndarray) -> np.ndarray:
        p = (np.asarray(px, float) - self.center) / self.scale
        r2 = (p**2).sum(-1, keepdims=True)
        return p * (1 + self.k1 * r2) * self.scale + self.center

    def to_m(self, px: np.ndarray) -> np.ndarray:
        p = self.undistort(np.atleast_2d(px)) if self.k1 else np.atleast_2d(np.asarray(px, float))
        q = np.c_[p.reshape(-1, 2), np.ones(p.size // 2)] @ self.H.T
        return (q[:, :2] / q[:, 2:]).reshape(p.shape)

    def to_px(self, m: np.ndarray) -> np.ndarray:
        m = np.atleast_2d(np.asarray(m, float))
        q = np.c_[m, np.ones(len(m))] @ np.linalg.inv(self.H).T
        u = q[:, :2] / q[:, 2:]
        if not self.k1:
            return u
        d = (u - self.center) / self.scale
        p = d.copy()
        for _ in range(12):
            p = d / (1 + self.k1 * (p**2).sum(-1, keepdims=True))
        return p * self.scale + self.center

    def as_dict(self) -> dict:
        return dict(H=self.H.tolist(), k1=self.k1, center=list(self.center), scale=self.scale, error_m=self.error_m)

    @classmethod
    def from_dict(cls, d: dict) -> "Court":
        return cls(np.array(d["H"], float), d.get("k1", 0.0), tuple(d.get("center", (0, 0))), d.get("scale", 1.0), d.get("error_m"))


def fit(points_px: dict[str, tuple[float, float]], size: tuple[int, int]) -> Court:
    """من 4 نقاط أو أكثر. مع 7 نقاط أو أكثر نقدّر تشوه العدسة بعد."""
    names = [n for n in points_px if n in POINTS]
    if len(names) < 4:
        raise ValueError("نحتاج 4 نقاط على الأقل")
    px = np.array([points_px[n] for n in names], float)
    m = np.array([POINTS[n] for n in names], float)
    flat = lambda q: np.linalg.svd(q - q.mean(0), compute_uv=False)
    if flat(m)[1] < 1.0 or flat(px)[1] < 0.02 * size[0]:
        raise ValueError("النقاط على خط واحد. اختر نقاط متباعدة")
    center, scale = (size[0] / 2, size[1] / 2), size[0] / 2

    def solve(k1: float) -> tuple[Court, float]:
        c = Court(np.eye(3), k1, center, scale)
        H, _ = cv2.findHomography(c.undistort(px), m, 0)
        if H is None:
            raise ValueError("النقاط ما تكوّن ملعب صحيح")
        c.H = H
        e = float(np.sqrt(((c.to_m(px) - m) ** 2).sum(-1).mean()))
        return c, e

    best, err = solve(0.0)
    if len(names) >= 7:
        for k in np.linspace(-0.3, 0.3, 61):
            c, e = solve(float(k))
            if e < err * 0.7:
                best, err = c, e
    best.error_m = round(err, 3) if len(names) > 4 else None
    corners = best.to_m(np.array([[size[0] / 2, size[1] * 0.6]]))
    if not np.isfinite(corners).all():
        raise ValueError("النقاط ما تكوّن ملعب صحيح")
    return best


def _line_mask(img: np.ndarray) -> np.ndarray:
    """خطوط فاتحة رفيعة على أرضية أغمق."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    hat = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, np.ones((11, 11), np.uint8))
    sat = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 1]
    m = ((hat > max(18, np.percentile(hat, 93))) & (sat < 130)).astype(np.uint8) * 255
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = [i for i in range(1, n) if max(st[i, 2], st[i, 3]) > img.shape[1] * 0.03]
    return np.isin(lab, keep).astype(np.uint8) * 255


def _samples(lines, step=0.12) -> np.ndarray:
    out = []
    for (a, b) in lines:
        a, b = np.array(a, float), np.array(b, float)
        out.append(a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / step)))[:, None])
    return np.concatenate(out)


def suggest(img: np.ndarray) -> tuple[Court | None, float]:
    """يقترح الملعب من لقطة خلفية. يرجع (الملعب، ثقة 0–1). المستخدم يأكد أو يعدل."""
    h0, w0 = img.shape[:2]
    s = 640 / w0
    im = cv2.resize(img, (640, int(h0 * s)))
    h, w = im.shape[:2]
    mask = _line_mask(im)
    if mask.sum() == 0:
        return None, 0.0
    dt = np.minimum(cv2.distanceTransform(255 - mask, cv2.DIST_L2, 5), 14.0)
    pts = _samples(LINES)
    # بعد نهاية خطوط الإرسال لازم ما يكون فيه خط، وإلا طابقنا جزء من الملعب بس
    beyond = _samples([((a, y), (b, y)) for y in (NET - SERVICE, NET + SERVICE) for a, b in ((-1.6, -0.5), (W + 0.5, W + 1.6))])
    n_in = len(pts)
    pts = np.concatenate([pts, beyond])
    src = np.array([POINTS[k] for k in ("far_service_left", "far_service_right", "near_service_right", "near_service_left")], np.float32)

    def cost(c: np.ndarray) -> float:
        H = cv2.getPerspectiveTransform(src, c.reshape(4, 2).astype(np.float32))
        q = np.c_[pts, np.ones(len(pts))] @ H.T
        if (q[:, 2] <= 1e-6).any():
            return 14.0
        p = q[:, :2] / q[:, 2:]
        ok = (p[:, 0] >= 0) & (p[:, 0] < w - 1) & (p[:, 1] >= 0) & (p[:, 1] < h - 1)
        d = np.full(len(p), 14.0)
        d[ok] = cv2.remap(dt, p[ok, 0].astype(np.float32), p[ok, 1].astype(np.float32), cv2.INTER_LINEAR).ravel()
        out = ok[n_in:]
        extra = np.maximum(0.0, 4.0 - d[n_in:][out]).sum() / len(beyond) if out.any() else 0.0
        return float(d[:n_in].mean() + 2.0 * extra)

    seeds = []
    for y1 in np.linspace(0.18, 0.55, 12):
        for y2 in np.linspace(y1 + 0.15, 0.98, 10):
            for w1 in (0.22, 0.3, 0.38, 0.46, 0.55):
                for r in (1.4, 1.8, 2.3, 2.9):
                    if w1 * r > 1.5:
                        continue
                    for cx in (0.44, 0.5, 0.56):
                        a, b = w1 / 2, w1 * r / 2
                        c = np.array([cx - a, y1, cx + a, y1, cx + b, y2, cx - b, y2]) * np.tile([w, h], 4)
                        seeds.append((cost(c), c))
    seeds.sort(key=lambda t: t[0])
    best = (99.0, None)
    for _, c in seeds[:6]:
        r = minimize(cost, c, method="Nelder-Mead", options=dict(maxiter=700, xatol=0.2, fatol=0.004,
                     initial_simplex=np.vstack([c, c + np.eye(8) * 10])))
        if r.fun < best[0]:
            best = (float(r.fun), r.x)
    if best[1] is None:
        return None, 0.0
    q = best[1].reshape(4, 2)
    if not cv2.isContourConvex(q.astype(np.float32)) or q[0, 1] >= q[3, 1] or q[0, 0] >= q[1, 0]:
        return None, 0.0
    H = cv2.getPerspectiveTransform((q / s).astype(np.float32), src)
    return Court(H, 0.0, (w0 / 2, h0 / 2), w0 / 2), float(np.clip(1 - best[0] / 5, 0, 1))


def draw(img: np.ndarray, court: Court, color=(80, 220, 255), thickness: int = 2) -> np.ndarray:
    out = img.copy()
    for a, b in LINES + EDGES:
        p = court.to_px(_samples([(a, b)], 0.5))
        cv2.polylines(out, [np.clip(p, -1e4, 1e4).round().astype(np.int32)], False, color, thickness, cv2.LINE_AA)
    return out
