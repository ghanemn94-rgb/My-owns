"""خطوط الملعب بالذكاء الاصطناعي: نموذج صغير يقول أي بكسل من أي خط، والهندسة تركب عليه ملعب 10×20 بكاميرا وعدسة حقيقية.

النموذج لنا: تدرب من الصفر على ملاعب مرسومة بالكود (tools/court_draw.py و tools/court_train.py). ما فيه أوزان ولا صور من أحد.
ليش خطوط مسماة؟ البحث القديم يشوف أي خط أبيض، فيخلط شريط الشبكة بخط الإرسال البعيد، والملعب بانعكاسه في الزجاج.
"""

from __future__ import annotations

import functools
from pathlib import Path

import cv2
import numpy as np

from .court import Court
from .findcourt import HIGH, LENS, LOW, Bent, _model, _polish_bent, _project, _residual, _start, apart, bend, cameras, support

MODEL = Path(__file__).with_name("court_lines.onnx")
SIDE = 512                  # أطول ضلع يشوفه النموذج
CELL = 2                    # كل خانة في الخريطة = بكسلين من صورة النموذج
NAMES = ("near", "mid_near", "net", "mid_far", "far", "left", "right", "wall", "floor")
OF = np.array([0, 1, 2, 3, 4, -1, 5, 6, 7])         # رقم الخط في findcourt._model إلى خريطته
SURE = 0.55                 # أقل من كذا نطلب من اللاعب يصحح بإصبعه


@functools.lru_cache(1)
def _net():
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.intra_op_num_threads = 4
    return ort.InferenceSession(str(MODEL), o, providers=["CPUExecutionProvider"])


def look(img: np.ndarray) -> np.ndarray:
    """(9، ارتفاع، عرض) احتمال كل خط. نشوف الصورة ومقلوبها ونأخذ المتوسط."""
    h, w = img.shape[:2]
    s = SIDE / max(h, w)
    im = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    a, b = im.shape[:2]
    x = cv2.copyMakeBorder(im, 0, -a % 32, 0, -b % 32, cv2.BORDER_REPLICATE)
    flip = x[:, ::-1]
    p, q = (_net().run(None, {"image": np.ascontiguousarray(v[None])})[0][0] for v in (x, flip))
    q = q[:, :, ::-1][[0, 1, 2, 3, 4, 6, 5, 7, 8]]
    return ((p + q) / 2)[:, : -(-a // CELL), : -(-b // CELL)]


class Seen(Bent):
    """نفس حساب Bent، بس كل خط يقيس بعده عن خريطته هو."""

    named = True
    weight = np.array([1.0, 1.0, 1.0, 0.6, 1.0, 0.0, 0.8, 0.8, 0.9])

    def __init__(self, maps: np.ndarray):
        self.maps = maps
        self.h, self.w = maps.shape[1:]
        self.on = maps[:8] > 0.5
        self.dt = np.stack([self._ridge(m, o) for m, o in zip(maps[:8], self.on)])
        self.has = np.array([o.sum() > 4 for o in self.on])

    @staticmethod
    def _ridge(m: np.ndarray, on: np.ndarray) -> np.ndarray:
        """البعد عن وسط الخط نفسه. الخط في الخريطة عريض، ولو حسبنا عن حافته ضاعت الدقة في الجهة البعيدة."""
        if on.sum() <= 4:
            return np.full(m.shape, np.nan, np.float32)
        to = lambda a: cv2.distanceTransform(a.astype(np.uint8) * 255, cv2.DIST_L2, 5)
        k = 4
        big = cv2.resize(m.astype(np.float32), None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC) > 0.5
        deep = to(big)
        peak = big & (deep >= cv2.dilate(deep, np.ones((3, 3), np.uint8)) - 0.3)
        d = to(~peak) / k
        # خانة الخريطة عند وسطها في الصورة المكبرة
        return cv2.resize(d, (m.shape[1], m.shape[0]), interpolation=cv2.INTER_AREA).astype(np.float32)

    def far(self, P, X, D, kind, cap):
        u, ok = self.place(P, X)
        x, y = u[..., 0], u[..., 1]
        ok &= (x >= 0) & (x <= self.w - 1) & (y >= 0) & (y <= self.h - 1)
        x, y = np.clip(x, 0, self.w - 1.001), np.clip(y, 0, self.h - 1.001)
        i, j = x.astype(int), y.astype(int)
        a, b = x - i, y - j
        c = np.maximum(OF[kind], 0)[None]
        T = self.dt
        d = T[c, j, i] * (1 - a) * (1 - b) + T[c, j, np.minimum(i + 1, self.w - 1)] * a * (1 - b) + T[c, np.minimum(j + 1, self.h - 1), i] * (1 - a) * b + T[c, np.minimum(j + 1, self.h - 1), np.minimum(i + 1, self.w - 1)] * a * b
        d = np.where(np.isfinite(d), d, cap * 0.5)          # خط ما شافه النموذج: لا يثبت ولا ينفي
        return np.where(ok & (OF[kind] >= 0)[None], np.minimum(d, cap), cap), ok


def _fit(sn: Seen, seed: int = 0, n: int = 24000) -> tuple[np.ndarray, np.ndarray]:
    """أفضل كاميرات تفسر الخرائط. كل صف: وصف الكاميرا السبعة ثم تقويس العدسة."""
    g, size = np.random.default_rng(seed), (sn.w, sn.h)
    q = np.c_[_start(g, n), np.where(g.random(n) < 0.3, 0.0, g.uniform(*LENS, n))]
    mid = [np.argwhere(o).mean(0)[::-1] if o.sum() > 4 else None for o in sn.on]
    # نوجه كل كاميرا عشان الشبكة تطلع مكانها، وإلا أغلب العشوائي يضيع
    X = np.array([[5, 10, 0.87]])
    if mid[2] is not None:
        at = lambda q: bend(np.clip(_project(cameras(q[:, :7], size), X)[0], -9e3, 9e3), q[:, 7], size)[:, 0]
        q[:, 4] = np.clip(q[:, 4], 2, 40)
        for _ in range(4):
            u = at(q)
            J = np.stack([(at(q + 0.1 * np.eye(8)[i]) - u) / 0.1 for i in (4, 5)], 2) + 1e-3 * np.eye(2)
            q[:, 4:6] += np.clip(np.linalg.solve(J, (mid[2] - u)[..., None])[..., 0], -15, 15)
        q[:, :7] = np.clip(q[:, :7], LOW, HIGH)
    wide, c = 0.16 * max(sn.w, sn.h), []
    m = _model(8)
    for p in np.array_split(q, max(1, n // 4000)):
        sn.k1 = p[:, 7]
        c.append((_residual(sn, p[:, :7], m, wide) ** 2).sum(1))
    q = q[np.argsort(np.concatenate(c))[:220]]
    for k, cap, times, most in ((12, wide, 12, 90), (20, wide / 3, 12, 36), (40, 7.0, 16, 12), (64, 3.5, 16, 8)):
        q, c = _polish_bent(sn, q, _model(k), cap, times)
        o = np.argsort(c)[:most]
        q, c = q[o], c[o]
    return q, c


def _court(q: np.ndarray, size: tuple[int, int], to: tuple[int, int]) -> Court:
    """كاميرا على صورة مقاسها size إلى ملعب على الصورة الأصلية."""
    s = size[0] / to[0]
    H = np.linalg.inv(cameras(q[None, :7], size)[0][:, [0, 1, 3]]) @ np.diag([s, s, 1.0])
    return Court(H / H[2, 2], float(q[7]), (to[0] / 2, to[1] / 2), to[0] / 2)


def _match(sn: Seen, q: np.ndarray) -> dict:
    """كم من كل خط مرسوم يقع على خريطته، وكم من الخريطة يفسره الرسم."""
    X, D, k = _model(60)
    sn.k1 = q[7:8]
    P = cameras(q[None, :7], (sn.w, sn.h))
    d, ok = sn.far(P, X, D, k, 99.0)
    u, _ = sn.place(P, X)
    out = {}
    for i, n in enumerate(("near", "mid_near", "net", "mid_far", "far", None, "left", "right", "wall")):
        if n is None:
            continue
        m, on = (k == i), sn.on[OF[i]]
        v = m & ok[0]
        if v.sum() < 12 and on.sum() < 12:
            out[n] = None
            continue
        a = float((d[0][v] < 2.2).mean()) if v.sum() >= 12 and sn.has[OF[i]] else 0.0
        line = np.zeros(on.shape, np.uint8)
        cv2.polylines(line, [np.clip(u[0][m], -999, 9999).round().astype(np.int32)], False, 255, 1)
        far = cv2.distanceTransform(255 - line, cv2.DIST_L2, 5)
        out[n] = min(a, float((far[on] < 4).mean()) if on.any() else 0.0)
    return out


def _sharpen(img: np.ndarray, q: np.ndarray, size: tuple[int, int], back: Court) -> tuple[Court | None, dict]:
    """نقرب الحل على خطوط الصورة الحقيقية بدقة أعلى، بشرط ما يبعد عن اللي قاله النموذج."""
    h, w = img.shape[:2]
    s = 1280 / max(h, w)
    im = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    ln = Bent(im)
    g = np.random.default_rng(1)
    near = q + g.normal(0, 1, (16, 8)) * np.array([0.06, 0.12, 0.06, 0.8, 0.25, 0.25, 0.15, 0.02]) * np.r_[0, np.ones(15)][:, None]
    r, c = _polish_bent(ln, near, _model(40), 9.0, 12)
    r, c = _polish_bent(ln, r[np.argsort(c)[:5]], _model(64), 5.0, 12)
    for i in np.argsort(c):
        court = _court(r[i], (ln.w, ln.h), (w, h))
        if apart(court, back) < 0.5:
            ln.k1 = r[i, 7:]
            return court, support(ln, cameras(r[i:i + 1, :7], (ln.w, ln.h))[0])
    return None, {}


def find(img: np.ndarray, debug: bool = False):
    """(الملعب، الثقة 0–1) من صورة وحدة. الثقة أقل من SURE: الملعب اقتراح يصححه اللاعب، مو قياس."""
    h, w = img.shape[:2]
    sn = Seen(look(img))
    none = (None, 0.0, {}) if debug else (None, 0.0)
    if sn.has[:5].sum() < 3 or not sn.has[2]:
        return none
    q, c = _fit(sn)
    if not len(q):
        return none
    size = (sn.w, sn.h)
    first = _court(q[0], size, (w, h))
    m = _match(sn, q[0])
    court, sup = _sharpen(img, q[0], size, first)
    other = max([apart(_court(p, size, (w, h)), first) for p, v in zip(q[1:], c[1:]) if v < c[0] + 0.06] or [0.0])
    d = dict(match=m, cost=float(c[0]), other=other, sup=sup, moved=apart(court, first) if court else 9.0, maps=sn.maps)
    conf = trust(d)
    court = court or first
    return (court, conf, d) if debug else (court, conf)


def trust(d: dict) -> float:
    """الثقة من أضعف دليل: خطوط النموذج، وخطوط الصورة نفسها، وهل فيه ملعب ثاني يفسر نفس الصورة."""
    ramp = lambda v, a, b: float(np.clip((v - a) / (b - a), 0, 1))
    m = d["match"]
    must = [m.get(k) or 0.0 for k in ("net", "far", "mid_near")]
    side = [v for k in ("left", "right", "wall", "near") if (v := m.get(k)) is not None]
    a = ramp(min(must), 0.3, 0.8) * ramp(float(np.mean(side)) if side else 0.0, 0.3, 0.8)
    a *= ramp(1.2 - d["cost"], 0.0, 0.6) * ramp(0.9 - d["other"], 0.0, 0.5)
    s = [v for k in ("near", "net", "far", "mid_near") if (v := d["sup"].get(k)) is not None]
    a *= 0.35 + 0.65 * ramp(float(np.mean(s)) if len(s) > 1 else 0.0, 0.25, 0.65)
    return round(a * (1.0 if d["moved"] < 0.35 else 0.6), 3)
