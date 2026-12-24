"""الضربات من وضعية الجسم: من ضرب، متى، ونوع الضربة المبدئي.

المحلل الذكي يأكد النوع بعدين (بانديخا/فيبورا/سماش/لوب ما تتفرق من الجسم لحاله).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .court import NET, SERVICE
from .tracks import I, Tracks

LABELS = {
    "serve": "إرسال", "return": "رد إرسال", "forehand": "فورهاند", "backhand": "باكهاند",
    "forehand_volley": "فولي فورهاند", "backhand_volley": "فولي باكهاند", "overhead": "ضربة فوق الراس",
    "bandeja": "بانديخا", "vibora": "فيبورا", "smash": "سماش", "lob": "لوب", "bajada": "باخادا",
    "glass_defense": "دفاع من الزجاج", "dropshot": "دروب شوت", "other": "غير محدد",
}
VOLLEY_ZONE = 4.0


@dataclass
class Shot:
    id: str
    t: float
    player: int
    team: int
    kind: str
    conf: float
    net_dist: float | None = None
    x: float | None = None
    contact_h: float | None = None
    knee_deg: float | None = None
    swing: float | None = None
    prep_s: float | None = None
    source: str = "pose"

    def as_dict(self) -> dict:
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in asdict(self).items()}


def _angle(a, b, c) -> float:
    u, v = a - b, c - b
    n = np.linalg.norm(u) * np.linalg.norm(v)
    return float(np.degrees(np.arccos(np.clip(u @ v / n, -1, 1)))) if n > 0 else float("nan")


def features(tr: Tracks, i: int, p: int, hand: str = "right") -> dict:
    """قياسات التكنيك حول لحظة التماس. الأطوال كلها نسبة من طول الجسم فما تتأثر ببعد الكاميرا."""
    fps = tr.fps
    w = lambda a, b: slice(max(0, i + int(round(a * fps))), max(1, i + int(round(b * fps)) + 1))
    K = tr.kps[:, p, :, :2]
    h = float(np.nanmedian(tr.height_px[w(-0.5, 0.5), p]))
    far = bool(tr.xy[i, p, 1] < NET) if not np.isnan(tr.xy[i, p, 1]) else False
    sgn = -1.0 if far else 1.0           # البعيد يواجه الكاميرا
    r = 1.0 if hand == "right" else -1.0
    wrist, elbow = I[f"{hand}_wrist"], I[f"{hand}_elbow"]
    mid = (K[:, I["left_shoulder"]] + K[:, I["right_shoulder"]] + K[:, I["left_hip"]] + K[:, I["right_hip"]]) / 4
    side = (K[:, wrist, 0] - mid[:, 0]) * sgn * r / h        # موجب = جهة الفورهاند
    foot = np.nanmax(K[w(-0.1, 0.1)][:, [I["left_ankle"], I["right_ankle"]], 1])
    top = np.nanmin(K[w(-0.12, 0.12), wrist, 1])
    nose = np.nanmedian(K[w(-0.12, 0.12), I["nose"], 1])
    v = np.linalg.norm(np.gradient(K[w(-0.35, 0.3), wrist], axis=0), axis=-1) * fps / h if fps else np.array([np.nan])
    knees = [_angle(K[i, I[f"{s}_hip"]], K[i, I[f"{s}_knee"]], K[i, I[f"{s}_ankle"]]) for s in ("left", "right")]
    sh = np.abs(K[:, I["right_shoulder"], 0] - K[:, I["left_shoulder"], 0]) / h
    turn = sh[w(-1.0, 0.0)]                                  # لف الكتف: كل ما ضاق عرض الكتفين، لف أكثر
    prep = float((len(turn) - 1 - int(np.nanargmin(turn))) / fps) if len(turn) and not np.isnan(turn).all() and fps else float("nan")
    return dict(
        contact_h=float((foot - K[i, wrist, 1]) / h), top_h=float((foot - top) / h),
        above_head=float((nose - top) / h),
        elbow_up=float((nose - np.nanmin(K[w(-0.3, 0.05), elbow, 1])) / h),
        side_pre=float(np.nanmean(side[w(-0.45, -0.05)])), side_hit=float(np.nanmean(side[w(-0.05, 0.1)])),
        side_post=float(np.nanmean(side[w(0.1, 0.4)])),
        swing=float(np.nanmax(v)) if not np.isnan(v).all() else float("nan"),
        knee_deg=float(np.nanmin(knees)) if not np.isnan(knees).all() else float("nan"), prep_s=prep,
        net_dist=float(abs(tr.xy[i, p, 1] - NET)), x=float(tr.xy[i, p, 0]),
    )


OFFSETS = (-0.5, -0.35, -0.2, -0.1, 0.0, 0.1, 0.2, 0.35)
CLASSES = ("forehand", "backhand", "overhead", "serve")


def pose_trajectory(tr: Tracks, p: int, hand: str = "right") -> np.ndarray:
    """حركة المضرب والكوع واليد الثانية والكتف حول كل لقطة (T، خصائص). نفس الشي للمحترف ولك."""
    T, fps = len(tr.t), tr.fps
    K = tr.kps[:, p, :, :2]
    k = max(1, int(round(fps * 0.5)))
    hp = tr.height_px[:, p]
    h = np.array([np.nanmedian(hp[max(0, i - k):i + k + 1]) if not np.isnan(hp[max(0, i - k):i + k + 1]).all() else np.nan for i in range(T)])
    sg = np.where(tr.xy[:, p, 1] < NET, -1.0, 1.0)
    r = 1.0 if hand == "right" else -1.0
    off = "left" if hand == "right" else "right"
    mid = (K[:, I["left_shoulder"]] + K[:, I["right_shoulder"]] + K[:, I["left_hip"]] + K[:, I["right_hip"]]) / 4
    base = []
    for n in (f"{hand}_wrist", f"{hand}_elbow", f"{off}_wrist"):
        base += [(K[:, I[n], 0] - mid[:, 0]) * sg * r / h, (mid[:, 1] - K[:, I[n], 1]) / h]
    base.append((K[:, I["right_shoulder"], 0] - K[:, I["left_shoulder"], 0]) * sg / h)
    wr = K[:, I[f"{hand}_wrist"]] - mid
    base.append(np.linalg.norm(np.gradient(wr, axis=0), axis=-1) * fps / h if T > 2 else np.full(T, np.nan))
    B = np.stack(base, 1)
    idx = [np.clip(np.arange(T) + int(round(o * fps)), 0, max(T - 1, 0)) for o in OFFSETS]
    return np.concatenate([B[j] for j in idx], 1)


class Linear:
    """نموذج خطي صغير محفوظ في pro.json، تدرب على ضربات المحترفين المعلّمة."""

    def __init__(self, d: dict):
        self.mu, self.sd, self.W = np.array(d["mu"]), np.array(d["sd"]), np.array(d["W"])

    def logits(self, X: np.ndarray) -> np.ndarray:
        Z = np.clip((np.nan_to_num(X, nan=0.0) - self.mu) / self.sd, -4, 4)
        return np.c_[Z, np.ones(len(Z))] @ self.W

    def proba(self, X: np.ndarray) -> np.ndarray:
        Z = self.logits(X)
        P = np.exp(Z - Z.max(1, keepdims=True))
        return P / P.sum(1, keepdims=True)


def fit_linear(X: np.ndarray, y: np.ndarray, n_class: int, l2: float = 0.02) -> Linear:
    from scipy.optimize import minimize

    X = np.nan_to_num(X, nan=0.0)
    mu, sd = X.mean(0), X.std(0) + 1e-6
    Z = np.c_[np.clip((X - mu) / sd, -4, 4), np.ones(len(X))]
    Y = np.eye(n_class)[y]
    d = Z.shape[1]

    def f(w):
        W = w.reshape(d, n_class)
        Q = Z @ W
        Q -= Q.max(1, keepdims=True)
        P = np.exp(Q)
        P /= P.sum(1, keepdims=True)
        reg = W.copy()
        reg[-1] = 0
        return -np.log((P * Y).sum(1) + 1e-12).mean() + l2 * (reg**2).sum(), (Z.T @ (P - Y) / len(X) + 2 * l2 * reg).ravel()

    W = minimize(f, np.zeros(d * n_class), jac=True, method="L-BFGS-B", options=dict(maxiter=300)).x.reshape(d, n_class)
    return Linear(dict(mu=mu, sd=sd, W=W))


def decode(t: np.ndarray, score: np.ndarray, team: np.ndarray, onsets: np.ndarray | None = None,
           threshold: float = 0.0, audio_gain: float = 1.5, floor: float = -3.0, new_rally: float = 1.5) -> list[tuple[int, int, float]]:
    """أفضل تسلسل ضربات: قمم الحركة + الصوت + تناوب الفريقين + فاصل معقول. يرجع [(لقطة، لاعب، نقاط)].

    score (T,P) من نموذج التماس. onsets أوقات أصوات الضربات بالثواني (تشمل ضجيج الملاعب المجاورة).
    فاصل أطول من 6 ثواني يعني نقطة جديدة، وتكلف new_rally عشان ما تنحسب حركة وحدة طايشة.
    """
    S = np.nan_to_num(score, nan=-9.0).copy()
    dt = float(np.median(np.diff(t))) if len(t) > 1 else 0.1
    if onsets is not None and len(onsets):
        on = np.sort(np.asarray(onsets, float))
        j = np.clip(np.searchsorted(on, t), 1, len(on) - 1) if len(on) > 1 else np.zeros(len(t), int)
        near = np.minimum(np.abs(t - on[j]), np.abs(t - on[np.maximum(j - 1, 0)]))
        S = S + np.where(near <= max(0.10, dt), audio_gain, -audio_gain * 0.6)[:, None]
    cand = []
    r = max(1, int(round(0.2 / dt)))
    for p in range(S.shape[1]):
        s = S[:, p]
        for i in np.flatnonzero(s > floor):
            if s[i] >= s[max(0, i - r):i + r + 1].max():
                cand.append((int(i), p, float(s[i]) - threshold))
    if not cand:
        return []
    cand.sort()
    best, prev = [], []
    done, done_j, ptr = 0.0, -1, 0  # أفضل سلسلة انتهت قبل أكثر من 6 ثواني
    for j, (i, p, s) in enumerate(cand):
        while ptr < j and t[i] - t[cand[ptr][0]] > 6:
            if best[ptr] > done:
                done, done_j = best[ptr], ptr
            ptr += 1
        b, a = done - new_rally, done_j
        for k in range(j - 1, ptr - 1, -1):
            g = t[i] - t[cand[k][0]]
            if g < 0.45:
                continue
            same = team[i, p] == team[cand[k][0], cand[k][1]]
            v = best[k] - (1.8 if same and g < 2.2 else 0.0) - (0.8 * max(0.0, g - 2.4)) + (0.9 if not same and g < 2.4 else 0.0)
            if v > b:
                b, a = v, k
        best.append(b + s)
        prev.append(a)
    j = int(np.argmax(best))
    if best[j] <= 0:
        return []
    out = []
    while j >= 0:
        out.append(cand[j])
        j = prev[j]
    return out[::-1]


def audio_trust(t: np.ndarray, score: np.ndarray, onsets: np.ndarray) -> dict:
    """نقيس هل الصوت نظيف: عدد الأصوات بالثانية معقول، والحركات القوية يصاحبها صوت أكثر من الصدفة.

    جربناها على داتا المحترفين: مع صوت نظيف وزن 3.5 يرفع F1 من 0.88 إلى 0.92، ومع ملاعب مجاورة ينزله إلى 0.67.
    """
    weak = dict(audio_gain=1.5, threshold=0.0)
    if len(t) < 30 or not len(onsets):
        return weak
    pk = [i for p in range(score.shape[1]) for i in np.flatnonzero(score[:, p] > 1.5) if score[i, p] >= score[max(0, i - 3):i + 4, p].max()]
    if len(pk) < 5:
        return weak
    near = lambda q: float((np.abs(q[:, None] - onsets[None]).min(1) < 0.1).mean())
    base = near(np.linspace(t[0], t[-1], 600))
    rel = (near(t[pk]) - base) / (1 - base + 1e-6)
    return dict(audio_gain=3.5, threshold=1.0) if rel > 0.12 and len(onsets) / (t[-1] - t[0]) < 1.1 else weak
