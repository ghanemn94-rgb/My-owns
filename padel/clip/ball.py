"""الكرة حول لحظة الضربة: وين كانت، وهل تغير مسارها عند المضرب؟

بدون نموذج مدرب: ندور أجسام صغيرة بلون الكرة وتتحرك، ونوصلها بخط ناعم. الكرة في الهواء ما تغير سرعتها فجأة،
فلو تغيرت عند المضرب فقد انضربت، ولو كملت على نفس خطها فالمضرب ما لمسها. وإذا ما بان خط واضح نقول ما ندري.
يحتاج كاميرا ثابتة، لأننا نفرق المتحرك عن الخلفية.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from ..ingest import frames
from ..tracks import I
from .follow import Person

BEFORE, AFTER = 0.55, 0.55
LOW, HIGH = (25, 70, 135), (80, 255, 255)        # أصفر مخضر، بترتيب HSV في OpenCV
GATE = 0.09             # من طولك: أبعد فرق بين مكان الكرة ومكانها المتوقع في اللقطة الجاية
REACH = 0.75            # من طولك: أبعد مسافة بين رسغك والكرة وقت اللمس (المضرب وذراع التصوير)


LIMBS = [(5, 7), (7, 9), (6, 8), (8, 10), (11, 13), (13, 15), (12, 14), (14, 16), (0, 5), (0, 6)]


def _body(k: np.ndarray, shape: tuple, h: float) -> np.ndarray:
    """جسم اللاعب وكفوفه، عشان لون القميص والجلد ما ينحسب كرة. الكرة وقت الضربة أبعد من الكف بطول المضرب."""
    m = np.zeros(shape[:2], np.uint8)
    at = lambda j: tuple(int(v) for v in k[j, :2])
    ok = np.isfinite(k[:, :2]).all(1) & (k[:, 2] > 0.3)
    if ok[[5, 6, 11, 12]].all():
        cv2.fillConvexPoly(m, cv2.convexHull(np.array([at(j) for j in (5, 6, 11, 12)], np.int32)), 255)
        for a, b in ((5, 6), (5, 11), (6, 12), (11, 12)):
            cv2.line(m, at(a), at(b), 255, int(0.2 * h))
    for a, b in LIMBS:
        if ok[a] and ok[b]:
            cv2.line(m, at(a), at(b), 255, int((0.13 if a == 0 or a >= 11 else 0.08) * h))
    for j in (9, 10):
        if ok[j]:
            cv2.circle(m, at(j), int(0.06 * h), 255, -1)
    if ok[0]:
        cv2.circle(m, at(0), int(0.075 * h), 255, -1)
    return m


def spots(ims: list[np.ndarray], h: float, K: list[np.ndarray]) -> list[np.ndarray]:
    """لكل لقطة: مراكز الأجسام الصغيرة المتحركة بلون الكرة، برا جسم اللاعب."""
    back, out = np.median(np.array(ims[:: max(1, len(ims) // 15)]), 0).astype(np.uint8), []
    M = [cv2.inRange(cv2.cvtColor(im, cv2.COLOR_BGR2HSV), LOW, HIGH) for im in ims]
    # كرسي أو شنطة بنفس اللون: يبقى في مكانه أغلب الوقت، ويطلع كأنه يتحرك إذا مر اللاعب قدامه
    stay = cv2.dilate((sum((m > 0).astype(np.uint16) for m in M) > max(3, 0.2 * len(M))).astype(np.uint8), np.ones((5, 5), np.uint8))
    for im, k, m in zip(ims, K, M):
        m[stay > 0] = 0
        m[cv2.absdiff(im, back).max(2) <= 25] = 0
        m[_body(k, m.shape, h) > 0] = 0
        _, _, st, ce = cv2.connectedComponentsWithStats(m)
        ok = (st[1:, 4] >= 4) & (st[1:, 4] <= 0.006 * h * h) & (st[1:, 2:4].max(1) <= 0.3 * h) & (st[1:, 4] <= 0.12 * h * st[1:, 2:4].max(1))      # السريعة تطلع خط رفيع طويل
        out.append(ce[1:][ok])
    return out


def paths(t: np.ndarray, S: list[np.ndarray], h: float) -> list[list[tuple[int, float, float]]]:
    """خطوط ناعمة: كل نقطة قريبة من المكان المتوقع بنفس السرعة. [(رقم اللقطة، x، y)]"""
    dt, out = float(np.median(np.diff(t))), []
    for i in range(len(S) - 2):
        for a in S[i]:
            for b in S[i + 1]:
                v = (b - a) / (t[i + 1] - t[i])
                if not 0.6 * h < np.hypot(*v) < 14 * h:
                    continue
                P, miss = [(i, *a), (i + 1, *b)], 0
                for j in range(i + 2, len(S)):
                    last = np.array(P[-1][1:])
                    want = last + v * (t[j] - t[P[-1][0]])
                    d = np.hypot(*(S[j] - want).T) if len(S[j]) else np.zeros(0)
                    if len(d) and d.min() < GATE * h * (1 + 0.5 * miss) + 0.3 * np.hypot(*v) * dt:
                        q = S[j][int(d.argmin())]
                        P.append((j, *q))
                        k = P[max(0, len(P) - 4)]            # السرعة من آخر أربع نقاط، أهدى من نقطتين
                        v, miss = (q - np.array(k[1:])) / (t[j] - t[k[0]]), 0
                    elif (miss := miss + 1) > 2:
                        break
                while len(P) >= 3 and not _smooth(t, P, h):
                    P.pop()                     # النقطة الأخيرة ممكن تكون بعد الضربة أو شيء ثاني
                if len(P) >= 3:
                    out.append(P)
    # الأطول أول، ونترك اللي كله داخل خط أطول منه
    out.sort(key=lambda P: -len(P))
    keep: list[tuple[set, list]] = []
    for P in out:
        ids = {(j, round(x), round(y)) for j, x, y in P}
        if not any(ids <= k for k, _ in keep):
            keep.append((ids, P))
    return [P for _, P in keep]


def _smooth(t: np.ndarray, P: list, h: float) -> bool:
    q = np.array(P)
    x = t[q[:, 0].astype(int)] - t[int(q[0, 0])]
    if len(P) == 3:         # ثلاث نقاط بس: لازم ورا بعض وسريعة وعلى خط واحد
        a, b = q[1, 1:] - q[0, 1:], q[2, 1:] - q[1, 1:]
        return q[2, 0] - q[0, 0] == 2 and np.hypot(*(b - a)) < 0.05 * h and np.hypot(*(a + b)) / x[-1] > 2.5 * h
    e = [np.abs(np.polyval(np.polyfit(x, q[:, k], min(2, len(P) - 2)), x) - q[:, k]) for k in (1, 2)]
    return float(np.sqrt(np.mean(e[0] ** 2 + e[1] ** 2))) < 0.035 * h and np.hypot(*(q[-1, 1:] - q[0, 1:])) > 0.15 * h


def _line(t: np.ndarray, P: list, end: bool) -> tuple[np.ndarray, np.ndarray, float]:
    """(المكان، السرعة، الوقت) عند آخر الخط أو أوله، من أقرب أربع نقاط."""
    q = np.array(P[-4:] if end else P[:4])
    x = t[q[:, 0].astype(int)]
    v = np.array([np.polyfit(x - x.mean(), q[:, k], 1)[0] for k in (1, 2)])
    k = -1 if end else 0
    return q[k, 1:], v, float(x[k])


def judge(t: np.ndarray, L: list, W: np.ndarray, h: float, near: float) -> dict:
    """W: مكان رسغ اليد الضاربة في كل لقطة. near: لحظة الضربة التقريبية من حركة اليد.
    يرجع {v: hit|miss|unknown, t, x, y, why, path}."""
    dt = float(np.median(np.diff(t)))

    def reach(j: int, xy) -> float:
        """بُعد الكرة عن الرسغ. وإذا ما بان الرسغ في هاللقطة ناخذ أقرب وحدة بان فيها."""
        ok = [k for k in range(max(0, j - 2), min(len(W), j + 3)) if np.isfinite(W[k]).all()]
        return float(np.hypot(*(np.array(xy) - W[min(ok, key=lambda k: abs(k - j))]))) / h if ok else np.inf

    best = None
    # آخر نقطة قبل الضربة وأول نقطة بعدها ممكن تكون من المضرب، فنجرب بدونها
    ins = [(i, P[:len(P) - c]) for i, P in enumerate(L) for c in (0, 1, 2) if len(P) - c >= 3 and abs(t[P[-1 - c][0]] - near) < 0.25]
    outs = [(i, P[c:]) for i, P in enumerate(L) for c in (0, 1, 2) if len(P) - c >= 3 and abs(t[P[c][0]] - near) < 0.25]
    # والضربة الهادية ممكن تطلع خط واحد منكسر، فنقسمه عند كل نقطة قريبة من الضربة
    for i, P in enumerate(L):
        for c in range(3, len(P) - 3):
            if abs(t[P[c][0]] - near) < 0.2:
                ins.append((-1 - len(L) * c - i, P[:c + 1]))
                outs.append((-1 - len(L) * c - i, P[c:]))
    pair = lambda i, j: i == j if i < 0 or j < 0 else i != j
    for i, A in ins:
        a, va, ta = _line(t, A, True)
        for j, B in outs:
            b, vb, tb = _line(t, B, False)
            if not pair(i, j) or not -1.5 * dt <= tb - ta <= 3.5 * dt or abs((ta + tb) / 2 - near) > 0.2:
                continue
            # يلتقون في نفس المكان، والسرعة تغيرت كثير، والمضرب يوصل له
            turn = float(np.hypot(*(vb - va)))
            u = np.linspace(min(ta, tb) - dt, max(ta, tb) + dt, 25)
            gap = np.hypot(*((a + va * (u[:, None] - ta)) - (b + vb * (u[:, None] - tb))).T)
            k = int(gap.argmin())
            c = ((a + va * (u[k] - ta)) + (b + vb * (u[k] - tb))) / 2
            if gap[k] > (0.1 * h + 0.5 * dt * turn) or turn < 1.8 * h or np.hypot(*vb) < 1.2 * h or reach(int(np.abs(t - u[k]).argmin()), c) > REACH:
                continue
            got = (turn / h + 0.15 * (len(A) + len(B)) - 15 * abs(float(u[k]) - near), dict(v="hit", t=float(u[k]), x=float(c[0]), y=float(c[1]), why="", path=[(float(t[j]), x, y) for j, x, y in A + B]))
            best = got if best is None or got[0] > best[0] else best
    if best:
        return best[1]
    # المضرب مر والكرة كملت على نفس خطها؟
    v = np.full(len(t), np.nan)
    v[1:-1] = np.hypot(*(W[2:] - W[:-2]).T) / (t[2:] - t[:-2]) / h
    s = np.where(np.abs(t - near) < 0.1, v, np.nan)
    if np.isfinite(s).any():
        fast = t[int(np.nanargmax(s))]
        for A in L:
            T = np.array([t[j] for j, _, _ in A])
            r = min((reach(j, (x, y)) for j, x, y in A if abs(t[j] - fast) <= 0.12), default=np.inf)
            moves = float(np.hypot(*(np.array(A[-1][1:]) - A[0][1:]))) / h / (T[-1] - T[0])
            q = np.array(A)
            side = [np.array([np.polyfit(T[m], q[m, k], 1)[0] for k in (1, 2)]) for m in (np.abs(T - fast + 0.09) <= 0.1, np.abs(T - fast - 0.09) <= 0.1) if m.sum() >= 3]
            # الجاذبية لحالها تغير السرعة أقل من طولك في الثانية بين القطعتين. أكثر من كذا يعني شيء لمسها
            if len(side) < 2 or np.hypot(*(side[1] - side[0])) > 1.3 * h:
                continue
            if len(A) >= 8 and sum(fast - 0.2 <= x <= fast + 0.1 for x in T) >= 0.8 * 0.3 / dt and T[0] < fast - 0.12 and T[-1] >= fast + 0.1 and r < REACH and moves > 1.2:
                return dict(v="miss", t=float(fast), x=None, y=None, why="", path=[(float(t[j]), x, y) for j, x, y in A])
    return dict(v="unknown", t=None, x=None, y=None, why="ball", path=[])


def see(video: Path, p: Person, near: float, hand: str, fixed: bool, span: tuple[float, float] = (0.0, 1e9)) -> dict:
    """span: المشهد اللي فيه الضربة، عشان ما نخلط مشهدين."""
    none = dict(v="unknown", t=None, x=None, y=None, why="camera", path=[])
    h = p.cut(near - 1.5, near + 1.5).tall
    if not fixed or not np.isfinite(h) or h < 40:
        return none if not fixed else none | dict(why="far")
    F = list(frames(video, 60, max(span[0], near - BEFORE), min(span[1] - 0.05, near + AFTER)))
    # فيديو تحول من 25 إلى 30 لقطة فيه لقطات مكررة، والكرة تبان واقفة فيها. نشيلها
    d = np.array([float(cv2.absdiff(a[1], b[1]).mean()) for a, b in zip(F, F[1:])])
    F = [x for x, keep in zip(F, [True, *(d > 0.1 * np.median(d))]) if keep] if len(d) and np.median(d) > 0 else F
    if len(F) < 12:
        return none | dict(why="short")
    t = np.array([a for a, _ in F])
    at = [int(np.abs(p.t - a).argmin()) for a in t]
    K = [p.kps[i] for i in at]
    w = I[f"{hand}_wrist"]
    W = np.array([k[w, :2] if k[w, 2] > 0.3 else (np.nan, np.nan) for k in K], float)
    S = spots([b for _, b in F], h, K)
    if np.mean([len(x) for x in S]) > 25:
        return none | dict(why="ball")            # الخلفية مليانة ألوان مثل الكرة
    return judge(t, paths(t, S, h), W, h, near)
