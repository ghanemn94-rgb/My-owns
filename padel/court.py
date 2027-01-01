"""هندسة الملعب: تحويل الصورة إلى أمتار. الاقتراح التلقائي في findcourt.py.

الإحداثيات: x من 0 إلى 10 (يسار ← يمين من جهة الكاميرا)، y من 0 (الجدار البعيد) إلى 20 (القريب). الشبكة عند y=10.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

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
        R = np.linalg.norm(d, axis=-1, keepdims=True)
        r = R / (1 + np.abs(self.k1) * R**2) ** (1 / 3)
        for _ in range(25):         # نيوتن على r + k1 r³ = R. التكرار البسيط ما كان يوصل عند أطراف الصورة
            r = r - (r + self.k1 * r**3 - R) / np.maximum(1 + 3 * self.k1 * r**2, 0.05)
        return d * np.where(R > 1e-12, r / np.maximum(R, 1e-12), 1.0) * self.scale + self.center

    def as_dict(self) -> dict:
        return dict(H=self.H.tolist(), k1=self.k1, center=list(self.center), scale=self.scale, error_m=self.error_m)

    @classmethod
    def from_dict(cls, d: dict) -> "Court":
        return cls(np.array(d["H"], float), d.get("k1", 0.0), tuple(d.get("center", (0, 0))), d.get("scale", 1.0), d.get("error_m"))


def fit(points_px: dict[str, tuple[float, float]], size: tuple[int, int], k1: float = 0.0) -> Court:
    """من 4 نقاط أو أكثر. k1: تقويس العدسة إذا لقيناه من الصورة. بدونه، ومع 7 نقاط أو أكثر، نقدّره من النقاط."""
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

    best, err = solve(k1)
    if len(names) >= 7 and not k1:
        for k in np.linspace(-0.3, 0.3, 61):
            c, e = solve(float(k))
            if e < err * 0.7:
                best, err = c, e
    best.error_m = round(err, 3) if len(names) > 4 else None
    corners = best.to_m(np.array([[size[0] / 2, size[1] * 0.6]]))
    if not np.isfinite(corners).all():
        raise ValueError("النقاط ما تكوّن ملعب صحيح")
    return best


def _samples(lines, step=0.12) -> np.ndarray:
    out = []
    for (a, b) in lines:
        a, b = np.array(a, float), np.array(b, float)
        out.append(a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / step)))[:, None])
    return np.concatenate(out)


def draw(img: np.ndarray, court: Court, color=(80, 220, 255), thickness: int = 2) -> np.ndarray:
    out = img.copy()
    for a, b in LINES + EDGES:
        p = court.to_px(_samples([(a, b)], 0.5))
        cv2.polylines(out, [np.clip(p, -1e4, 1e4).round().astype(np.int32)], False, color, thickness, cv2.LINE_AA)
    return out
