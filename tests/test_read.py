"""قراءة اللعبة: مسار الكرة، والحركة، والخيارات، والسبب. ملعب وكاميرا وكرة مصنوعة بأرقام نعرفها، مو مقاطع حقيقية."""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from padel.clip import advice, ai, cause, claims, flight, hunt, kind, moment, options, steps, tactics, words
from padel.clip.follow import Person
from padel.court import Court
from padel.db import DB
from padel.tracks import I

SIZE = (1280, 720)


def look(P):
    """كاميرا ورا الملعب على ارتفاع 3.5 متر، نعرف كل أرقامها."""
    P = np.atleast_2d(np.asarray(P, float))
    a, eye = np.radians(12), np.array([5.0, -2.5, 3.5])
    R = np.array([[1, 0, 0], [0, -np.sin(a), -np.cos(a)], [0, np.cos(a), -np.sin(a)]])
    q = (P * [1, -1, 1] + [0, 20, 0] - eye) @ R.T
    return q[:, :2] / q[:, 2:] * 1000 + [640, 360]


@pytest.fixture(scope="module")
def court():
    m = np.array([[0, 3.05], [10, 3.05], [0, 10], [10, 10], [0, 16.95], [10, 16.95]], float)
    H, _ = cv2.findHomography(look(np.c_[m, np.zeros(6)]), m)
    c = Court(H, 0.0, (640.0, 360.0), 640.0)
    assert np.abs(c.to_m(look([[3, 14, 0]])) - [3, 14]).max() < 0.05
    return c


def walk(t, X, up_from, lean=0.0, wide=0.35, hand_low=0.95, tall=1.75):
    """جسم مصنوع: X مكان الرجول لكل وقت، وup_from متى ترتفع يد المضرب."""
    K = np.zeros((len(t), 17, 3))
    K[..., 2] = 0.9
    for i, (s, (x, y)) in enumerate(zip(t, X)):
        L = np.array([[0, 0.92, 0], [0, 0.93, -0.03], [0, 0.93, 0.03], [0, 0.92, -0.05], [0, 0.92, 0.05], [0, 0.8, -0.12], [0, 0.8, 0.12], [0, 0.65, -0.15], [0, 0.65, 0.15], [0, 0.55, -0.1], [0, 0.55, 0.1],
                      [0, 0.52, -0.09], [0, 0.52, 0.09], [0, 0.28, -0.09], [0, 0.28, 0.09], [0, 0, -wide / 2 / tall], [0, 0, wide / 2 / tall]])
        if s >= up_from:
            L[10, 1] = 1.05
        L[:11, 2] += np.tan(np.radians(lean)) * np.maximum(L[:11, 1] - 0.52, 0) * (s > t[-1] - 0.9)
        K[i, :, :2] = look(np.c_[x + L[:, 2] * tall, np.full(17, y), np.maximum(L[:, 1] * tall, 0.09)])
    return Person(t, K)


T = np.arange(0.0, 3.0, 1 / 25)
STAND = lambda t: np.tile([3.4, 14.8], (len(t), 1))


def ball(q, t0=1.0, t1=4.0):
    s = np.arange(t0, t1, 0.02)
    X = flight.fly(np.array(q, float), t0, s)
    k = np.where(X[:, 2] < 0.03)[0]
    n = int(k[0]) + 1 if len(k) else len(s)
    return dict(v="ok", why="", t0=t0, path=[[float(a), *map(float, b)] for a, b in zip(s[:n], X[:n])], land=[float(s[n - 1]), *map(float, X[n - 1])] if len(k) else None, wall=bool((X[:n, 1] > 20).any()))


def struck(f, t):
    p = min(f["path"], key=lambda p: abs(p[0] - t))
    return f | dict(t=t, have=round(t - f["t0"], 2), hit=p[1:])


def test_camera_and_ball_are_recovered_from_a_drawn_video(tmp_path, court):
    """كرة نعرف مسارها، مرسومة على فيديو. لازم يرجع وقت ضربة الخصم ومكانها وارتفاعها."""
    q, t0, t = [2.0, 2.2, 1.3, 0.4, 13.5, 5.2], 1.2, 2.12
    v = cv2.VideoWriter(str(tmp_path / "v.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 25, SIZE)
    path = []
    for i in range(65):
        s, im = i / 25, np.full((720, 1280, 3), (150, 90, 40), np.uint8)
        X = flight.fly(np.array(q), t0, np.array([s]))[0] if s >= t0 else np.array([2.0 - 0.8 * (t0 - s), 2.2, 1.3 - 2.0 * (t0 - s)])
        if s <= t and s > 0.8:
            u = look(X)[0]
            cv2.circle(im, (int(u[0] * 16), int(u[1] * 16)), 5 * 16, (60, 255, 220), -1, cv2.LINE_AA, 4)
            path += [[s, *u]] if s > t - 0.5 else []
        v.write(im)
    v.release()
    p = walk(T, STAND(T) + [2.5, 0], 9)
    f = flight.incoming(tmp_path / "v.mp4", court, SIZE, p, t, path, [[2.2, 2.0], [7.0, 3.0]])
    want = flight.fly(np.array(q), t0, np.array([t]))[0]
    assert f["v"] == "ok" and abs(f["t0"] - t0) < 0.09 and np.abs(np.array(f["hit"]) - want).max() < 0.35 and abs(f["hit"][2] - want[2]) < 0.1
    # ما فيه خصم عند بداية المسار، أو الكرة بانت لحظة بس: ما ندري
    assert flight.incoming(tmp_path / "v.mp4", court, SIZE, p, t, path, [[8.5, 8.0]])["v"] == "unknown"
    assert flight.incoming(tmp_path / "v.mp4", court, SIZE, p, t, path[-4:], [[2.2, 2.0]])["why"] == "ball"


def _pale(tmp_path, q=None, t0=1.2, t=2.12, seed=0, at=None, far=75):
    """كرة بعيدة باهتة، ومعها كل لقطة نقاط صفراء عشوائية. q=None: النقاط بس، وما فيه كرة."""
    v, rng = cv2.VideoWriter(str(tmp_path / "p.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 30, SIZE), np.random.default_rng(seed)
    for i in range(far):
        s, im = i / 30, np.full((720, 1280, 3), (150, 90, 40), np.uint8)
        for x, y in rng.uniform([200, 60], [1080, 650], (15, 2)):
            cv2.circle(im, (int(x), int(y)), 3, (150, 190, 180), -1, cv2.LINE_AA)
        if q is not None and t0 <= s <= t:
            u = look((at or (lambda s: flight.fly(np.array(q), t0, np.array([s]))[0]))(s))[0]
            cv2.circle(im, (int(u[0] * 16), int(u[1] * 16)), 4 * 16, (165, 200, 185), -1, cv2.LINE_AA, 4)
        v.write(im)
    v.release()
    return tmp_path / "p.mp4"


def test_pale_ball_is_followed_without_any_seed(tmp_path, court):
    q, t = [2.0, 2.2, 1.3, 0.4, 13.5, 5.2], 2.12
    f = flight.incoming(_pale(tmp_path, q), court, SIZE, walk(T, STAND(T) + [2.5, 0], 9), t, [], [[2.2, 2.0], [7.0, 3.0]], me=[3.2, 14.6])
    want = flight.fly(np.array(q), 1.2, np.array([f["t"]]))[0]
    assert f["v"] == "ok" and abs(f["t"] - t) < 0.06 and f["seen"] >= 18 and not f["bounced"] and abs(f["t0"] - 1.2) < 0.1 and np.abs(np.array(f["hit"]) - want).max() < 0.4


def test_ball_that_bounced_first_is_followed_and_called_ground(tmp_path, court):
    """كرة تنزل الأرض قدامك وبعدها توصلك. نفس المسار مرسوم، ونعرف وين نزلت."""
    y = np.array([3.0, 13.0, 1.9, 0.3, 11.0, -5.5, 0.2, 7.0, 4.0, 0.0])
    at = lambda s: hunt._two(y, np.array([s]))[0]
    t0 = next(s for s in np.arange(0.8, 1.9, 0.01) if at(s)[1] > 2.6)
    t = next(s for s in np.arange(1.95, 3, 0.01) if at(s)[1] > 16.0)
    f = flight.incoming(_pale(tmp_path, 1, t0, t, at=at, far=90), court, SIZE, walk(np.arange(0, 3.4, 1 / 25), np.tile([5.9, 15.0], (85, 1)), 9), t, [], [[at(t0)[0], 2.6], [7.0, 3.0]], me=[3.4, 16.2])
    assert f["v"] == "ok" and f["bounced"] and np.hypot(f["land"][1] - 3, f["land"][2] - 13) < 0.3 and abs(f["land"][0] - 1.9) < 0.05 and abs(f["t"] - t) < 0.12
    assert f["path"][-1][0] <= f["land"][0] < f["rise"][0][0] + 0.01 and options.physics.floor(f) == ((f["keeps"][0],), (f["keeps"][1],))
    p = _swung(np.arange(0, 3, 1 / 30), STAND(np.arange(0, 3, 1 / 30)), 1.5)
    who = lambda b: kind.name(p, 1.5, "right", "up", None, True, bounced=b)
    assert [(who(b)["kind"], who(b)["sure"]) for b in (True, False)] == [("ground", True), ("volley", True)] and not who(None)["sure"]


def test_lob_that_leaves_the_picture_is_followed(tmp_path, court):
    """لوب يطلع فوق الصورة ويرجع: ما تبان منه إلا البداية والنهاية."""
    q, t = [2.0, 2.5, 1.0, 0.6, 7.0, 10.6], 3.0
    X = flight.fly(np.array(q), 1.0, s := np.arange(1.0, t, 1 / 30))
    out = (look(X)[:, 1] < 0).mean()
    assert out > 0.3
    f = flight.incoming(_pale(tmp_path, q, 1.0, t, far=100), court, SIZE, walk(np.arange(0, 3.4, 1 / 25), np.tile([5.9, 14.0], (85, 1)), 9), t, [], [[2.2, 2.3], [7.0, 3.0]], me=[float(X[-1, 0]), float(X[-1, 1]) + 0.4])
    assert f["v"] == "ok" and not f["bounced"] and abs(f["apex"][3] - X[:, 2].max()) < 0.4 and np.abs(np.array(f["hit"]) - X[-1]).max() < 0.5


def test_faint_swings_are_only_asked_about_when_far_from_known_hits():
    t = np.arange(0, 6, 1 / 30)
    p = _swung(t, np.tile([3.4, 14.8], (len(t), 1)), 3.0)
    k = moment.faint(p, "right", [], 0.5, 5.5)
    assert k and abs(k[0] - 3.0) < 0.2 and not moment.faint(p, "right", [3.5], 0.5, 5.5)


@pytest.mark.parametrize("seed", range(3))
def test_random_yellow_dots_are_not_a_ball(tmp_path, court, seed):
    f = flight.incoming(_pale(tmp_path, seed=seed), court, SIZE, walk(T, STAND(T) + [2.5, 0], 9), 2.12, [], [[2.2, 2.0], [7.0, 3.0]], me=[3.2, 14.6])
    assert f == dict(v="unknown", why="ball")


def _swung(t, X, hit, y=0.6):
    """walk، ومعها يد تضرب عند hit تحت الكتف."""
    p = walk(t, X, 99)
    k = p.kps.copy()
    w = np.interp(t, [hit - 0.15, hit, hit + 0.15], [-0.45, 0.45, 0.3])
    tall = (k[:, 15, 1] - k[:, 0, 1]) / 0.92
    k[:, I["right_wrist"], 0] = k[:, 0, 0] + w * tall
    k[:, I["right_wrist"], 1] = k[:, 15, 1] - y * tall
    return Person(t, k)


def test_serve_needs_standing_before_and_going_in_after():
    t = np.arange(0, 6, 1 / 30)
    y = lambda *v: np.c_[np.full(len(t), 6.5), np.interp(t, *v)]
    serve = _swung(t, y([3.1, 4.8], [17.3, 13.0]), 3.0)
    assert [round(x, 1) for x in kind.serves(serve, "right", "up")] == [3.0]
    assert kind.name(serve, 3.0, "right", "up", True, True)["kind"] == "serve" and not kind.name(serve, 3.0, "right", "up", True, True)["sure"]
    for other in (y([0, 6], [17.3, 17.3]), y([1.5, 4.8], [17.3, 11.0])):        # بقى مكانه، أو كان يمشي قبل الضربة
        assert not kind.serves(_swung(t, other, 3.0), "right", "up")


def test_shoulder_high_return_is_not_an_overhead_and_missing_joints_are_not_guessed():
    t = np.arange(0, 4, 1 / 30)
    p = _swung(t, np.tile([6.5, 16.0], (len(t), 1)), 2.0, 0.84)
    assert kind.high_return(p, 2.0, "right", "up")[0]["key"] == "shoulder_high"
    k = p.kps.copy()
    k[:, I["nose"], :2] = np.nan
    assert kind.high_return(Person(t, k), 2.0, "right", "up") == []


def cam(court):
    return flight.Cam(court, SIZE)


LEFT = [2.0, 2.0, 1.3, 0.35, 13.5, 5.2]           # تجي على يسار لاعب واقف عند 3.4، بارتفاع راسه


def test_still_and_early_player_has_no_movement_cause(court):
    f = struck(ball(LEFT), 1.92)
    m = steps.moves(cam(court), walk(T, STAND(T), 1.2), "right", f)
    assert (m["v"], m["stop"], m["late"]) == ("ok", "yes", "no") and 1.6 < m["tall"] < 1.9
    assert "no_stop" not in [x["key"] for x in cause.find("volley", f, m, options.options(f, m, "right"), {})["found"]]


def runner(f, stop_at, up, lean=-25.0, wide=1.1):
    X = np.array([[4.6 - 2.0 * min(max(s - 0.4, 0), stop_at - 0.4), 16.0 - 1.3 * min(max(s - 0.4, 0), stop_at - 0.4)] for s in T])
    return walk(T[T <= f["t"] + 0.5], X[T <= f["t"] + 0.5], up, lean, wide)


def test_running_through_the_hit_is_found_and_shoulders_are_not_blamed(court):
    f = struck(ball(LEFT), 1.92)
    m = steps.moves(cam(court), runner(f, 1.7, 1.6), "right", f)
    o = options.options(f, m, "right")
    bad = dict(v="issue", phase="prep")
    c = cause.find("smash", f, m, o, dict(not_side_on=bad, chest_open=bad))
    assert m["stop"] == "no" and m["late"] == "yes"
    assert c["first"] == "no_stop" and c["shoulders"] == "no" and {"not_side_on", "chest_open"} <= set(c["after"]) and c["maybe"]


def test_early_and_faster_are_different_answers():
    m = dict(v="ok", why="", stop="no", late="yes", speed=2.4, up=1.6, wide=0.6, planted=1.7, lean=-25, foot=-0.2, tall=1.7, start=[3.4, 14.8])
    f = struck(ball(LEFT), 1.92)
    near = cause.find("smash", f, m, options.options(f, m, "right"), {})
    assert near["faster"] == "no" and near["earlier"] == "yes"
    far = m | dict(start=[5.0, 15.5])
    o = options.options(f, far, "right")
    assert cause.find("smash", f, far, o, {})["faster"] in ("yes", "cannot") and o["all"]["overhead"]["ease"] != "easy"


BASE = dict(v="ok", why="", stop="yes", late="no", speed=0.1, up=1.2, wide=0.3, planted=None, lean=2, foot=0.1, tall=1.75)


@pytest.mark.parametrize("q,start,best", [
    ([3.3, 4.5, 1.2, 0.0, 7.6, 9.0], [3.2, 14.6], "overhead"),        # لوب عالي ينزل قدامك وعلى يمينك: خلك على ضربتك
    (LEFT, [3.4, 14.8], "high_bh"),                                      # على يسارك وبارتفاع راسك: غيّر الضربة
    ([3.0, 2.0, 1.2, 0.0, 24.0, 6.5], [6.5, 13.0], "bounce")])           # بتضرب الزجاج بدون ما تنزل: خلها
def test_options_follow_the_ball_and_the_time(q, start, best):
    f = struck(ball(q), 1.9)
    o = options.options(f, BASE | dict(start=start), "right")
    assert o["best"] == best, {k: (v["ease"], v.get("speed")) for k, v in o["all"].items()}
    for k in ("best", "alt", "risk"):
        assert o[k] is None or o["all"][o[k]]["ease"] in ("easy", "hurry")          # ما نقترح شيء ما يمديك
    assert not any("%" in str(v) or "chance" in str(v) for v in o.values())


def test_left_hander_is_the_mirror():
    f = struck(ball(LEFT), 1.92)
    m = BASE | dict(start=[3.4, 14.8])
    assert options.options(f, m, "right")["all"]["high_bh"]["speed"] == options.options(f, m, "left")["all"]["high_fh"]["speed"] or options.options(f, m, "left")["best"] == "high_fh"


def test_no_evidence_means_no_forced_mistake():
    f = struck(ball(LEFT), 1.92)
    m = BASE | dict(start=[3.4, 14.8])
    assert cause.find("volley", f, m, options.options(f, m, "right"), {})["v"] == "none"
    u = dict(v="unknown", why="ball")
    o = options.options(u, u, "right")
    c = cause.find("smash", u, u, o, {})
    assert (o["v"], c["v"], c["why"]) == ("unknown", "unknown", "ball") and "ball" in words.NO_READ


def shot(c, sid="s1"):
    return dict(id=sid, t=1.9, kind="smash", sure=True, conf=0.9, values={}, who={}, phases=None, read=dict(cause=c, moves=dict(v="unknown", why="x")), choice=None,
                checks=dict(not_side_on=dict(v="issue", t=1.5, why="")), ball={})


def test_report_starts_with_the_cause_and_moves_shoulders_down():
    c = dict(v="found", first="no_stop", cue="stop", drill="gkb.d.volley.split", after=["not_side_on"], why="", symptoms=["lean"])
    A = dict(shot="smash", shots=[shot(c)], mixed=0.0, summary=dict(not_side_on=dict(v="issue", ok=0, issue=1, seen=1, why="", refs=["s1"], good=[], phase="prep")))
    r = advice.advise(A, dict(level="intermediate", injuries=[]), None, [])
    assert r["lead"]["cause"] == "no_stop" and r["drills"][0] == "gkb.d.volley.split"
    assert all(i["after"] for i in r["priorities"] if i["key"] == "not_side_on")


def test_every_cause_and_option_has_words_in_both_languages():
    for D in (words.OPT, words.CAUSE, words.CUE, words.SYMPTOM, words.FASTER, words.MAYBE, words.EASE, words.RISK, words.GOAL):
        for x in D.values():
            assert x["ar"] and x["en"]
    assert set(words.CAUSE) == set(cause.CUE) and set(options.ZONE) | {"bounce", "ground"} == set(words.OPT)
    for w in ("read.root", "file name", "run faster"):
        assert w in ai.RULES


def test_choice_uses_what_was_reachable():
    f = struck(ball(LEFT), 1.92)
    o = options.options(f, BASE | dict(start=[3.4, 14.8]), "right")
    pl = dict(v="ok", why="", hit=[2.8, 14.5], now=[3.3, 14.8], back=0, late=0, mate=None, rivals=[[2, 1.4], [6.9, 2.8]])
    c = tactics.reach(tactics.decide("smash", True, pl, {}), o, "smash")
    assert c["v"] == "risky" and c["best"]["key"] == "high_bh" and c["best"]["key"] in words.PLAY


def test_history_is_kept_per_owner_and_replaced_on_reanalysis(tmp_path):
    db = DB(tmp_path / "x.db")
    p, q = db.add_player("a", {}), db.add_player("b", {})
    m = db.add_match("a", p, dict(kind="clip"))
    S = [dict(id="s1", kind="smash", choice=dict(v="risky", best=dict(key="high_bh"), alt=None, risk=None),
              read=dict(moves=dict(v="ok", stop="no", late="yes", steps=2, path=[1]), flight=dict(have=0.9), cause=dict(first="no_stop")))]
    db.save_reads("a", p, m, S)
    db.save_reads("a", p, m, S)
    assert db.habits("a", p) == {"no_stop": 1} and db.habits("a", p, m) == {} and db.habits("b", p) == {} and db.habits("b", q) == {}
    db.delete_match("a", m)
    assert db.habits("a", p) == {}


def test_a_drawn_coach_in_other_clothes_is_not_your_shot():
    from padel.clip.scenes import others

    t = np.arange(0, 6, 0.1)
    look = lambda i: np.eye(96)[i][None]
    D = [(s, np.array([[10.0, 10, 50, 100]]), look(3 if s < 3 else 40)) for s in t]
    B = np.tile([10.0, 10, 50, 100], (len(t), 1))
    assert others(D, t, B, 1.0, [1.5, 4.5]) == [4.5]
    assert others(D, t, B, 1.0, [4.5]) == []            # إذا كلها كذا ما نحذف كل شيء


def test_glass_far_behind_is_not_offered_when_a_volley_is_easy():
    f = struck(ball(LEFT), 1.92)
    o = options.options(f, BASE | dict(start=[3.4, 14.8]), "right")
    assert o["best"] == "high_bh" and o["all"]["bounce"]["why"] == "far" and "bounce" not in (o["best"], o["alt"], o["risk"])
    c = tactics.decide("smash", True, dict(v="ok", why="", hit=[2.8, 14.8], now=[3, 14.8], back=0, late=0, mate=None, rivals=[]), {})
    assert "glass" not in [c[k]["kind"] for k in ("best", "alt", "risk") if c[k]]


def test_deep_lob_over_your_head_still_goes_to_the_glass():
    f = struck(ball([5.0, 2.0, 1.0, 0.0, 9.5, 10.5]), 2.4)              # لوب عميق فوقك، ما لك ضربة مريحة
    o = options.options(f, BASE | dict(start=[5.0, 13.0]), "right")
    assert o["best"] == "bounce" or o["alt"] == "bounce", {k: (v["ease"], v["why"]) for k, v in o["all"].items()}


def test_ball_that_dies_before_the_glass_is_not_a_glass_ball():
    f = struck(ball([5.0, 6.0, 1.0, 0.0, 4.0, 7.0]), 1.9)
    assert options.options(f, BASE | dict(start=[5.0, 14.0]), "right")["glass"]["v"] == "unlikely"


def spread(f, n=24, sd=0.25):
    """نفس الكرة بخطأ قياس، مثل اللي يطلع من flight."""
    s, r = options.physics.landing(f)[0], np.random.default_rng(1)
    return f | dict(spread=[[float(v) for v in np.array(s) + r.normal(0, sd, 6) * [0, 1, 1, 0.5, 2, 0.5]] for _ in range(n)])


def test_the_ball_that_should_go_to_the_glass_is_supported():
    f = spread(struck(ball([5.0, 2.0, 1.0, 0.0, 9.5, 10.5]), 2.4))
    o = options.options(f, BASE | dict(start=[5.0, 13.5]), "right")
    assert o["glass"]["v"] == "supported" and o["best"] != "overhead" and "bounce" in (o["best"], o["alt"]), (o["glass"], o["best"], o["alt"])


def test_a_ball_near_the_limit_of_the_glass_is_not_promised():
    """مسارات توصل ومسارات ما توصل: ما ندري، فما نقترح."""
    for v in np.arange(4.0, 8.0, 0.25):
        f = spread(struck(ball([5.0, 4.0, 1.0, 0.0, float(v), 7.5]), 1.9), sd=0.6)
        g = options.options(f, BASE | dict(start=[5.0, 13.0]), "right")
        if g["glass"]["checks"]["reaches"] == "unsure":
            assert g["glass"]["v"] in ("conditional", "unlikely") and "bounce" not in (g["best"], g["alt"], g["risk"])
            return
    raise AssertionError("no ball near the limit")


def test_left_of_the_picture_is_not_always_the_backhand():
    """الكرة في يسار الصورة، بس اللاعب أبعد منها يسار: على جهة مضربه."""
    q = [2.0, 2.0, 1.3, 0.0, 13.5, 5.2]
    f = struck(ball(q), 1.92)
    o = options.options(f, BASE | dict(start=[1.3, 14.8]), "right")
    assert o["best"] in ("high_fh", "overhead"), o["best"]


def test_momentum_counts_against_going_back():
    f = spread(struck(ball([5.0, 2.0, 1.0, 0.0, 9.5, 10.5]), 2.4))
    at = lambda v: options.physics.glass(f, BASE | dict(start=[5.0, 13.0], vel=v), options.WAIT, False, 9)["speed"]
    assert at([0, -3.0]) > at([0, 0.0])


def test_split_step_done_is_not_corrected(court):
    f = struck(ball(LEFT), 1.92)
    P = dict(left=[[0.95, 1.2, 3.0, 14.8]], right=[[0.99, 1.25, 3.6, 14.8]])
    assert steps._split(P, 1.0, 1.5, 1.75) == "yes"
    assert steps._split(dict(left=[[0.6, 0.8, 3, 15]], right=[[1.4, 1.6, 3, 14]]), 1.0, 2.4, 1.75) == "no"
    assert steps._split(dict(left=[], right=[]), 1.0, 0.2, 1.75) == "unknown"
    m = BASE | dict(start=[3.4, 14.8], stop="no", speed=2.0, split="yes", wide=0.6, lean=-25, foot=-0.3, planted=1.7)
    assert "no_stop" not in [x["key"] for x in cause.find("smash", f, m, options.options(f, m, "right"), {})["found"]]


def test_every_claim_has_evidence_and_unsupported_ones_are_dropped():
    f = struck(ball(LEFT), 1.92) | dict(fit=1.0, sd=[0.1, 0.1, 0.1])
    m = BASE | dict(start=[3.4, 14.8], stop="no", late="yes", split="no", speed=2.4, up=1.6, wide=0.6, planted=1.7, lean=-25, foot=-0.2, height=1.1)
    o = options.options(f, m, "right")
    c = cause.find("smash", f, m, o, {})
    L = claims.build(f, m, o, c)
    assert L and all(x["status"] == "ok" and x["kind"] in claims.KINDS and x["t"] and x["source"] and x["unsure"] for x in L)
    assert all(x["seen"] for x in L if x["kind"] in ("INFERRED", "HYPOTHETICAL"))
    forced = o | dict(best="bounce")                    # لو أحد غصب الزجاج أو ضربة ما تنوصل: تنرفض
    assert [x["why"] for x in claims.build(f, m, forced, c) if x["type"] == "option.bounce"] == ["not_reachable"]
    assert claims.gate(forced, c, claims.build(f, m, forced, c))[0]["best"] is None
    forced["all"] = o["all"] | dict(bounce=o["all"]["bounce"] | dict(ease="easy"))
    assert [x["why"] for x in claims.build(f, m, forced, c) if x["type"] == "option.bounce"] == ["glass_not_supported"]
    assert claims.gate(o, c, [x for x in L if not x["type"].startswith("cause")])[1]["v"] == "none"


def test_ai_text_about_the_glass_is_dropped_without_support():
    r = ai.ClipReview(findings=[], story="You could have let it reach the glass.", alternative=None)
    assert ai.clean(r, "smash", [])["story"] == "" and ai.clean(r, "smash", [], glass=True)["story"]


def test_blind_score_counts_and_admits_missing_data(tmp_path):
    from tools import blind_eval as b

    f = struck(ball(LEFT), 1.92) | dict(fit=1.0, sd=[0.1, 0.1, 0.1])
    m = BASE | dict(start=[3.4, 14.8], split="no", stop="no", speed=2.4, wide=0.6, planted=1.7, lean=-25, foot=-0.2, height=1.1, late="no")
    o = options.options(f, m, "right")
    c = cause.find("smash", f, m, o, {})
    s = dict(t=1.92, kind="smash", read=dict(flight=f, moves=m, options=o, cause=c, claims=claims.build(f, m, o, c)))
    A = [dict(file="a.mp4", t="1.9", kind="smash", fault="none", option="high_bh", glass="no", split="no", readable="yes", who="coach", case="overhead"), dict(file="b.mp4", t="3", kind="volley", fault="")]
    r = b.score(A, {"a.mp4": dict(shots=[s])}, {"a.mp4": dict(clip="clip-01", seconds=9.0)})
    assert r["found"]["n"] == 1 and r["missed"] == 1 and r["false_corrections"] == dict(n=1, of=1, rate=None) and r["impossible_recommendations"]["n"] == 0 and r["unsupported_recommendations"]["n"] == 0
    assert r["glass_agrees"]["n"] == 1 and not r["enough"] and "volley" in r["missing_cases"]
    (tmp_path / "answers.csv").write_text("x")
    with pytest.raises(SystemExit):
        b.run(tmp_path, tmp_path / "w")


def test_side_with_less_movement_comes_first_when_both_are_easy(court):
    seen = set()
    for x in np.arange(1.5, 6.0, 0.3):
        o = options.options(struck(ball([x, 2.0, 1.0, 0.0, 12.0, 4.2]), 2.0), dict(v="ok", why="", tall=1.75, start=[3.4, 12.9], vel=[0, 0], speed=0.0, net=2.9, glass=7.1), "right")
        A = o["all"]
        for k in ("high", "low"):
            if A[k + "_fh"]["ease"] == A[k + "_bh"]["ease"] in ("easy", "hurry") and o["best"].startswith(k):
                want = "bh" if A[k + "_bh"]["speed"] < A[k + "_fh"]["speed"] else "fh"
                assert o["best"] == f"{k}_{want}", x
                seen.add(want)
    assert seen == {"fh", "bh"}


def test_overhead_next_to_a_serve_like_move_is_not_a_serve(monkeypatch):
    monkeypatch.setattr(kind, "serves", lambda *a: [1.0])
    monkeypatch.setattr(kind, "serve", lambda *a: [dict(key="stood_still", says="serve", w=1.5, v=0.1)])
    for lv, want in (("overhead", 0), ("low", 1)):
        monkeypatch.setattr(kind, "level", lambda *a, lv=lv: lv)
        assert len(kind.serve_near(None, 1.2, "right", "up")) == want


def test_racket_up_half_a_second_before_a_lob_is_not_late(court):
    """لوب يطير ثانيتين: رفعت مضربك قبل الضربة بست أعشار الثانية، يعني بعد ثلثين الوقت، ومع كذا بدري."""
    t = np.arange(0.0, 4.0, 1 / 25)
    f = struck(ball([2.0, 2.5, 1.0, 0.6, 7.0, 10.6]), 3.0)
    late = lambda up: steps.moves(flight.Cam(court, SIZE), walk(t, np.tile([3.4, 14.8], (len(t), 1)), up), "right", f)["late"]
    assert (late(2.4), late(2.7)) == ("no", "yes")
