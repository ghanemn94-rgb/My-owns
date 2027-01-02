"""يرسم ملاعب بادل متنوعة لتدريب نموذج الخطوط. كل شيء مرسوم بالكود: ما فيه ولا صورة لأحد.

كل صورة معها خريطة الخطوط الصحيحة بالضبط، لأننا نعرف الكاميرا اللي رسمنا منها.
  python tools/court_draw.py <مجلد> <عدد> [بداية]        # يكتب قطع npz. من 20000 وفوق كلها بالطول، ومن 30000 فيها حديد الجدار القريب، ومن 50000 جوال منخفض
"""

from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from padel.court import L, NET, SERVICE, W
from padel.findcourt import bend, cameras, tape

SIZE = (768, 432)           # نرسم أكبر ثم نصغر
IN, OUT = (512, 288), (256, 144)
FAR, NEAR = NET - SERVICE, NET + SERVICE
KINDS = ("near", "mid_near", "net", "mid_far", "far", "left", "right", "wall", "floor", "foot")


def line3d(a, b, n=40):
    return np.array(a, float) + (np.array(b, float) - np.array(a, float)) * np.linspace(0, 1, n)[:, None]


class Cam:
    def __init__(self, q: np.ndarray, size: tuple[int, int]):
        self.q, self.size = q, size
        self.P, self.k = cameras(q[None, :7], size)[0], q[7:8]
        self.P = self.P / np.linalg.norm(self.P[2, :3])

    def px(self, X) -> np.ndarray:
        q = np.c_[X, np.ones(len(X))] @ self.P.T
        u = q[:, :2] / np.maximum(q[:, 2:], 1e-6)
        return bend(np.clip(u, -2e4, 2e4)[None], self.k, self.size)[0]

    def depth(self, X) -> np.ndarray:
        return np.c_[X, np.ones(len(X))] @ self.P[2]

    def ring(self, X, closed=True) -> np.ndarray | None:
        """نقص اللي ورا الكاميرا ثم نسقط."""
        X = np.asarray(X, float)
        if closed:
            X = np.concatenate([line3d(a, b, 14)[:-1] for a, b in zip(X, np.roll(X, -1, 0))])
        z, out, near = self.depth(X), [], 0.12
        m = len(X)
        for i in range(m if closed else m - 1):
            j = (i + 1) % m
            if z[i] >= near:
                out.append(X[i])
            if (z[i] >= near) != (z[j] >= near):
                out.append(X[i] + (X[j] - X[i]) * (near - z[i]) / (z[j] - z[i]))
        if not closed and z[-1] >= near:
            out.append(X[-1])
        return self.px(np.array(out)) if len(out) >= 2 else None


def fill(im, cam, X, col, a=1.0, mask=None):
    u = cam.ring(X)
    if u is None or len(u) < 3:
        return
    p = (np.clip(u, -8000, 8000) * 16).astype(np.int32)
    x0, y0 = np.maximum(u.min(0).astype(int) - 2, 0)
    x1, y1 = np.minimum(u.max(0).astype(int) + 3, [im.shape[1], im.shape[0]])
    if x0 >= x1 or y0 >= y1:
        return
    m = np.zeros(im.shape[:2], np.uint8)
    cv2.fillPoly(m, [p], 255, cv2.LINE_AA, 4)
    w = m[y0:y1, x0:x1, None].astype(np.float32) * (a / 255)
    if mask is not None:
        w = w * (mask[y0:y1, x0:x1, None] / 255)
    im[y0:y1, x0:x1] = im[y0:y1, x0:x1] * (1 - w) + np.array(col, np.float32) * w


def wire(im, cam, A, col, t=1, a=1.0, mask=None):
    """خيوط كثيرة بسماكة بكسل: سياج وشبكة."""
    U = [cam.ring(x, False) for x in A]
    m = np.zeros(im.shape[:2], np.uint8)
    cv2.polylines(m, [(np.clip(u, -8000, 8000) * 16).astype(np.int32) for u in U if u is not None], False, 255, t, cv2.LINE_AA, 4)
    w = m[..., None].astype(np.float32) * (a / 255)
    if mask is not None:
        w *= mask[..., None] / 255
    im[:] = im * (1 - w) + np.array(col, np.float32) * w


def cloud(g, shape, cells, lo=-1.0, hi=1.0):
    return cv2.resize(g.uniform(lo, hi, (max(2, cells * shape[0] // shape[1]), cells)).astype(np.float32), (shape[1], shape[0]), interpolation=cv2.INTER_CUBIC)


def low_phone(g, size) -> np.ndarray:
    """جوال لاصق في الزجاج بالطول أو بالعرض، مستوي تقريبًا وعدسته واسعة. شريط الشبكة يغطي الجهة البعيدة، وأصعب وضع عندنا."""
    while True:
        hh, back, fov = g.uniform(1.0, 2.3), g.uniform(-0.2, 0.7), g.uniform(68, 112)
        q = np.array([hh, back, g.normal(5, 0.9), fov, g.normal(1.5, 4), g.normal(0, 5), g.normal(0, 1.2), 0.0 if g.random() < 0.6 else g.uniform(0, 0.35)])
        cam = Cam(q, size)
        X = np.array([[5, FAR, 0], [5, NET, 0.9], [5, NEAR, 0], [0.3, 0, 0], [W - 0.3, 0, 0], [1.5, NET, 0], [W - 1.5, NET, 0]])
        u = cam.px(X) / size
        if (cam.depth(X) > 0.3).all() and ((u > 0.02) & (u < 0.98)).all():
            return q


def camera(g, size) -> np.ndarray:
    """مكان تصوير معقول يبان منه الملعب."""
    w, h = size
    while True:
        k = g.random()
        if k < 0.45:            # جوال على حامل ورا الزجاج أو داخل الملعب
            hh, back, fov = g.uniform(1.1, 3.2), g.uniform(-0.3, 2.6), g.uniform(58, 112)
        elif k < 0.8:           # كاميرا النادي فوق الزجاج
            hh, back, fov = g.uniform(2.6, 5.0), g.uniform(-0.3, 1.5), g.uniform(75, 116)
        else:                   # بعيدة ومرتفعة
            hh, back, fov = g.uniform(3.5, 9.5), g.uniform(2, 14), g.uniform(38, 72)
        cx = np.clip(g.normal(5, 0.8), 0, 10) if g.random() < 0.65 else g.uniform(-1, 11)
        k1 = 0.0 if g.random() < 0.35 else g.uniform(0, 0.68) * np.clip((fov - 40) / 45, 0.15, 1)
        aim = np.array([g.normal(5, 1.3), g.uniform(3, 15), g.uniform(0, 1.5)])
        d = np.array([aim[0] - cx, L + back - aim[1]])
        yaw, pitch = np.degrees(np.arctan2(d[0], d[1])), np.degrees(np.arctan2(hh - aim[2], np.hypot(*d)))
        q = np.array([hh, back, cx, fov, pitch, yaw, g.normal(0, 1.6), k1])
        if abs(yaw) > 30 or not -4 < pitch < 48:
            continue
        cam = Cam(q, size)
        X = np.array([[0.5, FAR, 0], [W - 0.5, FAR, 0], [5, FAR, 0], [5, NET, 0.9], [5, NET + 3, 0], [0, NET, 0.9], [W, NET, 0.9], [0.5, NEAR, 0], [W - 0.5, NEAR, 0], [0, 0, 0], [W, 0, 0]])
        if (cam.depth(X) < 0.3).any():
            continue
        u = cam.px(X) / [w, h]
        into = ((u > 0.0) & (u < 1.0)).all(1)
        if into[2:5].all() and into[[0, 1, 9, 10]].sum() >= 3 and into[[5, 6]].sum() >= 1 and into.sum() >= (7 if g.random() < (0.6 if h > w else 0.25) else 9) and abs(u[1, 0] - u[0, 0]) > 0.12:
            return q


def colours(g):
    hsv = lambda h, s, v: cv2.cvtColor(np.uint8([[[int(h) % 180, int(np.clip(s, 0, 255)), int(np.clip(v, 0, 255))]]]), cv2.COLOR_HSV2BGR)[0, 0].astype(float)
    k = g.random()
    if k < 0.55:                # أزرق
        f = hsv(g.uniform(98, 122), g.uniform(70, 230), g.uniform(60, 220))
    elif k < 0.75:              # أخضر
        f = hsv(g.uniform(38, 85), g.uniform(50, 190), g.uniform(50, 170))
    elif k < 0.85:              # بنفسجي ووردي
        f = hsv(g.uniform(125, 172), g.uniform(50, 190), g.uniform(60, 200))
    elif k < 0.93:              # طيني وبرتقالي
        f = hsv(g.uniform(3, 20), g.uniform(70, 200), g.uniform(70, 200))
    else:                       # رمادي وأسود
        f = hsv(g.uniform(0, 180), g.uniform(0, 40), g.uniform(35, 160))
    out = hsv(g.uniform(0, 180), g.uniform(0, 200), g.uniform(20, 210)) if g.random() < 0.6 else f * g.uniform(0.6, 1.25)
    return f, out, hsv


def backdrop(g, size, hsv):
    w, h = size
    a, b = (hsv(g.uniform(0, 180), g.uniform(0, 120), g.uniform(10, 250)) for _ in range(2))
    im = (a + (b - a) * np.linspace(0, 1, h)[:, None, None] * np.ones((1, w, 1))).astype(np.float32)
    for _ in range(g.integers(4, 40)):          # لوحات وأعمدة ونوافذ وأنوار
        x, y = g.uniform(0, w), g.uniform(0, h * 0.75)
        s = g.uniform(4, w * 0.25, 2) * ([1, 1] if g.random() < 0.5 else [1, 0.15] if g.random() < 0.5 else [0.08, 1.4])
        c = hsv(g.uniform(0, 180), g.uniform(0, 230), g.uniform(0, 255))
        box = cv2.boxPoints(((x, y), tuple(s), float(g.normal(0, 6))))
        cv2.fillPoly(im, [(box * 16).astype(np.int32)], c.tolist(), cv2.LINE_AA, 4)
    for _ in range(g.integers(0, 14)):
        p = g.uniform([0, 0], [w, h * 0.8], (2, 2)).astype(int)
        cv2.line(im, p[0].tolist(), p[1].tolist(), hsv(0, 0, g.uniform(0, 255)).tolist(), int(g.integers(1, 5)), cv2.LINE_AA)
    return cv2.GaussianBlur(im, (0, 0), g.uniform(0.3, 2.5))


def grounds(im, cam, g, f, lines, lc, lw, flip=None, a=1.0, mask=None, la=1.0):
    """أرضية ملعب وخطوطه. flip: انعكاس حول جدار."""
    F = flip or (lambda X: X)
    fill(im, cam, F(np.array([(0, 0, 0), (W, 0, 0), (W, L, 0), (0, L, 0)], float)), f, a, mask)
    for p, q in lines:
        p, q = np.array(p, float), np.array(q, float)
        n = np.array([lw, 0]) if abs(p[0] - q[0]) < 0.01 else np.array([0, lw])
        fill(im, cam, F(np.c_[[p - n, q - n, q + n, p + n], np.zeros(4)]), lc, a * la, mask)


def person(im, cam, g, x, y, hsv, a):
    """لاعب من كبسولات بمقاسات جسم. يكفي عشان يغطي الخطوط."""
    tall, shirt, short, skin, shoe = g.uniform(1.55, 1.95), hsv(g.uniform(0, 180), g.uniform(0, 220), g.uniform(10, 255)), hsv(g.uniform(0, 180), g.uniform(0, 160), g.uniform(5, 250)), hsv(g.uniform(5, 16), g.uniform(60, 150), g.uniform(60, 235)), hsv(0, 0, g.uniform(30, 255))
    s = (cam.px(np.array([[x, y, 0]]))[0], cam.px(np.array([[x, y, tall]]))[0])
    z = cam.depth(np.array([[x, y, 0.9]]))[0]
    if z < 0.9:
        return
    k = np.linalg.norm(s[0] - s[1]) / tall          # بكسل لكل متر
    if k * tall > 3 * im.shape[0]:
        return
    sp, lean = g.uniform(0.12, 0.45), g.normal(0, 0.12)
    at = lambda dx, zz: cam.px(np.array([[x + dx, y, zz * tall / 1.75]]))[0]
    J = dict(h=at(lean, 1.62), n=at(lean, 1.42), c=at(0, 0.95), lk=at(-sp * 0.7, 0.5), rk=at(sp * 0.7, 0.5), lf=at(-sp, 0.05), rf=at(sp, 0.05))
    o = g.uniform(-0.6, 0.6, 4)
    J |= dict(le=at(lean - 0.3, 1.15 + o[0] * 0.3), lw=at(lean - 0.35 + o[1] * 0.4, 1.1 + o[0] * 0.8), re=at(lean + 0.3, 1.15 + o[2] * 0.3), rw=at(lean + 0.4 + o[3] * 0.4, 1.1 + o[2] * 0.8))
    top = im.copy()
    pt = lambda n: (np.clip(J[n], -4000, 4000) * 16).astype(int).tolist()
    bar = lambda p, q, r, c: cv2.line(top, pt(p), pt(q), c.tolist(), max(1, min(400, int(r * k * 2))), cv2.LINE_AA, 4)
    sh = cam.ring(np.array([(x + g.uniform(-0.2, 1.0) * np.cos(t) + 0.3, y + 0.35 * np.sin(t), 0) for t in np.linspace(0, 6.28, 16)]))
    if sh is not None and g.random() < 0.7:
        m = np.zeros(im.shape[:2], np.uint8)
        cv2.fillPoly(m, [np.clip(sh, -4000, 4000).astype(np.int32)], 255)
        top *= 1 - g.uniform(0.1, 0.5) * cv2.GaussianBlur(m, (0, 0), 3)[..., None].astype(np.float32) / 255
    for p, q, r, c in (("c", "lk", 0.085, short), ("c", "rk", 0.085, short), ("lk", "lf", 0.055, skin), ("rk", "rf", 0.055, skin), ("lf", "lf", 0.07, shoe), ("rf", "rf", 0.07, shoe),
                       ("n", "c", 0.18, shirt), ("n", "le", 0.055, shirt), ("le", "lw", 0.04, skin), ("n", "re", 0.055, shirt), ("re", "rw", 0.04, skin), ("h", "h", 0.11, skin)):
        bar(p, q, r, c)
    im[:] = im * (1 - a) + top * a


def scene(seed: int, size=SIZE) -> tuple[np.ndarray, np.ndarray]:
    """(الصورة، وصف الكاميرا)"""
    g = np.random.default_rng(seed)
    low = seed >= 50000
    q = low_phone(g, size) if low else camera(g, size)
    cam, (w, h) = Cam(q, size), size
    f, outc, hsv = colours(g)
    im = backdrop(g, size, hsv)
    yes = lambda p: g.random() < p
    v = g.uniform(0.75, 1.0) * 255
    lc = np.array([v, v, v]) if yes(0.8) else np.array([g.uniform(90, 190), 1, 1]) * v / 255 * [1, 245, 245]      # خطوط بيضا، وأحيانًا مصفرة
    lw, la = g.uniform(0.02, 0.032), g.uniform(0.35, 1.0) if yes(0.5) else 1.0
    over = 0.2 if yes(0.5) else 0.0             # خط النص يمتد 20 سم ورا خط الإرسال في ملاعب كثيرة
    lines = [((0, FAR), (W, FAR)), ((0, NEAR), (W, NEAR)), ((W / 2, FAR - over), (W / 2, NEAR + over))]
    grounds_all = np.array([(-30, -30, 0), (40, -30, 0), (40, L + 1, 0), (-30, L + 1, 0)], float)
    fill(im, cam, grounds_all, outc)
    for s in (-1, 1):                           # ملاعب جيران، خطوطها حقيقية بس مو ملعبنا
        if yes(0.55):
            d, e = s * g.uniform(11, 15), g.choice([0, 0, g.uniform(-4, 4)])
            grounds(im, cam, g, f * g.uniform(0.8, 1.1), lines, lc * 0.95, lw, lambda X: X + [d, e, 0])
            fill(im, cam, [(d, NET + e, 0.9), (d + W, NET + e, 0.9), (d + W, NET + e, 0.84), (d, NET + e, 0.84)], lc * 0.9)
    if yes(0.85 if low else 0.45):
        e = -g.uniform(20.3, 23) if low else -g.uniform(21, 26)
        grounds(im, cam, g, f * g.uniform(0.8, 1.1), lines, lc * 0.95, lw, lambda X: X + [0, e, 0])
        fill(im, cam, [(0, NET + e, 0.9), (W, NET + e, 0.9), (W, NET + e, 0.84), (0, NET + e, 0.84)], lc * 0.9)
        if low:                                 # جداره القريب: قاعدته خط واضح يشبه أسفل جدارنا
            b, c = L + e, hsv(0, 0, g.uniform(5, 110))
            fill(im, cam, [(0, b, 0), (W, b, 0), (W, b, z := g.uniform(0.04, 0.2)), (0, b, z)], c, g.uniform(0.5, 1))
            for x in np.arange(0, W + 0.1, 2):
                fill(im, cam, [(x - 0.04, b, 0), (x + 0.04, b, 0), (x + 0.04, b, 4), (x - 0.04, b, 4)], c)
    if seed >= 30000 and yes(0.5):              # فواصل السجاد: خطوط باهتة ما هي خطوط ملعب
        for _ in range(g.integers(1, 5)):
            y, x, c = g.uniform(0, L), g.uniform(0, W), f + g.choice([-1, 1]) * g.uniform(6, 45)
            a = g.uniform(0.01, 0.05)
            fill(im, cam, [(0, y - a, 0), (W, y - a, 0), (W, y + a, 0), (0, y + a, 0)] if yes(0.6) else [(x - a, 0, 0), (x + a, 0, 0), (x + a, L, 0), (x - a, L, 0)], c, g.uniform(0.3, 1))
    grounds(im, cam, g, f, lines, lc, lw, la=la)

    # الجدران: زجاج يعكس، أو جدار مصمت، أو ستارة. والسياج فوقه وفي الجوانب
    steel = hsv(g.uniform(90, 130), g.uniform(0, 200), g.uniform(5, 130)) if yes(0.85) else hsv(0, 0, g.uniform(150, 250))
    kind = g.choice(["glass", "wall", "cloth"], p=[0.85, 0.1, 0.05] if low else [0.68, 0.17, 0.15])
    G = [dict(X=[(0, 0, 0), (W, 0, 0), (W, 0, 3), (0, 0, 3)], f=lambda X: X * [1, -1, 1])]
    for x in (0, W):
        for y0, y1, z in ((0, 2, 3), (2, 4, 2), (L - 2, L, 3), (L - 4, L - 2, 2)):
            G.append(dict(X=[(x, y0, 0), (x, y1, 0), (x, y1, z), (x, y0, z)], f=(lambda X: X * [-1, 1, 1]) if x == 0 else (lambda X: X * [-1, 1, 1] + [2 * W, 0, 0])))
    refl = g.uniform(0.05, 0.55) if yes(0.8) else 0.0
    wallc = hsv(g.uniform(0, 180), g.uniform(0, 200), g.uniform(20, 240)) if yes(0.6) else f * g.uniform(0.5, 1.2)
    for i, o in enumerate(G):
        u = cam.ring(np.array(o["X"], float))
        if u is None or len(u) < 3:
            continue
        if kind != "glass" and (i == 0 or kind == "wall"):
            fill(im, cam, o["X"], wallc * g.uniform(0.85, 1.1))
            continue
        fill(im, cam, o["X"], hsv(g.uniform(80, 120), 60, g.uniform(10, 200)), g.uniform(0.02, 0.35))
        m = np.zeros((h, w), np.uint8)
        cv2.fillPoly(m, [np.clip(u, -8000, 8000).astype(np.int32)], 255)
        if refl and m.any():                    # الملعب نفسه معكوس داخل الزجاج
            grounds(im, cam, g, f, lines, lc, lw, o["f"], refl * g.uniform(0.6, 1.2), m)
            if i == 0:
                fill(im, cam, [(0, -NET, 0.9), (W, -NET, 0.9), (W, -NET, 0.84), (0, -NET, 0.84)], lc, refl, m)
    mesh, mw = [], 0.09 if h > 400 else 0.14
    sp = g.uniform(0.12, 0.3)
    for x in (0.0, W):
        mesh += [[(x, y, 0), (x, y, 3 if 4 < y < L - 4 else 4)] for y in np.arange(4, L - 4, sp)]
        mesh += [line3d((x, 4, z), (x, L - 4, z), 20) for z in np.arange(0.1, 3, sp)]
    mesh += [[(x, 0, 3), (x, 0, 4)] for x in np.arange(0, W, sp)] + [line3d((0, 0, z), (W, 0, z), 10) for z in np.arange(3, 4, sp)]
    wire(im, cam, mesh, steel, 1, g.uniform(0.15, 0.8))
    for x, y in [(x, y) for x in (0, W) for y in np.arange(0, L + 0.1, 2)] + [(x, 0) for x in np.arange(0, W + 0.1, 2)]:
        e = g.uniform(0.02, 0.05)
        fill(im, cam, [(x - e, y - e, 0), (x + e, y + e, 0), (x + e, y + e, 4), (x - e, y - e, 4)], steel)
    if yes(0.35):                               # لوحات إعلان على الجدار أو السياج
        for _ in range(g.integers(1, 5)):
            c, x0, z0, lx = hsv(g.uniform(0, 180), g.uniform(0, 230), g.uniform(10, 255)), g.uniform(0, 8), g.uniform(0.2, 3.2), g.uniform(0.8, 4)
            if yes(0.5):
                fill(im, cam, [(x0, 0, z0), (x0 + lx, 0, z0), (x0 + lx, 0, z0 + 0.7), (x0, 0, z0 + 0.7)], c)
            else:
                xx = g.choice([0, W])
                fill(im, cam, [(xx, x0 + 4, z0), (xx, x0 + 4 + lx, z0), (xx, x0 + 4 + lx, z0 + 0.7), (xx, x0 + 4, z0 + 0.7)], c)
    if yes(0.3):                                # شعار أو كتابة على الأرض
        for _ in range(g.integers(1, 4)):
            c, x0, y0 = lc if yes(0.5) else hsv(g.uniform(0, 180), 150, 200), g.uniform(0.5, 8), g.uniform(1, 18)
            for j in range(g.integers(2, 8)):
                fill(im, cam, [(x0 + j * 0.3, y0, 0), (x0 + j * 0.3 + 0.18, y0, 0), (x0 + j * 0.3 + g.uniform(0, 0.25), y0 + g.uniform(0.2, 0.8), 0)], c, g.uniform(0.3, 1))

    # إضاءة ورمل على الأرض
    lum = 1 + g.uniform(0.0, 0.3) * cloud(g, (h, w), int(g.integers(3, 9)))
    sand = cv2.GaussianBlur(g.normal(0, 1, (h, w)).astype(np.float32), (0, 0), g.uniform(0.5, 2)) * g.uniform(0, 14)
    im *= lum[..., None]
    im += sand[..., None]
    if yes(0.25):                               # بقعة نور ولا شمس بحد واضح
        a, b = g.uniform(0, L, 2), g.uniform(1, 5)
        fill(im, cam, [(0, a[0], 0), (W, a[1], 0), (W, a[1] + b, 0), (0, a[0] + b, 0)], (255, 255, 255), g.uniform(0.05, 0.35))

    n = int(g.integers(0, 5))
    ppl = sorted([(g.uniform(0.5, 9.5), g.uniform(0.5, 9) if i % 2 else g.uniform(10.5, 19.3)) for i in range(n)], key=lambda p: p[1])
    ghost = g.uniform(0.1, 0.6) if yes(0.5) else 1.0         # الصورة الوسطى تترك اللاعب خيال
    net = False
    for x, y in ppl + [(None, 99)]:
        if y > NET and not net:
            net = True
            X = np.linspace(0, W, 9)
            sag = lambda d: [(x, NET, tape(x) + d) for x in X]
            fill(im, cam, [(0, NET, 0), (W, NET, 0), *sag(0)[::-1]], hsv(0, 0, g.uniform(0, 70)), g.uniform(0.08, 0.6))
            if yes(0.6):
                wire(im, cam, [[(x, NET, 0), (x, NET, 0.86)] for x in np.arange(0, W, 0.12)] + [line3d((0, NET, z), (W, NET, z), 10) for z in np.arange(0.05, 0.85, 0.1)], hsv(0, 0, g.uniform(0, 70)), 1, g.uniform(0.1, 0.6))
            tc = lc * g.uniform(0.85, 1.0) if yes(0.9 if low else 0.8) else hsv(g.uniform(0, 180), g.uniform(0, 220), g.uniform(5, 120))
            tw = g.uniform(0.02, 0.05)
            if seed >= 30000 and yes(0.7):      # أسفل الشبكة: شريط أو حبل أو ظل على الأرض، مو الشريط اللي فوق
                z, e = g.uniform(0.0, 0.1), g.uniform(0.01, 0.06)
                fill(im, cam, [(0, NET, z), (W, NET, z), (W, NET, z + e), (0, NET, z + e)], hsv(0, 0, g.uniform(0, 60)) if yes(0.6) else lc * g.uniform(0.5, 1), g.uniform(0.4, 1))
                if yes(0.5):
                    fill(im, cam, [(0, NET, 0), (W, NET, 0), (W, NET + (d := g.uniform(0.1, 0.9)), 0), (0, NET + d, 0)], (0, 0, 0), g.uniform(0.1, 0.45))
            fill(im, cam, [*sag(tw), *sag(-tw)[::-1]], tc)
            if yes(0.6):
                fill(im, cam, [(W / 2 - 0.03, NET, 0), (W / 2 + 0.03, NET, 0), (W / 2 + 0.03, NET, 0.88), (W / 2 - 0.03, NET, 0.88)], tc)
            for x in (0, W):
                fill(im, cam, [(x - 0.06, NET, 0), (x + 0.06, NET, 0), (x + 0.06, NET, 1), (x - 0.06, NET, 1)], steel if yes(0.6) else hsv(0, 0, 220))
        if x is not None:
            person(im, cam, g, x, y, hsv, ghost)

    # الجدار القريب نفسه لما الكاميرا وراه: أعمدته وحديدته العرضية وشبكه. حديدته تشبه شريط الشبكة، فلازم يتعلم الفرق
    if seed >= 30000 and q[1] > 0.08 and yes(0.85):
        e = g.uniform(0.02, 0.05)
        if yes(0.8):
            wire(im, cam, [[(x, L, 3), (x, L, 4)] for x in np.arange(0, W, sp)] + [line3d((0, L, z), (W, L, z), 20) for z in np.arange(3, 4, sp)], steel, 1, g.uniform(0.3, 0.9))
        for x in np.arange(0, W + 0.1, g.choice([2.0, 2.5, 3.33, 5.0])):
            fill(im, cam, [(x - e, L, 0), (x + e, L, 0), (x + e, L, 4), (x - e, L, 4)], steel * g.uniform(0.7, 1.3))
        for z in (3.0, 4.0, *([g.uniform(0.9, 2.2)] if yes(0.2) else [])):
            fill(im, cam, [(0, L, z - e), (W, L, z - e), (W, L, z + e), (0, L, z + e)], steel * g.uniform(0.7, 1.3) if yes(0.8) else hsv(0, 0, g.uniform(120, 230)))

    # اللي بين الكاميرا والملعب: سياج قريب ووسخ الزجاج وشعار البث
    if yes(0.3):
        for _ in range(g.integers(1, 5)):
            a, t = g.uniform(0, 1, 4) * [w, h, w, h], int(g.integers(3, 26))
            if yes(0.7):
                a[2] = a[0] + g.normal(0, 30)
                a[1], a[3] = 0, h
            top = im.copy()
            cv2.line(top, a[:2].astype(int).tolist(), a[2:].astype(int).tolist(), (steel * g.uniform(0.5, 1.5)).tolist(), t, cv2.LINE_AA)
            im = cv2.addWeighted(im, 1 - (b := g.uniform(0.3, 1)), cv2.GaussianBlur(top, (0, 0), g.uniform(0.5, 4)), b, 0)
    if yes(0.3):
        im = im * (1 - (b := g.uniform(0.05, 0.3))) + 255 * b * np.clip(cloud(g, (h, w), 5, -0.6, 1), 0, 1)[..., None]
    if yes(0.25):
        x, y, s = g.uniform(0, w * 0.85), g.choice([g.uniform(0, 30), g.uniform(h - 60, h - 20)]), g.uniform(20, 90)
        cv2.rectangle(im, (int(x), int(y)), (int(x + s), int(y + s * g.uniform(0.3, 1))), hsv(g.uniform(0, 180), g.uniform(0, 255), g.uniform(0, 255)).tolist(), -1)
        top = np.clip(im, 0, 255).astype(np.uint8)
        cv2.putText(top, "PADEL"[: g.integers(2, 6)], (int(x), int(y + 20)), 0, g.uniform(0.4, 1), (255, 255, 255), 2, cv2.LINE_AA)
        im = top.astype(np.float32)
    # الكاميرا نفسها
    im = np.clip(im, 0, 255) / 255
    yy, xx = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]
    im = im * (1 - g.uniform(0, 0.45) * ((xx ** 2 + yy ** 2) / 2))[..., None]
    im = np.power(im, g.uniform(0.65, 1.5)) * g.uniform(0.7, 1.15) * (1 + g.normal(0, 0.07, 3)) + g.uniform(-0.03, 0.08)
    im = cv2.GaussianBlur(np.clip(im, 0, 1).astype(np.float32), (0, 0), g.uniform(0.3, 1.7))
    im = np.clip(im * 255 + g.normal(0, g.uniform(0.5, 9), im.shape), 0, 255).astype(np.uint8)
    im = cv2.resize(im, IN if w > h else IN[::-1], interpolation=cv2.INTER_AREA)
    if yes(0.7):
        im = cv2.imdecode(cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, int(g.integers(35, 96))])[1], 1)
    return im, q


def truth(q: np.ndarray, size=SIZE) -> np.ndarray:
    """خرائط الخطوط الصحيحة: (ارتفاع، عرض، 10). تشمل اللي غطاه لاعب."""
    cam, to = Cam(q, size), OUT if size[0] > size[1] else OUT[::-1]
    k = to[0] / size[0]
    m = W / 2
    S = dict(near=[line3d((0, NEAR, 0), (W, NEAR, 0))], mid_near=[line3d((m, NET, 0), (m, NEAR, 0))], net=[np.c_[x := np.linspace(0, W, 40), np.full(40, NET), tape(x)]],
             mid_far=[line3d((m, FAR, 0), (m, NET, 0))], far=[line3d((0, FAR, 0), (W, FAR, 0))], left=[line3d((0, 0, 0), (0, L, 0), 60)], right=[line3d((W, 0, 0), (W, L, 0), 60)], wall=[line3d((0, 0, 0), (W, 0, 0))])
    S["foot"] = [line3d((0, NET, 0), (W, NET, 0))]             # أسفل الشبكة على الأرض
    out = np.zeros((to[1], to[0], 10), np.uint8)
    for i, n in enumerate(KINDS):
        if n == "floor":
            continue
        a = np.zeros((to[1], to[0]), np.uint8)
        for X in S[n]:
            u = cam.ring(X, False)
            if u is not None:
                cv2.polylines(a, [(np.clip((u + 0.5) * k - 0.5, -4000, 4000) * 16).astype(np.int32)], False, 255, 2, cv2.LINE_AA, 4)
        out[..., i] = a
    a = np.zeros((to[1], to[0]), np.uint8)
    u = cam.ring(np.array([(0, 0, 0), (W, 0, 0), (W, L, 0), (0, L, 0)], float))
    cv2.fillPoly(a, [(np.clip((u + 0.5) * k - 0.5, -4000, 4000) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    out[..., 8] = a
    return out


def chunk(job):
    cv2.setNumThreads(1)
    to, a, b, tall = job
    size = SIZE[::-1] if tall else SIZE
    R = [scene(s, size) for s in range(a, b)]
    np.savez(Path(to) / f"{'tall' if tall else 'wide'}_{a:07d}.npz", x=np.array([cv2.imencode(".jpg", i, [cv2.IMWRITE_JPEG_QUALITY, 96])[1].tobytes() for i, _ in R], object), q=np.stack([q for _, q in R]), allow_pickle=True)


if __name__ == "__main__":
    to, n, a = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 0
    to.mkdir(parents=True, exist_ok=True)
    jobs = [(to, i, min(i + 200, a + n), (i // 200) % 4 != 3 if a >= 50000 else (i // 200) % 3 == 0 if a >= 30000 else (i // 200) % 8 == 7 or a >= 20000) for i in range(a, a + n, 200)]
    jobs = [j for j in jobs if not (to / f"{'tall' if j[3] else 'wide'}_{j[1]:07d}.npz").exists()]
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(chunk, jobs))
