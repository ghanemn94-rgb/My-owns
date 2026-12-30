"""كلام الكوتش وفيديوه: الأرقام من التقرير فقط، وتنقرأ صح، والفم يتبع الصوت."""

import ast
import builtins
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from padel import cli, clips, config, ingest, mouth, studio, talkvideo, voice
from padel.coach import demo, level, plan, talk
from padel.report import render
from padel.storage import MatchFiles
from padel.studio import tone as nabra
from padel.studio import worker


def report(**kw):
    P = dict(title="جهّز المضرب بدري", why="تكرر تأخر التجهيز 8 مرات. الكرة تجيك قريبة. وقتك في الخلف 29%.", fix="لف كتفك أول ما تعرف جهة الكرة", cue="لف بدري", drills=["shadow_prep"], evidence=[])
    x = dict(headline="شغلك على الشبكة زين", summary="", strengths=[dict(title="حضور عند الشبكة", text="تقضي هناك 38% من وقتك.", evidence=[])], priorities=[P])
    r = dict(name="سالم", text=x, level=level.official(dict(app_level=3.5)), clips=[dict(id="c01", kind="best", title="أ"), dict(id="c03", kind="mistake", title=P["title"])],
             plan=plan.build([P], dict(days_per_week=2), {}))
    return r | kw


@pytest.mark.parametrize("a, b", [
    ("38%", "ثمانية وثلاثين بالمية"), ("8 مرات", "ثمان مرات"), ("2 مرات", "مرتين"), ("25 مرة", "خمسة وعشرين مرة"), ("بين 3 و4.5", "بين ثلاثة وأربعة ونص"),
    ("3.0 – 4.0", "ثلاثة إلى أربعة"), ("4.05 م", "أربعة فاصلة صفر خمسة متر"), ("3 مجموعات", "ثلاث مجموعات"), ("4 من 7", "أربعة من سبعة"), ("89 م/د", "تسعة وثمانين متر بالدقيقة"),
    ("1:07", "دقيقة وسبع ثواني"), ("125°", "مية وخمسة وعشرين درجة"), ("1.10 × طولك", "واحد فاصلة واحد من طولك"), ("1,250", "ألف وميتين وخمسين"), ("«لوب»", "لوب")])
def test_numbers_are_said_in_words(a, b):
    assert talk.spoken(a) == b


KINDS = ["hello", "good", "problem", "fix", "cue", "drill", "level", "bye"]


def test_script_says_only_what_the_report_says():
    r = report()
    S = talk.script(r)
    known = set(re.findall(r"\d+(?:\.\d+)?", str(r)))
    assert [s["kind"] for s in S] == KINDS
    assert all(n in known or f"{float(n):.1f}" in known for s in S for n in re.findall(r"\d+(?:\.\d+)?", s["text"] + s["big"]))
    assert not re.search(r"\d", " ".join(s["say"] for s in S))
    assert sum(len(s["say"].split()) for s in S) <= talk.MAX_WORDS
    k = {s["kind"]: s for s in S}
    assert k["hello"]["text"] == "هلا سالم! شفت مباراتك،" and k["problem"]["big"] == "8 مرات" and k["problem"]["clip"] == "c03" and k["good"]["clip"] == "c01" and k["cue"]["big"] == "لف بدري!"
    assert "كوتش آلي" in (render.HERE / "talk.html").read_text(encoding="utf-8")      # ما يقولها بصوته، فلازم تبقى مكتوبة فوق طول الفيديو


def test_coach_says_what_the_analyst_wrote_for_him():
    T = dict(good="وشغلك عند الشبكة حلو. كمّل عليه.", problem="بس فيه شيء واحد أبيك تركز عليه: تتأخر في تجهيز المضرب.", why="صارت معك 8 مرات.", fix="المفروض لف كتفك على طول.")
    r = report()
    r["text"]["talk"] = T
    k = {s["kind"]: s for s in talk.script(r)}
    assert k["good"]["text"] == T["good"] and k["problem"]["text"] == f"{T['problem']} شف هنا، {T['why']}" and k["fix"]["text"] == T["fix"] and k["problem"]["big"] == "8 مرات"
    r["clips"] = []
    assert "شف هنا" not in talk.script(r)[2]["text"]        # ما يقول "شف" وما فيه شيء ينشاف
    r["text"]["talk"] = T | dict(fix="")                    # جزء ناقص: جملة جاهزة مكانه
    assert "لف كتفك أول ما تعرف جهة الكرة" in talk.script(r)[3]["text"]
    r["text"]["strengths"] = []
    assert talk.script(r)[1]["text"].startswith("فيه شيء واحد")


def test_reports_do_not_all_sound_the_same():
    say = {talk.script(report(name=n))[-1]["text"] for n in ("سالم", "فهد", "تركي", "ماجد", "راكان", "نواف", "بدر", "سعود")}
    assert len(say) == 3 and talk.script(report()) == talk.script(report())
    r = report()
    r["text"]["priorities"] = []
    assert "المشكلة" not in talk.script(r)[-1]["text"] and "تمرينك" not in talk.script(r)[-1]["text"]        # ما فيه مشكلة يرجع لها الكلام


def test_script_survives_thin_reports():
    r = report(level=dict(ok=True, low=3.0, high=4.5), clips=[], name="Sam <b>")
    r["text"] |= dict(headline="", strengths=[], priorities=[])
    S = talk.script(r)
    assert [s["kind"] for s in S] == ["hello", "drill", "bye"] and "Sam" not in S[0]["text"] and not S[0]["join"]
    r["plan"]["weeks"] = []
    assert [s["join"] for s in talk.script(r)] == [False, False]
    long = report()
    long["text"]["priorities"][0]["why"] = "جملة طويلة تشرح المشكلة بالتفصيل الممل. " * 40
    assert sum(len(s["say"].split()) for s in talk.script(long)) <= talk.MAX_WORDS


def tone(text: str) -> np.ndarray:
    """صوت وهمي: نغمة طولها على قد النص، وبنصها سكتة."""
    n = int(voice.RATE * max(0.5, 0.02 * len(text)))
    x = 0.4 * np.sin(2 * np.pi * 180 * np.arange(n) / voice.RATE)
    x[int(0.45 * n):int(0.6 * n)] = 0
    return x.astype(np.float32)


def test_mouth_follows_the_sound():
    x = np.concatenate([np.zeros(voice.RATE), tone("ا" * 100), np.zeros(voice.RATE)])
    n = int(len(x) / voice.RATE * talkvideo.FPS)
    o, w, p = map(np.array, talkvideo.lips(x, voice.RATE, n))
    f = talkvideo.FPS
    assert o[: f - 2].max() < 0.05 and o[f + 5: f + 18].min() > 0.5 and o[-f + 8:].max() < 0.05
    assert all(0 <= q <= 1 for q in o) and np.abs(w).max() <= 1 and 0 <= p.min() and p.max() <= 1


def test_captions_cover_the_speech_in_order():
    segs, x, _ = talkvideo.compose(talk.script(report()), tone)
    end = len(x) / voice.RATE
    assert segs[0]["t0"] == 0 and segs[-1]["t1"] == pytest.approx(end, abs=0.01)
    assert all(a["t1"] == b["t0"] for a, b in zip(segs, segs[1:]))
    assert [s["kind"] for s in segs] == KINDS
    L = [q for s in segs for q in s["lines"]]
    assert all(a["t0"] < a["t1"] <= b["t0"] + 0.01 for a, b in zip(L, L[1:])) and max(len(q["text"]) for q in L) <= 46


def test_a_number_stays_with_its_word_in_the_captions():
    L = [q["text"] for q in talkvideo.lines("شف هنا، تتأخر فيه، صارت معك 8 مرات، والكرة تجيك لاصقة في جسمك.", 0, 6)]
    assert any("8 مرات" in q for q in L) and " ".join(L).replace("،", "") == "شف هنا تتأخر فيه صارت معك 8 مرات والكرة تجيك لاصقة في جسمك"


def test_long_pauses_get_short_and_speech_stays():
    sr = voice.RATE
    s = lambda t: np.zeros(int(sr * t), np.float32)
    v = 0.4 * np.sin(2 * np.pi * 180 * np.arange(sr) / sr).astype(np.float32)
    y = talkvideo.tight(np.concatenate([s(0.5), v, s(0.9), v, s(0.15), v, s(0.6)]), sr)
    loud = (y[: len(y) // 441 * 441].reshape(-1, 441) ** 2).mean(1) > 0.001
    assert 3 * 0.98 < loud.sum() / 100 <= 3.02                                              # الكلام نفسه ما نقص
    assert len(y) / sr == pytest.approx(3 + talkvideo.REST + 0.15 + 0.12, abs=0.05)         # وبس السكتات الطويلة قصرت
    assert np.abs(np.diff(y)).max() < 0.05 and not talkvideo.tight(s(1), sr).any() and len(talkvideo.tight(s(0), sr)) == 0


def test_one_breath_is_one_recording():
    segs = talk.script(report())
    texts = []
    out, _, _ = talkvideo.compose(segs, lambda t: (texts.append(t), tone(t))[1])
    assert len(texts) == 4 and " ".join(texts) == " ".join(s["say"] for s in segs) and all(s["t1"] > s["t0"] for s in out)


@pytest.mark.skipif(not render.chromium(), reason="يحتاج متصفح")
def test_video_is_vertical_in_sync_and_keeps_your_clip(tmp_path):
    f = MatchFiles("local", "m1", tmp_path).ensure()
    f.path("clips").mkdir()
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=red:s=640x360:d=1.5:r=30", str(f.path("clips/c03.mp4"))], check=True)
    r = report()
    r["text"] |= dict(headline="", strengths=[])
    seen = []
    p = talkvideo.make(f, r, seen.append, say=lambda t: tone(t)[: voice.RATE // 2])
    i = ingest.probe(p)
    segs, x, _ = talkvideo.compose(talk.script(r), lambda t: tone(t)[: voice.RATE // 2])
    assert (i.width, i.height, i.has_audio) == (1080, 1920, True) and i.duration == pytest.approx(len(x) / voice.RATE, abs=0.1)
    assert f.has("coach.jpg") and seen[-1] == 1.0 and seen == sorted(seen) and not list(f.dir.glob("*.part.mp4"))
    s = next(s for s in segs if s["kind"] == "problem")
    X, Y, w, h = talkvideo.FILM
    on, off = (ingest.frame_at(p, t)[Y + h // 2, X + w // 2] for t in ((s["t0"] + s["t1"]) / 2, s["t0"] - 0.3))     # BGR
    assert on[2] > 200 and on[0] < 60 and off[2] < 150 and off[0] > off[2]      # قبله خلفية الكوتش البنفسجية، مو مقطعك


class Cast:
    """بدل الاستوديو: صوت نغمة، ووجه أخضر."""

    def say(self, texts, tick):
        self.texts = texts
        tick(1.0)
        return [tone(t)[: voice.RATE // 2][::2] for t in texts], voice.RATE // 2

    def face(self, x16, quiet, press, upto, out, tick):
        import cv2

        self.n, self.sec = (len(quiet), len(press), upto), len(x16) / 16000
        for i in range(upto):
            cv2.imwrite(str(out / f"{i:05d}.jpg"), np.full((64, 64, 3), (0, 255, 0), np.uint8))
        tick(1.0)
        return dict(crop=[142, 0, 740], size=64, head=[515, 75])


def test_real_coach_uses_the_studio_voice_and_face(tmp_path):
    f, c, seen = MatchFiles("local", "m1", tmp_path).ensure(), Cast(), []
    r = report(clips=[])
    r["text"] |= dict(headline="", strengths=[])
    p = talkvideo.make(f, r, seen.append, cast=c)
    i = ingest.probe(p)
    n = round(i.duration * talkvideo.FPS)
    assert len(c.texts) == len(set(c.texts)) and c.sec == pytest.approx(i.duration, abs=0.1)
    assert c.n[0] == c.n[1] and abs(c.n[0] - n) <= 1 and c.n[2] <= c.n[0] and seen == sorted(seen) and seen[-1] == 1.0
    b, g, red = ingest.frame_at(p, 1.0)[1100, 540]
    assert g > 180 and b < 90 and red < 90


def test_studio_files_fit_together():
    at = json.loads((studio.HERE / "face.json").read_text())
    assert (studio.HERE / at["photo"]).exists() and at["crop"][2] <= at["size"]
    z = np.load(studio.HERE / "voices.npz")
    assert set(z) == {f"{v}.{k}" for v in studio.VOICES if v not in studio.NAJDI for k in ("ref", "say", "text")} and set(studio.NAJDI.values()) < set(studio.VOICES) and studio.VOICE in studio.VOICES


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """استوديو وهمي: يسجل الشغلات اللي توصله، ويرد بنغمة. ومجلد بيانات فاضي."""
    jobs = []

    def work(j, tick=lambda p: None):
        jobs.append(j)
        if j["do"] == "learn":
            np.savez(j["out"], **{"me.ref": np.load(j["x"])[:10]})
        for i in range(len(j.get("texts", []))):
            np.save(f"{j['out']}/{i:03d}.npy", _voice(2.1))

    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(studio, "work", work)
    monkeypatch.delenv("PADEL_VOICE", raising=False)
    return jobs


def _voice(sec: float, up: float = 0.3) -> np.ndarray:
    return (up * np.sin(2 * np.pi * 180 * np.arange(int(48000 * sec)) / 48000)).astype(np.float32)


def test_coach_uses_your_voice_when_you_saved_one(desk, tmp_path, monkeypatch):
    x, rate = studio.say(["هلا"])
    assert (desk[-1]["voice"], Path(desk[-1]["file"])) == ("a", studio.HERE / "voices.npz") and rate == 48000
    assert len(x[0]) / rate == pytest.approx(2.1 / studio.PACE, abs=0.02)
    src = tmp_path / "me.wav"
    sf.write(src, np.concatenate([np.zeros(48000), _voice(4), np.zeros(96000), _voice(4)]), 48000)
    studio.learn(src, "هلا هلا")
    assert desk[-1]["text"] == "هلا هلا" and [f.name for f in (tmp_path / "data").iterdir()] == ["voice.npz"]
    studio.say(["هلا"])
    assert (desk[-1]["voice"], Path(desk[-1]["file"])) == ("me", tmp_path / "data/voice.npz")
    monkeypatch.setenv("PADEL_VOICE", "b")          # طلبت صوت مصنوع بالاسم
    studio.say(["هلا"])
    assert (desk[-1]["voice"], Path(desk[-1]["file"])) == ("b", studio.HERE / "voices.npz") and not desk[-1]["najdi"]
    studio.say(["هلا"], voice="f")                  # النجدي: صوت d ومعه تعديل اللهجة
    assert desk[-1]["voice"] == "d" and desk[-1]["najdi"]


@pytest.mark.parametrize("sound, why", [(_voice(2), "ثانية"), (_voice(70), "ثانية"), (np.zeros(48000 * 8), "سكوت"), (np.concatenate([_voice(1), np.zeros(48000 * 8)]), "سكوت"), (None, "ما فيه صوت")])
def test_bad_voice_recordings_are_refused_and_nothing_is_kept(desk, tmp_path, sound, why):
    src = tmp_path / "me.wav"
    src.write_bytes(b"not a sound") if sound is None else sf.write(src, sound, 48000)
    with pytest.raises(studio.StudioError, match=why):
        studio.learn(src)
    assert not desk and not studio.mine().exists()


def test_your_recording_is_cleaned_before_it_is_learned(tmp_path, monkeypatch):
    """النموذج يقلد التسجيل بضجته، فلازم ينظف أول."""
    np.save(tmp_path / "x.npy", _voice(3))
    seen = []
    fake = lambda name, **k: monkeypatch.setitem(sys.modules, name, SimpleNamespace(**k))
    fake("clean", clean=lambda home, x, rate, n: seen.append(("clean", home.name, len(x) / rate)) or (x[::2] * 0.5, rate // 2))
    fake("speak", HEAR=16000, RATE=48000, learn=lambda home, x, text: seen.append(("learn", len(x) / 16000, text)) or {"me.ref": x[:5]})
    fake("tone", even=nabra.even)
    worker.learn(dict(home=str(tmp_path), x=str(tmp_path / "x.npy"), text="هلا", out=str(tmp_path / "v.npz")))
    assert seen == [("clean", "clean", 3.0), ("learn", 3.0, "هلا")] and (tmp_path / "v.npz").exists()


def _hum(hz: float, sec: float = 2.0) -> np.ndarray:
    t = np.arange(int(48000 * sec)) / 48000
    return sum(0.2 / k * np.sin(2 * np.pi * hz * k * t) for k in range(1, 6)).astype(np.float32)


def test_paragraphs_keep_one_tone():
    """كل فقرة تتسجل لحالها: نختار الأقرب لبعض، وبعدها نقرب الباقي."""
    takes = [[(0.8, 132.0), (0.7, 150.0)], [(0.9, 131.0), (0.5, 112.0)], [(1.0, 133.0), (1.0, 170.0)]]
    assert nabra.choose(takes)[0] == [0, 0, 0]
    X = [_hum(130), _hum(134), _hum(131)]
    now = [nabra.pitch(x) for x in X]
    assert now == pytest.approx([130, 134, 131], abs=2)
    rates = nabra.bend(X)
    after = [p * r for p, r in zip(now, rates)]
    assert max(after) / min(after) < 1.012 and all(abs(r - 1) <= 0.045 + 1e-6 for r in rates)
    assert nabra.bend([_hum(100), _hum(160)])[1] >= 0.95                 # ما نمط الصوت أكثر من كذا


def test_quiet_between_sentences_is_steady():
    x = np.concatenate([_hum(130, 1), np.zeros(48000, np.float32), _hum(130, 1)])
    y = nabra.room(x, 48000)
    gap = y[50000:94000]
    level = lambda v: 20 * np.log10(np.sqrt(np.mean(v ** 2)))
    parts = [level(p) for p in np.split(gap, 4)]
    assert level(y[:48000]) - level(gap) >= 55 and max(parts) - min(parts) < 1


def test_studio_command_saves_your_voice(desk, tmp_path, monkeypatch, capsys):
    src = tmp_path / "me.wav"
    sf.write(src, _voice(8), 48000)
    monkeypatch.setattr(studio, "ready", lambda: True)
    monkeypatch.setattr(sys, "argv", ["padel", "studio", "--voice", str(src), "--text", "هلا"])
    cli.main()
    assert desk[-1]["text"] == "هلا" and studio.mine().exists() and "على جهازك بس" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["padel", "studio", "--voice", str(tmp_path / "no.wav")])
    with pytest.raises(SystemExit, match="ما لقينا الملف"):
        cli.main()


@pytest.mark.parametrize("name", ["clean", "face", "hear", "speak", "tone", "worker"])
def test_studio_code_has_no_missing_names(name):
    """ملفات الاستوديو تشتغل في بيئة ثانية وما نقدر نستوردها هنا، فنتأكد إن كل اسم فيها معرّف."""
    T = list(ast.walk(ast.parse((studio.HERE / f"{name}.py").read_text(encoding="utf-8"))))
    known = set(dir(builtins)) | {"__file__"} | {n.id for n in T if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} | {n.arg for n in T if isinstance(n, ast.arg)}
    known |= {n.name for n in T if isinstance(n, ast.FunctionDef | ast.ClassDef)} | {(a.asname or a.name).split(".")[0] for n in T if isinstance(n, ast.Import | ast.ImportFrom) for a in n.names}
    assert not {n.id for n in T if isinstance(n, ast.Name)} - known


def test_studio_reports_progress_errors_and_stops(tmp_path, monkeypatch):
    (tmp_path / "worker.py").write_text("import json, sys, time\nj = json.load(sys.stdin)\nprint(0.5, flush=True)\nif j['do'] == 'bad': raise SystemExit('النموذج ناقص')\nif j['do'] == 'long': time.sleep(60)\nprint(1.0)\n", encoding="utf-8")
    monkeypatch.setattr(studio, "HERE", tmp_path)
    monkeypatch.setattr(studio, "python", lambda: Path(sys.executable))
    seen = []
    studio.work(dict(do="ok"), seen.append)
    assert seen == [0.5, 1.0]
    with pytest.raises(studio.StudioError, match="النموذج ناقص"):
        studio.work(dict(do="bad"))

    def stop(p):
        raise KeyError

    t = time.time()
    with pytest.raises(KeyError):
        studio.work(dict(do="long"), stop)
    assert time.time() - t < 20


def test_cancel_stops_and_leaves_nothing(tmp_path):
    f = MatchFiles("local", "m1", tmp_path).ensure()

    def stop(p):
        raise KeyError

    with pytest.raises(KeyError):
        talkvideo.make(f, report(clips=[]), stop, say=tone)
    assert not list(f.dir.iterdir())


def fake_speech(text: str) -> tuple[np.ndarray, list]:
    """نرسم كلام من بصمات الحروف نفسها، فنعرف وقت كل حرف بالضبط: (خصائص، [(حرف، بداية، نهاية)])."""
    mu, _ = mouth.model()
    X, at, rng = [], [], np.random.default_rng(1)
    for u, skip, _ in mouth.units(text):
        if not skip:
            at.append((u, len(X)))
            X += [mu[u][k] for k in range(3) for _ in range(rng.integers(2, 5))]
    return np.array(X), at


def test_letters_land_on_their_sound():
    text = "جهز المضرب بدري وقف قدام الشبكة"
    X, at = fake_speech(text)
    U = mouth.units(text)
    seg = mouth.viterbi(mouth.score(X, U, *mouth.model()), U)
    got = [s for (_, skip, _), s in zip(U, seg) if not skip]
    assert len(got) == len(at) and np.median([abs(a - t) for (_, t), (a, _) in zip(at, got)]) <= 1
    assert all(a <= b for _, b in seg for a in [0]) and [s for s in seg if s[1]] == sorted(s for s in seg if s[1])


def test_mouth_shape_matches_the_letter():
    L = [("_", 0, .2, -1), ("ا", .2, .5, 0), ("ب", .5, .55, 0), ("ا", .55, .9, 0), ("و", .9, 1.2, 0), ("س", 1.2, 1.4, 0), ("ف", 1.4, 1.5, 0), ("_", 1.5, 2, -1)]
    n = 50
    S = mouth.shapes(L, ([0.8] * n, [0.0] * n), n, 25)
    at = lambda k, t: S[k][round((t - mouth.LEAD) * 25 - .5)]
    assert at("open", .35) > .6 > .3 > at("open", 1.75) and at("press", .525) == 1 and at("open", .525) == 0       # الباء تطبق الشفايف حتى وهي أقصر من لقطة ونص
    assert at("round", 1.05) > .9 and at("teeth", 1.3) > .9 and at("fv", 1.45) == 1 and at("press", .35) < .1
    assert set(mouth.SHAPE) >= set(mouth.model()[0]) and all(0 <= v <= 1 for v in sum(S.values(), []))


def analysis(kind="forehand", hand="right"):
    return dict(hand=hand, size=[640, 360], compare=[], rallies=[dict(id="r1", t0=0.0, t1=4.0, me=0, mate=1, shots=[dict(id="s1", t=2.0, kind=kind)])])


@pytest.mark.parametrize("title, drills, kind, want", [
    ("جهّز بدري", ["shadow_prep"], "backhand_volley", ("backhand_volley", "racket")), ("ارفعها", ["lob_pressure"], "forehand", ("lob", None)), ("اصبر", ["glass_wait"], "return", ("glass", "ball")),
    ("تقدموا", ["net_advance"], "forehand", ("advance", None)), ("لياقتك", ["intervals"], "forehand", None)])
def test_demo_shows_the_move_that_fixes_this_mistake(title, drills, kind, want, monkeypatch):
    monkeypatch.setattr(demo, "ready", lambda show: show)
    p = dict(title=title, drills=drills, evidence=["s1"])
    d = demo.pick(p, "s1", analysis(kind), None)
    assert (d and (d.get("move") or d.get("court"), (d.get("joint") or [None])[0])) == want


def test_moves_without_a_real_clip_are_written_not_drawn(monkeypatch):
    """ما نعرض إلا مقطع موجود وله علامات. غيره ينكتب الحل، ومقطع اليسار لحاله."""
    M, p = demo.moves(), dict(title="x", drills=["shadow_prep"], evidence=[])
    assert "CC BY" in M["source"] and (M["fps"], M["hit"]) == (demo.FPS, demo.HIT)
    assert {m for m in demo.MOVE.values() if m} <= set(demo.READY) and all(set(ok) <= set(demo.READY) for *_, ok in demo.BODY.values() if ok)
    for name in M["points"]:
        assert (demo.CLIPS / f"{name}.mp4").exists()
    monkeypatch.setattr(demo, "moves", lambda: M | dict(points={}))
    assert demo.pick(p, "s1", analysis(), None) is None
    monkeypatch.setattr(demo, "ready", lambda show: show)
    assert demo.name(demo.pick(p, "s1", analysis(hand="left"), None)) == "forehand-l"


def test_each_mistake_opens_a_real_lesson_for_the_same_stroke():
    """الغلط في الباكهاند يفتح شرح الباكهاند، وكل تمرين مكتوب في الشروحات موجود فعلًا."""
    L, D = plan.lessons(), plan.drills()
    assert all(re.fullmatch(r"[\w-]{11}", x["id"]) and x["what"] and x["by"] and set(x["drills"]) <= set(D) for x in L)
    p = lambda *d, ev=("s1",): dict(title="x", drills=list(d), evidence=list(ev))
    what = lambda *a, **k: (plan.lesson(*a, **k) or {}).get("what")
    assert what(p("shadow_prep"), analysis("backhand")) == "الباكهاند الصح" and what(p("shadow_prep"), analysis("forehand_volley")).startswith("فولي الفورهاند")
    assert what(p("shadow_prep"), analysis("return")) == what(p("shadow_prep", ev=()), analysis()) == "الفورهاند الصح"
    assert "اللوب" in what(p("lob_pressure"), analysis("backhand")) and what(p("intervals"), analysis()) is None
    assert plan.lesson(p("glass_wait"), analysis())["url"].startswith("https://www.youtube.com/watch?v=")


def test_logo_comes_before_everything_in_the_video():
    page = (render.HERE / "talk.html").read_text(encoding="utf-8")
    top = {k: int(re.search(rf"#{k}\{{[^}}]*top:(\d+)px", page)[1]) for k in ("top", "fly")}
    assert top["top"] + 60 <= top["fly"]


def test_your_clip_zooms_on_you_and_marks_the_spot(tmp_path):
    """لاعب أحمر يمشي يمين والمقطع يلحقه: يبقى وسط الصورة، والدائرة تطلع وقت الوقفة بس."""
    import cv2
    from padel.players import LOOK_DIM, Window
    from padel.tracks import I, KP, Tracks

    f = MatchFiles("local", "m1", tmp_path).ensure()
    f.path("rallies").mkdir()
    t = np.arange(0, 4, 0.04)
    x = 150 + 80 * t
    out = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "640x360", "-r", "25", "-i", "-", "-pix_fmt", "yuv420p", str(f.path("video.mp4"))], stdin=subprocess.PIPE)
    for q in x:
        im = np.zeros((360, 640, 3), np.uint8)
        cv2.rectangle(im, (int(q) - 12, 150), (int(q) + 12, 250), (0, 0, 255), -1)
        out.stdin.write(im.tobytes())
    out.stdin.close()
    assert out.wait() == 0
    K = np.full((len(t), 4, 17, 3), np.nan)
    K[:, 0, :, 0], K[:, 0, :, 1], K[:, 0, :, 2] = x[:, None], np.linspace(150, 250, len(KP)), 1
    h = np.full((len(t), 4), np.nan)
    h[:, 0] = 100
    Window(Tracks(t, K, np.full((len(t), 4, 2), np.nan), h), np.zeros(0), np.zeros((0, 4, LOOK_DIM))).save(f.path("rallies/r1.npz"))
    p = clips.focus(f, analysis(), "s1", tmp_path / "o.mp4", 6.0, (1000, 562), 0.0, ["knL"])
    assert ingest.probe(p).duration == pytest.approx(6.0, abs=0.05)
    F = [im for _, im in ingest.frames(p, 25)]
    red = [np.argwhere((im[..., 2] > 150) & (im[..., 1] < 90)) for im in F[::10]]
    assert all(abs(q[:, 1].mean() - 500) < 90 and np.ptp(q[:, 0]) > 200 for q in red)       # في الوسط ومقرّب
    plan = clips.replay(2.0, 2.0, 6.0)
    hold, move = next(i for i, (_, a) in enumerate(plan) if a == 1) + 8, 5
    y = lambda im: ((im[..., 1] > 170) & (im[..., 2] > 150) & (im[..., 0] < 140)).sum()
    assert y(F[hold]) > y(F[move]) + 800
    K[:, 0] = np.nan
    Window(Tracks(t, K, np.full((len(t), 4, 2), np.nan), h), np.zeros(0), np.zeros((0, 4, LOOK_DIM))).save(f.path("rallies/r1.npz"))
    with pytest.raises(LookupError):
        clips.focus(f, analysis(), "s1", tmp_path / "o2.mp4", 6.0, (1000, 562))
