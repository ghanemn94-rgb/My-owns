"""اختيار الضربة: ملعب ولاعبين مصنوعين بأماكن نعرفها. مو مقاطع حقيقية."""

from __future__ import annotations

import numpy as np
import pytest

from padel import knowledge as K
from padel.clip import board, place, tactics, words
from padel.clip.advice import areas
from padel.clip.follow import Person
from padel.court import Court
from padel.tracks import I

RIVALS = [[3.0, 4.5], [7.0, 4.5]]


def spot(y, late=0.0, mate=(7.0, 13.0), rivals=RIVALS):
    return dict(v="ok", why="", hit=[3.0, y], now=[3.0, y - late], back=late, late=late, mate=list(mate) if mate else None, rivals=rivals)


@pytest.mark.parametrize("kind,y,late,v,best", [
    ("smash", 12.5, 0.0, "same", "smash"), ("bandeja", 12.5, 0.0, "other", "smash"), ("smash", 15.8, 0.0, "risky", "bandeja"), ("bandeja", 15.8, 0.0, "same", "bandeja"), ("vibora", 15.8, 0.0, "same", "bandeja"),
    ("smash", 15.8, 1.0, "risky", "slow"), ("smash", 18.5, 0.0, "risky", "leave"), ("bandeja", 18.5, 0.0, "other", "leave"), ("smash", 14.3, 0.0, "depends", "bandeja")])
def test_choice_follows_place_and_movement(kind, y, late, v, best):
    c = tactics.decide(kind, True, spot(y, late), {})
    assert (c["v"], c["best"]["key"]) == (v, best)
    assert "lob" in c["missing"] and "score" in c["missing"]        # دايم نقول وش ما نعرفه


def test_every_option_is_in_the_guide_and_has_words_in_both_languages():
    ids = {o["id"]: s["id"] for k in ("smash", "bandeja") for s in K.scenarios(k) for o in s["options"]}
    for k, (kind, i) in tactics.PICK.items():
        assert i in ids and set(words.PLAY[k]) == {"ar", "en"} and kind in words.AFTER
    assert {p[0] for p in tactics.PLAN.values()} <= set(ids.values())


def test_choice_and_technique_are_judged_apart():
    shot = lambda kind, y, tech: dict(kind=kind, checks=dict(late_racket=dict(v=tech)), choice=tactics.decide(kind, True, spot(y), {}))
    a, b = areas(dict(shots=[shot("smash", 15.8, "ok")])), areas(dict(shots=[shot("bandeja", 15.8, "issue")]))
    assert (a["technique"]["v"], a["decision"]["v"]) == ("clean", "risky")          # تنفيذ سليم واختيار أخطر
    assert (b["technique"]["v"], b["decision"]["v"]) == ("issue", "fits")           # والعكس


def test_the_result_after_the_shot_does_not_change_the_choice():
    c = [tactics.decide("smash", True, spot(15.8), dict(missed_ball=dict(v=v), no_recovery=dict(v=v))) for v in ("ok", "issue")]
    assert c[0] == c[1]


def test_unknown_place_gives_no_choice_and_missing_people_are_admitted():
    for p, why in ((None, "court"), (dict(v="unknown", why="camera"), "camera"), (dict(v="unknown", why="feet"), "feet")):
        c = tactics.decide("smash", True, p, {})
        assert c["v"] == "unknown" and c["why"] == why and why in words.NO_PLACE and not board.stops(dict(kind="smash", choice=c, t=2.0), "ar")
    assert tactics.decide("volley", True, spot(12.5), {})["why"] == "kind"
    c = tactics.decide("smash", True, spot(12.5, mate=None, rivals=RIVALS[:1]), {})
    assert {"mate", "rivals"} <= set(c["missing"]) and tactics.rivals_are(c["rivals"]) is None and "الخصمين" not in words.situation(c, "ar")


def test_film_marks_drawings_as_drawings_and_promises_nothing():
    for y in (12.5, 14.3, 15.8, 18.5):
        for g in ("ar", "en"):
            S = board.stops(dict(kind="smash", choice=tactics.decide("smash", True, spot(y), {}), t=2.0), g)
            assert [x["show"] for x in S][:3] == ["who", "yours", "best"] and all(x["t"] < 2.0 and x["body"] for x in S)
            txt = " ".join(x["head"] + x["body"] + x["say"] for x in S)
            assert "%" not in txt and "٪" not in txt
            assert g == "ar" or not any("ء" <= ch <= "ي" for ch in txt)
            assert g == "en" or not any(ch.isdigit() for ch in txt)       # خط الفيديو العربي ما فيه أرقام


def _court():
    """كاميرا مرفوعة ورا الملعب."""
    from padel.court import L, W
    import cv2
    m = np.array([[0, 0], [W, 0], [W, L], [0, L]], np.float32)
    px = np.array([[480, 200], [800, 200], [1180, 700], [100, 700]], np.float32)
    return Court(cv2.getPerspectiveTransform(px, m).astype(float), 0.0, (640, 360), 640)


def _person(c, path, t):
    kps = np.zeros((len(t), 17, 3), np.float32)
    f = c.to_px(path)
    for n, (dx, up) in dict(left_shoulder=(-15, 130), right_shoulder=(15, 130), left_hip=(-10, 80), right_hip=(10, 80), left_knee=(-10, 40), right_knee=(10, 40), left_ankle=(-10, 5), right_ankle=(10, 5)).items():
        kps[:, I[n]] = np.c_[f[:, 0] + dx, f[:, 1] - up, np.full(len(t), 0.9)]
    return Person(t, kps)


@pytest.mark.parametrize("net", ["up", "down"])
def test_positions_come_back_in_metres_from_both_ends(net):
    c, t = _court(), np.arange(0, 3, 1 / 15)
    at = (lambda q: q) if net == "up" else (lambda q: np.array([10, 20]) - q)
    mine = np.c_[np.full(len(t), 4.0), np.interp(t, [1, 2], [13.5, 15.5])]
    box = lambda q: (lambda f: [f[0] - 20, f[1] - 150, f[0] + 20, f[1]])(c.to_px(at(np.array(q, float)))[0])
    D = [(s, np.array([box(m), box((7, 14)), box((3, 4)), box((7, 4.5))]), None) for s, m in zip(t, mine)]
    r = place.where(c, D, t, np.array([d[1][0] for d in D]), _person(c, at(mine), t), 2.0, net)
    assert r["v"] == "ok" and np.hypot(r["hit"][0] - 4, r["hit"][1] - 15.3) < 0.6 and r["late"] > 0.3
    assert np.hypot(r["mate"][0] - 7, r["mate"][1] - 14) < 0.3 and len(r["rivals"]) == 2 and all(q[1] < 10 for q in r["rivals"])
    assert place.where(c, D, t, np.array([d[1][0] for d in D]), _person(c, at(mine), t), 2.0, "left")["why"] == "side"


def test_no_court_in_the_picture_means_no_place():
    im = np.full((360, 640, 3), 90, np.uint8)
    im[100:200, 50:300] = 160
    assert place.find(im)[0] is None
