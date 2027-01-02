"""من مقطع قصير إلى تقرير ضربة. كل مرحلة تحفظ ناتجها."""

from __future__ import annotations

import subprocess
import time
from datetime import date
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from .. import audio, config, ingest, learn
from ..court import NET, Court, fit
from ..players import RTM, Vision
from ..storage import MatchFiles
from ..view import propose
from . import ai, ball, basic, camera, cause, claims, flight, kind, measure, moment, options, phases, place, scenes, show, steps, tactics
from .advice import advise
from .follow import BASE_FPS, FAST_FPS, Person, follow_all, merge, people, poses

Tick = Callable[[str, float], None]
MIN_S, MAX_S, LONG_S = 2.0, 60.0, 900.0
SHOTS = ("smash", "bandeja", "vibora", "volley")
ASK = ("auto", *SHOTS)   # auto: التطبيق يعرف النوع لحاله، وهذا الأساس
MOST = 6                # أكثر عدد ضربات في المقطع
EDGE = 0.3              # ضربة في أول المقطع أو آخره ما بان وش قبلها، فما نحسبها
LATE, SLIP = 0.2, 0.05    # ث: كم لازم يبعد وقت الكرة عن وقتنا عشان ناخذه: إذا وقتنا من الصوت، وإذا من حركة اليد بس
FAINT = 3               # كم حركة خفيفة نفحصها بالكرة في المقطع. كل وحدة تاخذ وقت
WIN = 1.6               # ثانية قبل الضربة وبعدها بكل اللقطات


def prepare(files: MatchFiles, src: Path, tick: Tick = lambda s, p: None) -> dict:
    info = ingest.probe(src)
    if info.duration < MIN_S:
        raise ingest.BadVideo("المقطع أقصر من ثانيتين. صوّر من قبل الضربة لين بعدها.")
    if info.duration > LONG_S:
        raise ingest.BadVideo("المقطع أطول من ربع ساعة. هنا نحلل ضربة وحدة، وللمباراة الكاملة اختر (مباراة).")
    tick("نجهز المقطع", 0.05)
    video = files.path("video.mp4")
    if not video.exists():
        ingest.make_proxy(src, video, info, lambda p: tick("نجهز المقطع", 0.05 + 0.75 * p), FAST_FPS)
    return _look(files, info.fps, tick)


def _look(files: MatchFiles, source_fps: float, tick: Tick) -> dict:
    tick("نقيّم التصوير", 0.85)
    video = files.path("video.mp4")
    got = ingest.probe(video)
    cut = scenes.look(video)
    v = camera.inspect(video, got, source_fps, cuts=cut["cuts"]) | cut | dict(size=[got.width, got.height], duration=round(got.duration, 2), fps=round(got.fps, 2), source_fps=round(source_fps, 1), long=got.duration > MAX_S + 0.5)
    if config.COURT_AI and v["fixed"] and not cut["cuts"] and not v["long"]:       # إذا ما وثقنا في الخطوط، يقدر اللاعب يصححها قبل التحليل
        bg = place.still(video, 0.0, got.duration)
        if bg is not None:
            cv2.imwrite(str(files.path("court.jpg")), bg, [cv2.IMWRITE_JPEG_QUALITY, 93])
            c, conf, by = propose(bg)
            v |= dict(court=c.as_dict() if c else None, court_conf=round(conf, 2), court_v=2, court_by=by)
    files.write_json("view.json", v)
    tick("جاهز للتأكيد", 1.0)
    return v


def trim(files: MatchFiles, a: float, b: float) -> dict:
    """نخلي بس الجزء اللي اخترته، والباقي ينمسح."""
    v = files.read_json("view.json")
    a, b = max(0.0, a), min(v["duration"], b)
    if not MIN_S <= b - a <= MAX_S + 0.01:
        raise ValueError("اختر من ثانيتين إلى 60 ثانية.")
    src, tmp = files.path("video.mp4"), files.path("trim.part.mp4")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.3f}", "-i", str(src), "-t", f"{b - a:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-g", "60",
                        "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(tmp)], capture_output=True)
    if r.returncode:
        tmp.unlink(missing_ok=True)
        raise ValueError("ما قدرنا نقص المقطع. جرب مرة ثانية.")
    tmp.replace(src)
    return _look(files, v["source_fps"], lambda s, p: None)


def analyze(files: MatchFiles, profile: dict, context: dict, setup: dict, vision: Vision | None = None, tick: Tick = lambda s, p: None, known: list | None = None) -> dict:
    """known: ضربات أكدها لاعبون (padel/learn.py). setup: {taps:[{t,x,y}], key: ثانية الضربة أو None, exact, drop:[أوقات حركات مو ضربات], kinds:[{t, kind} تصحيح اللاعب للنوع]}. يحفظ clip.json."""
    began = time.time()
    video, view = files.path("video.mp4"), files.read_json("view.json")
    size, dur, hand = tuple(view["size"]), view["duration"], profile["hand"]
    shot, net = context["shot"], context.get("net") or "up"
    vis = vision or RTM()
    tap = (setup.get("taps") or [None])[-1]
    if not tap:
        raise ingest.BadVideo("اضغط على نفسك في الصورة أول.")

    tick("ندور عليك في كل لقطة", 0.03)
    D = people(video, vis, 0.0, dur, lambda p: tick("ندور عليك في كل لقطة", 0.03 + 0.37 * p))
    cut = dict(cuts=view.get("cuts") or [], still=view.get("still") or [])
    got = follow_all(D, tap, size, cut["cuts"])
    if got is None:
        raise ingest.BadVideo("ما لقينا شخص في المكان اللي ضغطت عليه. اختر لقطة أنت واضح فيها واضغط على وسط جسمك.")
    T, B, mixed, lost = got
    base = poses(video, vis, T, B, 0.0, dur, min(BASE_FPS, view["fps"]), lambda p: tick("نرسم حركة جسمك", 0.4 + 0.25 * p))

    def tall_view(t: float) -> float | None:
        a, b = scenes.span(cut["cuts"], t, dur)
        return camera.height([d for d in D if a <= d[0] < b] if cut["cuts"] else D, size) if view["fixed"] else None

    eye = tall_view(tap["t"])
    high = eye is not None and eye > camera.HIGH

    tick("ندور على الضربة", 0.66)
    on, _ = audio.onsets(ingest.load_audio(video))
    key, drop = setup.get("key"), setup.get("drop") or []
    if key is not None:
        near = [key]
    else:
        cand = [s for s in moment.swings(base, hand, on, 40) if EDGE < s["t"] < dur - EDGE and all(abs(s["t"] - d) > 0.6 for d in drop)]
        # نحكم على نفس نوع الضربة بس: اللي فوق الراس مع اللي فوق الراس
        level = {s["t"]: kind.level(base, s["t"], hand) for s in cand}
        above = [s for s in cand if level[s["t"]] == "overhead"]
        low = shot == "volley" or shot == "auto" and not above
        cand = [s for s in cand if level[s["t"]] in ("low" if low else "overhead", "unknown")]
        near = [s["t"] for s in sorted(cand, key=lambda s: (-s["sound"], -s["speed"]))[:MOST]]
        if shot == "auto":      # الإرسال ينعرف من اللي قبله وبعده، فنضيفه حتى لو المقطع فيه ضربات فوق الراس
            start = [t for t in kind.serves(base, hand, net) if EDGE < t < dur - EDGE and all(abs(t - d) > 0.6 for d in drop) and all(abs(t - s["t"]) > 0.6 for s in above)][:2]
            near = [t for t in near if all(abs(t - s) > 1.0 for s in start)][:MOST - len(start)] + start
        near.sort()
    if not near:
        raise ingest.BadVideo("ما لقينا الضربة لحالنا. حدد لحظة الضربة بنفسك، وتأكد إن جسمك باين كامل.")
    fast = []
    for i, t in enumerate(near):
        a, b = scenes.span(cut["cuts"], t, dur)         # ما نخلط مشهدين
        fast.append(poses(video, vis, T, B, max(a, t - WIN), min(b - 0.04 if b < dur else dur, t + WIN), min(FAST_FPS, view["fps"]), lambda p, i=i: tick("ندقق في لحظة الضربة", 0.68 + 0.28 * (i + p) / len(near))))
    person = merge(base, fast)
    person.save(files.path("person.npz"))

    alien = scenes.others(D, T, B, tap["t"], near) if key is None else []
    near, fast = [t for t in near if t not in alien], [f for t, f in zip(near, fast) if t not in alien]
    # نقارن عند لحظة الضربة الدقيقة: الوقت التقريبي يبعد جزء من الثانية، وهذا يكفي عشان ما تنعرف الإعادة
    hits = [moment.contact(f, hand, t, on, bool(setup.get("exact")) and key is not None, shot in measure.OVERHEAD or shot == "auto" and kind.level(f, t, hand) != "low") for t, f in zip(near, fast)]
    again = scenes.repeats(person, [c["t"] for c in hits], cut["still"], cut["cuts"], bool(alien))
    tick("نشوف مكانك في الملعب", 0.97)
    courts: dict[tuple, tuple] = {}
    hand_court = fit({k: tuple(p) for k, p in setup["court_points"].items()}, size, setup.get("court_bend") or 0.0) if setup.get("court_points") else None      # صححها اللاعب بإصبعه

    def spot(t: float) -> dict:
        """مكانك ومكان الباقين قبل الضربة، إذا الكاميرا ثابتة وخطوط الملعب باينة."""
        if not view["fixed"]:
            return dict(v="unknown", why="camera")
        e = scenes.span(cut["cuts"], t, dur)
        if hand_court and not cut["cuts"]:
            courts.setdefault(e, (hand_court, 1.0))
        if e not in courts:
            courts[e] = place.court_of(video, *e) if len(courts) < 2 else (None, 0.0)
        c = courts[e][0]
        return place.where(c, D, T, B, person, t, net) | dict(court=c.as_dict()) if c else dict(v="unknown", why="court")

    def coming(t: float, at: dict, path: list, start: bool = False) -> dict:
        if at["v"] != "ok":
            return dict(v="unknown", why=at["why"])
        return flight.incoming(video, Court.from_dict(at["court"]), size, person, t, path, at["rivals"], scenes.span(cut["cuts"], t, dur)[0], net == "down", None if start else at["hit"])

    found = {}
    if key is None and shot == "auto" and view["fixed"]:        # حركات خفيفة ما دخلت فوق (لاعب بعيد أو فولي قصير): تنحسب ضربة بس إذا الكرة نفسها وصلتك وقتها
        for t in moment.faint(person, hand, [c["t"] for c in hits] + list(again) + drop, EDGE + 0.7, dur - EDGE)[:max(0, min(FAINT, MOST - len(hits)))]:
            tick("ندور على ضربات فاتتنا", 0.97)
            if (fly := coming(t, spot(t), []))["v"] == "ok" and abs(fly["t"] - t) < 2 * LATE and all(abs(fly["t"] - c["t"]) > 0.6 for c in hits):
                found[fly["t"]] = fly
                hits.append(dict(t=fly["t"], how="path", conf=0.7))
                fast.append(person.cut(max(scenes.span(cut["cuts"], t, dur)[0], t - WIN), t + WIN))
    S = []
    for c, f in sorted(zip(hits, fast), key=lambda q: q[0]["t"]):
        if c["t"] in again:     # إعادة لنفس الضربة، مو ضربة جديدة
            continue
        if cut["cuts"]:
            e = tall_view(c["t"])
            high = e is not None and e > camera.HIGH
        b = ball.see(video, person, c["t"], hand, view["fixed"], scenes.span(cut["cuts"], c["t"], dur))
        if b["v"] == "hit" and c["how"] != "you":           # تغير مسار الكرة أدق من سرعة اليد
            c = dict(t=b["t"], how="ball", conf=0.9)
        where, start = spot(c["t"]), kind.serve_near(person, c["t"], hand, net)
        first, fly = c, found.get(c["t"]) or coming(c["t"], where, sorted(b["path"]), bool(start))
        if fly["v"] == "ok" and c["how"] not in ("you", "ball", "path") and abs(fly["t"] - c["t"]) > (LATE if c["how"] == "sound" else SLIP) and all(abs(fly["t"] - o["t"]) > 0.5 for o in hits if o is not c):
            c = dict(t=fly["t"], how="path", conf=0.8)          # الكرة وصلتك قبل أسرع حركة ليدك: هذي لحظة الضربة
            where = spot(c["t"])
        bounced = None if fly["v"] != "ok" or start else True if fly["bounced"] else False if fly["hit"][2] > 0.3 and not fly.get("wall") else None
        from_net = where["hit"][1] - NET if where["v"] == "ok" else None
        S.append(dict(phases=phases.split(f, c["t"], hand), id=f"s{int(round(c['t'] * 100)):07d}", t=round(c["t"], 3), how=c["how"], conf=c["conf"]) | measure.judge(f, c["t"], next((x["kind"] for x in setup.get("kinds") or [] if abs(x["t"] - c["t"]) < 0.4), shot), hand, net, view["fixed"], high, b, from_net, lambda k, t=c["t"], d=from_net: learn.guess(known or [], learn.facts(person, t, hand, net, d), k), start, bounced) | dict(ball=b | dict(path=[[round(float(v), 3) for v in q] for q in sorted(b["path"])])))
        S[-1]["place"] = where
        S[-1]["facts"] = learn.facts(person, c["t"], hand, net, from_net)
        S[-1]["touch"] = touch(c, on, b)
        if S[-1]["touch"] == "unknown" and c is not first:      # عدلنا الوقت من مسار الكرة، والصوت كان جنب الوقت الأول
            S[-1]["touch"] = touch(first, on, b)
        if S[-1]["touch"] == "unknown":     # ممكن تكون انحناءة أو تهيئة. ما نطلع غلط من ضربة ما تأكدنا إنها صارت
            for q in S[-1]["checks"].values():
                if q["v"] != "unknown":
                    q |= dict(v="unknown", why="hit")
        S[-1]["basic"] = basic.look(person, S[-1], hand, net, view["fixed"], high)
        S[-1]["read"] = read(size, person, hand, net, S[-1], fly)
        S[-1]["choice"] = tactics.reach(tactics.decide(S[-1]["kind"], S[-1]["sure"], S[-1]["place"], S[-1]["checks"]), S[-1]["read"]["options"], S[-1]["kind"])
    seen = float(np.isfinite(person.kps[:, 0, 0]).mean()) if len(person.t) else 0.0
    G = measure.groups(dict(shots=S, shot=shot))
    shot = next(iter(G))
    out = dict(kind="clip", shot=shot, kinds={k: measure.summary(g) for k, g in G.items()}, net=net, hand=hand, size=list(size), duration=dur, fps=view["fps"], shots=S, summary=measure.summary(G[shot]), camera=view["checks"] + camera.player(person, size) + ([dict(key="height", ok=not high, value=eye)] if eye is not None else []),
               seen=round(seen, 2), mixed=round(mixed, 2), fixed=view["fixed"], cuts=cut["cuts"], repeats=[[round(k, 2), round(v, 2)] for k, v in again.items()], lost=lost + [[round(t, 2), round(t, 2)] for t in alien], others=max((len(b) for _, b, _ in D), default=1), seconds=round(time.time() - began, 1))
    files.write_json("clip.json", out)
    tick("خلصنا القياس", 1.0)
    return out


def touch(c: dict, sounds, ball: dict | None = None) -> str:
    """seen: اللاعب حددها، أو مسار الكرة تغيّر. missed: شفنا الكرة تكمل طريقها بدون ما يلمسها. heard: صوت ضربة جنبها. silent: المقطع بدون صوت. unknown: حركة يد بس."""
    if c["how"] in ("you", "ball"):
        return "seen"
    if ball and ball["v"] == "miss":        # ضربة صدق بس فاتته الكرة، فأغلاطها تنقال
        return "missed"
    if not len(sounds):         # مقطع بدون صوت: غياب الصوت ما يثبت شيء
        return "silent"
    return "heard" if min(abs(float(s) - c["t"]) for s in sounds) <= moment.NEAR_SOUND_S else "unknown"


def read(size: tuple, person: Person, hand: str, net: str, s: dict, f: dict) -> dict:
    """قراءة اللعبة قبل التنفيذ: f الكرة الجاية من flight، وبعدها حركتك، وش كان يمديك، والسبب. {flight, moves, options, cause}"""
    m = steps.moves(flight.Cam(Court.from_dict(s["place"]["court"]), size), person, hand, f, net == "down") if f["v"] == "ok" else dict(v="unknown", why=f["why"])
    o = options.options(f, m, hand)
    c = dict(v="unknown", why="hit") if s.get("touch") == "unknown" else cause.find(s["kind"], f, m, o, s["checks"])
    L = claims.build(f, m, o, c)
    o, c = claims.gate(o, c, L)
    return dict(flight=f, moves=m, options=o, cause=c, claims=L)


def coach(files: MatchFiles, profile: dict, context: dict, client=None, tick: Tick = lambda s, p: None, past: list[dict] | None = None) -> dict:
    """past: تقارير مقاطعه السابقة لنفس الضربة، عشان نقول وش تكرر."""
    A = files.read_json("clip.json")
    tick("نكتب تقرير ضربتك", 0.05)
    before = client.budget.spent if client else 0.0
    review, note = ai.review(files, A, profile, client)
    r = advise(A, profile, review, past or [])
    r |= dict(kind="clip", made=date.today().isoformat(), name=profile["name"], shot=A["shot"], kinds=list(measure.groups(A)), repeats=A.get("repeats") or [], lost=A.get("lost") or [], shots=A["shots"], camera=A["camera"], seconds=A["seconds"], seen=A["seen"], mixed=A["mixed"],
              ai=review is not None, note=note, cost=round(client.budget.spent - before, 4) if client else 0.0)
    tick("نجهز فيديو التصحيح", 0.4)
    r["film"] = show.make(files, A, r, lambda p: tick("نجهز فيديو التصحيح", 0.4 + 0.58 * p))
    files.write_json("report.json", r)
    tick("تقريرك جاهز", 1.0)
    return r
