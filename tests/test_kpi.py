"""مخطط المهارات: ما يطلع رقم إلا من ضربات انقاست."""

import pytest
from fastapi.testclient import TestClient

from padel import kpi
from web import app as webapp


def shot(kind="bandeja", ok=(), bad=(), zone=None, v="unknown", **k):
    c = {x: dict(v="ok") for x in ok} | {x: dict(v="issue") for x in bad} | {"late_racket": dict(v="unknown")}
    return dict(kind=kind, sure=True, checks=c, choice=dict(v=v, zone=zone)) | k


def axes(*S):
    return {a["key"]: a for a in kpi.build(kpi.rows(dict(shot="smash", shots=list(S))))["axes"]}


def test_order_is_bandeja_top_defence_right_smash_bottom_attack_left():
    P = {p["key"]: p["end"] for p in kpi.shape(kpi.build([]))["points"]}
    x, y = 220, 200
    assert P["bandeja"][0] == x and P["bandeja"][1] < y and P["smash"][0] == x and P["smash"][1] > y
    assert P["defence"][1] == y and P["defence"][0] > x and P["attack"][1] == y and P["attack"][0] < x


def test_every_check_belongs_to_one_phase_axis():
    assert sorted(kpi.PREP + kpi.CONTACT + kpi.BALANCE) == sorted(kpi.INDICATORS)


def test_no_number_without_enough_shots_or_checks():
    s = shot(ok=["no_free_hand"], bad=["low_elbow"])
    A = axes(*[s] * 4)
    assert A["bandeja"]["pct"] is None and A["bandeja"]["need"] == 1
    A = axes(*[s] * 5)
    assert A["bandeja"]["pct"] == 50 and A["bandeja"]["early"] and A["bandeja"]["worst"] == dict(key="low_elbow", bad=5, of=5)
    assert A["prep"]["pct"] is None and A["prep"]["need"] == 0          # علامة وحدة ما تكفي
    assert A["smash"]["pct"] is None and A["smash"]["need"] == 5
    assert kpi.build([])["ready"] == 0 and not kpi.shape(kpi.build([]))["edges"]


def test_unknown_checks_and_unsure_types_do_not_count():
    A = axes(*[shot(ok=["no_free_hand", "not_side_on"], sure=False)] * 6)
    assert A["bandeja"]["shots"] == 0 and A["prep"]["pct"] == 100 and A["prep"]["of"] == 12
    A = axes(*[shot("volley", ok=["hand_low_ready", "high_backswing"], sure=False)] * 6)
    assert A["volley"]["shots"] == 0
    A = axes(*[shot("volley", ok=["hand_low_ready", "high_backswing"], sure=False, who=dict(signs=[dict(key="near_net", says="volley")]))] * 6)
    assert A["volley"]["pct"] == 100


def test_attack_and_defence_come_from_shot_choice():
    A = axes(*[shot(zone="back", v="same")] * 3, *[shot(zone="back", v="risky")] * 2, *[shot(zone="near", v="depends")] * 9, shot(zone="near", v="other", touch="unknown"))
    assert A["defence"]["pct"] == 60 and A["defence"]["of"] == 5
    assert A["attack"]["pct"] is None and A["attack"]["shots"] == 0


def test_only_latest_shots_count():
    A = axes(*[shot(bad=["no_free_hand", "low_elbow"])] * 30, *[shot(ok=["no_free_hand", "low_elbow"])] * 30)
    assert A["bandeja"]["pct"] == 100 and A["bandeja"]["shots"] == 30


def test_line_never_crosses_a_missing_axis():
    K = kpi.build(kpi.rows(dict(shot="smash", shots=[shot(ok=["no_free_hand", "low_elbow", "not_side_on"])] * 5)))
    assert [a["key"] for a in K["axes"] if a["pct"] is not None] == ["bandeja", "prep"] and len(kpi.shape(K)["edges"]) == 1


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
    assert "مخطط مهاراتك" in t and "باقي 5 ضربات" in t and 'class="dot"' not in t
    assert 'class="edge"' in t
