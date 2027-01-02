"""خطوط الملعب بالذكاء الاصطناعي: نموذج صغير يقول أي بكسل من أي خط، والهندسة تركب عليه ملعب 10×20 بكاميرا وعدسة حقيقية.

النموذج لنا: تدرب من الصفر على ملاعب مرسومة بالكود (tools/court_draw.py و tools/court_train.py). ما فيه أوزان ولا صور من أحد.
ليش خطوط مسماة؟ البحث القديم يشوف أي خط أبيض، فيخلط شريط الشبكة بخط الإرسال البعيد، والملعب بانعكاسه في الزجاج.
"""

from __future__ import annotations

import functools
from pathlib import Path

import cv2
import numpy as np

from .court import NET, Court, W
from .findcourt import GRID, HIGH, LENS, LOW, Bent, _polish_bent, _project, _residual, _start, apart, bend, cameras, tape
from .findcourt import _model as _lines

MODEL = Path(__file__).with_name("court_lines.onnx")
SIDE = 512                  # أطول ضلع يشوفه النموذج
CELL = 2                    # كل خانة في الخريطة = بكسلين من صورة النموذج
NAMES = ("near", "mid_near", "net", "mid_far", "far", "left", "right", "wall", "floor", "foot")
OF = np.array([0, 1, 2, 3, 4, -1, 5, 6, 7, 8])         # رقم الخط في _model إلى خريطته
SIDE_INFO = ("err", "open", "net_up", "foot_map", "foot_seen", "carpet")        # معلومات عن القياس، مو نسبة خط
SURE = 0.55                 # أقل من كذا نطلب من اللاعب يصحح بإصبعه


def _model(n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """خطوط findcourt وزيادة 9: أسفل الشبكة على الأرض. هو اللي يثبت بعد الشبكة لما الكاميرا منخفضة."""
    X, D, k = _lines(n)
    F = np.linspace([0.1, NET, 0], [W - 0.1, NET, 0], n)
    return np.concatenate([X, F]), np.concatenate([D, np.tile([[0.05, 0, 0]], (n, 1))]), np.r_[k, np.full(n, 9)]


@functools.lru_cache(1)
def _net():
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.intra_op_num_threads = 4
    return ort.InferenceSession(str(MODEL), o, providers=["CPUExecutionProvider"])


def look(img: np.ndarray) -> np.ndarray:
    """(10، ارتفاع، عرض) احتمال كل خط. نشوف الصورة ومقلوبها ونأخذ المتوسط."""
    h, w = img.shape[:2]
    s = SIDE / max(h, w)
    im = cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    a, b = im.shape[:2]
    x = cv2.copyMakeBorder(im, 0, -a % 32, 0, -b % 32, cv2.BORDER_REPLICATE)
    flip = x[:, ::-1]
    p, q = (_net().run(None, {"image": np.ascontiguousarray(v[None])})[0][0] for v in (x, flip))
    q = q[:, :, ::-1][[0, 1, 2, 3, 4, 6, 5, 7, *range(8, len(q))]]
    return ((p + q) / 2)[:, : -(-a // CELL), : -(-b // CELL)]


class Seen(Bent):
    """نفس حساب Bent، بس كل خط يقيس بعده عن خريطته هو."""

    named = True
    weight = np.array([1.0, 1.0, 1.0, 0.6, 1.0, 0.0, 0.8, 0.8, 0.9, 1.0])

    def __init__(self, maps: np.ndarray):
        self.maps = maps
        self.h, self.w = maps.shape[1:]
        M = np.stack([*maps[:8], maps[9] if len(maps) > 9 else np.zeros_like(maps[0])])
        self.on = M > 0.5
        self.dt = np.stack([self._ridge(m, o) for m, o in zip(M, self.on)])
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
    sn.weight = Seen.weight
    for k, cap, times, most in ((12, wide, 12, 90), (20, wide / 3, 12, 36), (40, 7.0, 16, 12), (64, 3.5, 16, 8)):
        if cap < 10:            # الشبكة دلتنا على مكانها، والحين الأرض تحكم لأن ارتفاع الشبكة يختلف من نادي لنادي
            sn.weight = Seen.weight * np.where(np.arange(10) == 2, 0.15, 1.0)
        q, c = _polish_bent(sn, q, _model(k), cap, times)
        o = np.argsort(c)[:most]
        q, c = q[o], c[o]
    return q, c


def _net_up(sn: Seen, q: np.ndarray) -> float:
    """كم متر شريط الشبكة أعلى من الارتفاع الرسمي في الخريطة."""
    X = np.linspace([0.3, NET, 0], [W - 0.3, NET, 0], 50)
    X[:, 2] = tape(X[:, 0])
    Z = np.linspace(-0.06, 0.12, 19)
    u = bend(np.clip(_project(cameras(q[None, :7], (sn.w, sn.h)), np.concatenate([X + [0, 0, z] for z in Z]))[0], -9e3, 9e3), q[7:8], (sn.w, sn.h))[0]
    i, j = np.rint(np.clip(u, 0, [sn.w - 1, sn.h - 1])).astype(int).T
    return float(Z[np.minimum(sn.dt[2][j, i], 6).reshape(len(Z), -1).mean(1).argmin()])


def _court(q: np.ndarray, size: tuple[int, int], to: tuple[int, int]) -> Court:
    """كاميرا على صورة مقاسها size إلى ملعب على الصورة الأصلية."""
    s = size[0] / to[0]
    dx, dy = q[9:11] * to[0] if len(q) > 9 else (0.0, 0.0)
    H = np.linalg.inv(cameras(q[None, :7], size)[0][:, [0, 1, 3]]) @ np.diag([s, s, 1.0]) @ np.array([[1, 0, -dx], [0, 1, -dy], [0, 0, 1.0]])
    return Court(H / H[2, 2], float(q[7]), (to[0] / 2 + dx, to[1] / 2 + dy), to[0] / 2)


def _profiles(im: np.ndarray, u: np.ndarray, n: np.ndarray, far: int) -> np.ndarray:
    """(نقاط، عينات، 3): ألوان الصورة على خط عمودي على كل نقطة، من -far إلى far بكسل، كل نص بكسل."""
    at = u[:, None] + n[:, None] * np.arange(-far, far + 0.25, 0.5)[None, :, None]
    at = np.clip(at, -9999, 9999).astype(np.float32)
    return cv2.remap(im, at[..., 0], at[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)


def _hat(g: np.ndarray, m: int) -> np.ndarray:
    """كم وسط الخط أفتح من جنبيه، عند كل عينة. m: نص عرض الخط بالعينات."""
    e = np.pad(g, 3 * m, mode="edge")
    box = np.convolve(e, np.ones(2 * m + 1) / (2 * m + 1), "same")
    return (box - np.maximum(np.roll(box, 2 * m + 2), np.roll(box, -2 * m - 2)))[3 * m: 3 * m + len(g)]


def _sharpen(img: np.ndarray, q: np.ndarray, size: tuple[int, int], first: int = 14, net_up: float = 0.0, foot: bool = True) -> tuple[Court | None, dict]:
    """نقيس مكان كل خط في الصورة نفسها بأجزاء البكسل، ونحرك الكاميرا لين تطابقها. يرجع معها كم متر ممكن نغلط."""
    h, w = img.shape[:2]
    s = min(1.0, 1920 / max(h, w))
    im = cv2.GaussianBlur(cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else img, (3, 3), 0)
    full = (im.shape[1], im.shape[0])
    px = max(full) / 1280
    X, D, kind = _model(64)
    use = (kind != 5) & (kind != 3) & ((kind != 9) | foot)                 # خط النص ورا الشبكة يتقطع، والنص القريب يكفي
    X, D, kind = X[use], D[use], kind[use]
    N = np.where(np.abs(D[:, 1:2]) > 0, [[0.025, 0, 0]], [[0, 0.025, 0]])
    N[kind == 2] = [0, 0, 0.025]                    # شريط الشبكة واقف
    N[kind == 9] = [0, 0, 0.015]                    # وأسفلها حبل أو حافة رفيعة
    # الرقم التاسع: شبكات النوادي مو كلها على الارتفاع الرسمي، فنقيس فرقها بدل ما نميّل الملعب عشانها
    lo, hi, step = np.r_[LOW, LENS[0], -0.06, -0.05, -0.05, 0.0], np.r_[HIGH, LENS[1], 0.12, 0.05, 0.05, 0.08], np.array([0.01, 0.02, 0.01, 0.05, 0.02, 0.02, 0.02, 0.002, 0.005, 0.001, 0.001, 0.005])
    loose = np.array([0.35, 0.8, 0.3, 5.0, 2.5, 2.5, 1.0, 0.15, 0.05, 0.01, 0.01, 0.02])        # كم نسمح تبعد عن اللي قاله النموذج
    up, base_up = ((kind == j)[:, None] * np.array([0.0, 0.0, 1.0]) for j in (2, 9))

    def put(q, Y):
        u, ok = _project(cameras(q[None, :7], full), Y + up * q[8] + base_up * q[11])
        return bend(np.clip(u, -9e3, 9e3), q[7:8], full)[0] + q[9:11] * full[0], ok[0]

    q = np.r_[q[:8], net_up, 0.0, 0.0, 0.025]          # العاشر والحادي عشر: وسط العدسة مو دايم وسط الصورة، خصوصًا إذا الفيديو مقصوص. الأخير: حافة الشبكة ترتفع عن الأرض كم سنتي
    q0 = q.copy()
    got = None
    for far in [f for f in (14, 9, 6, 6, 6) if f <= first]:
        far = max(3, round(far * px))
        (u, ok), v, a, b = put(q, X), put(q, X + D)[0], put(q, X - N)[0], put(q, X + N)[0]
        ok = ok & (u >= 2).all(1) & (u < np.array(full) - 3).all(1)
        t = v - u
        n = np.c_[-t[:, 1], t[:, 0]] / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        wide = np.clip(np.abs(((b - a) * n).sum(1)), 1.2, 2 * far)
        # خط ثاني قريب منه: ما نبحث أبعد من نص المسافة بينهم
        room = np.array([np.abs(((u[i] - u[(kind != kind[i]) & ok]) * n[i]).sum(1))[np.linalg.norm(u[i] - u[(kind != kind[i]) & ok], axis=1) < 60 * px].min(initial=99.0) if ok[i] and kind[i] in (2, 4, 8, 9) else 99.0 for i in range(len(u))])
        reach = np.clip(0.55 * room, 1.5, far)
        C = _profiles(im, u, n, far)
        o = np.arange(-far, far + 0.25, 0.5)
        off, seen, high = np.zeros(len(u)), np.zeros(len(u), bool), np.zeros(len(u))
        dark = set()                # شريط الشبكة أبيض في أغلب النوادي وغامق في بعضها، وأسفلها العكس
        for j in (2, 9):
            m = ok & (kind == j)
            top = [float(np.median([_hat(g, max(1, round(k)))[np.abs(o) <= e].max() for g, k, e in zip(G[m], wide[m], reach[m])] or [0.0])) for G in (C.min(2), 255 - C.max(2))]
            if top[1] > 1.3 * top[0]:
                dark.add(j)
        for i in np.flatnonzero(ok):
            can = np.abs(o) <= reach[i]
            if kind[i] < 5 or kind[i] == 9:         # خط فاتح: وسط اللي أفتح من جنبيه
                g = C[i].min(1) if kind[i] not in dark else 255 - C[i].max(1)      # الأبيض عالي في كل الألوان
                hat = _hat(g, max(1, round(wide[i])))
                hat = np.where(can, hat, -1)
                j = int(hat.argmax())
                if hat[j] < 6 or j in (0, len(o) - 1):
                    continue
            else:                   # حد الأرضية: أقوى تغير لون
                hat = np.abs(np.gradient(cv2.GaussianBlur(C[i], (1, 5), 1.0), axis=0)).max(1)
                hat = np.where(can, hat * (1 - 0.6 * (o / reach[i]) ** 2), -1)        # السياج والظل حدودهم كثيرة، فالأقرب للي قاله النموذج أولى
                j = int(hat.argmax())
                if hat[j] < 2.5 or j in (0, len(o) - 1):
                    continue
            y0, y1, y2 = hat[j - 1], hat[j], hat[j + 1]
            d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if min(y0, y2) >= 0 and y0 - 2 * y1 + y2 < 0 else 0.0
            high[i] = hat[j]
            off[i], seen[i] = o[j] + 0.5 * float(np.clip(d, -1, 1)), True
        if seen.sum() < 60:
            return None, {}
        aim = (u * n).sum(1) + off
        base = np.where(kind >= 6, 0.5, 1.0)
        base[kind == 9] = 0.7
        for _ in range(8):
            r = (put(q, X)[0] * n).sum(1) - aim
            J = np.stack([((put(q + step * e, X)[0] * n).sum(1) - aim - r) / step[i] for i, e in enumerate(np.eye(12))], 1)
            wt = seen * base / np.where(kind >= 6, 1 + (r / (1.2 * px)) ** 2, np.maximum(1.0, np.abs(r) / (0.8 * px))) / np.maximum(1, np.bincount(kind[seen], minlength=10)[kind]) * 8      # كل خط يعد ثمان قياسات مستقلة، مو ستين
            A = (J * wt[:, None]).T @ J + np.diag(1 / loose ** 2)
            q = np.clip(q - np.linalg.solve(A, (J * wt[:, None]).T @ r + (q - q0) / loose ** 2), lo, hi)
        if got is None:
            wide_open = A
        got = (A, r, seen, ok, wide, high, u)
    A, r, seen, ok, wide, high, u = got
    court = _court(q, full, (w, h))
    sup = {}
    for i, name in enumerate(("near", "mid_near", "net", "mid_far", "far", None, "left", "right", "wall", "foot")):
        m = (kind == i) & ok
        if name and name != "mid_far":
            sup[name] = float((seen & (np.abs(r) < np.maximum(1.5 * px, 1.6 * wide)))[m].mean()) if m.sum() >= 12 else None
    m = (kind == 9) & ok
    sup["foot_seen"] = float(seen[m].mean()) if m.sum() >= 12 else None
    sup["carpet"] = _carpet(im, court, s)
    # الخطوط كلها بنفس الدهان: خط قريب أبهت بكثير من خط النص يعني لحام سجاد مو خط
    a, b = (np.median(high[seen & (kind == i)]) if (seen & (kind == i)).sum() > 8 else 0.0 for i in (0, 1))
    if sup.get("near") is not None and b > 0:
        sup["near"] *= float(np.clip((a / b - 0.15) / 0.3, 0, 1))
    # خط الإرسال البعيد ورا شريط الشبكة: اللي نشوفه الشريط، فما يثبت شي
    a, b = u[ok & (kind == 4)], u[ok & (kind == 2)]
    if len(a) and len(b) and np.median(np.linalg.norm(a[:, None] - b[None], axis=2).min(1)) < 1.2 * np.median(wide[ok & (kind == 2)]) + px:
        sup["far"] = None
    # كم يتحرك الملعب لو قسنا كل خط غلط ببكسل تقريبًا
    noise = max(0.6 * px, float(np.median(np.abs(r[seen])) * 1.5))
    V = np.linalg.inv(A) * noise ** 2
    move = np.stack([(court.to_m(_court(np.clip(q + step * e, lo - 1, hi + 1), full, (w, h)).to_px(GRID)) - GRID) / step[i] for i, e in enumerate(np.eye(12))], 2)
    sup["open"] = np.linalg.inv(wide_open)[:8, :8]          # في أي اتجاه الكاميرا أقل ثبات
    sup["net_up"] = float(q[8])
    sup["err"] = float(np.median(np.sqrt(np.einsum("gai,ij,gaj->g", move, V, move))))
    return court, sup


def _others(maps: np.ndarray) -> list[np.ndarray]:
    """لو طلع لخط واحد أكثر من قطعة متوازية (فاصل سجاد، أو أسفل الشبكة)، نجرب كل قطعة لحالها."""
    out = [maps.copy()]
    out[0][4] = 0           # خط الإرسال البعيد أكثر واحد ينخلط بشريط الشبكة، فنجرب بدونه
    for i in (0, 2, 4):
        n, lab, st, _ = cv2.connectedComponentsWithStats((maps[i] > 0.5).astype(np.uint8), connectivity=8)
        big = [j for j in range(1, n) if st[j, 2] > 0.06 * maps.shape[2]]
        rows = {j: np.median(np.argwhere(lab == j)[:, 0]) for j in big}
        kept = []
        for j in sorted(big, key=lambda j: -st[j, 4])[:4]:
            same = [k for k in big if abs(rows[k] - rows[j]) < 0.03 * maps.shape[1]]
            if len(same) < len(big) and set(same) not in kept:
                kept.append(set(same))
                m = maps.copy()
                m[i] = np.where(np.isin(lab, same), maps[i], 0)
                out.append(m)
    return out[:6]


def drift(a: Court, b: Court, size: tuple[int, int]) -> float:
    """كم بكسل بين خطوط ملعبين على صورة أطول ضلع فيها 1280. في الكاميرا المنخفضة بكسل واحد يساوي نص متر في آخر الملعب، فالمتر لحاله يظلم."""
    X, _, k = _model(40)
    X = X[(X[:, 2] == 0) & (k != 5), :2]
    u, v = a.to_px(X), b.to_px(X)
    on = ((u >= 0) & (u < size)).all(1)
    return float(np.percentile(np.linalg.norm(u - v, axis=1)[on], 90)) * 1280 / max(size) if on.sum() > 20 else 99.0


def find(img: np.ndarray, debug: bool = False, maps: np.ndarray | None = None):
    """(الملعب، الثقة 0–1) من صورة وحدة. الثقة أقل من SURE: الملعب اقتراح يصححه اللاعب، مو قياس.

    الجواب الصحيح ما يتغير لو صغرنا الصورة شوي. لو تغير، فهو حظ مو قياس."""
    c, conf, d = _find(img, maps)
    d["first"] = conf
    if conf >= SURE and maps is None:
        k = 0.92
        b, again, _ = _find(np.clip(cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) * 0.95 + 4, 0, 255).astype(np.uint8))
        kx = round(img.shape[1] * k) / img.shape[1]
        b = b and Court(b.H @ np.diag([kx, kx, 1.0]), b.k1, (b.center[0] / kx, b.center[1] / kx), b.scale / kx)
        d["moves"], d["moves_m"] = (drift(c, b, img.shape[1::-1]), apart(c, b)) if b else (99.0, 99.0)
        if again >= SURE:           # الثانية واثقة بعد: لازم يتفقون. غير واثقة: ما تنفي، بس ما نعطي ثقة كاملة
            # قريب من الكاميرا البكسلات كثيرة والأمتار قليلة، وفي آخر الملعب العكس. نشك إذا الاثنين كبار
            bad = min((d["moves"] - 4) / 4, (d["moves_m"] - 0.2) / 0.2)
            conf = round(conf * float(np.clip(1 - bad, 0, 1)), 3)
        else:
            conf = round(conf * 0.8, 3)
    return (c, conf, d) if debug else (c, conf)


def _find(img: np.ndarray, maps: np.ndarray | None = None) -> tuple[Court | None, float, dict]:
    h, w = img.shape[:2]
    maps = look(img) if maps is None else maps
    got, first = [], None
    for k, mp in enumerate([maps, *_others(maps)]):
        sn = Seen(mp)
        if sn.has[:5].sum() < 3 or not sn.has[2]:
            continue
        q, c = _fit(sn, n=24000 if k == 0 else 12000)
        new, first = _settle(img, sn, q, c, first)
        got += new
        if max((g["conf"] for g in got), default=0) >= 0.8:
            break
    if not got:
        return first, 0.0, dict(maps=maps)
    got.sort(key=_rank)
    b = got[0]
    rival = max([o["conf"] for o in got[1:] if apart(o["court"], b["court"]) > 0.4] or [0.0])        # ملعب ثاني يفسر نفس الصورة
    conf = round(b["conf"] * (1.0 - 0.7 * rival), 3)
    return b["court"], conf, dict(sup=b["sup"], rival=rival, maps=maps)


def _settle(img: np.ndarray, sn: Seen, q: np.ndarray, c: np.ndarray, first: Court | None) -> tuple[list[dict], Court | None]:
    """نجرب أكثر من بداية مختلفة، والصورة نفسها تحكم بينها."""
    h, w = img.shape[:2]
    size = (sn.w, sn.h)
    C, at = [_court(x, size, (w, h)) for x in q], []
    for i in np.argsort(c):
        if len(at) < 4 and all(apart(C[i], C[j]) > 0.12 for j in at):
            at.append(i)
    g, lo, hi = np.random.default_rng(1), np.r_[LOW, LENS[0]], np.r_[HIGH, LENS[1]]
    tries, best = [(q[i], n) for i in at for n in (14, 9)], []
    for _ in range(2):
        for x, n in tries:
            k, v = _sharpen(img, x, size, n, _net_up(sn, x), bool(sn.has[8]))
            if k:
                v["foot_map"] = _foot_gap(sn, k, (w, h))
                best.append(dict(court=k, sup=v, conf=trust(v)))
        best.sort(key=_rank)
        if not best or best[0]["conf"] >= SURE:
            break
        # الخريطة صغيرة، وفي الكاميرا المنخفضة أجزاء بكسل تفرق. نوسع البداية في الاتجاه اللي ما ثبت
        R = np.linalg.cholesky(best[0]["sup"]["open"] + 1e-9 * np.eye(8)) * 5.0
        tries = [(np.clip(q[i] + R @ g.normal(size=8), lo, hi), 9) for i in at[:2] for _ in range(8)]
    return best, first or C[at[0]]


def _carpet(im: np.ndarray, c: Court, s: float) -> float | None:
    """فرق لون الأرضية قدام الجدار البعيد عن لونها عند الشبكة من جهتنا، بوحدات Lab بدون الإضاءة. كبير: بينهم ممر، يعني هذا جدار ملعب ثاني."""
    lab = cv2.cvtColor(np.clip(im, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)[..., 1:]

    def tone(y0, y1):
        g = np.stack(np.meshgrid(np.linspace(1, W - 1, 24), np.linspace(y0, y1, 8)), 2).reshape(-1, 2)
        u = np.rint(c.to_px(g) * s)
        u = u[np.isfinite(u).all(1)]
        u = u[((u >= 0) & (u < [im.shape[1], im.shape[0]])).all(1)].astype(int)
        return lab[u[:, 1], u[:, 0]] if len(u) >= 40 else None

    a, b = tone(0.25, 1.5), tone(NET + 1.5, NET + 6)
    return None if a is None or b is None else float(np.linalg.norm(np.median(a, 0) - np.median(b, 0)))


def _foot_gap(sn: Seen, c: Court, size: tuple[int, int]) -> float | None:
    """كم خانة بين أسفل الشبكة عندنا وبين مكانه عند النموذج. نحتاجه لما الحافة ما تنقاس في الصورة."""
    if not sn.has[8]:
        return None
    u = c.to_px(np.c_[np.linspace(0.5, W - 0.5, 40), np.full(40, NET)]) * sn.w / size[0]
    u = u[((u >= 0) & (u <= [sn.w - 1, sn.h - 1])).all(1)]
    i, j = np.rint(u).astype(int).T
    return float(np.median(sn.dt[8][j, i])) if len(u) > 10 else None


def _rank(b: dict) -> tuple:
    """الأفضل أول. اللي يخالف شي مؤكد (شبكة أعلى من الحقيقي مثلًا) يجي بعد، حتى لو خطوطه كثيرة."""
    return b["conf"] < 0.3, -score(b["sup"])


def score(s: dict) -> float:
    """كم من الخطوط اللي لازم تبان لقيناها في مكانها بالضبط."""
    return float(np.mean([v for k, v in s.items() if k not in SIDE_INFO and v is not None] or [0.0]))


def trust(s: dict) -> float:
    """الثقة من الصورة نفسها: كل خط لازم يطابق خطه. خط الإرسال البعيد ممكن يتغطى بشريط الشبكة، فيكفينا أسفل الجدار مكانه بثقة أقل."""
    ramp = lambda v, a, b: float(np.clip((v - a) / (b - a), 0, 1))
    far, wall = s.get("far") or 0.0, s.get("wall") or 0.0
    rest = [v for k, v in s.items() if k not in (*SIDE_INFO, "far") and v is not None]
    if len(rest) < 4 or s.get("net") is None:
        return 0.0
    a = ramp(float(np.mean(rest)), 0.55, 0.85) * ramp(s["net"], 0.4, 0.8) * ramp(max(far, wall), 0.4, 0.8) * ramp(0.5 - s["err"], 0.0, 0.3)
    lines = min([s[k] for k in ("near", "mid_near") if s.get(k) is not None] or [0.0])      # خط لازم يبان وما لقيناه أبد: الملعب مو هنا
    a *= ramp(0.12 - s.get("net_up", 0.0), 0.0, 0.06)         # ما طابق إلا بشبكة أعلى من أي شبكة حقيقية: غالبًا الملعب مزحلق
    # أسفل الشبكة: يا نقيسه في الصورة، يا على الأقل يطابق اللي شافه النموذج (بثقة أقل، لأن خريطته خشنة). ما شفناه أبد: لازم كل شي ثاني يكون مضبوط
    gap = s.get("foot_map")
    seen = [ramp(s["foot"], 0.15, 0.5)] * (s.get("foot") is not None) + [0.7 * ramp(-gap, -2.2, -0.9)] * (gap is not None)
    a *= max(seen) if seen else 0.6
    a *= ramp(-(s.get("carpet") or 0.0), -35, -22)            # أرضية الملعب لازم توصل لجداره. ممر بلون ثاني يعني جدار الملعب اللي وراه
    side = [s[k] for k in ("left", "right") if s.get(k) is not None]
    a *= ramp(float(np.mean(side)), 0.4, 0.65) if side else 0.5         # الخطوط الجانبية هي اللي تثبت المسافة في الكاميرا المنخفضة
    return round(a * ramp(lines, 0.1, 0.45) * ramp(s["wall"] if s.get("wall") is not None else 1.0, 0.1, 0.45) * (0.7 + 0.3 * ramp(far, 0.3, 0.8)), 3)
