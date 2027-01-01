"""الكرة الجاية لك بالمتر: متى ضربها الخصم، وين مرت، وكم كان ارتفاعها، ووين كانت بتنزل.

كاميرا وحدة ما تعرف البعد لحالها. اللي يعطينا إياه شيئين: خطوط الملعب تعطي الكاميرا كاملة، والجاذبية معروفة. فيه مسار واحد بس
يمر على كل النقاط ويمشي بقانون الجاذبية ومقاومة الهواء. إذا ما انطبق المسار على النقاط، أو كان البعد مو محسوم، نقول ما ندري.
الدوران ما نقيسه ولا ندخله في الحساب.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares

from ..court import NET, L, W, Court
from ..ingest import frames
from .ball import _body
from .follow import Person

G, DRAG = 9.81, 0.0195      # الجاذبية، ومقاومة الهواء لكرة بادل (نص × كثافة الهواء × مساحتها ÷ وزنها)
BACK_S = 1.9                # أبعد وقت ندور فيه قبل ضربتك
FIT_PX, DEPTH_M = 1.8, 0.9  # أكبر خطأ نقبله على النقاط، وأكبر شك في بعد الكرة وقت ضربتك
ENOUGH = 10                 # أقل عدد نقاط. ست نقاط تنطبق على مسارات كثيرة بالصدفة
LOW, HIGH = (22, 40, 95), (85, 255, 255)


def _turn(P: np.ndarray) -> np.ndarray:
    return np.asarray(P, float) * [1, -1, 1] + [0, L, 0]


class Cam:
    """كاميرا كاملة من خطوط الملعب. العالم: x من اليسار، y من الزجاج البعيد لعندك (مثل Court)، وz الارتفاع."""

    def __init__(self, court: Court, size: tuple[int, int]):
        self.court, self.size, self.mid = court, size, np.array(size, float) / 2
        self.flat = Court(court.H, 0.0, court.center, court.scale)      # نفس الملعب بدون تقويس العدسة
        g = np.array([[x, y, 0] for x in np.linspace(0, W, 6) for y in np.linspace(2, 18, 9)], float)
        px = self.flat.to_px(g[:, :2])
        a, best = np.radians(20), None
        # y عندنا يكبر لعند الكاميرا، والدوران يبي العكس، فنقلبه جوا الكاميرا بس
        R = np.array([[1, 0, 0], [0, -np.sin(a), -np.cos(a)], [0, np.cos(a), -np.sin(a)]])
        for f in (0.4, 0.65, 1.0):
            p = np.r_[cv2.Rodrigues(R)[0].ravel(), -R @ np.array([W / 2, -3.0, 4.0]), f * size[0]]
            s = least_squares(lambda q: (self._see(q, g) - px).ravel(), p, x_scale=[0.1, 0.1, 0.1, 1, 1, 1, 300])
            best = s if best is None or s.cost < best.cost else best
        self.p, self.err = best.x, float(np.sqrt(2 * best.cost / len(g)))
        self.R = cv2.Rodrigues(self.p[:3])[0]
        self.eye = _turn(-self.R.T @ self.p[3:6])

    def _see(self, p: np.ndarray, P: np.ndarray) -> np.ndarray:
        q = _turn(P) @ cv2.Rodrigues(p[:3])[0].T + p[3:6]
        return q[:, :2] / q[:, 2:] * p[6] + self.mid

    @property
    def ok(self) -> bool:
        return self.err < 3 and 0.8 < self.eye[2] < 15 and self.p[6] > 0

    def to_flat(self, uv: np.ndarray) -> np.ndarray:
        return self.flat.to_px(self.court.to_m(np.asarray(uv, float).reshape(-1, 2)))

    def see(self, P: np.ndarray) -> np.ndarray:
        """مكان نقطة في الملعب على الصورة، بدون تقويس."""
        return self._see(self.p, np.asarray(P, float).reshape(-1, 3))

    def px(self, P: np.ndarray) -> np.ndarray:
        """مثلها، بس على الصورة الأصلية."""
        return self.court.to_px(self.flat.to_m(self.see(P)))

    def at_z(self, uv: np.ndarray, z: float) -> np.ndarray:
        """نقطة في الصورة نعرف ارتفاعها z عن الأرض: مكانها."""
        d = np.c_[(self.to_flat(uv) - self.mid) / self.p[6], np.ones(len(np.asarray(uv, float).reshape(-1, 2)))] @ self.R * [1, -1, 1]
        return self.eye + d * ((z - self.eye[2]) / d[:, 2])[:, None]

    def at_y(self, uv: np.ndarray, y: float) -> np.ndarray:
        """نقطة في الصورة نعرف بعدها y: مكانها وارتفاعها."""
        d = np.c_[(self.to_flat(uv) - self.mid) / self.p[6], np.ones(len(np.asarray(uv, float).reshape(-1, 2)))] @ self.R * [1, -1, 1]
        return self.eye + d * ((y - self.eye[1]) / d[:, 1])[:, None]


def fly(q: np.ndarray, t0: float, T: np.ndarray, drag: float = DRAG) -> np.ndarray:
    """مكان الكرة في الأوقات T (مرتبة). q: المكان والسرعة عند t0، وممكن سابع: تسارع زايد لتحت من الدوران."""
    T, out, g = np.asarray(T, float), np.zeros((len(T), 3)), G + (q[6] if len(q) > 6 else 0.0)
    acc = lambda v: np.array([0, 0, -g]) - drag * min(float(np.sqrt(v @ v)), 60.0) * v      # الرجوع في الوقت يكبّر السرعة، فنحط لها سقف
    for way in (1, -1):         # قدام في الوقت، وورا
        x, v, t = np.array(q[:3], float), np.array(q[3:6], float), t0
        for i in [i for i in range(len(T)) if (T[i] >= t0) == (way == 1)][::way]:
            n = max(1, int(np.ceil(abs(T[i] - t) / 0.045)))
            h = (T[i] - t) / n
            for _ in range(n):
                m = v + acc(v) * h / 2          # نص الخطوة، أدق بكثير من الخطوة الكاملة
                x, v = x + m * h, v + acc(m) * h
            t, out[i] = T[i], x
    return out


def _fan(Q: np.ndarray, t0: float, T: np.ndarray) -> np.ndarray:
    """fly لعدة مسارات مرة وحدة، بنفس الخطوات. يرجع (المسار، الوقت، 3)."""
    T, out = np.asarray(T, float), np.zeros((len(Q), len(T), 3))
    g = np.zeros((len(Q), 3))
    g[:, 2] = -G - (Q[:, 6] if Q.shape[1] > 6 else 0.0)
    acc = lambda v: g - DRAG * np.minimum(np.sqrt((v * v).sum(1, keepdims=True)), 60.0) * v
    for way in (1, -1):
        x, v, t = Q[:, :3].astype(float), Q[:, 3:6].astype(float), t0
        for i in [i for i in range(len(T)) if (T[i] >= t0) == (way == 1)][::way]:
            n = max(1, int(np.ceil(abs(T[i] - t) / 0.045)))
            h = (T[i] - t) / n
            for _ in range(n):
                m = v + acc(v) * h / 2
                x, v = x + m * h, v + acc(m) * h
            t, out[:, i] = T[i], x
    return out


def _clock(t: np.ndarray, t0: float, dt: float, phase: int | None) -> np.ndarray:
    """الوقت الحقيقي. فيديو تحول من 30 إلى 25 لقطة ناقص لقطة من كل ست، فالكرة تقفز كل خمس لقطات."""
    if phase is None:
        return t
    n = np.round((t - t0) / dt).astype(int) - phase
    return t0 + dt * (phase + 5 * (n // 5) + (n % 5) * 5 / 6)


def _guess(cam: Cam, t: np.ndarray, uv: np.ndarray) -> np.ndarray:
    """بدون مقاومة الهواء المعادلات خطية، ولها حل مباشر. نبدأ منه."""
    M, s = cam.R * [1, -1, 1], t - t[-1]            # الكاميرا: M·P + d
    d = cam.p[3:6] + cam.R @ [0, L, 0]
    n = (uv - cam.mid) / cam.p[6]
    A, b = [], []
    for (u, v), a in zip(n, s):
        for r in (M[0] - u * M[2], M[1] - v * M[2]):
            A.append(np.r_[r, r * a])
        b += [-(d[0] - u * d[2]) + (M[0, 2] - u * M[2, 2]) * G * a * a / 2, -(d[1] - v * d[2]) + (M[1, 2] - v * M[2, 2]) * G * a * a / 2]
    return np.linalg.lstsq(np.array(A), np.array(b), rcond=None)[0]


def _fit(cam: Cam, t: np.ndarray, uv: np.ndarray, q0: np.ndarray | None, most: int = 40) -> tuple[np.ndarray, float, np.ndarray, np.ndarray]:
    def f(q):
        r = (cam.see(fly(q, t[-1], t)) - uv).ravel()
        return np.sign(r) * np.sqrt(2 * (np.sqrt(1 + r * r) - 1))       # نقطة غلط وحدة ما تسحب المسار كله

    def jac(q):         # كل الإزاحات مرة وحدة، أسرع من least_squares لحالها
        d = np.array([1e-4, 1e-4, 1e-4, 1e-3, 1e-3, 1e-3])
        X = _fan(np.r_[q[None], q + np.diag(d)], t[-1], t)
        r = (cam.see(X.reshape(-1, 3)).reshape(7, -1, 2) - uv).reshape(7, -1)
        r = np.sign(r) * np.sqrt(2 * (np.sqrt(1 + r * r) - 1))
        return ((r[1:] - r[0]) / d[:, None]).T

    best = least_squares(f, _guess(cam, t, uv) if q0 is None else q0, jac=jac, x_scale=[1, 1, 1, 2, 5, 3], max_nfev=most)
    e = np.hypot(*(cam.see(fly(best.x, t[-1], t)) - uv).T)
    return best.x, float(np.sqrt(np.mean(np.minimum(e, 6) ** 2))), np.linalg.pinv(best.jac.T @ best.jac), e


def _dots(ims: list, K: list, h: float) -> list[np.ndarray]:
    """كل شيء صغير يتحرك وفيه صفرة. متساهلين هنا، لأن المسار هو اللي يختار."""
    back, out = np.median(np.array(ims[:: max(1, len(ims) // 15)]), 0).astype(np.uint8), []
    for im, k in zip(ims, K):
        m = cv2.inRange(cv2.cvtColor(im, cv2.COLOR_BGR2HSV), LOW, HIGH)
        m[cv2.absdiff(im, back).max(2) <= 18] = 0
        m[_body(k, m.shape, h) > 0] = 0
        _, _, st, ce = cv2.connectedComponentsWithStats(m)
        out.append(ce[1:][(st[1:, 4] >= 3) & (st[1:, 4] <= 0.006 * h * h)])
    return out


def _pale(ims: list, K: list, h: float) -> list[np.ndarray]:
    """مثل _dots، بس نقارن كل نقطة بالخلفية وراها: الكرة البعيدة تطلع باهتة، وتبقى أصفر من اللي وراها."""
    back, out = np.median(np.array(ims[:: max(1, len(ims) // 15)]), 0).astype(np.uint8), []
    b = cv2.cvtColor(back, cv2.COLOR_BGR2LAB).astype(np.int16)
    for im, k in zip(ims, K):
        a = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.int16)
        m = ((a[..., 2] - b[..., 2] >= 8) & (a[..., 0] - b[..., 0] > -12) & (a[..., 0] > 95) & (cv2.absdiff(im, back).max(2) > 16)).astype(np.uint8) * 255
        m[_body(k, m.shape, h) > 0] = 0
        _, _, st, ce = cv2.connectedComponentsWithStats(m)
        out.append(ce[1:][(st[1:, 4] >= 3) & (st[1:, 4] <= 0.006 * h * h) & (st[1:, 2:4].max(1) <= 0.35 * h)])
    return out


def _arc(P: np.ndarray, Q: np.ndarray, d: float, s: np.ndarray) -> np.ndarray:
    """المسار الوحيد من P إلى Q في d ثانية، حل مباشر (المقاومة على السرعة المتوسطة). يرجع (المسار، الوقت، 3)."""
    k = DRAG * np.maximum(np.linalg.norm(Q - P, axis=1), 0.5)[:, None] / d
    e, g = (lambda x: (1 - np.exp(-k * x)) / k), np.array([0, 0, G])
    return P[:, None] + ((Q - P + g * d / k) / e(d))[:, None] * e(s[None])[..., None] - g * (s[None] / k)[..., None]


def incoming(video: Path, court: Court, size: tuple[int, int], p: Person, t: float, path: list, rivals: list, a: float = 0.0, flip: bool = False, me: list | None = None) -> dict:
    """path: نقاط الكرة حول الضربة من ball. a: بداية المشهد. يرجع {v, why, t0, t, start, hit, sd, land, bounced, apex, net, path, seen}.

    t0: أول لحظة صارت الكرة فيها على هالمسار، يعني ضربة الخصم. t: متى وصلتك الكرة. bounced: نزلت الأرض قبل ضربتك.
    كل الأماكن (x, y, z) وأنت في النص القريب. path: الكرة لين أول نطة.
    """
    from . import hunt

    no = lambda why: dict(v="unknown", why=why)
    S = np.array([q for q in path if q[0] <= t + 0.005], float).reshape(-1, 3)
    cam = Cam(court, size)
    if not cam.ok:
        return no("court")
    look = bool(rivals) and me is not None
    F = list(frames(video, 60, max(a, t - (hunt.AGO + 0.1 if look else BACK_S)), t + 0.05))
    if len(F) < 10:
        return no("short")
    T = np.array([x for x, _ in F])
    dt, h = float(np.median(np.diff(T))), p.cut(t - 1.5, t + 1).tall
    if not np.isfinite(h):
        return no("far")
    ims, K = [im for _, im in F], [p.kps[int(np.abs(p.t - x).argmin())] for x in T]
    best, clocks = None, (None, *range(5)) if 0.038 < dt < 0.042 else (None,)
    sure = len(S) >= 6 and S[-1, 0] - S[0, 0] >= 0.15
    if sure:        # نقاط مؤكدة عند المضرب: نبدأ منها ونرجع لورا
        dots, seed = _dots(ims, K, h), [(int(np.abs(T - s).argmin()), u, v) for s, u, v in S if np.abs(T - s).min() < 0.6 * dt]
        for ph in clocks:
            c = _clock(T, T[0], dt, ph)
            pts = {i: (u, v) for i, u, v in seed}
            q, rms, cov, e = _grow(cam, c, pts, dots, size)
            if q is not None and (best is None or (round(rms, 1), -len(pts)) < best[0]):
                best = ((round(rms, 1), -len(pts)), q, rms, cov, pts, c)
    out = _read(cam, best, T, t, rivals, flip, me) if sure else no("ball")
    if out["v"] != "ok" and look:
        real = lambda o: [W - o[0], L - o[1]] if flip else list(o[:2])
        for see in (_dots, _pale):      # الأصفر الواضح أول: نقاطه قليلة فالبحث أسرع وما يتلخبط. وبعده الباهت
            flat = [cam.to_flat(d) if len(d) else np.zeros((0, 2)) for d in see(ims, K, h)]
            r = hunt.find(cam, T, flat, t, [real(o) for o in rivals], real(me), clocks[1:] or clocks)
            if not r or not hunt.trust(r[1]):
                continue
            kind, b, c = r
            new = _read(cam, (0, b["q"], b["rms"], b["cov"], b["pts"], c), T, float(np.interp(b["t1"], c, T)), rivals, flip, me, True) if kind == "direct" else _bounced(b, c, T, flip)
            if new["v"] == "ok":
                return new
    return out


def _bounced(b: dict, c: np.ndarray, T: np.ndarray, flip: bool) -> dict:
    """نفس جواب _read، لكرة نزلت الأرض وبعدها وصلتك. path لين النطة، وrise من النطة لين ضربتك."""
    from .hunt import _two

    y, sd = b["y"], np.sqrt(np.maximum(np.diag(b["cov"]), 0)) * max(b["rms"], 0.7)
    turn = lambda P: np.array([W - P[0], L - P[1], P[2]]) if flip else np.asarray(P)
    r = lambda P: [round(float(v), 2) for v in turn(P)]
    clip = lambda x: round(float(np.interp(x, c, T) if x <= c[-1] else T[-1] + x - c[-1]), 3)
    s, u = np.arange(b["t0"], y[2], 0.02), np.arange(y[2] + 0.001, b["t1"], 0.02)
    X, Y, hit = _two(y, s), _two(y, u), _two(y, np.array([b["t1"]]))[0]
    cross, top, way = np.where(np.diff(np.sign(X[:, 1] - NET)))[0], int(X[:, 2].argmax()), np.array([-1, -1, 1]) if flip else np.ones(3)
    draw, spread = np.random.default_rng(0).multivariate_normal(y[:6], b["cov"][:6, :6] * max(b["rms"], 0.7) ** 2, 24, check_valid="ignore"), []
    for d in [y[:6], *draw]:
        if 0 <= d[0] <= W and 0 <= d[1] <= L:
            p = turn(np.r_[d[:2], 0.033])
            spread.append([clip(d[2]), *(round(float(e), 3) for e in (p[0], p[1], *(d[3:6] * way)))])
    return dict(v="ok", why="", bounced=True, spread=spread, t0=clip(b["t0"]), t=clip(b["t1"]), have=round(float(b["t1"] - b["t0"]), 2), start=r(X[0]), hit=r(hit), sd=[round(float(v), 2) for v in sd[:3]], fit=round(b["rms"], 2), seen=len(b["pts"]),
                apex=[clip(s[top]), *r(X[top])], net=r(X[cross[0]]) if len(cross) else None, land=[clip(y[2]), *r(np.r_[y[:2], 0.033])], wall=False, path=[[clip(a), *r(p)] for a, p in zip(s[::2], X[::2])], rise=[[clip(a), *r(p)] for a, p in zip(u[::2], Y[::2])],
                keeps=[round(float(-y[8] / y[5]), 2), round(float(np.hypot(*y[6:8]) / max(np.hypot(*y[3:5]), 0.1)), 2)])


def _read(cam: Cam, best: tuple | None, T: np.ndarray, t: float, rivals: list, flip: bool, me: list | None, hunted: bool = False) -> dict:
    """المسار اللي طلع: هل نصدقه؟ ووش يقول عن الكرة؟ hunted: من hunt، وهناك انفحص بدليل أقوى من عدد النقاط."""
    no = lambda why: dict(v="unknown", why=why)
    if best is None or best[2] > (2.0 if hunted else FIT_PX):
        return no("path")
    _, q, rms, cov, pts, c = best
    first, last = min(pts), max(pts)
    k = float(np.interp(t, T, c))
    at = lambda s: fly(q, c[last], np.array([s]))[0]
    if at(k)[2] < 0.1 and 0 < k - c[last] < 0.2:        # لحظة الضربة متأخرة شوي: الكرة ما كملت لتحت الأرض، فناخذ آخر مكان شفناها فيه
        k = float(c[last])
    # الشك: كم يتغير بعد الكرة وقت الضربة لو غلطت النقاط بمقدار الخطأ اللي شفناه
    sd = np.sqrt(np.maximum(np.diag(cov), 0)) * max(rms, 0.7)
    if sd[1] > DEPTH_M:
        return no("depth")
    turn = lambda P: np.array([W - P[0], L - P[1], P[2]]) if flip else np.asarray(P)
    s = np.arange(c[first], k + 2.5, 0.02)
    X = fly(q, c[last], s)
    dist = lambda P: min(float(np.hypot(*(turn(P)[:2] - np.array(o[:2])))) for o in rivals)
    if rivals and dist(X[0]) > 2.5:         # أول لقطات الكرة تضيع قدام جسم الخصم. نكمل المسار لورا ربع ثانية بالكثير لين يوصل له
        b = np.arange(c[first] - 0.24, c[first], 0.02)
        Y = fly(q, c[last], b)
        z = int(np.argmin([dist(y) if y[2] > 0.15 else np.inf for y in Y]))
        if dist(Y[z]) < 1.8 and Y[z][2] > 0.15:
            s, X = np.r_[b[z:], s], np.r_[Y[z:], X]
    # الخصم يضرب الكرة وهي عنده أو قدامه بشوي، فلو رجع المسار ورا ظهره نبدأ من عنده
    far = np.array([turn(x)[1] for x in X])
    o = min(rivals, key=lambda o: np.hypot(*(turn(X[0])[:2] - np.array(o))), default=None)
    i = int(np.argmax(far >= o[1])) if o is not None and far[0] < o[1] else 0
    s, X = s[i:], X[i:]
    down = np.where((X[:, 2] < 0.033) & (s > k - 0.3))[0]
    end = int(down[0]) if len(down) else len(X) - 1
    start, hit = X[0], at(k)
    r = lambda P: [round(float(v), 2) for v in turn(P)]
    clip = lambda x: round(float(np.interp(x, c, T) if x <= c[-1] else T[-1] + x - c[-1]), 3)        # من الوقت الحقيقي لوقت الفيديو
    near = min((float(np.hypot(*(turn(start)[:2] - np.array(o)))) for o in rivals), default=None)
    # نصدقه إذا بدأ من عند خصم، ووصل لمكانك أنت، ومعه نقاط كفاية
    if near is None or near > 2.5 or turn(start)[1] > NET or start[2] < 0.15 or len(pts) < (7 if hunted else ENOUGH) or me is not None and abs(turn(hit)[1] - me[1]) > 2.0:
        return no("path")
    cross = np.where(np.diff(np.sign(X[:, 1] - NET)))[0]
    top = int(X[: end + 1, 2].argmax())
    glass = np.where((X[: end + 1, 1] > L) | (X[: end + 1, 1] < 0))[0]
    # كل المسارات اللي تناسب نفس النقاط: من خطأ القياس نفسه، عشان ما نبني توقع على مسار واحد
    draw, spread = np.random.default_rng(0).multivariate_normal(q, cov * max(rms, 0.7) ** 2, 24, check_valid="ignore"), []
    for d in [q, *draw]:
        Y = fly(d, c[last], g := np.arange(k, k + 2.5, 0.02))
        z = np.where(Y[:, 2] < 0.033)[0]
        n = int(z[0]) if len(z) else 0
        if n > 0 and not ((Y[:n, 1] > L) | (Y[:n, 0] < 0) | (Y[:n, 0] > W)).any():
            u, w = turn(Y[n]), (Y[n] - Y[n - 1]) / 0.02 * ([-1, -1, 1] if flip else 1)
            spread.append([clip(g[n]), *(round(float(e), 3) for e in (u[0], u[1], *w))])
    return dict(v="ok", why="", bounced=False, spread=spread, t0=clip(s[0]), t=round(float(t), 3), have=round(k - float(s[0]), 2), start=r(start), hit=r(hit), sd=[round(float(v), 2) for v in sd[:3]], fit=round(rms, 2), seen=len(pts),
                apex=[clip(s[top]), *r(X[top])], net=r(X[cross[0]]) if len(cross) else None,
                land=[clip(s[end]), *r(X[end])] if len(down) else None, wall=bool(len(glass)), path=[[clip(a), *r(b)] for a, b in zip(s[: end + 1: 2], X[: end + 1: 2])])


def _grow(cam: Cam, c: np.ndarray, pts: dict, dots: list, size: tuple) -> tuple:
    """نبدأ من النقاط المؤكدة قبل ضربتك، ونرجع لورا لقطة لقطة لين تطلع الكرة عن المسار: هناك ضربها الخصم."""
    def fit(q0=None):
        i = np.array(sorted(pts))
        return _fit(cam, c[i], cam.to_flat(np.array([pts[j] for j in i])), q0)

    q, rms, cov, e = fit()
    bad = [i for i, x in zip(sorted(pts), e) if x > 5]
    if len(bad) and len(pts) - len(bad) >= 5:
        for i in bad:
            del pts[i]
        q, rms, cov, e = fit(q)
    if rms > 2.5 * FIT_PX:
        return None, rms, cov, e
    miss, i = 0, min(pts) - 1
    while i >= 0 and miss < 5:
        last = max(pts)
        w = cam.px(fly(q, c[last], np.array([c[i]])))[0]
        if not (0 <= w[0] < size[0] and 0 <= w[1] < size[1]):       # طلعت فوق الصورة، ممكن ترجع
            i, miss = i - 1, miss + 0.25
            continue
        d = np.hypot(*(dots[i] - w).T) if len(dots[i]) else np.zeros(0)
        gate = 5 + 2.5 * (min(pts) - i)
        if len(d) and d.min() < gate:
            old = dict(pts)
            pts[i] = tuple(dots[i][int(d.argmin())])
            q2, rms2, cov2, e2 = fit(q)
            if rms2 < max(FIT_PX, 1.3 * rms) and e2[0] < 3.5:
                q, rms, cov, e, miss = q2, rms2, cov2, e2, 0
            else:
                pts.clear()
                pts.update(old)
                miss += 1
        else:
            miss += 1
        i -= 1
    while len(pts) > 6 and e[0] > 1.6:          # أول النقاط ممكن تكون من قبل ضربة الخصم
        del pts[min(pts)]
        q, rms, cov, e = fit(q)
    return q, rms, cov, e
