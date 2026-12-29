"""مساعد التصوير: وش اللي في تصويرك يضعف التحليل، وكيف تصلحه المرة الجاية."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from ..ingest import Info, sparse_frames
from ..tracks import I
from ..view import _moves, _shift
from .follow import Person

# المفتاح: (العنوان، النصيحة إذا فيه مشكلة) بالعربي والإنجليزي
TIPS = {
    "light": dict(ar=("الإضاءة", "المكان مظلم. صوّر بالنهار أو تحت كشافات الملعب."), en=("Lighting", "It is too dark. Film in daylight or under the court lights.")),
    "glare": dict(ar=("الانعكاس", "فيه وهج قوي. غيّر زاويتك عن الكشاف أو الشمس، وقرّب العدسة من الزجاج."), en=("Glare", "There is strong glare. Move off the light or sun, and hold the lens close to the glass.")),
    "steady": dict(ar=("ثبات الجوال", "الكاميرا تتحرك، فما نقدر نحكم على حركة رجولك. حط الجوال على حامل."), en=("Steadiness", "The camera moves, so we cannot judge your footwork. Put the phone on a stand.")),
    "sharp": dict(ar=("وضوح الصورة", "الصورة مو حادة. نظف العدسة واضغط على اللاعب عشان يثبت الفوكس."), en=("Sharpness", "The picture is soft. Clean the lens and tap the player to lock focus.")),
    "fps": dict(ar=("عدد اللقطات", "صوّر على 60 لقطة بالثانية. الضربة سريعة، و30 تفوّت لحظتها."), en=("Frame rate", "Film at 60 frames per second. A shot is fast and 30 can miss the moment.")),
    "height": dict(ar=("ارتفاع الكاميرا", "الكاميرا عالية، فما نقدر نحكم على ارتفاع ضربتك. حط الجوال على حامل بارتفاع صدرك تقريبًا."), en=("Camera height", "The camera is high up, so we cannot judge how high you hit the ball. Put the phone on a stand at about chest height.")),
    "size": dict(ar=("قربك من الكاميرا", "أنت صغير في الصورة. قرّب الجوال أو كبّر التصوير."), en=("Distance", "You are small in the picture. Move the phone closer or zoom in.")),
    "frame": dict(ar=("جسمك كامل في الصورة", "جزء من جسمك طالع برا الصورة. خل مسافة فوق راسك وتحت رجولك."), en=("Whole body in frame", "Part of your body leaves the picture. Leave space above your head and below your feet.")),
}


def _steady(video: Path, a: float, b: float, n: int = 10) -> bool:
    """مشهد واحد من مقطع ممنتج: الكاميرا ثابتة فيه؟ حدود الأشياء في الخلفية لازم تبقى مكانها. الكتابة فوق الفيديو تخرّب مقارنة النقاط، فنقارن البكسلات."""
    fr = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (640, 360), interpolation=cv2.INTER_AREA).astype(np.int16) for _, f in sparse_frames(video, np.linspace(a + 0.1 * (b - a), b - 0.1 * (b - a), n).tolist())]
    if len(fr) < 3:
        return False
    ref = np.median(np.array(fr), 0).astype(np.float32)
    edge = np.hypot(cv2.Sobel(ref, cv2.CV_32F, 1, 0), cv2.Sobel(ref, cv2.CV_32F, 0, 1)) > 80
    return bool(edge.sum() > 200 and np.median([(np.abs(f - ref)[edge] < 18).mean() for f in fr]) > 0.7)


def inspect(video: Path, info: Info, source_fps: float, n: int = 20, cuts: list[float] | None = None) -> dict:
    """قبل ما نعرف مين اللاعب. cuts: أوقات تغير المشهد إذا المقطع ممنتج."""
    fr = [f for _, f in sparse_frames(video, np.linspace(info.duration * 0.03, info.duration * 0.97, n).tolist())]
    if not fr:
        raise ValueError("الفيديو ما فيه لقطات مقروءة")
    s = 640 / max(fr[0].shape[:2])
    small = [cv2.cvtColor(cv2.resize(f, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for f in fr]
    orb, bf = cv2.ORB_create(600), cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    ref = small[len(small) // 2]
    sh = np.array([_shift(ref, g, orb, bf) for i, g in enumerate(small) if i != len(small) // 2] or [(0.0, 1.0)])
    moved, nudged = _moves(sh)
    v = dict(light=float(np.mean([g.mean() for g in small])), glare=float(100 * np.mean([(g >= 253).mean() for g in small])),
             steady=float(100 * moved.mean()), sharp=float(np.median([cv2.Laplacian(g, cv2.CV_64F).var() for g in small])), fps=float(source_fps))
    fixed = bool(moved.mean() < 0.15 and not nudged)
    if cuts:            # تغير المشهد مو حركة كاميرا
        E = [0.0, *cuts, info.duration]
        fixed = all(_steady(video, a, b) for a, b in zip(E, E[1:]) if b - a > 1.0)
        v["steady"] = 0.0 if fixed else 100.0
    ok = dict(light=v["light"] >= 55, glare=v["glare"] < 12, steady=fixed, sharp=v["sharp"] >= 25, fps=v["fps"] >= 49)
    return dict(fixed=fixed, checks=[dict(key=k, ok=bool(ok[k]), value=round(v[k], 1)) for k in ok])


HIGH = 1.4              # الكاميرا أعلى من طول اللاعب ونص تقريبًا


def height(D: list, size: tuple[int, int]) -> float | None:
    """ارتفاع الكاميرا بطول الشخص: 1 يعني بمستوى الراس. من كل الناس في الصورة: كل ما كبر الواحد نزلت رجوله،
    وسرعة هالعلاقة هي ارتفاع الكاميرا. None إذا كلهم على نفس البعد، فما فيه شي نقارن به."""
    B = np.vstack([np.zeros((0, 4))] + [b[:, :4] for _, b, _ in D if len(b)])
    B = B[(B[:, 3] < size[1] - 6) & (B[:, 1] > 4) & (B[:, 0] > 4) & (B[:, 2] < size[0] - 4)]
    h, foot = B[:, 3] - B[:, 1], B[:, 3]
    if len(B) < 40:
        return None
    r = np.random.default_rng(0)
    i, j = r.integers(0, len(B), (2, 20000))
    m = np.abs(foot[i] - foot[j]) > 0.08 * size[1]
    if m.mean() < 0.1:
        return None
    slope = float(np.median((h[i] - h[j])[m] / (foot[i] - foot[j])[m]))
    return round(1 / slope, 2) if 0.2 < slope < 5 else None


def player(p: Person, size: tuple[int, int]) -> list[dict]:
    """بعد ما نتبعك: قربك، وهل جسمك كامل."""
    tall = p.tall
    seen = np.isfinite(p.kps[:, 0, 0]) if len(p.t) else np.zeros(0, bool)
    K = p.kps[seen]
    parts = [I[n] for n in ("left_wrist", "right_wrist", "left_ankle", "right_ankle")]
    full = float((K[:, parts, 2] > 0.4).all(1).mean()) if len(K) else 0.0
    return [dict(key="size", ok=bool(np.isfinite(tall) and tall >= 0.28 * min(size)), value=round(float(tall) / size[1] * 100, 0) if np.isfinite(tall) else 0.0),
            dict(key="frame", ok=full >= 0.7, value=round(100 * full, 0))]
