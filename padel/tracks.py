"""شكل موحد لحركة اللاعبين، يستخدمه الفيديو وداتا المحترفين بنفس الكود."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import uniform_filter1d

KP = ["nose", "left_eye", "right_eye", "left_ear", "right_ear", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
      "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle"]
I = {n: i for i, n in enumerate(KP)}


@dataclass
class Tracks:
    """T لقطات، P لاعبين. NaN يعني ما شفنا اللاعب.

    team: 0 للفريق القريب من الكاميرا و1 للبعيد، ويتغير بعد تبديل الجهات (T,P).
    """

    t: np.ndarray            # (T,)
    kps: np.ndarray          # (T,P,17,3) بكسل + ثقة
    xy: np.ndarray           # (T,P,2) متر، أو NaN بدون ملعب
    height_px: np.ndarray    # (T,P)
    hands: list[str] = field(default_factory=list)

    @property
    def fps(self) -> float:
        return float(1 / np.median(np.diff(self.t))) if len(self.t) > 1 else 0.0

    @property
    def team(self) -> np.ndarray:
        return (self.xy[..., 1] < 10).astype(int)

    def slice(self, a: float, b: float) -> "Tracks":
        m = (self.t >= a) & (self.t <= b)
        return Tracks(self.t[m], self.kps[m], self.xy[m], self.height_px[m], self.hands)

    def save(self, path) -> None:
        np.savez_compressed(path, t=self.t, kps=self.kps.astype(np.float32), xy=self.xy.astype(np.float32),
                            height_px=self.height_px.astype(np.float32), hands=np.array(self.hands))

    @classmethod
    def load(cls, path) -> "Tracks":
        d = np.load(path)
        return cls(d["t"], d["kps"].astype(float), d["xy"].astype(float), d["height_px"].astype(float), [str(x) for x in d["hands"]])


def feet_px(kps: np.ndarray) -> np.ndarray:
    return (kps[..., I["left_ankle"], :2] + kps[..., I["right_ankle"], :2]) / 2


def body_height_px(kps: np.ndarray) -> np.ndarray:
    """طول تقريبي بالبكسل من الجذع والساق (ثابت حتى لو ثنى ركبته)."""
    d = lambda a, b: np.linalg.norm(kps[..., I[a], :2] - kps[..., I[b], :2], axis=-1)
    torso = (d("left_shoulder", "left_hip") + d("right_shoulder", "right_hip")) / 2
    leg = (d("left_hip", "left_knee") + d("left_knee", "left_ankle") + d("right_hip", "right_knee") + d("right_knee", "right_ankle")) / 2
    return (torso + leg) / 0.80


def fill_gaps(x: np.ndarray, max_gap: int) -> np.ndarray:
    """يكمل الفجوات القصيرة بس على المحور الأول."""
    out = x.reshape(len(x), -1).copy()
    for j in range(out.shape[1]):
        ok = np.flatnonzero(~np.isnan(out[:, j]))
        for a, b in zip(ok[:-1], ok[1:]):
            if 1 < b - a <= max_gap:
                out[a:b, j] = np.linspace(out[a, j], out[b, j], b - a + 1)[:-1]
    return out.reshape(x.shape)


def smooth(x: np.ndarray, n: int) -> np.ndarray:
    if n <= 1 or len(x) < n:
        return x
    ok = ~np.isnan(x)
    s = uniform_filter1d(np.where(ok, x, 0.0), n, axis=0, mode="nearest")
    c = uniform_filter1d(ok.astype(float), n, axis=0, mode="nearest")
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(ok, s / c, np.nan)


def speed(x: np.ndarray, t: np.ndarray) -> np.ndarray:
    """سرعة على المحور الأول، بنفس الطول."""
    if len(x) < 2:
        return np.full(x.shape[:-1], np.nan)
    v = np.gradient(x, t, axis=0)
    return np.linalg.norm(v, axis=-1)
