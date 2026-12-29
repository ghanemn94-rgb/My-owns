"""متى ضربت الكرة؟ من سرعة يدك ومن صوت الضربة. إذا ما اتفقوا نقول إننا مو متأكدين."""

from __future__ import annotations

import numpy as np

from ..tracks import I
from .follow import Person

NEAR_SOUND_S = 0.15
MIN_SWING = 1.5        # طول/ث. أقل منها مشي أو رفع يد


def hand_speed(p: Person, hand: str) -> np.ndarray:
    """سرعة يد المضرب بالنسبة لجذعك، بطولك في الثانية."""
    if len(p.t) < 5:
        return np.full(len(p.t), np.nan)
    K = p.kps[..., :2]
    mid = (K[:, I["left_shoulder"]] + K[:, I["right_shoulder"]] + K[:, I["left_hip"]] + K[:, I["right_hip"]]) / 4
    w = K[:, I[f"{hand}_wrist"]] - mid
    n = max(1, int(round(p.fps * 0.05)))        # نعومة 1/20 ثانية، عشان رجفة المفاصل ما تنحسب سرعة
    if n > 1:
        pad = np.pad(w, ((n // 2, n - 1 - n // 2), (0, 0)), mode="edge")
        w = np.stack([np.convolve(pad[:, c], np.ones(n) / n, "valid") for c in (0, 1)], 1)
    v = np.linalg.norm(np.gradient(w, p.t, axis=0), axis=1) / p.tall
    return np.where(p.kps[:, I[f"{hand}_wrist"], 2] > 0.3, v, np.nan)


def swings(p: Person, hand: str, sounds: np.ndarray, most: int = 6) -> list[dict]:
    """الحركات اللي شكلها ضربة: [{t, speed, sound}] مرتبة بالوقت."""
    v = np.nan_to_num(hand_speed(p, hand), nan=0.0)
    if not len(v) or v.max() < MIN_SWING:
        return []
    pick: list[dict] = []
    floor = max(MIN_SWING, 0.45 * float(np.percentile(v, 99.5)))
    for i in np.argsort(-v):
        if v[i] < floor:
            break
        if all(abs(p.t[i] - q["t"]) > 1.0 for q in pick):
            d = np.abs(sounds - p.t[i]).min() if len(sounds) else np.inf
            pick.append(dict(t=float(p.t[i]), speed=round(float(v[i]), 2), sound=bool(d <= NEAR_SOUND_S + 0.1)))
    pick.sort(key=lambda q: (-q["sound"], -q["speed"]))
    return sorted(pick[:most], key=lambda q: q["t"])


def contact(p: Person, hand: str, near: float, sounds: np.ndarray, exact: bool = False) -> dict:
    """لحظة الضربة بالضبط حول near. exact: اللاعب وقف على اللقطة بنفسه."""
    if exact:
        return dict(t=float(near), how="you", conf=0.95)
    v = np.where(np.abs(p.t - near) <= 0.35, np.nan_to_num(hand_speed(p, hand), nan=0.0), 0.0)
    if not len(v) or v.max() <= 0:
        return dict(t=float(near), how="guess", conf=0.2)
    t = float(p.t[int(v.argmax())])
    if len(sounds):
        s = float(sounds[int(np.abs(sounds - t).argmin())])
        if abs(s - t) <= NEAR_SOUND_S:
            return dict(t=s, how="sound", conf=0.85)
    return dict(t=t, how="motion", conf=0.55)
