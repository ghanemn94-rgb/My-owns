"""متى ضربت الكرة؟ من سرعة يدك ومن صوت الضربة. إذا ما اتفقوا نقول إننا مو متأكدين."""

from __future__ import annotations

import numpy as np

from ..tracks import I
from .follow import Person

NEAR_SOUND_S = 0.15    # حركة جنبها صوت
SAME_S = 0.05           # الصوت والحركة نفس اللحظة. جربناها على مقاطع حقيقية صوتها متأخر 0.12 ثانية عن الصورة
MIN_SWING = 1.5        # طول/ث. أقل منها مشي أو رفع يد
SEEN = 0.4             # ثقة الرسغ. السرعة فرق بين لقطتين، فلازم الثنتين باينين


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
    # لو الرسغ ضاع لقطة ورجع في مكان ثاني، القفزة تبان ضربة سريعة وهي مو حركة
    c = np.nan_to_num(p.kps[:, I[f"{hand}_wrist"], 2], nan=0.0)
    c = np.minimum(c, np.minimum(np.r_[c[0], c[:-1]], np.r_[c[1:], c[-1]]))
    return np.where(c > SEEN, v, np.nan)


def swings(p: Person, hand: str, sounds: np.ndarray, most: int = 6) -> list[dict]:
    """الحركات اللي شكلها ضربة: [{t, speed, sound}] مرتبة بالوقت."""
    v = np.nan_to_num(hand_speed(p, hand), nan=0.0)
    if not len(v) or v.max() < MIN_SWING:
        return []
    pick: list[dict] = []
    floor = max(MIN_SWING, 0.45 * float(np.percentile(v, 99.5)))
    near = np.array([len(sounds) > 0 and np.abs(sounds - t).min() <= NEAR_SOUND_S + 0.1 for t in p.t])
    for i in np.argsort(-v * np.where(near, 1.0, 0.5)):     # حركة بدون صوت ما تخفي ضربة لها صوت جنبها
        if v[i] >= floor and all(abs(p.t[i] - q["t"]) > 1.0 for q in pick):
            pick.append(dict(t=float(p.t[i]), speed=round(float(v[i]), 2), sound=bool(near[i])))
    pick.sort(key=lambda q: (-q["sound"], -q["speed"]))
    return sorted(pick[:most], key=lambda q: q["t"])


FAINT = 1.3             # طول/ث: أضعف حركة نسأل الكرة عنها


def faint(p: Person, hand: str, have: list[float], a: float, b: float) -> list[float]:
    """أوقات حركات خفيفة تبعد ثانية عن الضربات المعروفة (سحبة الضربة ونهايتها مو ضربة ثانية)، الأسرع أول. ما نسميها ضربة، بس تستاهل نشوف هل الكرة وصلت وقتها."""
    v, out = np.nan_to_num(hand_speed(p, hand), nan=0.0), []
    for i in np.argsort(-v):
        if v[i] < FAINT:
            break
        if a < p.t[i] < b and all(abs(p.t[i] - t) >= 1.0 for t in have) and all(abs(p.t[i] - t) > 0.7 for t in out):
            out.append(float(p.t[i]))
    return out


def _reach(p: Person, hand: str, i: int) -> int:
    """فوق الراس، أسرع حركة لليد تجي بعد الضربة وهي نازلة. الضربة قبلها: آخر لقطة واليد في أعلى مكان."""
    w = p.kps[:, I[f"{hand}_wrist"]]
    up = (p.kps[:, [I["left_shoulder"], I["right_shoulder"]], 1].mean(1) - w[:, 1]) / p.tall
    ok = (p.t >= p.t[i] - 0.3) & (p.t <= p.t[i] + 0.1) & (np.nan_to_num(w[:, 2]) > SEEN) & np.isfinite(up)
    if not ok.any() or up[ok].max() <= 0:
        return i
    return int(np.flatnonzero(ok & (up >= up[ok].max() - 0.015))[-1])


def contact(p: Person, hand: str, near: float, sounds: np.ndarray, exact: bool = False, over: bool = False) -> dict:
    """لحظة الضربة بالضبط حول near. exact: اللاعب وقف على اللقطة بنفسه. over: ضربة فوق الراس."""
    if exact:
        return dict(t=float(near), how="you", conf=0.95)
    v = np.where(np.abs(p.t - near) <= 0.35, np.nan_to_num(hand_speed(p, hand), nan=0.0), 0.0)
    if not len(v) or v.max() <= 0:
        return dict(t=float(near), how="guess", conf=0.2)
    i = int(v.argmax())
    if over:
        i = _reach(p, hand, i)
    t = float(p.t[i])
    if len(sounds):
        s = float(sounds[int(np.abs(sounds - t).argmin())])
        if abs(s - t) <= SAME_S:       # الصوت يوصل بعد الضربة، ما يسبقها
            return dict(t=min(t, s), how="sound", conf=0.85)
    return dict(t=t, how="motion", conf=0.55)
