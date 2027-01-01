"""حركتك قبل الضربة: هل وقفت لما ضرب الخصم؟ كم خطوة أخذت؟ متى ارتفع مضربك؟ وكيف كان توازنك؟

كله من كعوبك على أرض الملعب ومن مفاصلك، ومربوط بوقت ضربة الخصم. لو ما عرفنا وقتها ما نحكم على التوقيت.
الحدود من اختيارنا، حول وصف المدربين (قف لحظة ضربة الخصم، خطوات صغيرة، جهز بدري). مو من دراسة، والقريب منها (ما نجزم).
"""

from __future__ import annotations

import numpy as np

from ..tracks import I
from .flight import Cam
from .follow import Person

STILL, GO = 0.8, 1.0        # م/ث: أبطأ من هذا واقف، وأسرع من هذا ماشي. بينهم ما نجزم
ANKLE = 0.09                # متر: الكعب عن الأرض. بدونه يطلع مكانك أبعد من الحقيقي
SOON, SLOW_UP = 0.35, 0.5   # من الوقت المتاح: المضرب ارتفع بدري، أو تأخر
READY = 0.5                 # ث قبل الضربة: المضرب فوق قبلها بنص ثانية مو متأخر، حتى لو اللوب عطاك وقت طويل. حد اخترناه حنا
LEAN, WIDE = 20.0, 0.5      # درجة ميلان عن الرجول، ونسبة من طولك بين الرجلين: مد طويل


def _smooth(x: np.ndarray, n: int = 5) -> np.ndarray:
    k = n // 2
    return np.array([np.nanmedian(x[max(0, i - k): i + k + 1], 0) for i in range(len(x))])


def _speed(t: np.ndarray, X: np.ndarray, a: float, b: float) -> float:
    m = (t >= a) & (t <= b) & np.isfinite(X).all(1)
    if m.sum() < 4 or np.ptp(t[m]) < 0.12:
        return float("nan")
    return float(np.hypot(*np.polyfit(t[m] - t[m].mean(), X[m], 1)[0]))


def _vel(t: np.ndarray, X: np.ndarray, a: float, b: float) -> list[float] | None:
    m = (t >= a) & (t <= b) & np.isfinite(X).all(1)
    return [round(float(v), 2) for v in np.polyfit(t[m] - t[m].mean(), X[m], 1)[0]] if m.sum() >= 4 and np.ptp(t[m]) >= 0.12 else None


def _split(P: dict, t0: float, now: float, tall: float) -> str:
    """سبليت ستيب: الرجلين ينزلون على الأرض مع بعض وبينهم مسافة، حول ضربة الخصم. القفزة الصغيرة نفسها ما تبان في 25 لقطة، فنحكم من نزول الرجلين."""
    both = [(max(a[0], b[0]), min(a[1], b[1]), np.hypot(a[2] - b[2], a[3] - b[3]) / tall, abs(a[0] - b[0])) for a in P["left"] for b in P["right"]]
    near = [q for q in both if q[1] - q[0] >= 0.06 and q[0] <= t0 + 0.3 and q[1] >= t0 - 0.15]
    if any(q[3] <= 0.12 and q[2] >= 0.22 and abs(q[0] - t0) <= 0.3 for q in near):
        return "yes"
    return "no" if not near and np.isfinite(now) and now > GO else "unknown"


def _plants(t: np.ndarray, X: np.ndarray) -> list[list[float]]:
    """متى القدم ثابتة على الأرض: [بداية، نهاية، x، y]."""
    v = np.full(len(t), np.nan)
    v[1:-1] = np.hypot(*(X[2:] - X[:-2]).T) / (t[2:] - t[:-2])
    out, i = [], 0
    ok = v < 1.0
    while i < len(t):
        if not ok[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(t) and (ok[j + 1] or j + 2 < len(t) and ok[j + 2]):
            j += 1
        if t[j] - t[i] >= 0.07:
            c = np.nanmedian(X[i: j + 1], 0)
            if out and np.hypot(*(np.array(out[-1][2:]) - c)) < 0.2:       # نفس الوقفة
                out[-1][1] = float(t[j])
            else:
                out.append([float(t[i]), float(t[j]), float(c[0]), float(c[1])])
        i = j + 1
    return out


def moves(cam: Cam, p: Person, hand: str, f: dict, flip: bool = False) -> dict:
    """f من flight. يرجع {v, why, tall, start, speed, stop, up, late, plants, steps, lunge, planted, lean, side, height, path}"""
    if f["v"] != "ok":
        return dict(v="unknown", why=f["why"])
    t0, t = f["t0"], f["t"]
    q = p.cut(t0 - 1.2, t + 0.6)
    if len(q.t) < 12:
        return dict(v="unknown", why="hidden")
    K = q.kps
    see = lambda *n: (K[:, [I[x] for x in n], 2] > 0.4).all(1)
    ok = see("left_ankle", "right_ankle", "left_hip", "right_hip", "left_shoulder", "right_shoulder")
    win = (q.t >= t0 - 0.2) & (q.t <= t)
    if ok[win].mean() < 0.8:
        return dict(v="unknown", why="hidden")
    turn = (lambda X: np.array([10.0, 20.0]) - X) if flip else (lambda X: X)
    s = -1.0 if flip else 1.0
    F = {}
    for a in ("left", "right"):
        X = turn(cam.at_z(K[:, I[f"{a}_ankle"], :2], ANKLE)[:, :2])
        X[K[:, I[f"{a}_ankle"], 2] <= 0.4] = np.nan
        F[a] = _smooth(X)
    mid = (F["left"] + F["right"]) / 2
    T = q.t

    def up_at(i: int, name: str) -> np.ndarray:
        """x وارتفاع مفصل، ونحسبه على بعد رجولك."""
        y = 20 - mid[i, 1] if flip else mid[i, 1]
        P = cam.at_y(K[i, I[name], :2], y)[0]
        return np.array([10 - P[0] if flip else P[0], P[2]])

    good = [i for i in np.where(ok)[0] if np.isfinite(mid[i]).all()]
    tall = float(np.percentile([up_at(i, "nose")[1] for i in good if T[i] < t - 0.3 and K[i, 0, 2] > 0.3] or [np.nan], 85)) / 0.92        # الأنف قريب من 92% من الطول
    if not 1.2 < tall < 2.2:
        return dict(v="unknown", why="hidden")
    at = lambda a, b: np.nanmedian(mid[(T >= a) & (T <= b)], 0)
    start = at(t0 - 0.07, t0 + 0.07)
    now = _speed(T, mid, t0 - 0.15, t0 + 0.15)
    slow = min((v for c in np.arange(t0 - 0.05, t0 + 0.31, 0.05) if np.isfinite(v := _speed(T, mid, c - 0.1, c + 0.1))), default=float("nan"))
    stop = "unknown" if not np.isfinite(slow) else "yes" if slow < STILL else "no" if slow > GO and now > STILL else "unknown"

    w, sh = I[f"{hand}_wrist"], I[f"{hand}_shoulder"]
    high = np.array([T[i] for i in range(len(T)) if t0 - 0.3 <= T[i] <= t and K[i, w, 2] > 0.3 and K[i, w, 1] <= K[i, sh, 1] + 0.02 * q.tall])
    up = None
    for x in high:              # مرفوعة وبقت مرفوعة
        rest = [K[i, w, 1] <= K[i, sh, 1] + 0.05 * q.tall for i in range(len(T)) if x <= T[i] <= t and K[i, w, 2] > 0.3]
        if len(rest) >= 2 and np.mean(rest) > 0.85:
            up = float(x)
            break
    have = t - t0
    part = None if up is None else (up - t0) / have
    late = "unknown" if part is None else "no" if part <= SOON or t - up >= READY else "yes" if part >= SLOW_UP else "unknown"

    P = {a: [x for x in _plants(T, F[a]) if x[1] > t0 - 0.4 and x[0] < t + 0.1] for a in F}
    new = {a: [x for x in P[a] if t0 + 0.05 < x[0] < t - 0.03] for a in P}
    split = _split(P, t0, now, tall)
    n = int(np.abs(T - t).argmin())
    foot = np.array([F[a][n] for a in ("left", "right")])
    wide = float(np.hypot(*(foot[0] - foot[1])))
    planted = [a for a in F if any(x[0] < t - 0.15 and x[1] > t - 0.06 for x in P[a])]
    since = max((min(x[0] for x in P[a] if x[1] > t - 0.06 and x[0] < t - 0.15) for a in planted), default=None) if len(planted) == 2 else None
    hips, chest = [np.nanmean([up_at(n, f"{a}_{j}") for a in ("left", "right")], 0) for j in ("hip", "shoulder")]
    body = float((mid[n, 0]))
    lean = float(np.degrees(np.arctan2(chest[0] - hips[0], max(chest[1] - hips[1], 1e-3))))
    r = 1.0 if hand == "right" else -1.0
    ball = np.array(f["hit"])
    rd = lambda v: None if v is None or not np.isfinite(v) else round(float(v), 2)
    return dict(v="ok", why="", tall=rd(tall), start=[rd(v) for v in start], end=[rd(v) for v in mid[n]], speed=rd(now), vel=_vel(T, mid, t0 - 0.2, t0 + 0.12), split=split, net=rd(start[1] - 10), glass=rd(20 - start[1]), wall=rd(min(start[0], 10 - start[0])), stop=stop, up=rd(up), late=late, steps=sum(map(len, new.values())),
                plants={a: [[rd(v) for v in x] for x in P[a]] for a in P}, wide=rd(wide / tall), planted=rd(since), lean=round(lean), side=rd(r * (ball[0] - chest[0]) / tall), foot=rd(r * (ball[0] - body) / tall), height=rd(ball[2] / tall),
                moved=rd(float(np.hypot(*(mid[n] - start)))), path=[[rd(a), rd(b[0]), rd(b[1])] for a, b in zip(T, mid) if np.isfinite(b).all()])
