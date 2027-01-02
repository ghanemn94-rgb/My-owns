"""يلقى الملعب في الصورة: كاميرا حقيقية (مكان وزاوية وعدسة) تخلي كل الخطوط وشريط الشبكة في مكانها.

شريط الشبكة أبيض وبعرض الملعب، ويشبه خط الإرسال البعيد. عشان كذا نحسب مكانه هو بعد، وأي حل يخلي خط بدون تفسير ينزل.
"""

from __future__ import annotations

import cv2
import numpy as np

from .court import L, NET, SERVICE, W, Court

WIDTH = 1280            # عرض الصورة وقت البحث
BINS = 12               # اتجاهات الخطوط، كل 15 درجة
FAR_Y, NEAR_Y = NET - SERVICE, NET + SERVICE
#        الارتفاع، البعد خلف الملعب، x، فتحة العدسة، الميل، اللفة، الدوران
LOW = np.array([0.8, -0.3, -2.0, 38.0, -4.0, -32.0, -6.0])
HIGH = np.array([10.0, 16.0, 12.0, 118.0, 50.0, 32.0, 6.0])
STEP = np.array([0.02, 0.04, 0.03, 0.2, 0.05, 0.05, 0.05])
START = 15000           # كاميرات عشوائية نجربها فوق التخمينات


def tape(x: np.ndarray) -> np.ndarray:
    """ارتفاع وسط الشريط الأبيض: 88 سم بالنص و92 عند الأطراف."""
    return 0.85 + 0.04 * np.abs(np.asarray(x) - W / 2) / (W / 2)


def _seg(a, b, n: int) -> np.ndarray:
    return np.array(a, float) + (np.array(b, float) - np.array(a, float)) * np.linspace(0, 1, n)[:, None]


def _model(n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """نقاط الخطوط واتجاهها ورقم خطها. 0 القريب، 1 النص القريب، 2 الشبكة، 3 النص البعيد، 4 البعيد، 5 بعد نهايات الخطوط (لازم فاضي)،
    6 و7 طرف الأرضية يمين ويسار، 8 أسفل الجدار البعيد."""
    m, e = W / 2, max(3, n // 5)
    s = [_seg((0.1, NEAR_Y, 0), (W - 0.1, NEAR_Y, 0), n), _seg((m, NET + 0.3, 0), (m, NEAR_Y, 0), n), _seg((0.1, NET, 0), (W - 0.1, NET, 0), n),
         _seg((m, FAR_Y, 0), (m, NET - 0.3, 0), n), _seg((0.1, FAR_Y, 0), (W - 0.1, FAR_Y, 0), n),
         _seg((m, 0.7, 0), (m, FAR_Y - 0.45, 0), e), _seg((m, NEAR_Y + 0.35, 0), (m, L - 0.9, 0), e)]
    s += [_seg((x, y, 0), (x + 0.9 * np.sign(x - m), y, 0), e) for y in (FAR_Y, NEAR_Y) for x in (-0.25, W + 0.25)]
    s += [_seg((0, 0.3, 0), (0, L - 0.5, 0), n), _seg((W, 0.3, 0), (W, L - 0.5, 0), n), _seg((0.3, 0, 0), (W - 0.3, 0, 0), n)]
    s[2][:, 2] = tape(s[2][:, 0])
    k = (0, 1, 2, 3, 4, 5, 5, 5, 5, 5, 5, 6, 7, 8)
    d = [np.tile(np.eye(3)[int(abs(q[-1, 1] - q[0, 1]) > 0.1)] * 0.05, (len(q), 1)) for q in s]
    return np.concatenate(s), np.concatenate(d), np.concatenate([np.full(len(q), i) for i, q in zip(k, s)])


def cameras(q: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """(N,7) أوصاف كاميرات إلى (N,3,4) مصفوفات إسقاط."""
    w, h = size
    hh, back, cx, fov, pitch, yaw, roll = q.T
    p, a, r = np.radians(pitch), np.radians(yaw), np.radians(roll)
    f = max(w, h) / 2 / np.tan(np.radians(fov) / 2)
    z, o = np.zeros(len(q)), np.ones(len(q))
    fw = np.stack([np.cos(p) * np.sin(a), -np.cos(p) * np.cos(a), -np.sin(p)], 1)
    rt = np.stack([np.cos(a), np.sin(a), z], 1)
    dn = np.stack([-np.sin(p) * np.sin(a), np.sin(p) * np.cos(a), -np.cos(p)], 1)
    c, s = np.cos(r)[:, None], np.sin(r)[:, None]
    R = np.stack([c * rt - s * dn, s * rt + c * dn, fw], 1)
    K = np.stack([np.stack([f, z, o * w / 2], 1), np.stack([z, f, o * h / 2], 1), np.stack([z, z, o], 1)], 1)
    C = np.stack([cx, L + back, hh], 1)
    return K @ np.concatenate([R, -(R @ C[..., None])], 2)


def _project(P: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    q = np.einsum("nij,kj->nki", P, np.c_[X, np.ones(len(X))])
    ok = q[..., 2] > 0.2
    return q[..., :2] / np.where(ok, q[..., 2], 1.0)[..., None], ok


class Lines:
    """خطوط فاتحة رفيعة في الصورة، وكم يبعد كل بكسل عن أقرب خط بنفس الاتجاه."""

    either = named = False
    weight = np.array([1.0, 1.0, 1.2, 0.6, 0.8, 1.6, 0.35, 0.35, 0.35])     # وزن كل خط. البعيد رفيع وممكن ما يبان، فوزنه أقل من القريب

    def __init__(self, img: np.ndarray):
        self.h, self.w = img.shape[:2]
        g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (3, 3), 0)
        k = int(self.w / 1280 * 23) | 1
        hat = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, np.ones((k, k), np.uint8)).astype(np.float32)
        sat = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 1]
        gx, gy = cv2.Sobel(hat, cv2.CV_32F, 1, 0), cv2.Sobel(hat, cv2.CV_32F, 0, 1)
        b = lambda a: cv2.GaussianBlur(a, (0, 0), 2.5)
        xx, yy, xy = b(gx * gx), b(gy * gy), b(gx * gy)
        turn = np.sqrt((xx - yy) ** 2 + 4 * xy * xy)
        noise = max(7.0, 3.0 * float(np.median(hat)) + 4)
        on = (hat > noise) & (turn / (xx + yy + 1e-3) > 0.6) & (sat < 150)
        ang = (np.degrees(0.5 * np.arctan2(2 * xy, xx - yy)) + 90) % 180      # اتجاه الخط نفسه
        n, lab, st, _ = cv2.connectedComponentsWithStats(on.astype(np.uint8), connectivity=8)
        on = np.isin(lab, [i for i in range(1, n) if max(st[i, 2], st[i, 3]) > self.w * 0.02])
        self.on = on
        c = cv2.GaussianBlur(img, (5, 5), 0)
        gx, gy = (np.take_along_axis(q, np.abs(q).argmax(2)[..., None], 2)[..., 0] for q in (cv2.Sobel(c, cv2.CV_16S, 1, 0).astype(np.float32), cv2.Sobel(c, cv2.CV_16S, 0, 1).astype(np.float32)))
        edge = np.zeros(on.shape, bool)
        for ch in cv2.split(c):
            edge |= cv2.Canny(ch, 25, 60) > 0
        self.dt = np.stack([self._maps(on, ang), self._maps(edge, (np.degrees(np.arctan2(gy, gx)) + 90) % 180)])     # خط أبيض، أو حد بين لونين
        if self.either:
            # الشريط الأسود عريض ومعتم، وخيوط الشبكة رفيعة تختفي مع التنعيم
            soft = cv2.GaussianBlur(g, (0, 0), 2.5)
            low = cv2.morphologyEx(soft, cv2.MORPH_BLACKHAT, np.ones((k, k), np.uint8)).astype(np.float32)
            gx, gy = cv2.Sobel(low, cv2.CV_32F, 1, 0), cv2.Sobel(low, cv2.CV_32F, 0, 1)
            xx, yy, xy = b(gx * gx), b(gy * gy), b(gx * gy)
            ink = (low > max(18.0, 3.0 * float(np.median(low)) + 8)) & (np.sqrt((xx - yy) ** 2 + 4 * xy * xy) / (xx + yy + 1e-3) > 0.6)
            dark = self._maps(ink, (np.degrees(0.5 * np.arctan2(2 * xy, xx - yy)) + 90) % 180)
            self.dt = np.stack([*self.dt, self.dt.min(0), np.minimum(self.dt[0], dark)])

    def _maps(self, on: np.ndarray, ang: np.ndarray) -> np.ndarray:
        out = np.empty((BINS, self.h, self.w), np.float32)
        for i in range(BINS):
            off = np.abs((ang - (i + 0.5) * 180 / BINS + 90) % 180 - 90)
            out[i] = cv2.distanceTransform(255 - (on & (off < 15)).astype(np.uint8) * 255, cv2.DIST_L2, 5)
        return out

    def place(self, P: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return _project(P, X)

    def far(self, P: np.ndarray, X: np.ndarray, D: np.ndarray, kind: np.ndarray, cap: float) -> tuple[np.ndarray, np.ndarray]:
        """(المسافة لأقرب خط بنفس الاتجاه، هل النقطة داخل الصورة) لكل كاميرا وكل نقطة."""
        u, a = self.place(P, X)
        v, b = self.place(P, X + D)
        x, y = np.rint(np.clip(u[..., 0], -9, self.w + 9)).astype(int), np.rint(np.clip(u[..., 1], -9, self.h + 9)).astype(int)
        ok = a & b & (x >= 0) & (x < self.w) & (y >= 0) & (y < self.h)
        t = np.degrees(np.arctan2(v[..., 1] - u[..., 1], v[..., 0] - u[..., 0])) % 180
        i = np.minimum((t / 180 * BINS).astype(int), BINS - 1)
        return np.where(ok, np.minimum(self.dt[kind[None], i, np.clip(y, 0, self.h - 1), np.clip(x, 0, self.w - 1)], cap), cap), ok


def _edge(ln: Lines, k: np.ndarray) -> np.ndarray:
    """0 خط أبيض، 1 حد بين لونين، 2 أي واحد منهم لأن خط الإرسال البعيد باهت، 3 شريط أبيض أو أسود للشبكة."""
    if ln.named:                # courtai.py: كل خط له خريطته
        return k
    if not ln.either:
        return (k >= 6).astype(int)
    return np.array([0, 0, 3, 2, 2, 0, 1, 1, 1])[k]


def _residual(ln: Lines, q: np.ndarray, model, cap: float) -> np.ndarray:
    """(N, نقاط) بين 0 و1. آخر خط معكوس: الخسارة لما يكون فيه خط في مكان لازم يكون فاضي."""
    X, D, k = model
    d, ok = ln.far(cameras(q, (ln.w, ln.h)), X, D, _edge(ln, k), cap)
    r = d / cap
    end = k == 5
    r[:, end] = np.where(ok[:, end], np.maximum(0.0, 1 - d[:, end] / min(cap, 5.0)), 0.0)
    r[:, ~end] = np.where(ok[:, ~end], r[:, ~end], 0.55)       # طرف خط برا الصورة: لا يثبت ولا ينفي
    return r * np.sqrt(ln.weight[k] / (k == 0).sum())


def _polish(ln: Lines, q: np.ndarray, model, cap: float, rounds: int) -> tuple[np.ndarray, np.ndarray]:
    """يقرّب كل الكاميرات سوا بخطوات صغيرة."""
    q, lam = q.copy(), np.full(len(q), 1.0)
    r = _residual(ln, q, model, cap)
    c = (r ** 2).sum(1)
    h = STEP * max(1.0, cap / 6)
    for _ in range(rounds):
        J = np.stack([(_residual(ln, np.clip(q + h * e, LOW, HIGH), model, cap) - r) / 1.0 for e in np.eye(7)], 2)
        A = np.einsum("nki,nkj->nij", J, J)
        A += (lam[:, None] * (np.einsum("nii->ni", A) + 1e-4))[..., None] * np.eye(7)
        d = np.linalg.solve(A, -np.einsum("nki,nk->ni", J, r)[..., None])[..., 0]
        new = np.clip(q + np.clip(d, -12, 12) * h, LOW, HIGH)
        r2 = _residual(ln, new, model, cap)
        c2 = (r2 ** 2).sum(1)
        up = c2 < c
        q[up], r[up], c[up] = new[up], r2[up], c2[up]
        lam = np.where(up, lam * 0.4, lam * 4).clip(1e-3, 1e4)
    return q, c


def _corners(q: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    u, _ = _project(cameras(q, size), np.array([[0, FAR_Y, 0], [W, FAR_Y, 0], [W, NEAR_Y, 0], [0, NEAR_Y, 0], [0, NET, 0], [W, NET, 0]], float))
    return np.clip(u, -3 * size[0], 4 * size[0])


def _guesses(ln: Lines, joints: int = 12, across: int = 7) -> np.ndarray:
    """تخمينات من الخطوط نفسها: ملتقى خط النص مع خط الإرسال القريب، وفوقه خطين: واحد شريط الشبكة وواحد خط الإرسال البعيد.

    ما نعرف أي خط هو الشبكة، فنجرب كل الأزواج. كل صف 8 أرقام: x وy الملتقى، ميله، ميل خط النص، ثم لكل خط من الاثنين (y عند خط النص، الميل).
    """
    s = cv2.HoughLinesP(ln.on.astype(np.uint8) * 255, 1, np.pi / 360, 45, minLineLength=int(ln.w * 0.04), maxLineGap=int(ln.w * 0.015))
    if s is None:
        return np.zeros((0, 8))
    s = s.reshape(-1, 4).astype(float)
    a = np.degrees(np.arctan2(s[:, 3] - s[:, 1], s[:, 2] - s[:, 0])) % 180
    size, flat = np.hypot(s[:, 2] - s[:, 0], s[:, 3] - s[:, 1]), np.minimum(a, 180 - a) < 22
    h, d = s[flat][np.argsort(-size[flat])][:90], s[~flat][np.argsort(-size[~flat])][:60]
    if not len(h) or not len(d):
        return np.zeros((0, 8))
    h = np.where((h[:, 0] <= h[:, 2])[:, None], h, h[:, [2, 3, 0, 1]])
    d = np.where((d[:, 1] <= d[:, 3])[:, None], d, d[:, [2, 3, 0, 1]])
    k, wide = (h[:, 3] - h[:, 1]) / (h[:, 2] - h[:, 0]), h[:, 2] - h[:, 0]
    found = []
    for u1, v1, u2, v2 in d:
        c = (u2 - u1) / (v2 - v1)
        y = (h[:, 1] + k * (u1 - h[:, 0] - c * v1)) / (1 - k * c)
        x = u1 + c * (y - v1)
        on = (x > h[:, 0] - 0.03 * ln.w) & (x < h[:, 2] + 0.03 * ln.w)
        for i in np.flatnonzero(on & (np.abs(y - v2) < 0.03 * ln.w)):
            up = [j for j in np.flatnonzero(on & (y < y[i] - 0.05 * ln.h)) if abs(k[j] - k[i]) < 0.35]
            pick: list[int] = []
            for j in sorted(up, key=lambda j: -wide[j]):
                if all(abs(y[j] - y[t]) > 0.004 * ln.w for t in pick) and len(pick) < across:
                    pick.append(j)
            found.append((wide[i] + v2 - v1, x[i], y[i], k[i], c, [(y[j], k[j]) for j in pick]))
    out, seen = [], []
    for _, x, y, m, c, up in sorted(found, key=lambda o: -o[0]):
        if any(abs(x - p) + abs(y - q) + 60 * abs(c - r) < 0.012 * ln.w for p, q, r in seen):
            continue
        seen.append((x, y, c))
        out += [(x, y, m, c, *t, *f) for t in up for f in up if t[0] != f[0]]
        if len(seen) == joints:
            break
    return np.array(out).reshape(-1, 8)


def _solve(g: np.ndarray, size: tuple[int, int], rng: np.random.Generator) -> np.ndarray:
    """أقرب كاميرا لكل تخمين، من عدة بدايات."""
    if not len(g):
        return np.zeros((0, 7))
    g = np.repeat(g, int(np.clip(4000 // len(g), 8, 150)), 0)
    q = _start(rng, len(g))
    X = np.array([[W / 2, NEAR_Y, 0], [W / 2 + 1, NEAR_Y, 0], [W / 2, NET, 0.85], [W / 2 + 1, NET, 0.85], [W / 2, FAR_Y, 0], [W / 2 + 1, FAR_Y, 0]])
    x, y, m, c, ty, tk, fy, fk = g.T
    arm = 0.12 * size[0]

    def miss(q):
        u = np.clip(_project(cameras(q, size), X)[0], -4e3, 8e3)
        lean = lambda i: (u[:, i + 1, 1] - u[:, i, 1]) / np.where(np.abs(u[:, i + 1, 0] - u[:, i, 0]) < 1, 1, u[:, i + 1, 0] - u[:, i, 0])
        above = lambda i, y0, k: u[:, i, 1] - (y0 + k * (u[:, i, 0] - (x + c * (y0 - y))))
        r = np.stack([u[:, 0, 0] - x, u[:, 0, 1] - y, arm * (lean(0) - m), above(2, ty, tk), arm * 0.5 * (lean(2) - tk), above(4, fy, fk),
                      arm * 0.4 * (lean(4) - fk), u[:, 4, 0] - (x + c * (u[:, 4, 1] - y))], 1)
        return np.clip(r, -900, 900)

    r, lam, box = miss(q), np.full(len(q), 0.1), HIGH - LOW
    best = (r ** 2).sum(1)
    for _ in range(22):
        J = np.stack([(miss(q + STEP * e) - r) / (STEP[i] / box[i]) for i, e in enumerate(np.eye(7))], 2)
        A = np.einsum("nki,nkj->nij", J, J)
        A += (lam[:, None] * np.einsum("nii->ni", A) + 1.0)[..., None] * np.eye(7)
        d = np.linalg.solve(A, -np.einsum("nki,nk->ni", J, r)[..., None])[..., 0]
        new = np.clip(q + np.clip(d, -0.25, 0.25) * box, LOW, HIGH)
        r2 = miss(new)
        c2 = (r2 ** 2).sum(1)
        up = c2 < best
        q[up], r[up], best[up] = new[up], r2[up], c2[up]
        lam = np.where(up, lam * 0.3, lam * 5).clip(1e-6, 1e6)
    return q[best < (0.05 * size[0]) ** 2]


def _start(g: np.random.Generator, n: int) -> np.ndarray:
    q = LOW + (HIGH - LOW) * g.random((n, 7))
    q[:, 0] = np.exp(g.uniform(np.log(LOW[0]), np.log(HIGH[0]), n))
    q[:, 1] = np.where(g.random(n) < 0.4, g.uniform(-0.2, 1.0, n), g.uniform(0, HIGH[1], n))
    q[:, 5] = np.clip(g.normal(0, 9, n), LOW[5], HIGH[5])
    q[:, 6] = np.clip(g.normal(0, 1.8, n), LOW[6], HIGH[6])
    return q


def _search(ln: Lines, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """أفضل كاميرات مختلفة عن بعض، والأفضل أول."""
    g = np.random.default_rng(seed)
    q = np.concatenate([_start(g, START), _solve(_guesses(ln), (ln.w, ln.h), g)])
    of = np.arange(len(q)) >= START
    u, ok = _project(cameras(q, (ln.w, ln.h)), np.array([[5, NEAR_Y, 0], [5, NET, 0.85], [5, FAR_Y, 0], [2, FAR_Y, 0], [8, FAR_Y, 0]], float))
    see = ok.all(1) & ((u[..., 1] > 0.02 * ln.h) & (u[..., 1] < 1.02 * ln.h) & (u[..., 0] > 0) & (u[..., 0] < ln.w)).all(1) & (u[:, 0, 1] - u[:, 1, 1] > 0.08 * ln.h)
    q, of = q[see], of[see]
    if not len(q):
        return q, np.zeros(0)
    m = _model(14)
    c = np.concatenate([(_residual(ln, p, m, 25.0) ** 2).sum(1) for p in np.array_split(q, max(1, len(q) // 4000))])
    o = np.argsort(c)
    q = np.concatenate([q[o[of[o]]][:240], q[o[~of[o]]][:80]])
    q, c = _polish(ln, q, _model(18), 25.0, 9)
    q = q[np.argsort(c)[:90]]
    q, c = _polish(ln, q, _model(28), 12.0, 9)
    q = q[np.argsort(c)[:45]]
    q, c = _polish(ln, q, _model(48), 6.0, 12)
    q, c = _polish(ln, q[np.argsort(c)[:14]], _model(64), 6.0, 18)
    o = np.argsort(c)
    q, c = q[o], c[o]
    k, keep = _corners(q, (ln.w, ln.h)), []
    for i in range(len(q)):
        if all(np.abs(k[i] - k[j]).max() > 0.02 * ln.w for j in keep):
            keep.append(i)
    return q[keep], c[keep]


def support(ln: Lines, P: np.ndarray, near: float = 3.0) -> dict[str, float | None]:
    """كم من كل خط له أثر في الصورة. None إذا أغلبه برا الصورة."""
    X, D, k = _model(80)
    d, ok = ln.far(P[None], X, D, _edge(ln, k), 99.0)
    out = {}
    for i, n in enumerate(("near", "mid_near", "net", "mid_far", "far", "beyond", "left", "right", "wall")):
        m = (k == i) & ok[0]
        out[n] = float((d[0][m] < near).mean()) if m.sum() >= 24 else None
    return out


def trust(s: dict[str, float | None], cost: float, other: float | None) -> float:
    """الثقة من أضعف خط مو من المتوسط. وتنزل إذا أطراف الأرضية مو في مكانها، أو فيه ملعب ثاني يفسر الصورة بنفس القوة."""
    v = [s[k] if s[k] is not None else 0.4 for k in ("near", "net", "far")] + [s["mid_near"] or 0.0]
    a = float(np.clip((min(v) - 0.35) / 0.5, 0, 1)) * float(np.mean(v))
    a *= float(np.clip((1.0 - cost) / 0.35, 0, 1)) * float(np.clip(1 - 1.5 * (s["beyond"] or 0.0), 0, 1))
    edges = [s[k] for k in ("left", "right", "wall") if s[k] is not None]
    a *= float(np.clip((np.mean(edges) - 0.2) / 0.5, 0.2, 1)) if edges else 0.5
    if other is not None:
        a *= float(np.clip((other / max(cost, 1e-3) - 1.05) / 0.45, 0, 1))
    return a


LENS = np.array([0.0, 0.7])         # تقويس العدسة اللي نبحث فيه


def bend(u: np.ndarray, k1: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """عكس Court.undistort: من مكان النقطة بدون تقويس إلى مكانها في الصورة نفسها. k1 رقم لكل كاميرا، وما يقل عن صفر."""
    mid, half = np.array(size, float) / 2, size[0] / 2
    d = (u - mid) / half
    r = np.linalg.norm(d, axis=-1, keepdims=True)
    k = np.maximum(np.asarray(k1, float), 1e-6).reshape(-1, 1, 1)
    p = 2 / np.sqrt(3 * k) * np.sinh(np.arcsinh(1.5 * r * np.sqrt(3 * k)) / 3)
    return d * np.where(r > 1e-9, p / np.maximum(r, 1e-9), 1.0) * half + mid


class Bent(Lines):
    """نفس Lines، بس على الصورة الأصلية المقوّسة: كل كاميرا معها تقويسها."""

    k1: np.ndarray
    either = True
    weight = np.array([1.0, 1.0, 0.8, 0.4, 0.8, 1.6, 0.8, 0.8, 0.8])       # أطراف الأرضية أوضح دليل لما الخطوط ناقصة

    def place(self, P: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        u, ok = _project(P, X)
        return bend(np.clip(u, -9e3, 9e3), self.k1, (self.w, self.h)), ok


def _polish_bent(ln: Bent, q: np.ndarray, model, cap: float, rounds: int) -> tuple[np.ndarray, np.ndarray]:
    """مثل _polish، والتقويس ثامن رقم يتحرك مع الكاميرا."""
    lo, hi, h = np.r_[LOW, LENS[0]], np.r_[HIGH, LENS[1]], np.r_[STEP, 0.004] * max(1.0, cap / 6)

    def res(q):
        ln.k1 = q[:, 7]
        return _residual(ln, q[:, :7], model, cap)

    q, lam = np.clip(q, lo, hi), np.full(len(q), 1.0)
    r = res(q)
    c = (r ** 2).sum(1)
    for _ in range(rounds):
        J = np.stack([res(np.clip(q + h * e, lo, hi)) - r for e in np.eye(8)], 2)
        A = np.einsum("nki,nkj->nij", J, J)
        A += (lam[:, None] * (np.einsum("nii->ni", A) + 1e-4))[..., None] * np.eye(8)
        d = np.linalg.solve(A, -np.einsum("nki,nk->ni", J, r)[..., None])[..., 0]
        new = np.clip(q + np.clip(d, -12, 12) * h, lo, hi)
        r2 = res(new)
        c2 = (r2 ** 2).sum(1)
        up = c2 < c
        q[up], r[up], c[up] = new[up], r2[up], c2[up]
        lam = np.where(up, lam * 0.4, lam * 4).clip(1e-3, 1e4)
    return q, c


def _middles(ln: Lines, most: int = 6) -> np.ndarray:
    """خطوط ممكن تكون خط النص: طويلة وواقفة تقريبًا وقريبة من وسط الصورة. كل صف (x عند نص الارتفاع، الميل، y أعلاه، y أسفله)."""
    s = cv2.HoughLinesP(ln.on.astype(np.uint8) * 255, 1, np.pi / 360, 60, minLineLength=int(ln.h * 0.2), maxLineGap=int(ln.h * 0.04))
    if s is None:
        return np.zeros((0, 4))
    s = s.reshape(-1, 4).astype(float)
    dy = s[:, 3] - s[:, 1]
    s, dy = s[np.abs(dy) > 0.18 * ln.h], dy[np.abs(dy) > 0.18 * ln.h]
    c = (s[:, 2] - s[:, 0]) / dy
    M = np.c_[s[:, 0] + c * (ln.h / 2 - s[:, 1]), c][np.argsort(-np.abs(dy))]
    keep: list[np.ndarray] = []
    for m in M[(np.abs(M[:, 0] - ln.w / 2) < 0.3 * ln.w) & (np.abs(M[:, 1]) < 0.5)]:
        if all(abs(m[0] - k[0]) + 200 * abs(m[1] - k[1]) > 0.012 * ln.w for k in keep):
            keep.append(m)
    out, y = [], np.arange(ln.h)
    on = cv2.dilate(ln.on.astype(np.uint8), np.ones((1, 9), np.uint8)) > 0
    for x0, c in keep[:most]:           # نمشي على الخط من وسطه لين يختفي، الشبكة تغطي جزء منه، فكل بداية قطعة منه ممكن تكون أعلاه
        x = np.rint(x0 + c * (y - ln.h / 2)).astype(int)
        hit = np.flatnonzero(on[y, np.clip(x, 0, ln.w - 1)] & (x >= 0) & (x < ln.w))
        parts = [a for a in np.split(hit, np.flatnonzero(np.diff(hit) > 0.012 * ln.h) + 1) if len(a) > 0.008 * ln.h]
        if not parts:
            continue
        end = max(parts, key=len)[-1]
        if end > 0.6 * ln.h:
            out += [(x0, c, a[0], end) for a in parts if a[0] < end - 0.2 * ln.h and a[0] > 0.05 * ln.h][-6:]
    return np.array(out, float).reshape(-1, 4)


def suggest_bent(img: np.ndarray, seed: int = 0, rounds: int = 28) -> list[dict]:
    """للعدسة الواسعة: نبحث على الصورة نفسها عن الكاميرا والتقويس سوا، حتى لو نص خط الإرسال القريب تحت الصورة وما يبان إلا طرفيه.
    يرجع أفضل الحلول المختلفة: [{court, cost, sup}] والأفضل أول."""
    ln, s = _open(img, Bent)
    if not ln.on.any():
        return []
    g, size = np.random.default_rng(seed), (ln.w, ln.h)
    mid = _middles(ln)
    if not len(mid):
        return []
    X = np.array([[W / 2, NET, 0.85], [W / 2, FAR_Y, 0], [1, FAR_Y, 0], [W - 1, FAR_Y, 0], [W / 2, NEAR_Y, 0], [W / 2, NET + 2.5, 0], [0, NET, 0], [W, NET, 0]], float)
    Q = []
    for _ in range(rounds):
        n = 60000
        q = np.c_[_start(g, n), g.uniform(*LENS, n)]
        q[:, 5], q[:, 6], q[:, 4] = g.normal(0, 4, n), np.clip(g.normal(0, 1.5, n), LOW[6], HIGH[6]), 12
        aim = mid[g.integers(0, len(mid), n)]
        aim[::2, 2] = g.uniform(0.08, 0.6, len(aim[::2])) * ln.h        # انعكاس الزجاج يمد الخط فوق نهايته، فما نعتمد على بداياته بس
        goal = np.stack([aim[:, 0] + aim[:, 1] * (aim[:, 2] - ln.h / 2), aim[:, 2]], 1)
        # خط النص يبدأ من خط الإرسال البعيد: نوجّه كل كاميرا عشان يطلع هناك بالضبط، ونبقي اللي باقي الخط فيها على مكانه
        at = lambda q: bend(np.clip(_project(cameras(q[:, :7], size), X[1:2])[0], -9e3, 9e3), q[:, 7], size)[:, 0]
        for _ in range(4):
            u = at(q)
            J = np.stack([(at(q + 0.1 * np.eye(8)[i]) - u) / 0.1 for i in (4, 5)], 2) + 1e-3 * np.eye(2)
            q[:, 4:6] += np.clip(np.linalg.solve(J, (goal - u)[..., None])[..., 0], -15, 15)
        q = np.c_[np.clip(q[:, :7], LOW, HIGH), q[:, 7]]
        u, ok = _project(cameras(q[:, :7], size), X)
        u = bend(np.clip(u, -9e3, 9e3), q[:, 7], size)
        into = (u[..., 0] > 0) & (u[..., 0] < ln.w) & (u[..., 1] > 0.02 * ln.h) & (u[..., 1] < ln.h)
        end = u[:, 4, 1] - aim[:, 3]
        end = np.where(aim[:, 3] > 0.97 * ln.h, np.maximum(0, -end), np.abs(end))         # وصل لآخر الصورة: القريب تحتها أو عندها
        off = np.abs(u[:, 5, 0] - aim[:, 0] - aim[:, 1] * (u[:, 5, 1] - ln.h / 2))
        ok = ok.all(1) & into[:, :4].all(1) & (np.abs(u[:, 1] - goal).max(1) < 0.01 * ln.w) & (off < 0.01 * ln.w) & (end < 0.05 * ln.h) & (u[:, 4, 1] < 1.35 * ln.h) & (u[:, 7, 0] - u[:, 6, 0] > 0.35 * ln.w)
        Q.append(q[ok])
    q = np.concatenate(Q)
    q = q[:24000]
    m, c = _model(14), []
    for p in np.array_split(q, max(1, len(q) // 4000)):
        ln.k1 = p[:, 7]
        c.append((_residual(ln, p[:, :7], m, 30.0) ** 2).sum(1))
    q = q[np.argsort(np.concatenate(c))[:900]]
    for n, cap, times, most in ((18, 30.0, 10, 160), (28, 14.0, 12, 60), (48, 7.0, 14, 25), (64, 5.0, 20, 12)):
        q, c = _polish_bent(ln, q, _model(n), cap, times)
        o = np.argsort(c)[:most]
        q, c = q[o], c[o]
    # نفس المكان بتقويس مختلف: البحث يوقف أحيانًا على تقويس غلط
    q = np.concatenate([np.c_[np.repeat(q[:, :7], 5, 0), np.tile(np.linspace(0.08, 0.62, 5), len(q))], q])
    for n, cap, times in ((28, 14.0, 12), (64, 5.0, 20)):
        q, c = _polish_bent(ln, q, _model(n), cap, times)
    P = cameras(q[:, :7], size)
    ln.k1 = q[:, 7]
    c = c + 1.5 * (1 - _floor(ln, P, cv2.resize(img, size, interpolation=cv2.INTER_AREA)))
    out: list[dict] = []
    h, w = img.shape[:2]
    for i in np.argsort(c):
        H = np.linalg.inv(P[i][:, [0, 1, 3]]) @ np.diag([s, s, 1.0])
        court = Court(H / H[2, 2], float(q[i, 7]), (w / 2, h / 2), w / 2)
        if all(apart(court, o["court"]) > 0.35 for o in out):
            ln.k1 = q[i, 7:]
            out.append(dict(court=court, cost=float(c[i]), sup=support(ln, P[i])))
    return out


def trust_bent(R: list[dict]) -> float:
    """الثقة في أول حل من suggest_bent. خط الإرسال القريب ممكن ما يبان، فلازم الباقي كله واضح، وما فيه ملعب ثاني قريب منه."""
    if not R:
        return 0.0
    s = R[0]["sup"]
    if any(s[k] is None for k in ("mid_near", "net", "far", "wall")):
        return 0.0
    edges = [s[k] for k in ("left", "right", "wall") if s[k] is not None]
    v = [s["mid_near"], s["net"], s["far"], float(np.mean(edges))] + ([s["near"]] if s["near"] is not None else [])
    a = float(np.clip((min(v) - 0.4) / 0.3, 0, 1)) * float(np.mean(v)) * float(np.clip(1 - 2 * (s["beyond"] or 0.0), 0, 1))
    a *= float(np.clip((1.9 - R[0]["cost"]) / 0.4, 0, 1))
    return round(a * (float(np.clip((R[1]["cost"] - R[0]["cost"]) / 0.3, 0, 1)) if len(R) > 1 else 1.0), 3)


def _floor(ln: Bent, P: np.ndarray, img: np.ndarray) -> np.ndarray:
    """كم من حدود الملعب داخلها لون الأرضية وبرّاها لون ثاني؟ 0–1 لكل كاميرا. السياج مليان خطوط تشبه الحدود، واللون يفرق بينهم."""
    lab = cv2.cvtColor(cv2.GaussianBlur(img, (0, 0), 2), cv2.COLOR_BGR2LAB).astype(np.float32)
    y, x = np.linspace(0.4, 16.5, 40), np.linspace(0.6, W - 0.6, 24)
    z = lambda a, b: np.stack([np.broadcast_to(a, np.broadcast(a, b).shape), np.broadcast_to(b, np.broadcast(a, b).shape), np.zeros(np.broadcast(a, b).shape)], 1)
    side = np.abs(y - NET) > 1.2            # العمود والباب عند الشبكة
    y = y[side]
    I_ = np.concatenate([z(0.45, y), z(W - 0.45, y), z(x, 0.5)])
    O_ = np.concatenate([z(-0.35, y), z(W + 0.35, y), z(x, 0.0) + [0, 0, 0.5]])         # ورا: على الجدار نفسه فوق الأرض
    F_ = z(np.tile(np.linspace(1.5, W - 1.5, 9), 5), np.repeat(np.linspace(NET + 1, NET + 5.5, 5), 9))

    def look(X):
        u, ok = ln.place(P, X)
        x, y = np.rint(u[..., 0]), np.rint(u[..., 1])
        ok &= (x >= 0) & (x < ln.w) & (y >= 0) & (y < ln.h)
        v = lab[np.clip(y, 0, ln.h - 1).astype(int), np.clip(x, 0, ln.w - 1).astype(int)]
        return np.where(ok[..., None], v, np.nan)

    base = np.nanmedian(look(F_), 1)[:, None]
    far = lambda v: np.linalg.norm((v - base) * [0.35, 1.0, 1.0], axis=2)          # الإضاءة تختلف في الملعب، واللون لا
    i, o = far(look(I_)), far(look(O_))
    see = np.isfinite(i) & np.isfinite(o)
    return np.where(see, (i < 14) & (o > i + 6), 0).sum(1) / np.maximum(see.sum(1), 12)


def _open(img: np.ndarray, kind: type[Lines] = Lines) -> tuple[Lines, float]:
    h, w = img.shape[:2]
    s = WIDTH / max(w, h)
    to = (round(w * s), round(h * s))
    return kind(cv2.resize(img, to, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)), s


def camera_of(court: Court, size: tuple[int, int], tries: int = 80) -> tuple[np.ndarray, float]:
    """أي كاميرا حقيقية تشوف هذا الملعب بهذا الشكل؟ يرجع (وصفها، متوسط الفرق كنسبة من عرض الصورة). فرق كبير = الزوايا غلط."""
    X = np.array([[0, FAR_Y, 0], [W, FAR_Y, 0], [W, NEAR_Y, 0], [0, NEAR_Y, 0], [0, 0, 0], [W, 0, 0], [W / 2, NET, 0]], float)
    to = court.to_px(X[:, :2])
    q = _start(np.random.default_rng(0), tries)

    def miss(q):
        return np.clip(_project(cameras(q, size), X)[0] - to, -4e3, 4e3).reshape(len(q), -1)

    r, lam, box = miss(q), np.full(len(q), 0.1), HIGH - LOW
    best = (r ** 2).sum(1)
    for _ in range(40):
        J = np.stack([(miss(q + STEP * e) - r) / (STEP[i] / box[i]) for i, e in enumerate(np.eye(7))], 2)
        A = np.einsum("nki,nkj->nij", J, J)
        A += (lam[:, None] * np.einsum("nii->ni", A) + 1.0)[..., None] * np.eye(7)
        new = np.clip(q + np.clip(np.linalg.solve(A, -np.einsum("nki,nk->ni", J, r)[..., None])[..., 0], -0.25, 0.25) * box, LOW, HIGH)
        r2 = miss(new)
        up = (r2 ** 2).sum(1) < best
        q[up], r[up], best[up] = new[up], r2[up], (r2[up] ** 2).sum(1)
        lam = np.where(up, lam * 0.3, lam * 5).clip(1e-6, 1e6)
    i = int(best.argmin())
    return q[i], float(np.sqrt(best[i] / len(X)) / size[0])


GRID = np.array([(x, y) for x in (2, 5, 8) for y in (4, 6, 8, 12, 14, 16)], float)


def apart(a: Court, b: Court) -> float:
    """كم متر الفرق بين ملعبين على نفس الصورة، بالمتوسط."""
    d = np.linalg.norm(a.to_m(b.to_px(GRID)) - GRID, axis=1)
    return float(np.median(np.where(np.isfinite(d), d, 99.0)))


def check(img: np.ndarray, court: Court, auto: Court | None = None) -> float:
    """كم نثق في ملعب حدده اللاعب بيده؟ 0–1. auto = اقتراحنا إذا كنا واثقين منه.

    نقرّب ملعبه لأقرب خطوط حوله: إذا طابقت كل الخطوط والشبكة والملعب ما تحرك واجد، فهو صحيح. وإذا انزلق لمكان ثاني أو بقى
    خط بدون تفسير، فغالبًا خط الإرسال البعيد محطوط على شريط الشبكة.
    """
    ln, s = _open(img)
    small = Court(court.H @ np.diag([1 / s, 1 / s, 1.0]), court.k1, (court.center[0] * s, court.center[1] * s), court.scale * s)
    q, off = camera_of(small, (ln.w, ln.h))
    near = np.clip(q + np.random.default_rng(1).normal(0, 1, (24, 7)) * np.array([0.15, 0.3, 0.15, 2.0, 0.6, 0.6, 0.4]) * np.r_[0, np.ones(23)][:, None], LOW, HIGH)
    r, c = _polish(ln, near, _model(28), 14.0, 10)
    r, c = _polish(ln, r[np.argsort(c)[:8]], _model(64), 6.0, 15)
    P = cameras(r[[c.argmin()]], (ln.w, ln.h))[0]
    fine = Court(np.linalg.inv(P[:, [0, 1, 3]]))
    sup = support(ln, P, 4.0)
    v = [sup[k] for k in ("near", "net", "far", "mid_near") if sup[k] is not None]
    if len(v) < 3:
        return 0.0
    conf = np.clip((min(v) - 0.35) / 0.45, 0, 1) * np.clip((1.35 - c.min()) / 0.45, 0, 1) * np.clip((0.035 - off) / 0.02, 0, 1)
    conf *= np.clip((0.9 - apart(small, fine)) / 0.4, 0, 1)
    if auto is not None:
        conf *= np.clip((1.2 - apart(court, auto)) / 0.5, 0.2, 1)
    return round(float(conf), 2)


def suggest(img: np.ndarray, debug: bool = False):
    """يقترح الملعب من لقطة خلفية. يرجع (الملعب، ثقة 0–1). اللاعب يأكد الزوايا بنفسه دايم."""
    h0, w0 = img.shape[:2]
    ln, s = _open(img)
    if not ln.on.any():
        return None, 0.0
    q, c = _search(ln)
    if not len(q):
        return None, 0.0
    P = cameras(q[:1], (ln.w, ln.h))[0]
    H = np.linalg.inv(P[:, [0, 1, 3]]) @ np.diag([s, s, 1.0])
    sup = support(ln, P)
    conf = trust(sup, float(c[0]), float(c[1]) if len(c) > 1 else None)
    out = Court(H / H[2, 2], 0.0, (w0 / 2, h0 / 2), w0 / 2), round(conf, 3)
    return (*out, dict(q=q[:4], c=c[:4], sup=sup, lines=ln)) if debug else out
