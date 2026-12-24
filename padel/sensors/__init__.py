"""حساسات اختيارية فوق الفيديو. الفيديو يبقى الأساس."""

from __future__ import annotations

import numpy as np

from .. import audio, ingest
from ..storage import MatchFiles
from .base import Reading, Source
from .sensorlog import SensorLog
from .strokes import detect, jolts
from .sync import fit

SOURCES: list[Source] = [SensorLog()]


def read(raw: bytes) -> Reading:
    head = raw[:20000].decode("utf-8-sig", errors="replace").split("\n", 1)[0]
    for s in SOURCES:
        if s.matches(head):
            return s.read(raw)
    raise ValueError("ما عرفنا نوع الملف. صدّر CSV من SensorLog وفيه Device Motion (التسارع والدوران).")


def attach(files: MatchFiles, raw: bytes, name: str, context: dict) -> dict:
    """يقرأ ملف الساعة ويزامنه ويحفظ أوقات الضربات بوقت الفيديو. ملف ثاني يضاف للأول."""
    if context.get("watch_wrist") == "other":
        raise ValueError("الساعة كانت على اليد الثانية، فما تحس بالضربات. البسها على يد المضرب المرة الجاية.")
    if not files.has("video.mp4"):
        raise ValueError("ارفع الفيديو أول.")
    r = read(raw)
    if r.hz < 40:
        raise ValueError(f"سرعة التسجيل {r.hz:.0f} قراءة بالثانية، ونحتاج 50 على الأقل. الأفضل 100.")
    video = files.path("video.mp4")
    dur = ingest.probe(video).duration
    on, _ = audio.onsets(ingest.load_audio(video))
    if not len(on):
        raise ValueError("الفيديو بدون صوت، فما نقدر نزامن الساعة معه.")
    S = detect(r)
    s = fit(jolts(r)[0], S["t"], on, dur)
    to = lambda t: s["a"] * t + s["b"]
    q = to(S["t"])
    m = (q >= 0) & (q <= dur)
    old = files.read_json("sensor_sync.json") or dict(times=[], rot=[], spans=[], hr=[])
    span = [round(max(0.0, float(to(r.t[0]))), 2), round(min(dur, float(to(r.t[-1]))), 2)]
    if any(a < span[1] - 5 and span[0] < b - 5 for a, b in old["spans"]):
        old = dict(times=[], rot=[], spans=[], hr=[])       # نفس الفترة = المستخدم يعيد الرفع
    step = max(1, len(r.hr) // 600)
    hr = [[round(float(to(a)), 1), round(float(b))] for a, b in zip(r.hr_t[::step], r.hr[::step]) if 0 <= to(a) <= dur]
    both = sorted(zip(old["times"] + np.round(q[m], 3).tolist(), old["rot"] + np.round(S["rot"][m], 1).tolist()))
    out = dict(source=r.device, times=[a for a, _ in both], rot=[b for _, b in both], spans=sorted(old["spans"] + [span]), hr=sorted(old["hr"] + hr),
               match=s["match"], how=s["how"], offset=s["b"], hz=round(r.hz))
    files.write_json("sensor_sync.json", out)
    return dict(strokes=len(out["times"]), match=s["match"], how=s["how"], hr=len(out["hr"]) > 0)


def summary(sensor: dict, rallies: list[dict]) -> dict:
    """اللي يطلع بالتقرير: عدد الضربات، النبض وقت اللعب، وسرعة المعصم."""
    d = dict(source=sensor["source"], strokes=len(sensor["times"]), match=sensor["match"])
    if sensor.get("rot"):
        d["rot_p90"] = round(float(np.percentile(sensor["rot"], 90)), 1)
    h = np.array(sensor.get("hr") or np.zeros((0, 2)), float).reshape(-1, 2)
    if len(h) >= 5:
        play = np.array([any(r["t0"] <= t <= r["t1"] + 5 for r in rallies) for t in h[:, 0]])
        d["hr_max"] = int(h[:, 1].max())
        if play.sum() >= 3:
            d["hr_play"] = int(round(h[play, 1].mean()))
    return d
