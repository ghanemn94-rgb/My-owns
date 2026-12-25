"""كلام الكوتش وفيديوه: الأرقام من التقرير فقط، وتنقرأ صح، والفم يتبع الصوت."""

import re
import subprocess

import numpy as np
import pytest

from padel import ingest, talkvideo, voice
from padel.coach import plan, talk
from padel.report import render
from padel.storage import MatchFiles


def report(**kw):
    P = dict(title="جهّز المضرب بدري", why="تكرر تأخر التجهيز 8 مرات. الكرة تجيك قريبة. وقتك في الخلف 29%.", fix="لف كتفك أول ما تعرف جهة الكرة", cue="لف بدري", drills=["shadow_prep"], evidence=[])
    x = dict(headline="شغلك على الشبكة زين", summary="", strengths=[dict(title="حضور عند الشبكة", text="تقضي هناك 38% من وقتك.", evidence=[])], priorities=[P])
    r = dict(name="سالم", text=x, level=dict(ok=True, low=3.0, high=4.5), clips=[dict(id="c01", kind="best", title="أ"), dict(id="c03", kind="mistake", title=P["title"])],
             plan=plan.build([P], dict(days_per_week=2), {}))
    return r | kw


@pytest.mark.parametrize("a, b", [
    ("38%", "ثمانية وثلاثين بالمية"), ("8 مرات", "ثمان مرات"), ("2 مرات", "مرتين"), ("25 مرة", "خمسة وعشرين مرة"), ("بين 3 و4.5", "بين ثلاثة وأربعة ونص"),
    ("3.0 – 4.0", "ثلاثة إلى أربعة"), ("4.05 م", "أربعة فاصلة صفر خمسة متر"), ("3 مجموعات", "ثلاث مجموعات"), ("4 من 7", "أربعة من سبعة"), ("89 م/د", "تسعة وثمانين متر بالدقيقة"),
    ("1:07", "دقيقة وسبع ثواني"), ("125°", "مية وخمسة وعشرين درجة"), ("1.10 × طولك", "واحد فاصلة واحد من طولك"), ("1,250", "ألف وميتين وخمسين"), ("«لوب»", "لوب")])
def test_numbers_are_said_in_words(a, b):
    assert talk.spoken(a) == b


def test_script_says_only_what_the_report_says():
    r = report()
    S = talk.script(r)
    known = set(re.findall(r"\d+(?:\.\d+)?", str(r)))
    assert [s["kind"] for s in S] == ["hello", "headline", "level", "good", "problem", "fix", "cue", "drill", "bye"]
    assert all(n in known or f"{float(n):.1f}" in known for s in S for n in re.findall(r"\d+(?:\.\d+)?", s["text"] + s["big"]))
    assert not re.search(r"\d", " ".join(s["say"] for s in S))
    assert sum(len(s["say"].split()) for s in S) <= talk.MAX_WORDS
    k = {s["kind"]: s for s in S}
    assert "آلي" in k["hello"]["text"] and k["problem"]["big"] == "8 مرات" and k["problem"]["clip"] == "c03" and k["good"]["clip"] == "c01" and k["cue"]["big"] == "لف بدري!"


def test_script_survives_thin_reports():
    r = report(level=dict(ok=False, why="ما فيه محلل"), clips=[], name="Sam <b>")
    r["text"] |= dict(headline="", strengths=[], priorities=[])
    S = talk.script(r)
    assert [s["kind"] for s in S] == ["hello", "drill", "bye"] and "Sam" not in S[0]["text"]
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
    segs, x = talkvideo.compose(talk.script(report()), tone)
    end = len(x) / voice.RATE
    assert segs[0]["t0"] == 0 and segs[-1]["t1"] == pytest.approx(end, abs=0.01)
    assert all(a["t1"] == b["t0"] for a, b in zip(segs, segs[1:]))
    L = [q for s in segs for q in s["lines"]]
    assert all(a["t0"] < a["t1"] <= b["t0"] + 0.01 for a, b in zip(L, L[1:])) and max(len(q["text"]) for q in L) <= 46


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
    segs, x = talkvideo.compose(talk.script(r), lambda t: tone(t)[: voice.RATE // 2])
    assert (i.width, i.height, i.has_audio) == (1080, 1920, True) and i.duration == pytest.approx(len(x) / voice.RATE, abs=0.1)
    assert f.has("coach.jpg") and seen[-1] == 1.0 and seen == sorted(seen) and not list(f.dir.glob("*.part.mp4"))
    s = next(s for s in segs if s["kind"] == "problem")
    X, Y, w, h = talkvideo.FILM
    on, off = (ingest.frame_at(p, t)[Y + h // 2, X + w // 2] for t in ((s["t0"] + s["t1"]) / 2, s["t0"] - 0.3))     # BGR
    assert on[2] > 200 and on[0] < 60 and off[2] < 150 and off[0] > off[2]      # قبله خلفية الكوتش البنفسجية، مو مقطعك


def test_cancel_stops_and_leaves_nothing(tmp_path):
    f = MatchFiles("local", "m1", tmp_path).ensure()

    def stop(p):
        raise KeyError

    with pytest.raises(KeyError):
        talkvideo.make(f, report(clips=[]), stop, say=tone)
    assert not list(f.dir.iterdir())
