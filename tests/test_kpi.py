"""مخطط المهارات: ما يطلع رقم إلا من ضربات انقاست."""

import pytest
from fastapi.testclient import TestClient

from padel import kpi
from web import app as webapp


def shot(kind="bandeja", ok=(), bad=(), dist=None, v="unknown", **k):
    c = {x: dict(v="ok") for x in ok} | {x: dict(v="issue") for x in bad} | {"late_racket": dict(v="unknown")}
    return dict(kind=kind, sure=True, checks=c, choice=dict(v=v), place=dict(v="unknown") if dist is None else dict(v="ok", hit=[3.0, 10 + dist])) | k


def rows(*S):
    return kpi.rows(dict(shot="smash", shots=list(S)))


def axes(*S):
    return {a["key"]: a for a in kpi.strokes(rows(*S))["axes"]}


def areas(*S):
    return {a["key"]: a for a in kpi.play(rows(*S), [])["areas"]}


def test_every_stroke_is_on_the_chart_and_nothing_else():
    assert list(axes()) == ["bandeja", "smash", "volley", "forehand", "backhand", "serve", "lob", "glass", "vibora"]
    assert {k for k, a in axes().items() if a["blind"]} == {"lob", "glass"} and all(a["pct"] is None for a in axes().values())


def basic(kind, sure=True, **v):
    return dict(shot("serve" if kind == "serve" else "ground"), sure=False, checks={}, basic=dict(kind=kind, sure=sure, checks={k: dict(v=x) for k, x in v.items()}))


def test_serve_forehand_and_backhand_use_their_own_checks():
    A = axes(*[basic("backhand", turn="ok", two_hands="issue", stay_up="unknown")] * 5, *[basic("serve", serve_ready="ok", stay_up="issue")] * 5, *[basic("forehand", sure=False, turn="ok", stay_up="ok")] * 5)
    assert A["backhand"]["pct"] == 50 and A["backhand"]["worst"]["key"] == "two_hands" and A["serve"]["pct"] == 50
    assert A["forehand"]["shots"] == 0          # ما تأكدنا إنها أرضية


def test_every_check_belongs_to_one_part():
    assert sorted(sum(kpi.PARTS.values(), ())) == sorted([*kpi.INDICATORS, *kpi.CHECKS])
    assert [p["key"] for p in axes()["volley"]["parts"]] == ["prep"]        # ما عندنا علامات للباقي في الفولي


def test_no_number_without_enough_shots_or_checks():
    s = shot(ok=["no_free_hand"], bad=["low_elbow"])
    A = axes(*[s] * 4)
    assert A["bandeja"]["pct"] is None and A["bandeja"]["need"] == 1
    A = axes(*[s] * 5)
    assert A["bandeja"]["pct"] == 50 and A["bandeja"]["early"] and A["bandeja"]["worst"] == dict(key="low_elbow", bad=5, of=5)
    assert {p["key"]: p["pct"] for p in A["bandeja"]["parts"]} == dict(prep=100, contact=0, balance=None)
    assert A["smash"]["pct"] is None and A["smash"]["need"] == 5
    assert axes(*[shot(ok=["no_free_hand"])] * 6)["bandeja"]["pct"] is None          # علامة وحدة ما تكفي
    assert not kpi.shape(kpi.strokes([]))["edges"]


def test_unsure_types_do_not_count():
    assert axes(*[shot(ok=["no_free_hand", "not_side_on"], sure=False)] * 6)["bandeja"]["shots"] == 0
    v = dict(ok=["hand_low_ready", "high_backswing"], sure=False)
    assert axes(*[shot("volley", **v)] * 6)["volley"]["shots"] == 0
    assert axes(*[shot("volley", **v, who=dict(signs=[dict(key="near_net", says="volley")]))] * 6)["volley"]["pct"] == 100


def test_attack_and_defence_split_by_place():
    c = dict(ok=["no_free_hand", "low_elbow"], bad=["off_balance", "no_recovery"])
    A = areas(*[shot(dist=8.5, v="same", **c)] * 3, *[shot(dist=8.5, v="risky", **c)] * 2, *[shot(dist=3, v="depends", ok=["no_free_hand", "low_elbow"])] * 9, shot(dist=3, v="other", touch="unknown"))
    assert A["defence"]["choice"]["pct"] == 60 and A["defence"]["doing"]["pct"] == 50
    assert A["attack"]["choice"]["pct"] is None and A["attack"]["choice"]["shots"] == 0 and A["attack"]["doing"]["pct"] == 100
    assert areas(*[shot(v="same")] * 9)["attack"]["choice"]["shots"] == 0         # ما نعرف مكانه


def test_heat_map_uses_matches_then_shot_places():
    S, h = rows(*[shot(dist=8.5)] * 5), [[0.0] * 10 for _ in range(10)]
    assert kpi.play(S[:4], [])["src"] is None and kpi.play(S[:4], [])["heat"] == []
    P = kpi.play(S, [])
    assert P["src"] == "clip" and P["heat"][8][3] == 1 and not P["zones"] and len(P["spots"]) == 5
    h[2][4] = 1.0
    Z = dict(net_pct=40.0, mid_pct=20.0, back_pct=40.0)
    P = kpi.play(S, [dict(heat=[], zones={}), dict(heat=h, zones=Z)])
    assert P["src"] == "match" and P["matches"] == 1 and P["heat"][2][4] == 1 and P["zones"]["net_pct"] == 40 and not P["spots"]


def test_only_latest_shots_count():
    A = axes(*[shot(bad=["no_free_hand", "low_elbow"])] * 30, *[shot(ok=["no_free_hand", "low_elbow"])] * 30)
    assert A["bandeja"]["pct"] == 100 and A["bandeja"]["shots"] == 30


def test_line_never_crosses_a_missing_axis():
    good = lambda k: [shot(k, ok=["no_free_hand", "not_side_on"])] * 5
    assert len(kpi.shape(kpi.strokes(rows(*good("bandeja"), *good("smash"))))["edges"]) == 1
    assert not kpi.shape(kpi.strokes(rows(*good("bandeja"), *good("volley"))))["edges"]


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setattr("padel.config.DATA_DIR", tmp_path)
    monkeypatch.delenv("PADEL_PASSCODE", raising=False)
    a = webapp.create_app(start_worker=False)
    with TestClient(a) as c:
        yield c, a.state.db


def test_page_shows_the_chart_with_and_without_shots(ctx):
    c, db = ctx
    pid = c.post("/players/new", data=dict(name="سالم", side="right", hand="right"), follow_redirects=False).headers["location"].split("player=")[1]
    t = c.get(f"/players/{pid}/dna").text
    assert "جودة ضرباتك" in t and "لعبك في الملعب" in t and "باقي 5 ضربات" in t and 'class="dot"' not in t
    assert 'class="edge"' in t


def test_old_summaries_are_read_again_from_the_clip_file(ctx):
    from padel import config
    from padel.storage import MatchFiles
    c, db = ctx
    pid = c.post("/players/new", data=dict(name="سالم", side="right", hand="right"), follow_redirects=False).headers["location"].split("player=")[1]
    m = db.add_match("local", pid, dict(kind="clip"))
    f = MatchFiles("local", m, config.DATA_DIR)
    f.ensure()
    f.write_json("clip.json", dict(shot="bandeja", shots=[shot(ok=["no_free_hand", "low_elbow"], dist=3, v="same")] * 5))
    db.update_match("local", m, status="done", summary=dict(kind="clip", shot="bandeja", net="up", hand="right", n=5, best="s1", checks={}, priorities=[], values={}, ai=False, cost=0, kpi=[dict(kind="bandeja", ok=[], bad=[], zone=None, v=None)]))
    t = c.get(f"/players/{pid}/dna").text
    assert 'class="dot"' in t and 'class="ht"' in t and "5 من 5 ضربات" in t


def body(hand="right", up=-0.1, across=0.4, free=None, walk=0.0, lean=0.0, turn=0.0):
    """جسم مرسوم من ورا، طوله 400. up: يد المضرب فوق الحوض، across: لجهة اليمين، free: بعد اليد الثانية عن يد المضرب، وكلها من طوله."""
    import numpy as np
    from padel.clip.follow import Person
    from padel.tracks import I
    t = np.arange(0, 4, 1 / 30)
    K = np.ones((len(t), max(I.values()) + 1, 3)) * [500.0, 500.0, 1.0]
    y = -walk * 400 * np.clip(t - 2, 0, 1)
    wide = np.where(t < 1.0, 40, 40 * (1 - turn))
    off = "left" if hand == "right" else "right"
    w = np.c_[500 + across * 400 + 0 * t, 480 - up * 400 + y]
    for n, x, h in (("nose", 0 * t, 300), ("left_shoulder", -wide, 350), ("right_shoulder", wide, 350), ("left_hip", -25 + 0 * t, 480), ("right_hip", 25 + 0 * t, 480), ("left_ankle", -30 + 0 * t, 680), ("right_ankle", 30 + 0 * t, 680)):
        K[:, I[n], :2] = np.c_[500 + x + (lean * 130 if h < 400 else 0), h + y]
    K[:, I[f"{hand}_wrist"], :2] = w
    K[:, I[f"{off}_wrist"], :2] = w - [(free if free is not None else 0.1) * 400, 0]
    return Person(t, K)


def test_body_checks_for_serve_and_backhand():
    from padel.clip import basic as B
    from padel.tracks import I
    s = lambda k, *e, **x: dict(t=2.0, kind=k, touch="heard", by="app", who=dict(signs=[dict(key=q, says=k) for q in e])) | x
    look = lambda p, q, **k: B.look(p, q, k.get("hand", "right"), "up", True, True)
    r = look(body(up=0.3, walk=0.5), s("serve", "stood_still", "went_in"))
    assert r["sure"] and r["kind"] == "serve" and r["checks"]["serve_ready"]["v"] == "ok" and r["checks"]["serve_step"]["v"] == "unknown"      # عرفناه من تقدمك، فما نمدحك عليه
    assert look(body(up=-0.1, walk=0.5), s("serve", by="you"))["checks"]["serve_step"]["v"] == "ok"
    r = look(body(up=-0.3, walk=0.0), s("serve", by="you"))
    assert r["checks"]["serve_ready"]["v"] == "issue" and r["checks"]["serve_step"]["v"] == "issue"
    r = look(body(across=-0.4, free=0.05), s("ground", "deep", "backhand_side"))
    assert r["kind"] == "backhand" and r["sure"] and r["checks"]["two_hands"]["v"] == "ok"
    assert look(body(across=-0.4, free=0.5), s("ground", "backhand_side"))["checks"]["two_hands"]["v"] == "issue" and not look(body(across=-0.4), s("ground", "backhand_side"))["sure"]
    assert look(body(hand="left", across=-0.4), s("ground", "deep"), hand="left")["kind"] == "forehand"
    assert look(body(), s("ground", touch="unknown")) == {} and look(body(), s("smash")) == {}
    p = body(across=-0.4)
    p.kps[p.t < 1.8, I["right_wrist"], 0] = 660          # كانت يمين قبلها ربع ثانية: يمكن هذي نهاية الفورهاند
    assert look(p, s("ground", "deep")) == {}
