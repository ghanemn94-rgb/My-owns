"""الإنجليزي: كل جملة ثابتة يعرضها التقرير لها ترجمة، والجملة ما تطلع نصين."""

import re

import pytest

from padel import benchmark, quality
from padel.coach import level, plan, talk
from padel.coach.schema import BETTERS, CAUSES
from padel.court import POINT_LABELS
from padel.lang import DRILLS, LANG, deep, english, num
from padel.metrics import METRICS, PHRASES
from padel.profile import MATCH_QUESTIONS
from padel.report import render
from padel.shots import LABELS
from padel.view import GRADES
from web import app as webapp

AR = re.compile("[ء-ي]")


def texts(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from texts(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from texts(v)


def test_every_fixed_sentence_has_english():
    lessons = [plan.lesson(dict(drills=[d], evidence=[]), dict(rallies=[])) for d in plan.drills()]
    drills = [{k: d[k] for k in ("name", "how", "dose", "check")} for d in plan.drills().values()]
    studies = [s["text"] for s in benchmark.studies()]
    src = [METRICS, PHRASES, LABELS, GRADES, CAUSES, BETTERS, POINT_LABELS, webapp.KIND_CHOICES, webapp.OUTCOMES, MATCH_QUESTIONS, level.SKILLS, level.ADD["ar"], plan.WARMUP, [w[0] for w in plan.WEEKS],
           drills, lessons, studies, benchmark.pro()["source"], [v for v in vars(quality).values() if isinstance(v, dict)], [v[0] for v in render.SKILLS.values()]]
    missing = {s for s in texts(src) if AR.search(s) and (english(s) is None or AR.search(english(s)))}
    assert not missing, missing
    assert set(DRILLS) == set(plan.drills())


def test_sentences_with_numbers_and_unknown_text():
    assert english("نسبة وقت اللعب وأنت أقرب من 4 متر للشبكة. رقمك 18%، هدفك الجاي 26%، والمحترف في جهتك 42%.") == "Share of play when you were closer than 4 m to the net. You: 18%. Your next goal: 26%. A pro on your side: 42%."
    assert english("كان الأفضل لوب") == "Better: Lob" and english("3 من 20 نقطة ما قدرنا نتأكد كيف انتهت.") == "We could not confirm how 3 of 20 points ended."
    assert english("كلام كتبه المحلل") is None and english("كان الأفضل كلام غريب") is None        # ما نترجم نص الجملة ونترك نصها
    k = LANG.set("en")
    try:
        r = {"a": ["لوب", 3, None], "name": "سالم"}
        assert deep(r) == {"a": ["Lob", 3, None], "name": "سالم"} and r["a"][0] == "لوب"
        assert num(1, "point") == "1 point" and num(3, "person") == "3 people" and render.day("2026-12-24") == "24 Dec 2026"
    finally:
        LANG.reset(k)
    assert render.day("2026-12-24") == "24 ديسمبر 2026"


@pytest.mark.parametrize("said", [True, False])
def test_coach_voice_stays_arabic_when_the_report_is_english(said):
    T = dict(good="وشغلك عند الشبكة حلو.", problem="بس تتأخر في التجهيز.", why="", fix="لف كتفك بدري.") if said else {}
    r = dict(name="Sam", lang="en", level=None, clips=[], plan=dict(weeks=[]), text=dict(headline="Prepare early", talk=T, strengths=[dict(title="Net play", text="Good net play.")], priorities=[dict(title="Late racket", why="It was late.", fix="Turn early", cue="Turn")]))
    S = talk.script(r)
    assert not re.search("[A-Za-z]", " ".join(s["say"] + s["sub"] + s.get("note", "") for s in S)) and ("problem" in {s["kind"] for s in S}) == said
