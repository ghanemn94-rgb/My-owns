"""ندور الكرة الجاية بالفيزياء، بدون نقاط مؤكدة: تجي مباشرة، أو تطلع فوق الصورة وترجع، أو تنزل الأرض وبعدها تضربها.

نجرب كل مسار يبدأ من عند خصم وينتهي عندك (أو على الأرض قبلك)، ونحسب له دليل: كم مرة كانت فيه نقطة صفراء بالضبط وين لازم تكون الكرة،
وكم مرة ما كانت. النقطة في مكان مليان نقاط دليلها ضعيف، وفي مكان فاضي دليلها قوي. والفيديو اللي ما فيه مسار واضح يرجع بدون جواب.
"""

from __future__ import annotations

import cv2
import numpy as np
from scipy.optimize import least_squares

from ..court import NET, L, W
from .flight import G, Cam, _arc, _clock, _fit, fly

CELL, WIDE, ROUGH = 4, 8.0, 3.5     # خريطة الدليل: حجم الخانة، وأبعد نقطة ناخذها، وسماحية البحث الأول (بكسل)
SIGMA, MISS = 1.5, 0.25     # خطأ مكان الكرة، واحتمال ما تبان وهي داخل الصورة
Z0 = 0.033                  # نص قطر الكرة
LATE = 0.5                  # وقت الضربة من حركة اليد ممكن يتأخر إلى كذا
AGO = 2.5                   # أبعد وقت لضربة الخصم. اللوب يقعد فوق ثانيتين
PROOF, EACH = 80.0, 3.0      # أقل دليل نصدقه: المجموع، ومتوسط اللقطة. من نفس النقاط مقلوبة فوق تحت، وما فيها كرة حقيقية (docs/CLIP_AUDIT.md)
FEW, CLEAR = 35.0, 4.4      # اللوب يطلع من الصورة وتبان منه لقطات قليلة، فنقبل مجموع أقل إذا كل لقطة دليلها قوي
SPIN = 2.0                  # الدوران ينزل الكرة أسرع أو أبطأ من الجاذبية لحالها. نسمح بفرق بهالحدود، وما نقول عنه شيء للاعب
GATES = (6, 4.5, 3.5, 3.5, 3.5)


def clean(D: list) -> list:
    """الكرة تتحرك. نقطة واقفة في نفس مكانها في اللقطات اللي حولها مو كرة."""
    out = []
    for i, d in enumerate(D):
        n = np.zeros(len(d))
        for j in (i - 2, i - 1, i + 1, i + 2):
            if 0 <= j < len(D) and len(D[j]) and len(d):
                n += np.hypot(*np.moveaxis(d[:, None] - D[j][None], 2, 0)).min(1) < 1.2
        out.append(d[n < 3])
    return out


class Sky:
    """نقاط المقطع كله، ومعها خريطة دليل لكل لقطة (شوف proof)، خشنة شوي عشان البحث الأول سريع."""

    def __init__(self, cam: Cam, c: np.ndarray, D: list):
        self.cam, self.c, self.D, self.size = cam, c, D, cam.size
        w, h = self.size[0] // CELL + 1, self.size[1] // CELL + 1
        self.M, r = np.full((len(D), h, w), np.log(MISS), np.float32), int(60 / CELL) * 2 + 1
        for i, d in enumerate(D):
            u = (d / CELL).round().astype(int)
            u = u[(u >= 0).all(1) & (u[:, 0] < w) & (u[:, 1] < h)]
            if len(u):
                m, n = np.full((h, w), 255, np.uint8), np.zeros((h, w), np.float32)
                m[u[:, 1], u[:, 0]] = 0
                np.add.at(n, (u[:, 1], u[:, 0]), 1)
                e, crowd = cv2.distanceTransform(m, cv2.DIST_L2, 5) * CELL, (cv2.boxFilter(n, -1, (r, r), normalize=False) + 0.5) / (r * CELL) ** 2
                self.M[i] = np.log(MISS + (1 - MISS) * np.exp(-e * e / (2 * ROUGH ** 2)) / (2 * np.pi * ROUGH ** 2) / crowd)

    def at(self, uv: np.ndarray, axis: int, v: float) -> np.ndarray:
        """نقطة في الصورة نعرف وحدة من إحداثياتها."""
        d = np.c_[(uv - self.cam.mid) / self.cam.p[6], np.ones(len(uv))] @ self.cam.R * [1, -1, 1]
        return self.cam.eye + d * ((v - self.cam.eye[axis]) / d[:, axis])[:, None]

    def inside(self, uv: np.ndarray) -> np.ndarray:
        return (uv >= 0).all(-1) & (uv[..., 0] < self.size[0]) & (uv[..., 1] < self.size[1])

    def rate(self, P: np.ndarray, fr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(دليل كل مسار) و(مكانه في الصورة). برا الصورة ما ينحسب له ولا عليه."""
        _, h, w = self.M.shape
        uv = self.cam.see(P).reshape(len(P), len(fr), 2)
        x = np.nan_to_num(uv / CELL, nan=-1, posinf=-1, neginf=-1).round().astype(int)
        on = (x >= 0).all(2) & (x[..., 0] < w) & (x[..., 1] < h)
        x[~on] = 0
        v = np.where(on, self.M[fr[None], x[..., 1], x[..., 0]], 0)
        return v.sum(1), uv

    def near(self, fr: np.ndarray, uv: np.ndarray, gate: float) -> dict[int, tuple]:
        out = {}
        for f, a in zip(fr, uv):
            if len(self.D[f]):
                d = np.hypot(*(self.D[f] - a).T)
                if d.min() < gate:
                    out[int(f)] = tuple(self.D[f][int(d.argmin())])
        return out

    def smooth(self, i: int, way: int) -> np.ndarray:
        """نقاط لقطة لها ثنتين بعدها (way=1) أو قبلها (-1) على خط ناعم."""
        d = self.D[i]
        if not 0 <= i + 2 * way < len(self.D) or min(len(d), len(self.D[i + way]), len(self.D[i + 2 * way])) == 0:
            return d[:0]
        b, e, ok = self.D[i + way], self.D[i + 2 * way], np.zeros(len(d), bool)
        v = b[None] - d[:, None]
        n = np.hypot(v[..., 0], v[..., 1])
        for x, y in zip(*np.where((n > 2) & (n < 60))):
            ok[x] = ok[x] or np.hypot(*(e - b[y] - v[x, y]).T).min() < 6
        return d[ok]

    def proof(self, fr: np.ndarray, uv: np.ndarray) -> float:
        """الدليل: لوغاريتم (احتمال اللي شفناه لو هذي الكرة) على (احتماله لو صدفة)."""
        s = 0.0
        for f, a in zip(fr, uv):
            if not self.inside(a):
                continue
            hit = 0.0
            if len(self.D[f]):
                d = np.hypot(*(self.D[f] - a).T)
                e, crowd = float(d.min()), ((d < 60).sum() + 0.5) / (np.pi * 60 ** 2)
                hit = (1 - MISS) * np.exp(-e * e / (2 * SIGMA ** 2)) / (2 * np.pi * SIGMA ** 2) / crowd
            s += float(np.log(MISS + hit))
        return s


def _start(sky: Sky, k: float, rivals: list) -> dict[int, np.ndarray]:
    """لكل لقطة: أماكن ممكنة للكرة عند خصم وهي طالعة من مضربه."""
    out = {}
    for i in np.where((sky.c >= k - AGO) & (sky.c <= k - 0.35))[0]:
        d = sky.smooth(int(i), 1)
        A = [sky.at(d, 1, o[1] + y) for o in rivals for y in (-0.6, 0.3)] if len(d) else []
        A = [a[(np.abs(a[:, 0] - o[0]) < 1.8) & (a[:, 2] > 0.15) & (a[:, 2] < 3.2)] for a, o in zip(A, (o for o in rivals for _ in range(2)))]
        if A and sum(map(len, A)):
            out[int(i)] = np.concatenate(A)
    return out


def _try(sky: Sky, S: dict, ends: list) -> list[tuple]:
    """كل بداية مع كل نهاية. [(الدرجة، نقاطه، آخر لقطة)]"""
    c, got = sky.c, []
    for i, A in S.items():
        for j, end in ends:
            if not 0.3 <= c[j] - c[i] <= AGO:
                continue
            B = end(c[i])
            if not len(B):
                continue
            fr = np.arange(i, j + 1)
            P = _arc(np.repeat(A, len(B), 0), np.tile(B, (len(A), 1)), c[j] - c[i], c[fr] - c[i])
            P = P[(P[..., 2] > -0.05).all(1) & (P[..., 2].max(1) < 10)]
            if len(P):
                s, uv = sky.rate(P, fr)
                for z in np.argsort(-s)[:2]:
                    got.append((float(s[z]), sky.near(fr, uv[z], WIDE), j))
    return sorted(got, key=lambda g: -g[0])


def _settle(sky: Sky, pts: dict, hi: int) -> tuple | None:
    """نعيد: أقرب نقطة للمسار، ثم المسار من النقاط. ست لقطات داخل الصورة بدون كرة تقطعه."""
    q, c = None, sky.c
    for gate in (*GATES, None):
        i = np.array(sorted(pts))
        if len(i) < 7:
            return None
        q, rms, cov, _ = _fit(sky.cam, c[i], np.array([pts[j] for j in i]), q, 40 if gate is None else 10)
        if gate is None:
            return q, rms, cov, pts
        fr = np.arange(max(0, i[0] - 4), hi + 1)
        uv = sky.cam.see(fly(q, c[i[-1]], c[fr]))
        on, near, runs, gap = sky.inside(uv), sky.near(fr, uv, gate), [[]], 0
        for f in fr[on]:
            if int(f) in near:
                if runs[-1] and gap > 5:
                    runs.append([])
                runs[-1].append(int(f))
                gap = 0
            else:
                gap += 1
        pts = {j: near[j] for j in max(runs, key=len)}


def _from(q: np.ndarray, t0: float, first: float, k: float, rivals: list) -> float | None:
    """متى طلعت من عند خصم، أو None. أول لقطاتها ممكن تضيع قدام جسمه، وممكن تكون من قبل ضربته."""
    t = np.arange(first - 0.24, first + 0.5 * (k - first), 0.02)
    X = fly(q, t0, t)
    d = np.min([np.hypot(*(X[:, :2] - np.array(o[:2])).T) for o in rivals], 0)
    d[(X[:, 2] < 0.1) | (X[:, 2] > 3.5)] = np.inf
    return float(t[int(np.argmax(d < d.min() + 0.5))]) if d.min() < 1.8 else None       # أبدر لحظة قريبة منه، عشان ما نضيع أول المسار


def _reach(t: np.ndarray, X: np.ndarray, me: list) -> float | None:
    """متى وصلت لك: أقرب لحظة لمكانك وأنت تقدر تلمسها. الحركة لحالها تغلط في الوقت إلى نص ثانية."""
    d = np.hypot((X[:, 0] - me[0]) * 0.5, X[:, 1] - me[1] + 0.4)
    d[(X[:, 2] < 0) | (X[:, 2] > 3.2) | (np.abs(X[:, 0] - me[0]) > 2.2)] = np.inf
    return float(t[int(d.argmin())]) if d.min() < 1.5 else None


def _met(sky: Sky, pts: dict, t1: float) -> float:
    """لحظة الضربة: إذا كانت الكرة باينة لقطة ورا لقطة وبعدها تركت المسار قبل ما توصل لك بشوي، فالمضرب هو اللي غيّرها."""
    i, n = np.array(sorted(pts)), max(pts)
    dt = float(np.median(np.diff(sky.c)))
    return min(t1, float(sky.c[n]) + dt / 2) if (i > n - 5).sum() >= 4 and t1 - sky.c[n] < 0.3 else t1


def direct(sky: Sky, k: float, rivals: list, me: list, S: dict, top: int = 80) -> dict | None:
    """الكرة ما لمست الأرض. {q, c0, rms, cov, pts, proof}"""
    c, ends = sky.c, []
    for j in np.where((c >= k - 0.22) & (c <= k + 0.01))[0]:
        for d in (1.0, 0.2):
            def end(t0, j=int(j), d=d):
                y0 = rivals[0][1]
                B = sky.at(sky.D[j], 1, y0 + (me[1] - d - y0) * (c[j] - t0) / (k - t0)) if len(sky.D[j]) else np.zeros((0, 3))
                return B[(B[:, 2] > 0.1) & (B[:, 2] < 5) & (np.abs(B[:, 0] - me[0]) < 3.5)]
            ends.append((int(j), end))
    best, seen, went = None, set(), set()
    for _, pts, _ in _try(sky, S, ends):
        if (z := tuple(sorted(pts.items()))) in went or len(went) >= top:
            continue
        went.add(z)
        r = _settle(sky, pts, len(c) - 1)
        if r is None or (key := tuple(sorted(r[3].items()))) in seen:
            continue
        seen.add(key)
        q, rms, cov, pts = r
        last, t = c[max(pts)], np.arange(k - LATE, k + 0.05, 0.01)
        if rms > 2.0 or np.sqrt(cov[1, 1]) * max(rms, 0.7) > 0.9 or (t1 := _reach(t, fly(q, last, t), me)) is None or (t0 := _from(q, last, c[min(pts)], t1, rivals)) is None:
            continue
        fr = np.where((c >= min(max(t0, c[min(pts)]), t1 - 0.3)) & (c <= t1 - 0.02))[0]
        uv = sky.cam.see(fly(q, last, c[fr]))
        e, n = sky.proof(fr, uv), int(sky.inside(uv).sum())
        if best is None or e > best["proof"]:
            best = dict(q=q, c0=float(last), rms=rms, cov=cov, pts=pts, proof=e, seen=n, t0=t0, t1=_met(sky, pts, t1))
    return best


def _two(y: np.ndarray, t: np.ndarray) -> np.ndarray:
    """مكان الكرة قبل النطة وبعدها. y: [x، y، وقت النطة، السرعة قبلها، السرعة بعدها، تسارع الدوران قبلها]"""
    o, a = np.zeros((len(t), 3)), t <= y[2]
    for m, v in ((a, np.r_[y[3:6], y[9]]), (~a, y[6:9])):
        if m.any():
            o[m] = fly(np.r_[y[:2], Z0, v], y[2], t[m])
    return o


def _after(sky: Sky, k: float, me: list, q: np.ndarray, c0: float) -> np.ndarray | None:
    """مسار ينزل الأرض: ندور وش صار بعد النطة لين ضربتك."""
    c, T = sky.c, np.arange(c0, k + 0.05, 0.004)
    X = fly(q, c0, T)
    down = np.where((X[:, 2] < Z0) & (np.r_[0, np.diff(X[:, 2])] < 0))[0]
    if not len(down):
        return None
    tb, p = T[down[0]], X[down[0]]
    v, got = (p - X[down[0] - 1]) / 0.004, None
    if not (NET - 0.5 < p[1] < L + 0.5 and -0.5 < p[0] < W + 0.5) or k - tb < 0.15:
        return None
    at, C = sky.cam.see(p[None])[0], [(tb, p)]
    for f in np.where(np.abs(c - tb) < 0.14)[0]:        # مكان النطة بالضبط: نقطة على الأرض قريبة من اللي توقعناه
        d = sky.D[f][np.hypot(*(sky.D[f] - at).T) < 50] if len(sky.D[f]) else []
        if len(d):
            C += [(c[f], b) for b in sky.at(d, 2, Z0) if np.hypot(*(b - p)[:2]) < 2 and NET < b[1] < L + 0.1]
    for t0, b in C:
        fr = np.where((c > t0) & (c <= k - 0.03))[0]
        for j in [j for j in fr if c[j] - t0 > 0.15 and len(sky.D[j])][::3]:
            dt = c[j] - t0
            for y in np.arange(b[1] - 0.2, min(L + 0.2, max(b[1], me[1]) + 1.5), 0.4):
                B = sky.at(sky.D[j], 1, y)
                B = B[(B[:, 2] > 0.05) & (B[:, 2] < 2.5) & (np.abs(B[:, 0] - me[0]) < 3)]
                up, on = (B[:, 2] - Z0) / dt + G / 2 * dt, np.hypot(B[:, 0] - b[0], B[:, 1] - b[1]) / dt
                ok = (up > -0.3 * v[2]) & (up < -1.1 * v[2]) & (on < 1.15 * np.hypot(*v[:2]))
                if not ok.any():
                    continue
                B, f2 = B[ok], fr[fr <= j]
                s, _ = sky.rate(_arc(np.repeat(np.r_[b[:2], Z0][None], len(B), 0), B, dt, np.r_[0, c[f2] - t0])[:, 1:], f2)
                z = int(s.argmax())
                if got is None or s[z] > got[0]:
                    got = (float(s[z]), np.r_[b[:2], t0, v, (B[z, :2] - b[:2]) / dt, up[ok][z], 0.0])
    return got and got[1]


def bounced(sky: Sky, k: float, rivals: list, me: list, S: dict, top: int = 14) -> dict | None:
    """الكرة نزلت الأرض في نصك وبعدها ضربتها. {y (شوف _two)، rms, cov, pts, pre, post, proof}"""
    c, ends = sky.c, []
    for j in np.where((c >= k - 1.5) & (c <= k - 0.12))[0]:
        d = sky.smooth(int(j), -1)
        if len(d):
            B = sky.at(d, 2, Z0)
            B = B[(B[:, 1] > NET + 0.3) & (B[:, 1] < L + 0.1) & (B[:, 0] > -0.1) & (B[:, 0] < W + 0.1) & (np.abs(B[:, 0] - me[0]) < 5)]
            if len(B):
                ends.append((int(j), lambda t0, B=B: B))
    best, seen = None, set()
    for _, pts, j in _try(sky, S, ends)[:4 * top]:
        r = _settle(sky, pts, min(j + 1, len(c) - 1))
        if r is None or (key := tuple(sorted(r[3]))) in seen or len(seen) >= top:
            continue
        seen.add(key)
        q, last, first = r[0], max(r[3]), min(r[3])
        a, b = fly(q, c[last], np.array([c[first], c[first] + 0.002]))
        y = _after(sky, k, me, np.r_[a, (b - a) / 0.002], float(c[first]))
        if y is None:
            continue
        fr = np.where((np.arange(len(c)) >= first) & (c <= k - 0.03))[0]
        for gate in (9, *GATES[:-1]):
            pts = sky.near(fr, sky.cam.see(_two(y, c[fr])), gate)
            i = np.array(sorted(pts))
            if len(i) < 12:
                break
            uv = np.array([pts[n] for n in i])

            def off(y):
                r = (sky.cam.see(_two(y, c[i])) - uv).ravel()
                return np.r_[np.sign(r) * np.sqrt(2 * (np.sqrt(1 + r * r) - 1)), y[9] / SPIN]
            s = least_squares(off, y, x_scale=[1, 1, 0.05, 2, 5, 3, 2, 3, 3, 2], max_nfev=40)
            y = s.x
        else:
            e = np.hypot(*(sky.cam.see(_two(y, c[i])) - uv).T)
            rms, up, on, t = float(np.sqrt(np.mean(np.minimum(e, 6) ** 2))), -y[8] / y[5], np.hypot(*y[6:8]) / max(np.hypot(*y[3:5]), 0.1), np.arange(max(y[2] + 0.05, k - LATE), k + 0.05, 0.01)
            if rms > 2.0 or not 0.3 < up < 1.1 or on > 1.3 or not NET < y[1] < L + 0.1 or not len(t) or (t1 := _reach(t, _two(y, t), me)) is None or (t0 := _from(np.r_[y[:2], Z0, y[3:6], y[9]], y[2], c[i[0]], y[2], rivals)) is None:
                continue
            fr = np.where((c >= min(max(t0, c[i[0]]), y[2] - 0.2)) & (c <= t1 - 0.02))[0]
            uv, post = sky.cam.see(_two(y, c[fr])), int(((c[i] > y[2]) & (c[i] <= t1)).sum())
            g = sky.proof(fr, uv)
            if post >= 4 and (best is None or g > best["proof"]):
                best = dict(y=y, rms=rms, cov=np.linalg.pinv(s.jac.T @ s.jac), pts=pts, pre=int((c[i] <= y[2]).sum()), post=post, proof=g, seen=int(sky.inside(uv).sum()), t0=t0, t1=max(_met(sky, pts, t1), float(y[2]) + 0.06))
    return best


def trust(b: dict) -> bool:
    each = b["proof"] / max(b["seen"], 1)
    return b["proof"] >= PROOF and each >= EACH or b["proof"] >= FEW and each >= CLEAR


def find(cam: Cam, T: np.ndarray, D: list, k: float, rivals: list, me: list, phases: tuple = (None,)) -> tuple | None:
    """أقوى مسار مباشر وأقوى مسار نازل، لكل ساعة ممكنة للفيديو. ("direct" أو "bounced"، المسار، الساعة) أو None."""
    D, best = clean(D), None
    for ph in phases:
        c = _clock(T, T[0], float(np.median(np.diff(T))), ph)
        sky, kc = Sky(cam, c, D), float(np.interp(k, T, c))
        S = _start(sky, kc, rivals)
        for kind, one in (("direct", direct), ("bounced", bounced)):
            r = one(sky, kc, rivals, me, S)
            if r and (best is None or r["proof"] > best[1]["proof"]):
                best = (kind, r, c)
    return best
