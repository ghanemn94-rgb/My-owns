"""فم الكوتش من الحروف: نعرف وش يقول، فنلقى وقت كل حرف في الصوت ونعطيه شكل فمه.

المحاذاة: كل حرف له بصمة صوتية (mouth.json) متدربة على كلام التطبيق بنفس أصوات الكوتش، وViterbi يوزع الحروف على الصوت.
الحركات القصيرة ما تنكتب بالعربي، فبين كل حرفين فيه حركة اختيارية.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

SR, HOP, N = 16000, 160, 400          # خطوة كل 10 ملي
MODEL = Path(__file__).with_name("mouth.json")
STATES = 3
SKIP = 3                               # أكثر عدد وحدات اختيارية ورا بعض
ALEF = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ا", "ئ": "ء", "ؤ": "ء"})
SUN = set("تثدذرزسشصضطظلن")


def words(text: str) -> list[str]:
    return re.findall(r"[\u0621-\u064a]+", text.replace("ـ", ""))


def units(text: str) -> list[tuple[str, bool, int]]:
    """(الوحدة، اختيارية؟، رقم الكلمة). '_' سكوت، و'v' حركة قصيرة."""
    out: list[tuple[str, bool, int]] = [("_", False, -1)]
    for k, w in enumerate(words(text)):
        w = w.translate(ALEF)
        for i, c in enumerate(w):
            last = i == len(w) - 1
            silent = c == "ء" or c == "ة" or (c == "ا" and (i == 0 or (last and i > 1 and w[i - 1] == "و"))) or (c == "ل" and i == 1 and w[0] == "ا" and len(w) > 2 and w[2] in SUN)
            out.append((c, silent, k))
            if c not in "اة" and not (not last and w[i + 1] == "ا"):
                out.append(("v", True, k))
        out.append(("_", True, k))
    out[-1] = ("_", False, -1)
    return out


def _mel() -> np.ndarray:
    m = np.linspace(0, 2595 * np.log10(1 + 8000 / 700), 28)
    f = 700 * (10 ** (m / 2595) - 1)
    q = np.fft.rfftfreq(N, 1 / SR)
    return np.stack([np.clip(np.minimum((q - a) / (b - a), (c - q) / (c - b)), 0, None) for a, b, c in zip(f, f[1:], f[2:])])


def features(x: np.ndarray, rate: int) -> np.ndarray:
    """MFCC مع فروقها. الصوت ينضبط على أعلى مستوى فيه، فما يفرق معنا العالي والواطي."""
    from scipy.fft import dct
    from scipy.signal import resample_poly

    g = np.gcd(rate, SR)
    y = resample_poly(np.asarray(x, float), SR // g, rate // g)
    y = np.append(y[:1], y[1:] - 0.97 * y[:-1])
    T = max(1, len(y) // HOP)
    y = np.pad(y, (N // 2, N))
    F = np.stack([y[i * HOP:i * HOP + N] for i in range(T)]) * np.hanning(N)
    E = np.log(np.abs(np.fft.rfft(F)) ** 2 @ _mel().T + 1e-8)
    E = np.maximum(E - np.percentile(E.max(1), 95), -14)
    c = dct(E, norm="ortho", axis=1)[:, :13]
    d = lambda v: (np.roll(np.pad(v, ((2, 2), (0, 0)), "edge"), -2, 0) - np.roll(np.pad(v, ((2, 2), (0, 0)), "edge"), 2, 0))[2:-2]
    return np.concatenate([c, d(c), d(d(c))], 1)


def viterbi(L: np.ndarray, U: list[tuple[str, bool, int]]) -> list[tuple[int, int]]:
    """L: احتمال كل لقطة لكل حالة (T، وحدات×3). يرجع بداية ونهاية كل وحدة، والمحذوفة طولها صفر."""
    T, S = L.shape
    prev = np.full((S, SKIP + 2), -1)
    prev[:, 0] = np.arange(S)
    prev[1:, 1] = np.arange(S - 1)
    for u in range(len(U)):                       # القفز فوق الوحدات الاختيارية
        j, k = u - 1, 0
        while j >= 1 and U[j][1] and k < SKIP:
            prev[u * STATES, 2 + k] = j * STATES - 1
            j, k = j - 1, k + 1
    bad = prev < 0
    pen = np.array([0.0, 0.0] + [-1.0] * SKIP)
    D, back = np.full(S, -np.inf), np.zeros((T, S), int)
    D[0] = L[0, 0]
    for t in range(1, T):
        C = np.where(bad, -np.inf, D[prev]) + pen
        b = C.argmax(1)
        back[t] = prev[np.arange(S), b]
        D = C[np.arange(S), b] + L[t]
    s, path = S - 1, np.zeros(T, int)
    for t in range(T - 1, -1, -1):
        path[t] = s
        s = back[t, s]
    seg = []
    for u in range(len(U)):
        w = np.flatnonzero(path // STATES == u)
        seg.append((int(w[0]), int(w[-1]) + 1) if len(w) else (0, 0))
    return seg


def score(X: np.ndarray, U: list, mu: dict, var: dict) -> np.ndarray:
    """لوغاريتم الاحتمال. لكل حرف 3 حالات: بداية ووسط ونهاية."""
    ks = {u for u, _, _ in U}
    P = {k: -0.5 * (((X[:, None] - mu[k][None]) ** 2 / var[k][None]).sum(-1) + np.log(var[k]).sum(-1)[None]) for k in ks}
    return np.concatenate([P[u] for u, _, _ in U], 1)


@lru_cache
def model() -> tuple[dict, dict]:
    d = json.loads(MODEL.read_text(encoding="utf-8"))
    return {k: np.array(v) for k, v in d["mu"].items()}, {k: np.array(v) for k, v in d["var"].items()}


def align(text: str, x: np.ndarray, rate: int) -> list[tuple[str, float, float, int]]:
    """[(حرف، من، إلى، رقم الكلمة)] بالثواني."""
    U, X = units(text), features(x, rate)
    if len(X) < STATES * (sum(not o for _, o, _ in U)):
        return []
    return [(u, a * HOP / SR, b * HOP / SR, w) for (u, _, w), (a, b) in zip(U, viterbi(score(X, U, *model()), U)) if b > a]


KEYS = ("open", "wide", "press", "fv", "round", "teeth", "tip", "th")
SHAPE = {**{c: dict(press=1) for c in "مب"}, "ف": dict(fv=1, open=0.3), "و": dict(round=1, open=0.36), **{c: dict(teeth=1, open=0.24, wide=0.4) for c in "سزص"}, **{c: dict(teeth=0.9, round=0.45, open=0.32) for c in "شج"},
         **{c: dict(tip=1, open=0.4) for c in "لنتدطضر"}, **{c: dict(th=1, open=0.32) for c in "ثذظ"}, "ي": dict(open=0.38, wide=0.8), "ا": dict(open=0.92), **{c: dict(open=0.6) for c in "عحه"},
         **{c: dict(open=0.42) for c in "كقخغ"}, "ة": dict(open=0.35), "ء": dict(open=0.3), "v": dict(open=0.52), "_": {}}
LEAD = 0.03                            # الفم يسبق الصوت شوي، زي الناس


def shapes(letters: list[tuple[str, float, float, int]], sound: tuple[list, list], n: int, fps: float) -> dict[str, list[float]]:
    """شكل الفم لكل لقطة. sound: فتحة الفم وعرضه من الصوت، ناخذ منها قوة الحركات وشكل الحركة القصيرة."""
    step = 0.01
    G = np.zeros((int(n / fps / step) + 20, len(KEYS)))
    t = np.arange(len(G)) * step
    loud, wide = (np.interp(t, (np.arange(n) + 0.5) / fps, v) for v in sound)
    for u, a, b, _ in letters:
        m = (t >= a - 1e-6) & (t < b - 1e-6)
        for k, v in SHAPE[u].items():
            G[m, KEYS.index(k)] = v
        if u in "اvعحهيو":
            G[m, 0] *= 0.62 + 0.5 * loud[m]
        if u == "v":
            G[m, 1], G[m, 4] = np.clip(wide[m], 0, 0.8), np.clip(-wide[m] - 0.25, 0, 0.6)
    w = np.array([1, 2, 3, 4, 4, 4, 3, 2, 1], float)
    G = np.stack([np.convolve(g, w / w.sum(), "same") for g in G.T], 1)
    at = (np.arange(n) + 0.5) / fps + LEAD
    out = np.stack([np.interp(at, t, g) for g in G.T], 1)
    for u, a, b, _ in letters:           # الشفايف لازم تطبق في الميم والباء حتى لو الحرف أقصر من لقطة
        if u in "مبف":
            i = min(n - 1, max(0, int(round(((a + b) / 2 - LEAD) * fps - 0.5))))
            out[i] = [SHAPE[u].get(k, 0) for k in KEYS]
    return {k: [round(float(v), 3) for v in out[:, j]] for j, k in enumerate(KEYS)}
