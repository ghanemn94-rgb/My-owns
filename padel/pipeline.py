"""من فيديو إلى نقاط وضربات وأرقام. كل مرحلة تحفظ ناتجها، فلو انقطعت تكمل من مكانها."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import multiprocessing
import os
import shutil
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

import numpy as np

from . import audio, benchmark, config, ingest, metrics, quality, rallies, sensors, shots, view
from .court import Court, fit
from .players import RTM, Vision, Window, active_windows, coarse, fetch, find_me, smooth_me_no_court, stitch, track_window
from .quality import SURE_ME
from .storage import MatchFiles
from .tracks import Tracks

Tick = Callable[[str, float], None]
CHUNK_S = 12.0


def prepare(files: MatchFiles, src: Path, tick: Tick = lambda s, p: None) -> dict:
    """بعد الرفع مباشرة: نسخة موحدة، تقييم التصوير، واقتراح الملعب. بعدها المستخدم يأكد ويضغط على نفسه."""
    info = ingest.probe(src)
    cut = (files.read_json("part.json") or {}).get("cut")       # اختار جزء من المباراة
    if cut:
        cut = (cut[0], min(cut[1], info.duration))
        info = dataclasses.replace(info, duration=cut[1] - cut[0])
    tick("نجهز الفيديو", 0.05)
    proxy = files.path("video.mp4")
    if not proxy.exists():
        ingest.make_proxy(src, proxy, info, lambda p: tick("نجهز الفيديو", 0.05 + 0.8 * p), cut=cut)
    tick("نقيّم التصوير", 0.87)
    q = view.inspect(proxy, ingest.probe(proxy), bg_to=files.path("court.jpg"))
    q["source"] = dict(width=info.width, height=info.height, fps=round(info.fps, 1), has_audio=info.has_audio, vfr=info.vfr)
    q["duration"] = round(info.duration, 1)
    if q["source"]["fps"] < 25 and not any("اللقطات" in n for n in q["notes"]):
        q["notes"].append("عدد اللقطات قليل. صوّر على 30 أو 60 لقطة بالثانية.")
    t = min(info.duration * 0.25, 120.0)
    q["pick_time"] = round(t, 2)
    files.write_json("view.json", q)
    tick("جاهز للتأكيد", 1.0)
    return q


def court_from_setup(setup: dict, size: tuple[int, int]) -> Court | None:
    if setup.get("court_exact"):        # وافق على خطوط النموذج بدون ما يحرك شي: نأخذها كما هي
        return Court.from_dict(setup["court_exact"])
    pts = {k: tuple(v) for k, v in (setup.get("court_points") or {}).items()}
    return fit(pts, size, setup.get("court_bend") or 0.0) if len(pts) >= 4 else None


def _split(a: float, b: float) -> list[tuple[float, float]]:
    e = np.linspace(a, b, max(1, int(np.ceil((b - a) / CHUNK_S))) + 1)
    return list(zip(e[:-1].tolist(), e[1:].tolist()))


_VIS: Vision | None = None


def _init_worker() -> None:
    global _VIS
    _VIS = RTM(threads=1)


def _coarse_job(a: tuple) -> list:
    video, court, t0, t1 = a
    return coarse(Path(video), _VIS, Court.from_dict(court) if court else None, t0, t1)


def _track_job(a: tuple) -> str:
    video, court, t0, t1, out = a
    track_window(Path(video), _VIS, Court.from_dict(court) if court else None, t0, t1, config.POSE_FPS).save(out)
    return out


def _hands() -> int:
    """كم عملية سوا: نواة لكل وحدة، وما نزيد عن وحدة لكل 2 جيجا ذاكرة عشان ما يضيق الجهاز."""
    try:
        ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except (ValueError, OSError):
        ram = 8.0
    return max(1, min(os.cpu_count() or 1, round(ram / 2)))


def _run_jobs(fn, jobs: list, vision: Vision | None, tick: Callable[[float], None]) -> list:
    """كل نواة تاخذ قطعة. أسرع 1.8 مرة من نموذج واحد على كل الأنوية."""
    global _VIS
    out: list = [None] * len(jobs)
    if not jobs:
        return out
    if vision is not None:
        _VIS = vision
        for i, j in enumerate(jobs):
            out[i] = fn(j)
            tick((i + 1) / len(jobs))
        return out
    fetch()
    with ProcessPoolExecutor(min(len(jobs), _hands()), initializer=_init_worker,
                             mp_context=multiprocessing.get_context("spawn")) as ex:
        fs = {ex.submit(fn, j): i for i, j in enumerate(jobs)}
        try:
            for n, f in enumerate(as_completed(fs)):
                out[fs[f]] = f.result()
                tick((n + 1) / len(jobs))
        except BaseException:      # المباراة انحذفت أو صار خطأ: ما نكمل الباقي
            ex.shutdown(wait=False, cancel_futures=True)
            raise
    return out


def _key(setup: dict) -> str:
    """نفس الملعب = نفس التتبع، فلو صححت مكانك بس ما نعيد الشغل الطويل."""
    q = json.dumps([setup.get("no_court"), setup.get("court_points")] + [b for b in [setup.get("court_bend")] if b], sort_keys=True)
    return hashlib.sha256(q.encode()).hexdigest()[:8]


def _slot_at(w: Window, tap: dict, size: tuple[int, int]) -> int | None:
    """أقرب لاعب للنقطة اللي ضغطتها. x وy نسبة من الصورة."""
    if not len(w.tracks.t):
        return None
    i = int(np.argmin(np.abs(w.tracks.t - tap["t"])))
    k = w.tracks.kps[max(0, i - 2):i + 3]
    ok = np.where(k[..., 2:] > 0.3, k[..., :2], np.nan)
    if np.isnan(ok).all():
        return None
    with np.errstate(all="ignore"):
        c = np.nanmean(ok, axis=(0, 2))
    d = np.linalg.norm(c - [tap["x"] * size[0], tap["y"] * size[1]], axis=1)
    return None if np.isnan(d).all() or np.nanmin(d) > 0.15 * size[0] else int(np.nanargmin(d))


def detect_shots(tr: Tracks, hands: list[str], onsets: np.ndarray, court: bool, sensor: np.ndarray | None = None, me: int | None = None) -> list[shots.Shot]:
    """ضربات نافذة وحدة. sensor = أوقات ضرباتك من الساعة إذا توفرت."""
    M = benchmark.pro()["models"]
    contact, kind = shots.Linear(M["contact"]), shots.Linear(M["shot"])
    if len(tr.t) < 8:
        return []
    F = np.stack([shots.pose_trajectory(tr, p, hands[p]) for p in range(4)], 1)
    seen = ~np.isnan(tr.kps[:, :, 0, 0])
    Z = contact.logits(F.reshape(-1, F.shape[-1])).reshape(*F.shape[:2], 2)
    S = np.where(seen, Z[..., 1] - Z[..., 0], -9.0)
    if sensor is not None and me is not None:
        near = np.abs(tr.t[:, None] - np.r_[sensor, -1e9][None]).min(1) < 0.2
        S[:, me] += np.where(near, 3.0, -2.0)
    team = np.array([[0, 0, 1, 1]] * len(tr.t))
    on = onsets[(onsets >= tr.t[0] - 0.2) & (onsets <= tr.t[-1] + 0.2)]
    out: list[shots.Shot] = []
    last = -99.0
    for i, p, sc in shots.decode(tr.t, S, team, on if len(onsets) else None, **shots.audio_trust(tr.t, S, on)):
        t = float(tr.t[i])
        first = t - last > rallies.BREAK_S
        q = shots.features(tr, i, p, hands[p])
        P = kind.proba(np.r_[F[i, p], float(first)][None])[0]
        behind = not court or q["net_dist"] > shots.SERVICE - 1.2
        if not first or not behind:
            P[shots.CLASSES.index("serve")] *= 0.05
            P /= P.sum()
        k = shots.CLASSES[int(P.argmax())]
        if court and k in ("forehand", "backhand") and q["net_dist"] < shots.VOLLEY_ZONE:
            k += "_volley"
        elif k in ("forehand", "backhand") and out and out[-1].kind == "serve" and t - out[-1].t < 3:
            k = "return"
        num = lambda v: float(v) if np.isfinite(v) else None
        out.append(shots.Shot(f"s{int(round(t * 100)):07d}", t, p, int(p >= 2), k, round(float(P.max()), 2),
                              net_dist=num(q["net_dist"]) if court else None, x=num(q["x"]) if court else None, contact_h=num(q["contact_h"]),
                              knee_deg=num(q["knee_deg"]), swing=num(q["swing"]), prep_s=num(q["prep_s"]), source="pose+audio" if len(onsets) else "pose"))
        last = t
    return out


def analyze(files: MatchFiles, profile: dict, context: dict, setup: dict, vision: Vision | None = None,
            tick: Tick = lambda s, p: None, sensor: dict | None = None) -> dict:
    """setup: {court_points, taps:[{t,x,y}], no_court}. يرجع ويحفظ analysis.json."""
    started = time.time()
    video = files.path("video.mp4")
    info = ingest.probe(video)
    size = (info.width, info.height)
    vw = files.read_json("view.json") or {}
    court = None if setup.get("no_court") or not vw.get("fixed", True) else court_from_setup(setup, size)
    grade = view.grade(info.duration, vw.get("fixed", True), court, size)
    trust, blind = setup.get("court_conf"), None
    if court is not None:
        blind = float(court.to_m([[size[0] / 2, size[1] - 1]])[0, 1])
        if trust is None:       # ملعب تأكد من نسخة قديمة أو من سطر الأوامر
            bg = files.path("court.jpg")
            trust = view.check_court(bg, court, view.inspect(video, info, bg_to=bg) if not bg.exists() else vw)
    side, hand = context.get("side") or profile["side"], profile["hand"]

    tick("نسمع صوت الضربات", 0.02)
    snd = ingest.load_audio(video)
    on, _ = audio.onsets(snd)

    tick("نحدد وقت اللعب", 0.05)
    cd = court.as_dict() if court else None
    n = os.cpu_count() or 1
    e = np.linspace(0, info.duration, n + 1).tolist()
    cz = sum(_run_jobs(_coarse_job, [(str(video), cd, a, b) for a, b in zip(e[:-1], e[1:])], vision,
                       lambda p: tick("نحدد وقت اللعب", 0.05 + 0.13 * p)), [])
    taps = [t for t in setup.get("taps") or [] if 0 <= t["t"] <= info.duration]
    wins = active_windows(cz, on, info.duration, need=3 if court is not None else 1) or [(0.0, info.duration)]
    for tp in taps:  # نتأكد إن وقت ضغطتك داخل التحليل
        if not any(a <= tp["t"] <= b for a, b in wins):
            wins.append((max(0.0, tp["t"] - 4), min(info.duration, tp["t"] + 4)))
    wins.sort()

    files.path("tracks").mkdir(exist_ok=True)
    key = _key(setup)
    parts = [(i, a, b, files.path(f"tracks/{key}-{int(a * 100):07d}.npz")) for i, w in enumerate(wins) for a, b in _split(*w)]
    todo = [(str(video), cd, a, b, str(out)) for _, a, b, out in parts if not out.exists()]
    had = 1 - len(todo) / max(len(parts), 1)
    _run_jobs(_track_job, todo, vision, lambda p: tick("نتابع حركة اللاعبين", 0.18 + 0.72 * (had + (1 - had) * p)))
    W = [stitch([Window.load(o) for i, _, _, o in parts if i == k]) for k in range(len(wins))]

    tick("نحدد الضربات والنقاط", 0.91)
    segs: list[dict] = []
    for k, w in enumerate(W):
        for r in rallies.group(detect_shots(w.tracks, ["right"] * 4, on, court is not None)):
            segs.append(dict(win=k, t0=r.t0, t1=r.t1, rally=r))
    for tp in taps:
        if not any(s["t0"] <= tp["t"] <= s["t1"] for s in segs):
            segs.append(dict(win=next(k for k, (a, b) in enumerate(wins) if a <= tp["t"] <= b), t0=tp["t"] - 3, t1=tp["t"] + 3, rally=None))
    segs.sort(key=lambda s: s["t0"])
    cuts = [W[s["win"]].cut(s["t0"], s["t1"]) for s in segs]

    tick("نعرف أي واحد أنت", 0.95)
    marks = []
    for tp in taps:
        i = next(j for j, s in enumerate(segs) if s["t0"] <= tp["t"] <= s["t1"])
        slot = _slot_at(cuts[i], tp, size)
        if slot is not None:
            marks.append(dict(window=i, slot=slot))
    if not marks:
        raise ingest.BadVideo("ما قدرنا نحدد مكانك من الضغطة. اختر لقطة ثانية تكون فيها واضح واضغط على نفسك مرة ثانية.")
    who = find_me(cuts, side, marks) if court is not None else smooth_me_no_court(cuts, marks)

    off = metrics.off_ends([w for s, w in zip(segs, cuts) if s["rally"]]) if court is not None else []
    R, all_r, unsure = [], [], {}
    shutil.rmtree(files.path("rallies"), ignore_errors=True)
    files.path("rallies").mkdir()
    for seg, w, m in zip(segs, cuts, who):
        r, me = seg["rally"], m["slot"]
        if r is None:
            continue
        ts = None
        if sensor and me is not None and any(a <= seg["t0"] and seg["t1"] <= b for a, b in sensor.get("spans") or [[0, 1e9]]):
            ts = np.array([x for x in sensor["times"] if seg["t0"] <= x <= seg["t1"]])
        if me is not None and (hand == "left" or ts is not None):  # نعيد الكشف بيدك الصحيحة أو بأوقات الساعة
            hands = ["right"] * 4
            hands[me] = hand
            S = detect_shots(w.tracks, hands, on, court is not None, ts, me)
            if len(S) >= 2:
                r.shots = S
        r.id = f"r{int(r.shots[0].t):05d}"   # من الوقت مو الترتيب، فتصحيحاتك ما تروح لنقطة ثانية لو أعدنا التحليل
        mate = None if me is None else me ^ 1
        for s in r.shots:
            if ("far" if s.player >= 2 else "near") in off:      # مكان مستحيل: ما نعرف، ونوع الضربة ما نبنيه عليه
                s.net_dist = s.x = None
                s.kind = s.kind.replace("_volley", "")
        all_r.append(dict(r.as_dict(), me=me, mate=mate, me_conf=m["conf"], end=None if me is None else ("far" if me >= 2 else "near")))
        if m["conf"] < SURE_ME:
            unsure.setdefault(m.get("block", 0), []).append(dict(rally=r.id, t=round(r.shots[0].t, 1)))
        if me is not None and len(w.tracks.t) > 5:
            w.save(files.path(f"rallies/{r.id}.npz"))
            R.append(dict(tracks=w.tracks, player=me, mate=mate, shots=r.shots, t0=r.shots[0].t, t1=r.shots[-1].t, conf=m["conf"], blind=blind if me < 2 else None, off=("far" if me >= 2 else "near") in off))
            if court is not None:
                all_r[-1]["pos"] = metrics.rally_pos(R[-1])
    use = court is not None and grade in ("A", "B")
    known = [r for r in R if r["conf"] >= SURE_ME]      # نقطة ممكن فيها خصمك ما تدخل في أرقامك
    M = metrics.compute(known, use)
    Q = quality.assess(known, [r["shots"] for r in R], M, use, grade, trust, vw.get("nudged", (vw.get("moved_pct") or 0) > 8), 1 - len(known) / max(len(R), 1), off)
    mine = [s for r in known for s in r["shots"] if s.player == r["player"]]
    # سؤال واحد لكل مجموعة نقاط بين وقفتين، والأكبر أول
    ask = [max(v, key=lambda x: len(next(r for r in all_r if r["id"] == x["rally"])["shots"])) for v in sorted(unsure.values(), key=len, reverse=True)][:6]
    out = dict(
        grade=grade, grade_info=view.GRADES[grade], side=side, hand=hand, duration=round(info.duration, 1),
        court=court.as_dict() if court else None, size=list(size), windows=[[round(a, 2), round(b, 2)] for a, b in wins],
        rallies=all_r, metrics=M, compare=benchmark.compare(M, side, Q["approx"], Q["margin"]), quality=Q, mix=metrics.shot_mix(mine),
        heatmap=metrics.heatmap(known) if use and not {"court", "moved"} & set(sum(Q["approx"].values(), [])) else [],
        pro_heatmap=benchmark.pro()["sides"][side]["heatmap"], fatigue={k: v for k, v in metrics.fatigue(known, use).items() if k not in Q["approx"]},
        play_s=round(sum(r["t1"] - r["t0"] for r in R), 1), my_shots=len(mine),
        ask=ask,
        sensor=sensors.summary(sensor, all_r) if sensor else None, seconds=round(time.time() - started, 1),
    )
    files.write_json("analysis.json", out)
    tick("خلصنا القياس", 1.0)
    return out
