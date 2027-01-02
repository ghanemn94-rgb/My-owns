"""اللاعبون الأربعة: كشف، تتبع، وضعية الجسم، ومعرفة أي واحد أنت بعد تبديل الجهات."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Protocol

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment

from .court import Court
from .ingest import frames
from .tracks import I, Tracks, body_height_px, feet_px, fill_gaps

DET_EVERY = 5
KP_MIN = 0.3
LOOK_DIM = 640
NET_SLACK = 1.2     # متر: خطأ موقع مقبول حول الشبكة قبل ما نعتبره من الفريق الثاني


class Vision(Protocol):
    def detect(self, im: np.ndarray) -> np.ndarray: ...          # (N,4) xyxy
    def pose(self, im: np.ndarray, boxes: np.ndarray) -> np.ndarray: ...  # (N,17,3)


class RTM:
    """YOLOX + RTMPose عن طريق rtmlib (Apache-2.0). يشتغل على المعالج، وعلى كرت الشاشة إذا توفر."""

    def __init__(self, mode: str = "balanced", threads: int | None = None):
        import contextlib
        import io

        import onnxruntime as ort
        from rtmlib import YOLOX, Body, RTMPose

        gpu = "CUDAExecutionProvider" in ort.get_available_providers()
        dev = "cuda" if gpu else "cpu"
        m, b = Body.MODE[mode], Body.MODE["balanced"]
        with contextlib.redirect_stdout(io.StringIO()):
            self._d = YOLOX(m["det"], model_input_size=m["det_input_size"], backend="onnxruntime", device=dev)
            self._p = RTMPose(b["pose"], model_input_size=b["pose_input_size"], backend="onnxruntime", device=dev)
        if threads and not gpu:
            cv2.setNumThreads(threads)
            for tool in (self._d, self._p):
                o = ort.SessionOptions()
                o.intra_op_num_threads, o.inter_op_num_threads = threads, 1
                tool.session = ort.InferenceSession(tool.onnx_model, o, providers=["CPUExecutionProvider"])

    def detect(self, im: np.ndarray) -> np.ndarray:
        r = self._d(im)
        return np.asarray(r, float).reshape(-1, 4) if len(r) else np.zeros((0, 4))

    def pose(self, im: np.ndarray, boxes: np.ndarray) -> np.ndarray:
        pre = [self._p.preprocess(im, b) for b in boxes]
        x = np.ascontiguousarray(np.stack([q[0] for q in pre]).transpose(0, 3, 1, 2), np.float32)
        ses = self._p.session
        sx, sy = ses.run(None, {ses.get_inputs()[0].name: x})
        out = []
        for i, (_, c, s) in enumerate(pre):
            k, v = self._p.postprocess([sx[i:i + 1], sy[i:i + 1]], c, s)
            out.append(np.c_[k[0], v[0]])
        return np.asarray(out, float)


def fetch(mode: str = "balanced") -> list[str]:
    """ننزّل النموذجين مرة وحدة وبعملية وحدة قبل ما نوزع الشغل.

    أول تحليل على جهاز جديد: كل نواة كانت تنزّل وتفك الضغط في نفس المجلد، فوحدة تمسح ملف الثانية والتحليل يطيح.
    """
    import onnxruntime as ort
    from rtmlib import Body
    from rtmlib.tools.file import download_checkpoint

    out = []
    for url in (Body.MODE[mode]["det"], Body.MODE["balanced"]["pose"]):
        for again in (False, True):
            f = Path(download_checkpoint(url, progress=False))
            try:
                ort.InferenceSession(str(f), providers=["CPUExecutionProvider"])
                break
            except Exception:       # ملف ناقص من تنزيل انقطع: نمسحه وننزّله مرة ثانية
                if again:
                    raise
                f.unlink(missing_ok=True)
        out.append(str(f))
    return out


def court_roi(court: Court | None, size: tuple[int, int]) -> tuple[int, int, int, int]:
    """نقص الصورة على الملعب عشان اللاعب البعيد يطلع أكبر للنموذج."""
    w, h = size
    if court is None:
        return 0, 0, w, h
    c = np.clip(court.to_px(np.array([[0, 0], [10, 0], [10, 20], [0, 20]], float)), [-w, -h], [2 * w, 2 * h])
    top = c[:, 1].min() - 0.22 * h
    x0, x1 = c[:, 0].min() - 0.04 * w, c[:, 0].max() + 0.04 * w
    b = [int(np.clip(x0, 0, w)), int(np.clip(top, 0, h)), int(np.clip(x1, 0, w)), int(np.clip(c[:, 1].max() + 0.08 * h, 0, h))]
    return tuple(b) if b[2] - b[0] > 0.3 * w and b[3] - b[1] > 0.3 * h else (0, 0, w, h)


def _box_from_pose(k: np.ndarray) -> np.ndarray | None:
    ok = k[:, 2] > KP_MIN
    if ok.sum() < 8:
        return None
    a, b = k[ok, :2].min(0), k[ok, :2].max(0)
    pad = (b - a) * [0.22, 0.12] + 4
    return np.r_[a - pad, b + pad]


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    x = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - x
    return x / u if u > 0 else 0.0


def in_court(court: Court, feet: np.ndarray, margin: float = 1.0) -> np.ndarray:
    m = court.to_m(feet)
    return (m[:, 0] > -margin) & (m[:, 0] < 10 + margin) & (m[:, 1] > -margin - 0.5) & (m[:, 1] < 20 + margin)


def coarse(video: Path, vis: Vision, court: Court | None, t0: float, t1: float, fps: float = 1.0) -> list[tuple[float, np.ndarray]]:
    """مرور سريع: وين الناس كل ثانية. نستخدمه نتخطى الوقت الميت الواضح."""
    out = []
    for t, im in frames(video, fps, t0, t1):
        x0, y0, x1, y1 = court_roi(court, (im.shape[1], im.shape[0]))
        b = vis.detect(im[y0:y1, x0:x1]) + [x0, y0, x0, y0]
        f = np.c_[(b[:, 0] + b[:, 2]) / 2, b[:, 3]]
        if court is not None and len(f):
            f = court.to_m(f[in_court(court, f)]) if in_court(court, f).any() else np.zeros((0, 2))
        elif len(f):
            f = f / im.shape[1] * 20
        out.append((t, f))
    return out


def active_windows(cz: list[tuple[float, np.ndarray]], onsets: np.ndarray, duration: float, need: int = 3, pad: float = 3.0) -> list[tuple[float, float]]:
    """نتخطى الوقت فقط إذا كان ميت بوضوح: ناقص لاعبين، أو محد يتحرك وما فيه أصوات ضرب."""
    if not cz:
        return [(0.0, duration)]
    t = np.array([a for a, _ in cz])
    n = np.array([len(f) for _, f in cz])
    v = np.zeros(len(cz))
    for i in range(1, len(cz)):
        a, b = cz[i - 1][1], cz[i][1]
        if len(a) and len(b):
            c = np.linalg.norm(a[:, None] - b[None], axis=-1)
            r, q = linear_sum_assignment(c)
            v[i] = np.minimum(c[r, q], 5).mean() / max(t[i] - t[i - 1], 1e-3)
    w = 6.0
    act = np.zeros(len(cz), bool)
    for i, ti in enumerate(t):
        m = np.abs(t - ti) <= w / 2
        hits = int((np.abs(onsets - ti) <= w / 2).sum()) if len(onsets) else 0
        act[i] = np.median(n[m]) >= need and (v[m].mean() > 0.55 or hits >= 3)
    out: list[list[float]] = []
    for ti, a in zip(t, act):
        if a:
            if out and ti - pad <= out[-1][1]:
                out[-1][1] = min(duration, ti + pad)
            else:
                out.append([max(0.0, ti - pad), min(duration, ti + pad)])
    return [(a, b) for a, b in out if b - a >= 4]


def _torso_hist(im: np.ndarray, k: np.ndarray) -> np.ndarray | None:
    """لون القميص والشورت. نتجاهل الإضاءة قدر الإمكان."""
    parts = []
    for a, b in ((("left_shoulder", "right_shoulder"), ("left_hip", "right_hip")), (("left_hip", "right_hip"), ("left_knee", "right_knee"))):
        p = np.array([k[I[n]] for n in a + b])
        if (p[:, 2] < KP_MIN).any():
            return None
        c = p[:, :2]
        hgt = max(4.0, abs(c[2:, 1].mean() - c[:2, 1].mean()))
        cx, wd = c[:, 0].mean(), max(3.0, 0.35 * hgt)
        y0, y1 = c[:2, 1].mean() + 0.15 * hgt, c[2:, 1].mean() - 0.15 * hgt
        r = im[int(max(0, y0)):int(max(0, y1)) + 1, int(max(0, cx - wd / 2)):int(max(0, cx + wd / 2)) + 1]
        if r.size < 30:
            return None
        lab = cv2.cvtColor(r, cv2.COLOR_BGR2LAB).reshape(-1, 3)
        hv = np.histogramdd(lab, bins=(5, 8, 8), range=((0, 256), (88, 168), (88, 168)))[0].ravel()
        parts.append(np.sqrt(hv / max(hv.sum(), 1)))
    return np.concatenate(parts) / np.sqrt(2)


@dataclass
class Window:
    """قطعة متصلة من اللعب. look_t وlooks عينات لون الملابس كل ثانية (N,P,خصائص)."""

    tracks: Tracks
    look_t: np.ndarray
    look: np.ndarray

    @property
    def looks(self) -> np.ndarray:
        return self.looks_in(-1e9, 1e9)

    def looks_in(self, a: float, b: float) -> np.ndarray:
        q = self.look[(self.look_t >= a) & (self.look_t <= b)]
        n = (~np.isnan(q[..., 0])).sum(0) if len(q) else np.zeros(4)
        return np.where(n[:, None] > 0, np.nansum(q, 0) / np.maximum(n, 1)[:, None], np.nan) if len(q) else np.full((4, LOOK_DIM), np.nan)

    def cut(self, a: float, b: float) -> "Window":
        m = (self.look_t >= a) & (self.look_t <= b)
        return Window(self.tracks.slice(a, b), self.look_t[m], self.look[m])

    def save(self, path) -> None:
        tr = self.tracks
        path = Path(path)
        tmp = path.with_name(path.stem + ".part.npz")       # لو امتلأ الجهاز بالنص، ما يبقى ملف ناقص نحسبه خالص
        try:
            np.savez_compressed(tmp, t=tr.t, kps=tr.kps.astype(np.float32), xy=tr.xy.astype(np.float32), height_px=tr.height_px.astype(np.float32),
                                look_t=self.look_t, look=self.look.astype(np.float16))
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)

    @classmethod
    def load(cls, path) -> "Window":
        d = np.load(path)
        return cls(Tracks(d["t"], d["kps"].astype(float), d["xy"].astype(float), d["height_px"].astype(float)), d["look_t"], d["look"].astype(float))


def stitch(parts: list[Window]) -> Window:
    """يلصق قطع متتابعة، ويطابق خانات كل قطعة مع اللي قبلها حسب المكان واللون."""
    parts = [p for p in parts if len(p.tracks.t)]
    if not parts:
        return Window(Tracks(np.zeros(0), np.zeros((0, 4, 17, 3)), np.zeros((0, 4, 2)), np.zeros((0, 4))), np.zeros(0), np.zeros((0, 4, LOOK_DIM)))
    out = [parts[0]]
    for w in parts[1:]:
        a = out[-1]
        feet = lambda tr, sl: np.where(np.isnan(tr.xy[sl]), feet_px(tr.kps[sl]) / max(float(np.nanmedian(tr.height_px)), 1.0), tr.xy[sl])
        with np.errstate(all="ignore"):
            pa, pb = np.nanmedian(feet(a.tracks, slice(-5, None)), 0), np.nanmedian(feet(w.tracks, slice(0, 5)), 0)
        C = np.nan_to_num(np.linalg.norm(pa[:, None] - pb[None], axis=-1), nan=3.0)
        C += 2.0 * np.nan_to_num(np.linalg.norm(a.looks[:, None] - w.looks[None], axis=-1), nan=0.7)
        if not np.isnan(a.tracks.xy).all():   # القريب ما يصير بعيد وسط اللعب
            C[:2, 2:] += 50
            C[2:, :2] += 50
        o = linear_sum_assignment(C)[1]
        tr = w.tracks
        out.append(Window(Tracks(tr.t, tr.kps[:, o], tr.xy[:, o], tr.height_px[:, o]), w.look_t, w.look[:, o]))
    keep = []
    for w in out:  # لقطة الحد تتكرر في القطعتين
        m = w.tracks.t > (keep[-1].tracks.t[-1] + 1e-3 if keep else -1)
        tr = w.tracks
        keep.append(Window(Tracks(tr.t[m], tr.kps[m], tr.xy[m], tr.height_px[m]), w.look_t, w.look))
    cat = lambda f: np.concatenate([f(w) for w in keep])
    return Window(Tracks(cat(lambda w: w.tracks.t), cat(lambda w: w.tracks.kps), cat(lambda w: w.tracks.xy), cat(lambda w: w.tracks.height_px)),
                  cat(lambda w: w.look_t), cat(lambda w: w.look))


def track_window(video: Path, vis: Vision, court: Court | None, t0: float, t1: float, fps: float,
                 tick: Callable[[float], None] = lambda p: None) -> Window:
    """يتبع 4 خانات: 0 و1 للفريق القريب، 2 و3 للبعيد. بدون ملعب: أكبر 4 أشخاص."""
    T, K, X = [], [], []
    look_t: list[float] = []
    looks: list[np.ndarray] = []
    boxes: list[np.ndarray | None] = [None] * 4
    last: list[np.ndarray | None] = [None] * 4     # آخر مكان معروف
    miss = [0] * 4
    for n, (t, im) in enumerate(frames(video, fps, t0, t1)):
        size = (im.shape[1], im.shape[0])
        if n % DET_EVERY == 0 or any(b is None for b in boxes) and n % 2 == 0:
            x0, y0, x1, y1 = court_roi(court, size)
            det = vis.detect(im[y0:y1, x0:x1]) + [x0, y0, x0, y0]
            if len(det):
                f = np.c_[(det[:, 0] + det[:, 2]) / 2, det[:, 3]]
                if court is not None:
                    m = in_court(court, f)
                    det, P = det[m], court.to_m(f[m]) if m.any() else np.zeros((0, 2))
                else:
                    o = np.argsort(-(det[:, 3] - det[:, 1]))[:4]
                    det, P = det[o], f[o] / (det[o, 3] - det[o, 1]).mean() * 1.7 if len(o) else np.zeros((0, 2))
                boxes = _assign(det, P, boxes, last, court is not None)
        idx = [p for p in range(4) if boxes[p] is not None]
        sample = n % int(max(1, fps)) == 0
        if sample:
            look_t.append(t)
            looks.append(np.full((4, LOOK_DIM), np.nan))
        k = np.full((4, 17, 3), np.nan)
        xy = np.full((4, 2), np.nan)
        if idx:
            est = vis.pose(im, np.array([boxes[p] for p in idx]))
            for p, q in zip(idx, est):
                nb = _box_from_pose(q)
                if nb is None:
                    miss[p] += 1
                    if miss[p] > int(fps):
                        boxes[p] = None
                    continue
                miss[p] = 0
                k[p] = q
                ft = feet_px(q)
                g = court.to_m(ft)[0] if court is not None else ft / max(body_height_px(q), 1) * 1.7
                if court is not None:
                    crossed = g[1] < 10 - NET_SLACK if p < 2 else g[1] > 10 + NET_SLACK   # التقط لاعب من الفريق الثاني
                    if crossed or not (-2 < g[0] < 12 and -3 < g[1] < 23):
                        boxes[p] = None
                        k[p] = np.nan
                        continue
                    xy[p] = g
                last[p] = g
                boxes[p] = nb
                if sample:
                    h = _torso_hist(im, q)
                    if h is not None:
                        looks[-1][p] = h
            for a in range(4):   # خانتين على نفس الشخص
                for b in range(a + 1, 4):
                    if boxes[a] is not None and boxes[b] is not None and _iou(boxes[a], boxes[b]) > 0.75:
                        boxes[b] = None
                        k[b], xy[b] = np.nan, np.nan
        T.append(t)
        K.append(k)
        X.append(xy)
        tick((t - t0) / max(t1 - t0, 1e-3))
    if not T:
        return Window(Tracks(np.zeros(0), np.zeros((0, 4, 17, 3)), np.zeros((0, 4, 2)), np.zeros((0, 4))), np.zeros(0), np.zeros((0, 4, LOOK_DIM)))
    gap = int(fps * 0.6)
    Kp = np.array(K)
    Kp = np.concatenate([fill_gaps(Kp[..., :2], gap), Kp[..., 2:]], -1)
    return Window(Tracks(np.array(T), Kp, fill_gaps(np.array(X), gap), body_height_px(Kp)), np.array(look_t), np.stack(looks))


def _assign(det: np.ndarray, P: np.ndarray, boxes: list, last: list, teams: bool) -> list:
    if len(det) == 0:
        return boxes
    if all(p is None for p in last):
        out: list = [None] * 4
        if teams:
            for slots, sel in (((0, 1), P[:, 1] >= 10), ((2, 3), P[:, 1] < 10)):
                ix = np.flatnonzero(sel)
                ix = ix[np.argsort(-(det[ix, 3] - det[ix, 1]))[:2]]
                for s, i in zip(slots, ix[np.argsort(P[ix, 0])]):
                    out[s] = det[i]
        else:
            for s, i in enumerate(np.argsort(P[:, 0])[:4]):
                out[s] = det[i]
        return out
    C = np.full((4, len(det)), 50.0)
    for p in range(4):
        far = p >= 2
        for j in range(len(det)):
            if teams and ((P[j, 1] < 9.3) != far) and abs(P[j, 1] - 10) > 0.7:
                continue
            C[p, j] = min(np.linalg.norm(P[j] - last[p]), 8.0) if last[p] is not None else 6.0
            if boxes[p] is not None:
                C[p, j] -= 2.0 * _iou(boxes[p], det[j])
    out = list(boxes)
    for p, j in zip(*linear_sum_assignment(C)):
        if C[p, j] < (4.0 if boxes[p] is not None else 8.0):
            out[p] = det[j]
    return out


def corners(tr: Tracks) -> dict[int, tuple[str, str]]:
    """{الخانة: (near/far, left/right)}. جهة البعيد من منظوره هو (يمينه على يسار الصورة)."""
    out = {}
    with np.errstate(all="ignore"):
        x = np.nanmedian(tr.xy[..., 0], axis=0) if len(tr.t) else np.full(4, np.nan)
    for ps, end, s in (((0, 1), "near", 1), ((2, 3), "far", -1)):
        a, b = ps
        if np.isnan(x[a]) and np.isnan(x[b]):
            continue
        if np.isnan(x[a]) or np.isnan(x[b]):
            q = b if np.isnan(x[a]) else a
            out[q] = (end, "left" if (x[q] < 5) == (s == 1) else "right")
            continue
        first = a if x[a] * s <= x[b] * s else b
        out[first], out[b if first == a else a] = (end, "left"), (end, "right")
    return out


CHANGE_S = 35.0       # فاصل أطول من كذا بين نقطتين ممكن يكون تبديل جهات
FAR_TAP_S = 480.0     # التبديل كل 8 دقايق تقريبًا. أبعد من كذا عن ضغطتك، لازم اللون يثبت إنك أنت


def _pauses(windows: list[Window]) -> list[float]:
    """الوقت الفاضي قبل كل نافذة. الأولى صفر."""
    out, end = [], None
    for w in windows:
        t = w.tracks.t
        a, b = (float(t[0]), float(t[-1])) if len(t) else (end or 0.0, end or 0.0)
        out.append(0.0 if end is None else a - end)
        end = b
    return out


def blocks(windows: list[Window], alike: bool = False) -> list[int]:
    """رقم المجموعة لكل نافذة. الجهات ما تتبدل داخل المجموعة، لأن ما فيه وقفة طويلة.

    alike: الملابس متشابهة، فنشك في أي وقفة أطول من المعتاد في هذي المباراة، حتى لو قصيرة."""
    p = _pauses(windows)
    long = min(CHANGE_S, max(8.0, 1.5 * float(np.median(p[1:])))) if alike and len(p) > 1 else CHANGE_S
    return np.cumsum([x > long for x in p]).tolist()


def told_apart(windows: list[Window], me: list[int | None], block: list[int]) -> float:
    """هل لون ملابسك يفرق عن خصومك؟ 0 نفس اللون، 1 واضح.

    لازم ينجح شرطين. الفرق بينك وبينهم أكبر من فرق اللاعب عن نفسه من نقطة لنقطة، لأن الإضاءة تختلف من ملعب لملعب.
    والفرق كبير بحد ذاته: في المقاطع المرسومة نفس القميص 0.23 إلى 0.32، وقميص مختلف 0.62 وفوق. ما قسناه على ملابس حقيقية.
    """
    L = [w.looks for w in windows]
    team = [min(d) for x, m in zip(L, me) if m is not None and (d := [v for o in ((2, 3) if m < 2 else (0, 1)) if np.isfinite(v := float(np.linalg.norm(x[m] - x[o])))])]
    own = [v for i in range(1, len(L)) if block[i] == block[i - 1] for v in np.linalg.norm(L[i] - L[i - 1], axis=1) if np.isfinite(v)]
    if not team:
        return 0.0
    drift = max(float(np.median(own)) if len(own) >= 4 else 0.35, 0.05)
    d = float(np.median(team))
    return float(np.clip(min((d / drift - 1.2) / 0.4, (d - 0.4) / 0.15), 0, 1))


def find_me(windows: Iterable[Window], side: str, taps: list[dict]) -> list[dict]:
    """أي خانة أنت في كل نقطة. نبدأ من ضغطتك، ونكمل بلون الملابس مع أفضلية إنك في نفس المكان.

    taps: [{t, slot, window}] مؤكدة منك. يرجع [{slot, conf, how}] لكل نافذة، والثقة الأقل من 0.6 نسألك عنها.
    """
    W = list(windows)
    if not W or not taps:
        return [dict(slot=None, conf=0.0, how="none") for _ in W]
    fixed = {tp["window"]: tp["slot"] for tp in taps}
    ref = [W[i].looks[s] for i, s in fixed.items() if not np.isnan(W[i].looks[s]).any()]
    ref = np.mean(ref, 0) if ref else None
    st = [("near", "left"), ("near", "right"), ("far", "left"), ("far", "right")]
    E, slots = np.zeros((len(W), 4)), []
    for i, w in enumerate(W):
        c = {v: k for k, v in corners(w.tracks).items()}
        slots.append([c.get(s) for s in st])
        for j, s in enumerate(st):
            q = c.get(s)
            if q is None:
                E[i, j] = 1.2
                continue
            if ref is not None and not np.isnan(w.looks[q]).any():
                E[i, j] = 4.0 * float(np.linalg.norm(w.looks[q] - ref))
            else:
                E[i, j] = 0.8
            E[i, j] += 0.25 * (s[1] != side)
        if i in fixed:
            E[i] += [0.0 if slots[i][j] == fixed[i] else 50.0 for j in range(4)]
    A = np.array([[0.0 if a == b else (0.9 if a[1] == b[1] else 1.6 if a[0] == b[0] else 2.0) for b in st] for a in st])

    # تبديل الجهة بدون وقفة نادر، فلازم اللون يثبته أكثر من مرة. كذا إجابتك ترجع لين الوقفة، مو لنص المجموعة
    end = 2.0 * np.array([[a[0] != b[0] for b in st] for a in st])

    def sweep(e, T):
        F = [e[0]]
        for i in range(1, len(e)):
            F.append((F[-1][:, None] + T[i - 1]).min(0) + e[i])
        return np.array(F)

    for alike in (False, True):
        block = blocks(W, alike)
        move = [A + end * (block[i] == block[i - 1]) for i in range(1, len(W))]
        M = sweep(E, move) + sweep(E[::-1], move[::-1])[::-1] - E  # أقل تكلفة لمسار يمر بكل حالة
        if not alike:
            sure = told_apart(W, [slots[i][int(np.argmin(M[i]))] for i in range(len(W))], block)
            if sure >= 0.6:
                break
    when = [float(w.tracks.t[0]) if len(w.tracks.t) else 0.0 for w in W]

    def tapped(i: int) -> bool:
        """ضغطتك تغطي هذي النقطة: في نفس المجموعة وقريبة، أو ضغطتين قبلها وبعدها على نفس الخانة وبينهم وقت قصير."""
        if any(block[k] == block[i] and abs(when[k] - when[i]) < FAR_TAP_S for k in fixed):
            return True
        a, b = max((k for k in fixed if k < i), default=None), min((k for k in fixed if k > i), default=None)
        return a is not None and b is not None and fixed[a] == fixed[b] and when[b] - when[a] < FAR_TAP_S

    out = []
    for i in range(len(W)):
        o = np.argsort(M[i])
        margin = M[i][o[1]] - M[i][o[0]]
        conf = 1.0 if i in fixed else float(np.clip(0.5 + margin / 2.4, 0.5, 0.98))
        if i not in fixed:      # ملابس متشابهة: نصدق ضغطتك لين الوقفة الجاية بس. بعدها ممكن بدلتوا الجهات، فنسألك
            conf = min(conf, 0.5 + 0.48 * max(sure, 0.6 * tapped(i)))
        out.append(dict(slot=slots[i][o[0]], conf=round(conf, 2), how="tap" if i in fixed else "look", block=block[i]))
    return out


def smooth_me_no_court(windows: list[Window], taps: list[dict]) -> list[dict]:
    """بدون ملعب: نختار الشخص الأقرب لون لملابسك."""
    ref = [windows[t["window"]].looks[t["slot"]] for t in taps]
    ref = [r for r in ref if not np.isnan(r).any()]
    fixed = {t["window"]: t["slot"] for t in taps}
    out = []
    for i, w in enumerate(windows):
        if i in fixed:
            out.append(dict(slot=fixed[i], conf=1.0, how="tap"))
            continue
        d = np.array([np.linalg.norm(w.looks[p] - ref[0]) if ref and not np.isnan(w.looks[p]).any() else np.inf for p in range(4)])
        if np.isinf(d).all():
            out.append(dict(slot=None, conf=0.0, how="none"))
            continue
        o = np.argsort(d)
        out.append(dict(slot=int(o[0]), conf=round(float(np.clip(0.5 + (d[o[1]] - d[o[0]] - 0.1) * 1.5, 0.5, 0.95)), 2), how="look"))
    return out
