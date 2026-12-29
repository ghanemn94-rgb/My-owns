"""فيديو التصحيح من مقطعك أنت: مرة بسرعته، وبعدها ببطء ومفاصلك مرسومة، ويوقف عند كل ملاحظة ويأشر عليها.
في السماش والبانديخا يطلع جنبك لاعب مرسوم يسوي الحركة المفروضة بنفس التوقيت (model.py)، وبالأخير الحركة كاملة مع شرحها.

مسار الكرة نرسمه بس إذا تتبعناها فعلًا في المقطع، وما نكمله من عندنا. المضرب ما نرسمه. السهم اتجاه مقترح، مو قياس.
"""

from __future__ import annotations

import logging
import os
import subprocess
import wave
from pathlib import Path
from typing import Callable

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .. import knowledge as K
from .. import voice
from ..coach.talk import spoken
from ..ingest import frames, probe
from ..storage import MatchFiles
from ..tracks import I
from . import model, words
from .follow import Person
from .measure import INDICATORS, NET, joints_of

FONTS = Path(__file__).parents[2] / "web" / "static" / "fonts"
FPS = 30
SLOW, HOLD = 0.3, 2.6               # سرعة الإعادة، ومدة الوقفة
HOT, NIGHT, LILAC = (221, 242, 63), (25, 3, 33), (205, 187, 238)        # RGB
BONES = [("left_shoulder", "right_shoulder"), ("left_hip", "right_hip"), ("left_shoulder", "left_hip"), ("right_shoulder", "right_hip")] + \
        [(f"{s}_{a}", f"{s}_{b}") for s in ("left", "right") for a, b in (("shoulder", "elbow"), ("elbow", "wrist"), ("hip", "knee"), ("knee", "ankle"))]
UP, DOWN = (0, -1), (0, 1)
ARROW = {"no_free_hand": UP, "late_racket": UP, "wide_contact": UP, "low_contact": UP, "hand_low_ready": UP, "high_backswing": DOWN, "moving_back": "net", "no_recovery": "net"}
log = logging.getLogger(__name__)
SAY = {"voice": dict(ar="الشرح بصوت آلي", en="Explained by an AI voice"), "play": dict(ar="ضربتك بسرعتها", en="Your shot at full speed"), "slow": dict(ar="نفسها ببطء", en="The same shot, slowly"), "hit": dict(ar="لحظة الضربة", en="Contact"),
       "good": dict(ar="هذي نقطة وحدة بس، وما تعني إن الضربة كلها صحيحة", en="This is one point only. It does not mean the whole shot is right"), "fix": dict(ar="المفروض", en="Instead"), "you": dict(ar="ضربتك", en="Your shot"), "model": dict(ar="المفروض", en="How it should be"),
       "demo": dict(ar="الحركة المفروضة كاملة", en="The full correct movement"), "drawn": dict(ar="رسم توضيحي من شرح المرجع", en="An illustration based on the coaching guide"), "guess": dict(ar="لحظة الضربة تقريبًا", en="Contact, roughly")}


class Pen:
    """يكتب على الصورة عربي متصل من اليمين، أو إنجليزي من اليسار."""

    def __init__(self, lang: str, w: int):
        self.lang, self.made, self.flush = lang, {}, False       # flush: تحت شريط فاضي، فننزل الكلام للآخر
        f = FONTS / f"alexandria-{'latin' if lang == 'en' else 'arabic'}.woff2"
        self.big, self.small = (ImageFont.truetype(str(f), int(w * k), layout_engine=ImageFont.Layout.RAQM) for k in (0.044, 0.033))
        self.big.set_variation_by_axes([600])

    def clean(self, s: str) -> str:
        """خط العربي ما فيه نقطة ولا نقطتين لاتينية."""
        return s if self.lang == "en" else s.replace(".", "،").replace(":", "،").replace("(", "").replace(")", "").strip("، ")

    def wrap(self, s: str, f: ImageFont.FreeTypeFont, room: float) -> list[str]:
        out, line = [], ""
        for word in self.clean(s).split():
            if line and f.getlength(f"{line} {word}", **self._dir()) > room:
                out.append(line)
                line = word
            else:
                line = f"{line} {word}".strip()
        return out + [line] if line else out

    def _dir(self) -> dict:
        return dict(direction="rtl", language="ar") if self.lang == "ar" else dict(direction="ltr")

    def tag(self, im: np.ndarray, text: str, x0: int, w: int, hot: bool = False) -> None:
        """اسم صغير فوق كل نص من الشاشة."""
        k = ("tag", text, w, hot)
        if k not in self.made:
            f, m = self.small, int(self.small.size * 0.55)
            tw = int(f.getlength(self.clean(text), **self._dir()))
            o = Image.new("RGBA", (tw + 2 * m, int(f.size * 1.75)), (0, 0, 0, 0))
            d = ImageDraw.Draw(o)
            d.rounded_rectangle((0, 0, o.width - 1, o.height - 1), radius=o.height // 2, fill=(*(HOT if hot else NIGHT), 235))
            d.text((m, o.height / 2), self.clean(text), font=f, fill=(*(NIGHT if hot else (255, 255, 255)), 255), anchor="lm", **self._dir())
            self.made[k] = np.asarray(o).astype(np.float32)
        q = self.made[k]
        h, tw = q.shape[:2]
        y, x = int(h * 0.4), x0 + (int(h * 0.4) if self.lang == "en" else w - tw - int(h * 0.4))
        a = q[..., 3:] / 255
        im[y:y + h, x:x + tw] = (im[y:y + h, x:x + tw] * (1 - a) + q[..., 2::-1] * a).astype(np.uint8)

    def panel(self, im: np.ndarray, head: str, body: str = "") -> np.ndarray:
        """شريط تحت الصورة. im بترتيب BGR. نرسم كل جملة مرة وحدة، وبعدها ندمجها في اللقطات."""
        k = (head, body, im.shape)
        if k not in self.made:
            self.made[k] = self._draw(*k)
        y, color, a = self.made[k]
        out = im.copy()
        out[y:y + len(color)] = (out[y:y + len(color)] * (1 - a) + color * a).astype(np.uint8)
        return out

    def _draw(self, head: str, body: str, shape: tuple) -> tuple[int, np.ndarray, np.ndarray]:
        H, W = shape[:2]
        m, room = int(W * 0.035), W * 0.86
        rows = [(s, self.big, HOT) for s in self.wrap(head, self.big, room)] + [(s, self.small, (255, 255, 255)) for s in self.wrap(body, self.small, room)]
        lh = [int(f.size * 1.62) for _, f, _ in rows]
        h = sum(lh) + int(m * 1.3)
        o = Image.new("RGBA", (W, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(o)
        d.rounded_rectangle((m, 0, W - m, h - 1), radius=int(W * 0.035), fill=(*NIGHT, 226))
        y = int(m * 0.6)
        for (s, f, c), k in zip(rows, lh):
            at, anchor = ((W - 2 * m, y), "ra") if self.lang == "ar" else ((2 * m, y), "la")
            d.text(at, s, font=f, fill=(*c, 255), anchor=anchor, **self._dir())
            y += k
        q = np.asarray(o).astype(np.float32)
        return H - h - (0 if self.flush else m), q[..., 2::-1], q[..., 3:] / 255


class Scene:
    """نافذة ثابتة على اللاعب حول الضربة، ومفاصله في كل لقطة."""

    def __init__(self, files: MatchFiles, A: dict, t: float, out: tuple[int, int], a: float = 1.7, b: float = 1.4, low: float = 0.30, top: float = 0.28):
        self.p, self.t, self.A = Person.load(files.path("person.npz")), t, A
        (W, H), (w, h) = A["size"], out
        self.a, self.b = max(0.0, t - a), min(A["duration"], t + b)
        q = self.p.cut(self.a, self.b)
        P = q.kps[..., :2][q.kps[..., 2] > 0.4]
        if not len(P):
            raise LookupError("ما كنت باين في هالضربة")
        self.tall = q.tall if np.isfinite(q.tall) else H / 2
        lo, hi = np.percentile(P, 0.5, axis=0), np.percentile(P, 99.5, axis=0)
        z = self.p.cut(t - 0.12, t + 0.12)      # اليد لحظة الضربة أعلى مكان، وما نقصها
        z = z.kps[..., 1][z.kps[..., 2] > 0.5]
        lo[1] = min(lo[1], z.min()) if len(z) else lo[1]
        # تحت مكان للكلام، وفوق مكان للمضرب
        lo, hi = lo - [0.18 * self.tall, top * self.tall], hi + [0.18 * self.tall, low * self.tall]
        ch = min(max(hi[1] - lo[1], (hi[0] - lo[0]) * h / w), H, W * h / w)
        cw = ch * w / h
        c = (lo + hi) / 2
        self.org = np.array([np.clip(c[0] - cw / 2, 0, W - cw), np.clip(c[1] - ch / 2, 0, H - ch)])
        self.k = w / cw
        self.size = out
        self.im: list[tuple[float, bytes]] = []
        M = np.array([[self.k, 0, -self.org[0] * self.k], [0, self.k, -self.org[1] * self.k]])
        for ts, im in frames(files.path("video.mp4"), 60, self.a, self.b):
            self.im.append((ts, cv2.imencode(".jpg", cv2.warpAffine(im, M, out, flags=cv2.INTER_AREA if self.k < 1 else cv2.INTER_CUBIC), [cv2.IMWRITE_JPEG_QUALITY, 94])[1]))
        if not self.im:
            raise LookupError("ما قدرنا نقرأ مقطعك")
        self.ts = np.array([x for x, _ in self.im])

    def empty(self) -> np.ndarray:
        """نفس المكان بدون اللاعب، وأهدى، عشان يوقف عليه الشكل المرسوم."""
        q = np.median([cv2.imdecode(self.im[i][1], cv2.IMREAD_COLOR) for i in np.linspace(0, len(self.im) - 1, 15).astype(int)], 0).astype(np.uint8)
        q = cv2.GaussianBlur(q, (0, 0), max(2.0, self.size[0] * 0.012))
        return (q * 0.55 + np.array(NIGHT[::-1]) * 0.45).astype(np.uint8)

    def frame(self, t: float) -> np.ndarray:
        return cv2.imdecode(self.im[int(np.abs(self.ts - t).argmin())][1], cv2.IMREAD_COLOR)

    def kps(self, t: float) -> np.ndarray:
        """مفاصل أقرب لقطة، بإحداثيات الفيديو الناتج. المفصل اللي ما نثق فيه فاضي."""
        i = int(np.abs(self.p.t - t).argmin())
        k = self.p.kps[i]
        ok = (k[:, 2] > 0.35) & (abs(self.p.t[i] - t) < 0.12)
        return np.where(ok[:, None], (k[:, :2] - self.org) * self.k, np.nan)

    def bones(self, im: np.ndarray, t: float, a: float = 0.9) -> np.ndarray:
        q, top, r = self.kps(t), im.copy(), max(2, int(self.tall * self.k * 0.009))
        for n, m in BONES:
            u, v = q[I[n]], q[I[m]]
            if np.isfinite([u, v]).all():
                u, v = tuple(int(x) for x in u), tuple(int(x) for x in v)
                cv2.line(top, u, v, NIGHT[::-1], r * 2 + 2, cv2.LINE_AA)
                cv2.line(top, u, v, (255, 255, 255), r, cv2.LINE_AA)
        for j in range(5, 17):
            if np.isfinite(q[j]).all():
                cv2.circle(top, tuple(int(x) for x in q[j]), r + 2, LILAC[::-1], -1, cv2.LINE_AA)
        return cv2.addWeighted(top, a, im, 1 - a, 0)

    def ball(self, im: np.ndarray, path: list, t: float) -> np.ndarray:
        """أماكن الكرة اللي شفناها لين هاللحظة."""
        r = max(3, int(self.tall * self.k * 0.016))
        P = [tuple(int(v) for v in (np.array(q[1:]) - self.org) * self.k) for q in path if q[0] <= t + 0.01]
        for a, b in zip(P, P[1:]):
            cv2.line(im, a, b, HOT[::-1], max(2, r // 2), cv2.LINE_AA)
        for c in P:
            cv2.circle(im, c, r + 1, NIGHT[::-1], -1, cv2.LINE_AA)
            cv2.circle(im, c, r - 1, HOT[::-1], -1, cv2.LINE_AA)
        return im

    def mark(self, im: np.ndarray, t: float, key: str, hand: str, net: str, a: float) -> np.ndarray:
        """دائرة على المفصل المقصود، وسهم للاتجاه المقترح."""
        q, R, col, top = self.kps(t), int(self.tall * self.k * 0.055), HOT[::-1], im.copy()
        P = [q[j] for j in joints_of(key, hand) if np.isfinite(q[j]).all()]
        w = max(3, R // 7)
        for p in P:
            c = tuple(int(x) for x in p)
            cv2.circle(top, c, int(R * (1.6 - 0.6 * a)), NIGHT[::-1], w + 4, cv2.LINE_AA)
            cv2.circle(top, c, int(R * (1.6 - 0.6 * a)), col, w, cv2.LINE_AA)
        if key in ("not_side_on", "off_balance") and len(P) == 2:
            u, v = (tuple(int(x) for x in p) for p in P)
            cv2.line(top, u, v, col, w + 2, cv2.LINE_AA)
        if P and key in ARROW:
            d = np.array(NET[net] if ARROW[key] == "net" else ARROW[key], float)
            s = np.mean(P, 0) + d * R * 1.3
            e = s + d * self.tall * self.k * 0.2 * a
            for c, k in ((NIGHT[::-1], w + 6), (col, w + 1)):
                cv2.arrowedLine(top, tuple(int(x) for x in s), tuple(int(x) for x in e), c, k, cv2.LINE_AA, tipLength=0.32)
        return top


def _canvas(size: list[int]) -> tuple[int, int]:
    return (720, 1280) if size[1] > size[0] else (1280, 720)


def _pipe(dst: Path, size: tuple[int, int], sound: tuple[Path, float, float, float] | None = None) -> subprocess.Popen:
    """sound: (الفيديو، بداية الصوت، طوله، متى يبدأ في الناتج)"""
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{size[0]}x{size[1]}", "-r", str(FPS), "-i", "-"]
    if sound:
        v, a, d, at = sound
        cmd += ["-ss", f"{a:.3f}", "-t", f"{d:.3f}", "-i", str(v), "-map", "0:v", "-map", "1:a?", "-af", f"adelay={int(at * 1000)}:all=1,apad", "-c:a", "aac", "-b:a", "96k", "-shortest"]
    return subprocess.Popen(cmd + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)], stdin=subprocess.PIPE)


def _write(dst: Path, size: tuple[int, int], plan, n: int, tick: Callable[[float], None], sound=None) -> None:
    tmp = dst.with_name(dst.stem + ".part.mp4")
    ff = _pipe(tmp, size, sound)
    try:
        for i, im in enumerate(plan):
            ff.stdin.write(im.tobytes())
            if i % 15 == 0:
                tick(min(1.0, i / max(n, 1)))
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("ما قدرنا نجهز الفيديو")
        tmp.replace(dst)
    finally:
        if ff.poll() is None:
            ff.kill()
            ff.wait()
        tmp.unlink(missing_ok=True)


def _speech(S: list[dict], lang: str) -> bool:
    """يقرأ الملاحظة بصوت آلي على جهازنا، ويطوّل الوقفة لين يخلص الكلام. لو ما اشتغل الصوت، الفيديو يطلع بدونه."""
    if os.environ.get("PADEL_FILM_VOICE", "1") == "0":
        return False
    try:
        for x in S:
            if x["key"] or x["body"]:
                text = f"{x['head'].rstrip('. ')}. {x['body']}"
                x["wav"] = voice.speak(spoken(text) if lang == "ar" else text, lang=lang)
                x["hold"] = max(x["hold"], len(x["wav"]) / voice.RATE + 0.6)
    except Exception:
        log.exception("ما اشتغل صوت فيديو التصحيح")
        for x in S:
            x.pop("wav", None)
    return any("wav" in x for x in S)


def _narrate(q: Path, lines: list[tuple[float, np.ndarray]]) -> None:
    """يحط الكلام فوق صوت المقطع. الصورة ما تنعاد. صوت المقطع نرفع دقته عشان ما ينزل صوت الشرح معه."""
    info = probe(q)
    X = np.zeros(int(info.duration * voice.RATE) + 1, np.float32)
    for at, w in lines:
        i = int(at * voice.RATE)
        w = w[:max(0, len(X) - i)]
        X[i:i + len(w)] += w
    snd, out = q.with_suffix(".voice.wav"), q.with_suffix(".voice.mp4")
    try:
        with wave.open(str(snd), "wb") as f:
            f.setnchannels(1), f.setsampwidth(2), f.setframerate(voice.RATE)
            f.writeframes((np.clip(X, -1, 1) * 32767).astype("<i2").tobytes())
        mix = ["-filter_complex", f"[0:a]aresample={voice.RATE}[o];[o][1:a]amix=inputs=2:duration=longest:normalize=0[a]", "-map", "0:v", "-map", "[a]"] if info.has_audio else ["-map", "0:v", "-map", "1:a"]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(q), "-i", str(snd), *mix, "-c:v", "copy", "-c:a", "aac", "-b:a", "96k", "-t", f"{info.duration:.3f}", "-movflags", "+faststart", str(out)], check=True)
        out.replace(q)
    finally:
        snd.unlink(missing_ok=True), out.unlink(missing_ok=True)


def first(text: str) -> str:
    """أول جملة بس. الباقي مكتوب في التقرير."""
    return text.split(". ")[0].rstrip(".") + "."


def stops(A: dict, r: dict, sid: str, lang: str) -> list[dict]:
    """وين نوقف في هالضربة، ووش نقول."""
    s = next(x for x in A["shots"] if x["id"] == sid)
    out = [dict(t=s["t"], key=None, head=SAY["guess" if s["how"] in ("guess", "motion") else "hit"][lang], body="", hold=0.7)]
    for i in r["priorities"]:
        if sid in i["refs"]:
            m = K.get(i["mistake"])
            out.append(dict(t=i["t"][sid], key=i["key"], head=words.CHECK[i["key"]][lang][1] if i["key"] else m["name"][lang], body=f"{SAY['fix'][lang]}: {first(m['correction'][lang])}", phase=i["phase"], hold=HOLD))
    if len(out) == 1:
        for g in r["strengths"][:2]:
            if sid in g["refs"]:
                out.append(dict(t=s["checks"][g["key"]]["t"], key=g["key"], good=True, head=words.CHECK[g["key"]][lang][0], body=SAY["good"][lang], hold=1.8))
    return sorted(out, key=lambda x: x["t"])


def pick(A: dict, r: dict) -> str:
    """الضربة اللي توضح أكثر الملاحظات، وإذا ما فيه فأوضحها."""
    n = lambda s: sum(s["id"] in i["refs"] for i in r["priorities"])
    good = lambda s: sum(s["id"] in g["refs"] for g in r["strengths"])      # إذا ما فيه ملاحظة، الضربة اللي بان فيها أكثر
    top = next((i for i in r["priorities"] if i["key"]), None)
    clear = lambda s: -(s["checks"][top["key"]].get("x") or 0.0) if top and s["id"] in top["refs"] else 0.0      # أوضح غلط، مو اللي على الحد
    return max(A["shots"], key=lambda s: (n(s), clear(s), good(s), s["conf"]))["id"]


MARKS = {"late_racket": ("right_wrist",), "no_free_hand": ("left_wrist",), "not_side_on": ("left_shoulder", "right_shoulder"), "wide_contact": ("tip",), "low_contact": ("tip",), "missed_ball": ("tip",),
         "one_leg": ("left_ankle", "right_ankle"), "off_balance": ("left_ankle", "right_ankle"), "moving_back": ("left_ankle", "right_ankle"), "no_recovery": ("left_ankle", "right_ankle")}
TEACH = (("prep", "racket"), ("contact", "contact"), ("finish", "recovery"))       # مرحلة الرسم، وجملتها من المرجع


def _sync(s: dict, S: list[dict], a: float, b: float) -> Callable[[float], float]:
    """وقت ضربتك ← وقت الحركة المرسومة: الضربة مع الضربة، وكل وقفة مع مرحلتها."""
    P, n = {a: model.START, s["t"]: 0.0, b: model.END}, 0
    for x in S:
        ph = x.get("phase") or (INDICATORS[x["key"]]["phase"] if x["key"] else "contact")
        if ph != "contact":
            n += 1
            P[x["t"]] = model.PHASE[ph] + 0.02 * n
    keep: list[tuple[float, float]] = []
    for t, d in sorted(P.items()):
        before = d < 0 if t < s["t"] else d > 0 if t > s["t"] else True
        if before and (not keep or d > keep[-1][1]):
            keep.append((t, d))
    T, D = zip(*keep)
    return lambda t: float(np.interp(t, T, D))


def make(files: MatchFiles, A: dict, r: dict, tick: Callable[[float], None] = lambda p: None, lang: str | None = None) -> dict | None:
    """يحفظ fix-<اللغة>.mp4. يرجع {shot, s} أو None إذا ما قدرنا (والتقرير يطلع بدونه)."""
    lang = lang or r.get("lang") or "ar"
    sid = pick(A, r)
    s = next(x for x in A["shots"] if x["id"] == sid)
    size, both = _canvas(A["size"]), (s.get("kind") or A["shot"]) in model.SHOTS
    kind, sure = s.get("kind") or A["shot"], s.get("sure", True)
    title = words.SHOT[kind][lang] if sure else words.MAYBE[kind][lang]
    wide = size[0] > size[1]
    strip = 226 if wide else 232                # مكان الكلام تحت، عشان ما يغطي الرجول
    room = size[1] - strip
    half = (size[0] // 2, room) if wide else (size[0], room // 2)
    try:
        sc = Scene(files, A, s["t"], size)
        sp = Scene(files, A, s["t"], half, low=0.08, top=0.45) if both else sc
    except LookupError:
        return None
    pen, S = Pen(lang, 720 if not wide else 900), stops(A, r, sid, lang)
    pen.flush = both
    high = any(c["key"] == "height" and not c["ok"] for c in A.get("camera") or [])
    teach = []
    if both:
        T = next(t for t in K.kb()["techniques"] if t["category"] == kind)["phases"]
        teach = [dict(key=None, d=model.PHASE[ph], head=SAY["demo"][lang], body=first(T[k][lang]), hold=HOLD) for ph, k in TEACH]
    said, lines = _speech(S + teach, lang), []
    fast = [("play", t) for t in np.arange(sc.a, sc.b, 1 / FPS)]
    plan: list[tuple] = list(fast)

    def pause(x: dict, kind: str, at: float) -> None:
        if "wav" in x:
            lines.append((len(plan) / FPS + 0.2, x["wav"]))
        plan.extend((kind, at, x, min(1.0, (i + 1) / 8)) for i in range(int(x["hold"] * FPS)))

    at = sc.a
    for x in S + [None]:
        end = min(x["t"], sc.b) if x else sc.b
        plan += [("slow", t) for t in np.arange(at, end, SLOW / FPS)]
        if x:
            pause(x, "stop", end)
        at = max(at, end)
    at = model.START
    for x in teach + [None] if teach else []:
        end = x["d"] if x else model.END
        plan += [("demo", d) for d in np.arange(at, end, 0.5 / FPS)]
        if x:
            pause(x, "teach", end)
        at = end

    way, when = (s.get("ball") or {}).get("path") or [], _sync(s, S, sc.a, sc.b)
    bare = {"half": sp.empty(), "full": sc.empty()[:room]} if both else {}
    base = np.full((strip, size[0], 3), NIGHT[::-1], np.uint8)
    still: dict[float, np.ndarray] = {}         # الوقفة لقطة وحدة، فما نعيد رسمها

    def figure(where: str, d: float, marks: tuple = (), a: float = 1.0) -> np.ndarray:
        im = bare[where].copy()
        h, w = im.shape[:2]
        scale = h / (3.4 if high else 3.1)
        model.draw(im, kind, d, A["net"], A["hand"], high, (w / 2, h - (0.3 if high else 0.2) * scale), scale, marks, a)
        return im if where == "half" else np.vstack([im, base])

    def slow(t: float, x: dict | None = None, a: float = 1.0) -> np.ndarray:
        """ضربتك، ومعها المفروض إذا عندنا له رسم."""
        if t not in still:
            still.clear()
            still[t] = sp.ball(sp.bones(sp.frame(t), t), way, t)
        im, bad = still[t], bool(x and x["key"] and not x.get("good"))
        if bad:
            im = sp.mark(im, t, x["key"], A["hand"], A["net"], a)
        if not both:
            return im
        im, m = im.copy(), figure("half", when(t), MARKS.get(x["key"], ()) if bad else (), a)
        pen.tag(im, SAY["you"][lang], 0, half[0])
        pen.tag(m, SAY["model"][lang], 0, half[0], True)
        out = np.hstack([m, im] if lang == "ar" else [im, m]) if wide else np.vstack([im, m])
        cv2.line(out, (half[0], 0) if wide else (0, half[1]), (half[0], room) if wide else (size[0], half[1]), NIGHT[::-1], 6)
        return np.vstack([out, base])

    def draw():
        for q in plan:
            if q[0] == "play":
                yield pen.panel(sc.frame(q[1]), f"{SAY['play'][lang]}: {title}", SAY["voice"][lang] if said else "")
            elif q[0] == "slow":
                yield pen.panel(slow(q[1]), SAY["slow"][lang])
            elif q[0] == "stop":
                yield pen.panel(slow(q[1], q[2], q[3]), q[2]["head"], q[2]["body"])
            elif q[0] == "demo":
                yield pen.panel(figure("full", q[1]), SAY["demo"][lang], SAY["drawn"][lang])
            else:
                yield pen.panel(figure("full", q[1]), q[2]["head"], q[2]["body"])

    _write(files.path(f"fix-{lang}.mp4"), size, draw(), len(plan), tick, (files.path("video.mp4"), sc.a, sc.b - sc.a, 0.0))
    if lines:
        try:
            _narrate(files.path(f"fix-{lang}.mp4"), lines)
        except (subprocess.CalledProcessError, OSError):
            log.exception("ما انضاف الصوت، والفيديو طلع بدونه")
            said = False
    im = sc.bones(sc.frame(s["t"]), s["t"])
    cv2.imwrite(str(files.path("poster.jpg")), im, [cv2.IMWRITE_JPEG_QUALITY, 86])
    return dict(shot=sid, s=round(len(plan) / FPS, 1), size=list(size), stops=len(S) - 1, voice=said, model=both)


def versus(a: tuple[MatchFiles, dict, str], b: tuple[MatchFiles, dict, str], dst: Path, lang: str, names: tuple[str, str]) -> Path:
    """ضربتين جنب بعض، والاثنين يضربون في نفس اللحظة. لمقارنة قبل وبعد."""
    size = (640, 960)
    pen, SC = Pen(lang, 640), []
    for f, A, sid in (a, b):
        SC.append(Scene(f, A, next(s["t"] for s in A["shots"] if s["id"] == sid), size, 1.3, 1.0))
    off = [*np.arange(-1.3, 0, SLOW / FPS), *[0.0] * int(1.2 * FPS), *np.arange(0, 1.0, SLOW / FPS)]
    clip = lambda s, d: float(np.clip(s.t + d, s.a, s.b))
    order = (1, 0) if lang == "ar" else (0, 1)       # القديم يطلع أول حسب اتجاه القراءة

    def draw():
        for d in off:
            both = [pen.panel(s.bones(s.frame(clip(s, d)), clip(s, d)), n, SAY["hit"][lang] if d == 0 else "") for s, n in zip(SC, names)]
            yield np.hstack([both[i] for i in order])

    _write(dst, (1280, 960), draw(), len(off), lambda p: None)
    return dst
