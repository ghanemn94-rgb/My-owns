"""التقرير كمجلد ينفتح بدون سيرفر: صفحة ومعها مقاطعها وفيديو الكوتش."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..coach import chat
from ..ingest import probe
from ..storage import MatchFiles
from . import render

MAX_FILE = 30 * 1024**2      # حد الملف الواحد على الرابط الخاص 32 ميقا، ونخلي هامش
AUDIO_BPS = 64_000
FULL_BPS = 900_000           # أقل من كذا والصورة ما تنفع
SHARED = ("fonts.css", "theme.css", "ui.css", "report.css", "cover.js", "report.js", "chat.js", "fonts", "brand/icon.svg", *(f"brand/{n}.webp" for n in ("ball-s", "coach-tall", "coach-wide", "court", "court-wide", "racket", "wall")))


def _merge(spans: list[tuple[float, float]], end: float) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for a, b in sorted((max(0.0, a - 0.5), min(end, b + 0.5)) for a, b in spans):
        if out and a <= out[-1][1] + 0.5:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        elif b > a:
            out.append((a, b))
    return out


def _film(video: Path, report: dict, dst: Path, limit: int):
    """فيديو المباراة لأزرار (شوفها). الصغير ينسخ كما هو، والكبير نلصق منه الأوقات اللي لها زر. يرجع دالة تحول وقت المباراة لوقت الملف."""
    if video.stat().st_size <= limit:
        shutil.copyfile(video, dst)
        return lambda t: t
    end = probe(video).duration
    proof = [tuple(s) for s in report["spans"].values() if s]
    every = proof + [(p["t0"], p["t1"]) for p in report["points"]]
    rate = lambda S: int(limit * 0.92 * 8 / max(1.0, sum(b - a for a, b in S))) - AUDIO_BPS
    S = _merge(every, end)
    if rate(S) < FULL_BPS:      # مباراة طويلة: لقطات الأدلة أهم من كل النقاط
        S = _merge(proof, end)
    while S and rate(S) < FULL_BPS:
        S.pop()
    if not S:
        return lambda t: ""
    v = min(4_000_000, rate(S))
    size = 1280 if v > 2_000_000 else 960
    with tempfile.TemporaryDirectory(dir=dst.parent) as d:
        for i, (a, b) in enumerate(S):
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.3f}", "-i", str(video), "-t", f"{b - a:.3f}", "-vf", f"scale='min({size},iw)':-2,fps=30", "-c:v", "libx264", "-preset", "veryfast",
                            "-crf", "25", "-maxrate", str(v), "-bufsize", str(v * 2), "-g", "30", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", str(AUDIO_BPS), "-ar", "44100", "-ac", "1",
                            f"{d}/{i:03d}.ts"], check=True)
        Path(d, "l.txt").write_text("".join(f"file '{i:03d}.ts'\n" for i in range(len(S))))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-i", f"{d}/l.txt", "-c", "copy", "-movflags", "+faststart", str(dst)], check=True)
        at, starts = 0.0, []
        for i in range(len(S)):
            starts.append(at)
            at += probe(Path(d, f"{i:03d}.ts")).duration

    def place(t: float):
        for (a, b), s in zip(S, starts):
            if a <= t <= b:
                return round(s + t - a, 2)
        return ""
    return place


def export(files: MatchFiles, dst: Path, static: str = "static", note: str = "", limit: int = MAX_FILE) -> Path:
    """static: مكان ملفات الشكل بالنسبة للصفحة، فعدة تقارير تقدر تشترك فيها."""
    r = files.read_json("report.json")
    if not r:
        raise ValueError("المباراة ما لها تقرير جاهز.")
    dst.mkdir(parents=True, exist_ok=True)
    shared = (dst / static).resolve()
    for n in SHARED:
        a, b = render.STATIC / n, shared / n
        b.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(a, b, dirs_exist_ok=True) if a.is_dir() else shutil.copyfile(a, b)
    (dst / "clips").mkdir(exist_ok=True)
    r = dict(r, clips=[c for c in r["clips"] if files.has(f"clips/{c['id']}.mp4")])
    for c in r["clips"]:
        a = files.path(f"clips/{c['id']}.mp4")
        shutil.copyfile(a, dst / "clips" / a.name)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{0.4 * probe(a).duration:.2f}", "-i", str(a), "-frames:v", "1", "-vf", "scale='min(960,iw)':-2", "-q:v", "5", str(dst / "clips" / f"{c['id']}.jpg")], check=True)
    talk = None
    if files.has("coach.mp4"):
        shutil.copyfile(files.path("coach.mp4"), dst / "coach.mp4")
        talk = dict(state="ready", v=1, s=round(probe(dst / "coach.mp4").duration))
    at = _film(files.path("video.mp4"), r, dst / "play.mp4", limit)
    r["spans"] = {k: s if s and at(s[0]) != "" else None for k, s in r["spans"].items()}
    page = render.html(r, base=static, static=True, note=note, talk=talk, at=at, chat=chat.pack(r, at, rules=True), clip_url=lambda c: f"clips/{c}.mp4", poster=lambda c: f"clips/{c}.jpg")
    (dst / "index.html").write_text(re.sub(r"\n\s*\n+", "\n", page), encoding="utf-8")
    return dst / "index.html"
