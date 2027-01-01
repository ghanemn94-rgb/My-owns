"""تجهيز الفيديو: معلوماته، نسخة موحدة سهلة القراءة، والصوت."""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator

import cv2
import numpy as np

from . import config


class BadVideo(ValueError):
    """رسالة مفهومة تنعرض للمستخدم."""


@dataclass
class Info:
    duration: float
    width: int
    height: int
    fps: float
    has_audio: bool
    codec: str
    vfr: bool = False


def _run(cmd: list[str]) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        logging.getLogger("padel").warning("%s: %s", cmd[0], r.stderr.strip()[-300:])
        raise BadVideo("ما قدرنا نقرأ الفيديو. تأكد إن الملف سليم وكامل الرفع.")
    return r.stdout


def _rate(s: str) -> float:
    a, _, b = s.partition("/")
    return float(a) / float(b or 1) if float(b or 1) else 0.0


def _probe_plain(path: Path) -> Info:
    """بدون ffprobe: نقرا نفس المعلومات من كلام ffmpeg. نحتاجه على جهاز ما فيه إلا ffmpeg اللي يجي مع مكتبة بايثون."""
    try:
        s = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path)], capture_output=True, text=True, errors="replace").stderr
    except FileNotFoundError:
        raise BadVideo("ناقص برنامج ffmpeg على الجهاز.") from None
    s = s.split("Output #")[0]
    v = next((x for x in re.split(r"(?=Stream #)", s) if re.match(r"Stream #\S+ Video:|Stream #[^\n]*?: Video:", x) and "(attached pic)" not in x.split("\n")[0]), None)
    long = re.search(r"Duration: (\d+):(\d+):([\d.]+)", s)
    if not v:
        raise BadVideo("الملف ما فيه فيديو." if long else "ما قدرنا نقرأ الفيديو. تأكد إن الملف سليم وكامل الرفع.")
    line = v.split("\n")[0]
    size = re.search(r", (\d{2,5})x(\d{2,5})", line)
    dur = int(long[1]) * 3600 + int(long[2]) * 60 + float(long[3]) if long else 0.0
    if not size or dur < 1:
        raise BadVideo("الفيديو قصير جدًا أو ناقص.")
    w, h = int(size[1]), int(size[2])
    rot = re.search(r"rotation of (-?[\d.]+)", v)
    if rot and round(abs(float(rot[1]))) in (90, 270):
        w, h = h, w
    num = lambda unit: next((float(m[1]) * (1000 if m[2] else 1) for m in [re.search(rf"([\d.]+)(k?) {unit}\b", line)] if m), 0.0)
    avg, real = num("fps"), num("tbr")
    return Info(dur, w, h, avg or real, bool(re.search(r"Stream #[^\n]*?: Audio:", s)), re.search(r"Video: (\w+)", line)[1], abs(avg - real) > 0.5)


def probe(path: Path) -> Info:
    if not shutil.which("ffprobe"):
        return _probe_plain(path)
    d = json.loads(_run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)]))
    v = next((s for s in d["streams"] if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    if not v:
        raise BadVideo("الملف ما فيه فيديو.")
    w, h = int(v["width"]), int(v["height"])
    rot = next((abs(int(x.get("rotation", 0))) for x in v.get("side_data_list", []) if "rotation" in x), 0)
    if rot in (90, 270):
        w, h = h, w
    dur = float(d["format"].get("duration") or v.get("duration") or 0)
    if dur < 1:
        raise BadVideo("الفيديو قصير جدًا أو ناقص.")
    avg, real = _rate(v.get("avg_frame_rate", "0/1")), _rate(v.get("r_frame_rate", "0/1"))
    return Info(dur, w, h, avg or real, any(s["codec_type"] == "audio" for s in d["streams"]), v["codec_name"], abs(avg - real) > 0.5)


def make_proxy(src: Path, dst: Path, info: Info, tick: Callable[[float], None] = lambda p: None, top: float = config.PROXY_FPS, cut: tuple[float, float] | None = None) -> Path:
    """نسخة 30 لقطة ثابتة، بعرض 1920 كحد أقصى، تشتغل في المتصفح ويسهل القفز داخلها."""
    fps = min(top, info.fps or top)
    vf = f"fps={fps:.3f},scale='min({config.PROXY_WIDTH},iw)':-2,format=yuv420p"
    tmp = dst.with_name(dst.stem + ".part.mp4")
    part = ["-ss", f"{cut[0]:.3f}", "-t", f"{cut[1] - cut[0]:.3f}"] if cut else []
    cmd = ["ffmpeg", "-y", "-v", "error", "-nostats", "-progress", "pipe:1", *part, "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
           "-crf", "26", "-g", "60", "-c:a", "aac", "-b:a", "96k", "-ac", "1", "-movflags", "+faststart", "-map_metadata", "-1", str(tmp)]
    with tempfile.TemporaryFile("w+") as err:      # ملف عشان ما يتعلق لو كثرت رسائل الأخطاء
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, text=True) as p:
            try:
                for ln in p.stdout:
                    if ln.startswith("out_time_us=") and ln[12:].strip().isdigit():
                        tick(min(1.0, int(ln[12:]) / 1e6 / (cut[1] - cut[0] if cut else info.duration)))
            except BaseException:       # المستخدم حذف المباراة أو وقف التطبيق
                p.kill()
                raise
        if p.returncode:
            err.seek(0)
            why = err.read()[-500:]
            tmp.unlink(missing_ok=True)
            if "No space left" in why:
                raise BadVideo("مساحة الجهاز ممتلئة. فضّ مساحة وجرب من جديد، والفيديو سليم.")
            raise BadVideo("ما قدرنا نقرأ الفيديو. جرب ملف ثاني أو صدّره من جديد.") from RuntimeError(why)
    tmp.replace(dst)
    return dst


def load_audio(path: Path, sr: int = 22050) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32) if r.returncode == 0 else np.zeros(0, np.float32)


def frames(path: Path, fps: float, start: float = 0.0, end: float | None = None) -> Iterator[tuple[float, np.ndarray]]:
    """(الوقت، الصورة) بالمعدل المطلوب. يفك الترميز بالتسلسل فما يضيع التوقيت."""
    cap = cv2.VideoCapture(str(path))
    try:
        src = cap.get(cv2.CAP_PROP_FPS) or 30.0
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        i = max(0, int(round(start * src)))
        if i:
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        last = min(n, int(end * src) + 1) if end is not None else n
        step = max(1.0, src / fps)
        want = float(i)
        while i < last:
            if not cap.grab():
                return
            if i >= want - 0.5:
                ok, im = cap.retrieve()
                if ok:
                    yield i / src, im
                want += step
            i += 1
    finally:
        cap.release()


def frame_at(path: Path, t: float) -> np.ndarray | None:
    for _, im in frames(path, 30, t, t + 0.2):
        return im
    return None


def sparse_frames(path: Path, times: list[float]) -> list[tuple[float, np.ndarray]]:
    cap = cv2.VideoCapture(str(path))
    out = []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, im = cap.read()
        if ok:
            out.append((t, im))
    cap.release()
    return out
