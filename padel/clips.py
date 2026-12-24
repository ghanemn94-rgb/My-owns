"""مقاطع قصيرة من الفيديو: أفضل نقاطك، أخطاء متكررة، وقرارات كان لها حل أفضل."""

from __future__ import annotations

import secrets
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .ingest import frames, probe
from .players import Window
from .storage import MatchFiles


def span(analysis: dict, eid: str) -> tuple[float, float] | None:
    """بداية ونهاية المقطع لأي دليل (ضربة أو نقطة)."""
    for r in analysis["rallies"]:
        if r["id"] == eid:
            return r["t0"], r["t1"]
        for s in r["shots"]:
            if s["id"] == eid:
                return max(r["t0"], s["t"] - 3.0), min(r["t1"], s["t"] + 2.5)
    return None


def choose(analysis: dict, reviews: dict, tally: dict | None, priorities: list[dict]) -> list[dict]:
    from .coach.schema import BETTERS, CAUSES

    out: list[dict] = []
    used: set[str] = set()

    def add(kind: str, eid: str | None, title: str, note: str = "") -> None:
        s = span(analysis, eid) if eid else None
        if s and eid not in used and s[1] - s[0] > 1:
            used.add(eid)
            out.append(dict(id=f"c{len(out) + 1:02d}", kind=kind, ref=eid, title=title, note=note, t0=round(s[0], 2), t1=round(s[1], 2)))

    sh = {s["id"]: s for r in reviews.values() for s in r["shots"]}
    best = [k for k, r in reviews.items() if r["winner"] == "us" and (r["highlight"] == "great_point" or (r["ended_by"] == "me" and r["how"] == "winner")) and r["outcome_sure"] != "low"]
    for k in best[:5]:
        add("best", k, "نقطة ممتازة", reviews[k]["comment"])
    for p in priorities:
        for e in p["evidence"][:2]:
            add("mistake", e, p["title"], sh.get(e, {}).get("note", ""))
    if tally:
        for c, ids in sorted(tally["causes"].items(), key=lambda x: -len(x[1]))[:3]:
            for e in ids[:2]:
                add("mistake", e, CAUSES[c], sh[e]["note"])
        for b, ids in sorted(tally["better"].items(), key=lambda x: -len(x[1]))[:4]:
            add("decision", ids[0], f"كان الأفضل {BETTERS[b]}", sh[ids[0]]["note"])
    if not best:
        mine = [r for r in analysis["rallies"] if r.get("me") is not None]
        for r in sorted(mine, key=lambda r: -len(r["shots"]))[:3]:
            add("long", r["id"], "من أطول نقاطك")
    return out[:16]


def _cut(video: Path, a: float, b: float, dst: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.2f}", "-i", str(video), "-t", f"{b - a:.2f}", "-vf", "scale='min(1280,iw)':-2", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(dst)], check=True)


def make(files: MatchFiles, clips: list[dict]) -> None:
    shutil.rmtree(files.path("clips"), ignore_errors=True)      # نسخ المشاركة القديمة تروح مع مقاطعها
    files.path("clips").mkdir()
    v = files.path("video.mp4")
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(lambda c: _cut(v, c["t0"], c["t1"], files.path(f"clips/{c['id']}.mp4")), clips))


def vertical(files: MatchFiles, analysis: dict, clip: dict) -> Path:
    """نسخة 9:16 للمشاركة، تتبعك وسط الصورة. تنعمل وقت الطلب."""
    dst = files.path(f"clips/{clip['id']}-share.mp4")
    if dst.exists():
        return dst
    tmp = dst.with_name(f"{clip['id']}-{secrets.token_hex(4)}.part.mp4")
    w, h = analysis["size"]
    cw = int(h * 9 / 16) // 2 * 2
    r = next(r for r in analysis["rallies"] if r["id"] == clip["ref"] or any(s["id"] == clip["ref"] for s in r["shots"]))
    tr = Window.load(files.path(f"rallies/{r['id']}.npz")).tracks
    cx = np.nanmean(tr.kps[:, r["me"], :, 0], axis=1) if len(tr.t) else np.zeros(0)
    ok = ~np.isnan(cx)
    fps = min(30.0, probe(files.path("video.mp4")).fps)
    t = np.arange(clip["t0"], clip["t1"] + 1, 1 / fps)     # المسار نحسبه أول، والصور تمر وحدة وحدة بدون ما تنحفظ بالذاكرة
    x = np.interp(t, tr.t[ok], cx[ok]) if ok.sum() > 2 else np.full(len(t), w / 2)
    x = np.clip(gaussian_filter1d(x, 12) - cw / 2, 0, max(0, w - cw)).astype(int)
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{cw}x{h}", "-r", f"{fps:.3f}", "-i", "-", "-ss", f"{clip['t0']:.2f}",
                           "-t", f"{clip['t1'] - clip['t0']:.2f}", "-i", str(files.path("video.mp4")), "-map", "0:v", "-map", "1:a?", "-vf", "scale=720:1280", "-c:v", "libx264",
                           "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(tmp)], stdin=subprocess.PIPE)
    try:
        for (_, im), a in zip(frames(files.path("video.mp4"), fps, clip["t0"], clip["t1"]), x):
            ff.stdin.write(np.ascontiguousarray(im[:, a:a + cw]).tobytes())
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("ما قدرنا نجهز نسخة المشاركة")
        tmp.replace(dst)
    finally:
        if ff.poll() is None:
            ff.kill()
            ff.wait()
        tmp.unlink(missing_ok=True)
    return dst
