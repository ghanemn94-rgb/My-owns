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


def test_strokes_chart_holds_strokes_only():
    assert set(axes()) == {"bandeja", "smash", "volley"}
    P = {p["key"]: p["end"] for p in kpi.shape(kpi.strokes(rows(shot("vibora"))))["points"]}
    assert set(P) == {"bandeja", "smash", "volley", "vibora"}
    assert P["bandeja"][1] < 200 and P["smash"][1] > 200 and P["bandeja"][0] == P["smash"][0] == 220


def test_every_check_belongs_to_one_part():
    assert sorted(sum(kpi.PARTS.values(), ())) == sorted(kpi.INDICATORS)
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
    S = [shot(k, ok=["no_free_hand", "not_side_on"]) for k in ("bandeja", "smash")] * 5
    assert len(kpi.shape(kpi.strokes(rows(*S)))["edges"]) == 1
    assert not kpi.shape(kpi.strokes(rows(*S, shot("vibora"))))["edges"]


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
