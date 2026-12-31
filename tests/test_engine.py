"""محرك القرار والقوانين والهندسة والاسترجاع. المواقف واللاعبين من عندنا (synthetic)، والمحتوى هو محتوى التطبيق."""

import itertools
import json
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from padel import db as D, knowledge as K
from padel.db import DB
from padel.library import STATE, engine, geometry as G, library, quality, shape
from padel.library.decide import Rules, clean, decide, from_clip
from padel.library.store import Store, state
from padel.profile import Profile
from web.app import create_app

BACK = dict(me="back", opp="both_net", height="mid", depth="mid", time="enough", balance="set", bounced="once", partner="level")
LOB = dict(me="net", opp="both_back", height="over", lob="mid", time="enough", balance="set", bounced="no", partner="level")
names = lambda d: [a["id"][6:] for a in [d["best"], *d["also"]] if a]


@pytest.fixture
def lib(tmp_path):
    s = Store(DB(tmp_path / "k.db"))
    s.sync()
    return s


@pytest.fixture
def R(lib):
    return Rules(lib)


@pytest.fixture
def app(tmp_path):
    yield TestClient(create_app(start_worker=False))
    K.overlay(set(), {})


# الأسماء
def test_names_keep_shot_spin_wall_and_result_apart():
    T = {i: x for i, x in library().items.items() if x["kind"] == "term"}
    assert sum(x["body"]["dim"] == "stroke" for x in T.values()) >= 30 and len({x["body"]["dim"] for x in T.values()}) >= 6
    assert all(x["body"].get("es") for x in T.values() if x["body"]["dim"] == "stroke")


@pytest.mark.parametrize("q,want", [("البانديخا", "bandeja"), ("volea de revés", "backhand_volley"), ("bandeja", "bandeja"), ("الفيبورا", "vibora")])
def test_shot_names_in_three_languages(lib, q, want):
    assert any(want in x["id"] for x in lib.search(q, ("term", "technique"), 5))


# القانون
def test_every_rule_names_its_edition_source_and_is_not_advice(lib):
    for x in lib.all("rule"):
        b = x["body"]
        assert b["edition"] and b["effective"] and b["url"].startswith("https://") and b["ref"] and b["scope"] in ("universal", "format", "venue")
        assert x["category"] == "rules" and x["evidence"] in ("official_full", "official_older") and "not confirmed" not in b["ref"]


def test_two_bounces_end_the_point(R):
    d = decide(R, dict(BACK, bounced="twice"))
    assert d["v"] == "point_over" and d["best"] is None and d["law"]["id"].startswith("gkb.l.")


def test_a_ball_that_spins_back_over_the_net_may_be_reached_for(R):
    at = dict(BACK, me="net", glass="none", ball_side="theirs")
    assert decide(R, dict(at, bounced="no"))["law"]["id"] == "gkb.l.play.before_net"
    d = decide(R, dict(at, bounced="once"))
    assert d["v"] == "none" and d["best"] is None and d["law"]["id"] == "gkb.l.play.reach_over"


def test_ball_out_ends_the_point_only_where_outside_play_is_not_allowed(R):
    at = dict(BACK, ball_out="yes")
    assert decide(R, dict(at, outside_ok="no"))["law"]["id"] == "gkb.l.out.not_allowed"
    assert decide(R, dict(at, outside_ok="yes"))["v"] != "point_over" and decide(R, at)["v"] != "point_over"


def test_return_of_serve_cannot_be_volleyed(R):
    d = decide(R, dict(phase="return", me="back", opp="moving_in", height="mid", bounced="no", time="enough", balance="set"))
    assert d["best"] is None and any(c["step"] == "legality" and c["law"]["id"] == "gkb.l.return.no_volley" for c in d["cannot"])


# الممكن
@pytest.mark.parametrize("s", [dict(me="net", glass="back"), dict(bounced="no", glass="side"), dict(phase="rally", lob="short", depth="deep")])
def test_impossible_situations_are_refused(R, s):
    assert decide(R, s)["v"] == "impossible"


def test_glass_only_when_it_will_come_back(R):
    deep = dict(LOB, lob="deep", time="little", balance="moving")
    assert "leave_glass" in names(decide(R, dict(deep, glass_ok="yes")))
    assert "leave_glass" not in names(decide(R, dict(deep, glass_ok="no")))
    d = decide(R, deep)
    assert "leave_glass" not in names(d) and any(m["id"] == "gkb.a.leave_glass" and "glass_ok" in m["needs"] for m in d["maybe"])


def test_no_big_smash_when_late_or_stretched(R):
    d = decide(R, dict(LOB, time="little", balance="stretched"))
    assert not {"smash_flat", "smash_out", "vibora"} & set(names(d)) and any(c["id"] == "gkb.a.smash_flat" and c["step"] in ("physical", "time", "balance") for c in d["cannot"])


def test_missing_view_says_so_and_does_not_guess(R):
    d = decide(R, dict(me="back"))
    assert d["v"] == "insufficient" and d["best"] is None and {"height", "bounced"} <= set(d["missing"])
    p = decide(R, {k: v for k, v in LOB.items() if k not in ("opp", "partner")})
    assert p["sure"] != "supported" and {"opp", "partner"} <= set(p["missing"])


def test_more_than_one_right_answer_with_reasons_and_no_numbers(R):
    d = decide(R, dict(BACK, opp_spot="tight"))
    assert d["sure"] == "supported" and len(names(d)) >= 2 and "lob_up" in names(d)
    for a in [d["best"], *d["also"]]:
        assert a["because"] and a["goal"] and a["after"] and a["techniques"]
    s = json.dumps(d)
    assert "score" not in s and "probab" not in s and "%" not in s


# اللاعب
def test_levels_and_injuries_change_the_answer(R):
    new, good = decide(R, dict(LOB, lob="short"), dict(app_level=1)), decide(R, dict(LOB, lob="short"), dict(app_level=6))
    assert names(new) != names(good) or [a["notes"] for a in new["also"]] != [a["notes"] for a in good["also"]]
    h = decide(R, dict(LOB, lob="short"), dict(app_level=6, injuries=["shoulder"]))
    assert "smash_flat" not in names(h) and any(c["step"] == "player" and "shoulder" in c["keys"] for c in h["cannot"])


def test_forehand_side_is_the_racket_side_for_left_handers(R):
    """side يعني جهة المضرب، مو يمين الملعب، فالأعسر ما يتغير جوابه. والتكنيك يطابق الجهة."""
    f, b = decide(R, dict(BACK, side="fh")), decide(R, dict(BACK, side="bh"))
    ids = lambda d: [t["id"] for a in [d["best"], *d["also"]] for t in a["techniques"]]
    assert not any("backhand" in i for i in ids(f)) and not any("forehand" in i for i in ids(b))


# الهندسة
def test_geometry():
    assert G.zone([5, 11.5]) == "net" and G.zone([5, 19]) == "back" and G.zone([1, 19]) == "corner" and G.zone([5, 30]) is None and G.zone(None) is None
    assert G.height(0.5) == "low" and G.height(1.6) is None and G.height(2.4, 1.8) == "over" and G.height(9, 1.8) is None
    assert G.rivals([]) == {} and G.rivals([[3, 1], [7, 1]])["opp"] == "both_back" and G.rivals([[3, 9], [7, 9]]) == dict(opp="both_net", opp_spot="tight")
    assert G.serve_in(2.5, 5, 7) is True and G.serve_in(7.5, 5, 7) is False and G.serve_in(5.05, 5, 7) is None and G.serve_in(2.5, 1, 7) is False
    assert G.in_time(0.5, 1.2) == "easy" and G.in_time(9, 0.8) == "no"


def test_shot_from_a_clip_only_uses_what_was_measured(R):
    shot = dict(id="s1", t=1.0, kind="bandeja", place=dict(v="ok", hit=[5, 12.5], mate=None, rivals=[]), choice=dict(v="same", zone="near", steady=True, missing=["mate"]), read=None)
    s, can = from_clip(shot)
    assert "partner" not in s and "opp" not in s and "lob" not in s and "gkb.a.leave_glass" not in can
    d = decide(R, s, allow=can)
    assert set(a["id"] for a in [d["best"], *d["also"]] if a) <= can and "opp" in d["missing"]
    assert from_clip(dict(id="s2", choice=dict(v="unknown", why="court"), read=dict(options=None))) is None


# كل المواقف اللي نقدر نوصفها
def test_no_unsupported_or_impossible_advice_in_the_whole_grid(R):
    grid = dict(me=("net", "mid", "back", "corner"), opp=("both_net", "both_back", "one_up", "moving_in"), height=("low", "mid", "high", "over"), time=("little", "enough"), balance=("set", "moving", "stretched"), bounced=("no", "once"), depth=("short", "mid", "deep"))
    n = dict(all=0, ok=0, bare=0, wrong=0)
    R.load()
    for v in itertools.product(*grid.values()):
        s = dict(zip(grid, v))
        d = decide(R, s)
        n["all"] += 1
        n["ok"] += d["v"] == "ok"
        n["bare"] += any(a and not a["because"] for a in [d["best"], *d["also"]])
        for a in [d["best"], *d["also"]]:
            if a:
                need = R.actions[a["id"]]["body"]["needs"]
                n["wrong"] += any(k not in clean(s) or clean(s)[k] not in ok for k, ok in need.items())
    assert n["wrong"] == 0 and n["bare"] == 0 and n["ok"] > n["all"] * 0.35, n


# المعرفة تكبر بدون كود
def test_a_rule_added_by_the_owner_works_at_once_and_a_draft_does_not(lib, R):
    two = lambda s: dict(en=s, ar="سبب")
    x = dict(id="gkb.h.mine", kind="choice", category="general", level=None, name=dict(en="Mine", ar="قاعدتي"), sources=[], body=dict(when=dict(me=["back"], opp=["both_net"]), weight="strong", why=two("Because"), unless=two("Never")))
    assert lib.save(x, "me") == [] and lib.link("gkb.h.mine", "prefers", "gkb.a.drop_ground", True, "me") is True and lib.link("gkb.h.mine", "prefers", "gkb.a.lob_up", True, "me")
    used = lambda: [b["id"] for a in (lambda d: [d["best"], *d["also"]])(decide(R, BACK)) if a for b in a["because"]]
    assert "gkb.h.mine" not in used()
    lib.review("gkb.h.mine", "unreviewed", "me")
    assert "gkb.h.mine" in used() and state(lib.get("gkb.h.mine")) == "ai_unverified"
    lib.review("gkb.h.mine", "deprecated", "me")
    assert "gkb.h.mine" not in used()


def test_bad_rules_are_refused(lib):
    x = lib.get("gkb.h.no_hit_through", hidden=True)
    x["sources"] = [s["id"] for s in x["sources"]]
    for b in (dict(x["body"], when={}), dict(x["body"], when=dict(me=["moon"])), dict(x["body"], weight="huge"), {k: v for k, v in x["body"].items() if k != "why"}):
        assert lib.save(dict(x, body=b), "me")
    assert shape("action", dict(needs=[], risk="low")) 


def test_states_reviewer_and_rollback(lib):
    i = "gkb.m.lob.short"
    assert state(lib.get(i)) == "source_supported" and not lib.review(i, "coach_reviewed", "me") and not lib.review(i, "approved", "me", " ")
    x = lib.get(i)
    was = x["name"]
    assert lib.save(dict(x, name=dict(en="Changed", ar="تغير"), sources=[s["id"] for s in x["sources"]]), "me") == []
    y = lib.get(i)
    assert y["evidence"] == "adapted" and state(y) == "ai_unverified"      # نص جديد ما ياخذ قوة المصدر
    h = lib.history(i)[0]
    assert ("name_en", was["en"], "Changed") in lib.compare(i, h["id"])
    assert lib.rollback(i, h["id"], "me") and lib.get(i)["name"] == was and lib.get(i)["version"] == y["version"] + 1 and len(lib.history(i)) == 2
    assert not lib.rollback("gkb.m.lob.wrist", h["id"], "me")
    with lib.db._conn() as c, pytest.raises(sqlite3.IntegrityError):
        c.execute("UPDATE kb_item SET status='coach_reviewed', reviewer=NULL WHERE id=?", (i,))


def test_conflicts_are_found_and_shown(lib):
    a = quality.report(lib)
    assert all(x["how"] in ("said", "found") for x in a["conflicts"])
    lib.link("gkb.h.no_hit_through", "avoids", "gkb.a.lob_up", True, "me")
    b = quality.report(lib)["conflicts"]
    assert len(b) > len(a["conflicts"]) and any(x["b"] == "gkb.h.no_hit_through" and x["over"] == "gkb.a.lob_up" for x in b)


def test_counts_reach_the_targets_without_copies(lib):
    k = quality.report(lib)["kinds"]
    signs = k["indicator"]["n"] + k["mistake"]["n"]
    assert k["movement"]["n"] >= 15 and signs >= 100 and k["mistake"]["n"] >= 100 and k["cause"]["n"] >= 50 and k["drill"]["n"] >= 50 and k["scenario"]["n"] >= 75 and k["choice"]["n"] >= 30
    pair = {x["id"] for t in ("gkb.t.partner_sync", "gkb.t.middle_coverage") for x in lib.near(t, "involves", True, 200)} | {x["id"] for x in lib.all("scenario") if ".pair." in x["id"]}
    assert len(pair) >= 20
    assert all(k[x]["reviewed"] == 0 for x in k)      # ما راجع أحد شي، وما ندعي


# التكنيك والاسترجاع
def test_technique_has_14_phases_and_says_what_has_no_source(lib):
    p = engine.profile(lib, "gkb.t.bandeja")
    assert len(p["phases"]) == 14 and [q["phase"]["body"]["order"] for q in p["phases"]] == [str(i) for i in range(1, 15)]
    assert "gkb.o.recognition" in p["empty"] and all(bool(q["do"]) == q["own"] for q in p["phases"])
    m = next(m for q in p["phases"] for m in q["mistakes"])
    assert m["causes"] and m["fix"] and m["drills"] and m["symptom"]
    assert engine.profile(lib, "gkb.m.lob.short") is None


def test_no_joint_angle_is_given_as_a_target():
    for i, x in library().items.items():
        if x["kind"] in ("technique", "indicator", "movement", "action", "choice", "phase", "correction"):
            assert "degree" not in json.dumps(x["body"]).lower() and "°" not in json.dumps(x["body"], ensure_ascii=False), i


def test_fix_the_place_before_the_stroke(lib):
    o = engine.order(lib, ["gkb.m.backhand.wrist", "gkb.m.move.late_split"], 2)
    assert o["now"][0]["mistake"]["id"] == "gkb.m.move.late_split"
    c = [lib.near(m, "fixed_by")[0]["id"] for m in ("gkb.m.backhand.wrist", "gkb.m.move.late_split")]
    assert lib.link(c[0], "contradicts", c[1], True, "me")
    assert engine.order(lib, ["gkb.m.backhand.wrist", "gkb.m.move.late_split"], 2)["later"] == ["gkb.m.backhand.wrist"]


def test_evidence_check(lib):
    seen = [dict(id="c1.s1", text="late")]
    V = lambda **k: engine.validate(lib, [dict(text="x", **k)], seen)[0]
    assert V(knowledge=["gkb.m.lob.short"], seen=["c1.s1"])["ok"]
    assert V(knowledge=[])["why"] == "no_knowledge" and V(knowledge=["gkb.m.nope"])["why"] == "dead_knowledge"
    assert V(knowledge=["gkb.m.lob.short"])["why"] == "no_observation" and V(knowledge=["gkb.m.lob.short"], seen=["c9"])["why"] == "no_observation"
    assert V(knowledge=["gkb.r.rushes"], about="general")["tone"] == "suggestion"
    lib.review("gkb.m.lob.short", "rejected", "me")
    assert V(knowledge=["gkb.m.lob.short"], seen=["c1.s1"])["why"] == "dead_knowledge"


def test_brief_references_knowledge_and_admits_nothing(lib, R):
    b = engine.brief(lib, R, "كيف أرد على لوب عميق", LOB | dict(lob="deep", glass_ok="yes"), dict(app_level=3, people=2), ["gkb.m.move.late_split"])
    roles = {u["role"] for u in b["used"]}
    assert {"recommended", "reason", "own_mistake", "fix"} <= roles and all(lib.get(u["id"]) for u in b["used"])
    assert engine.brief(lib, R, "كم سعر الدولار اليوم")["v"] == "insufficient"
    r = engine.brief(lib, R, "هل يجوز أرد الإرسال في الهوا")
    assert r["used"][0]["kind"] == "rule"


def test_fast_enough(lib, R):
    R.load()
    t = time.perf_counter()
    for _ in range(50):
        decide(R, BACK)
    assert (time.perf_counter() - t) / 50 < 0.05


# الترقية
def test_old_library_rows_survive_the_upgrade(tmp_path, monkeypatch):
    full = list(D.MIGRATIONS)
    n = next(i for i, m in enumerate(full) if "kb_item_v1" in m)
    monkeypatch.setattr(D, "MIGRATIONS", full[:n])
    old = DB(tmp_path / "a.db")
    with old._conn() as c:
        c.execute("INSERT INTO kb_source(id,kind,publisher,title,url,licence,class,access) VALUES ('s','coach','p','t','https://a.b','x','D','link_only')")
        c.execute("INSERT INTO kb_item(id,kind,category,name_ar,name_en,body,evidence,origin,version,content_hash,status,reviewer,reviewed_at,note,locked,active,created_at,updated_at) VALUES ('gkb.m.mine','mistake','lob','لي','Mine','{}','admin','admin',4,'h','approved','Sara',5,'n',1,1,1,2)")
        c.execute("INSERT INTO kb_item_source VALUES ('gkb.m.mine','s')")
    monkeypatch.setattr(D, "MIGRATIONS", full)
    s = Store(DB(tmp_path / "a.db"))
    s.sync()
    x = s.get("gkb.m.mine")
    assert x["version"] == 4 and x["reviewer"] == "Sara" and x["status"] == "approved" and x["sources"][0]["id"] == "s"
    with s.db._conn() as c:
        assert c.execute("SELECT COUNT(*) FROM kb_item_v1").fetchone()[0] == 1 and not c.execute("PRAGMA foreign_key_check").fetchall()


# الواجهة
def test_api(app):
    assert app.get("/api/library/options").json()["situation"]["me"]["values"]
    assert app.get("/api/library/search", params=dict(q="لوب")).json() and app.get("/api/library/search", params=dict(q="x", kind="plan")).status_code == 422
    assert len(app.get("/api/library/rules").json()) == 93 and len(app.get("/api/library/technique/gkb.t.bandeja").json()["phases"]) == 14
    assert app.get("/api/library/item/gkb.p.s30").status_code == 404 and app.get("/api/library/item/gkb.a.bandeja").json()["sources"]
    d = app.post("/api/library/decide", json=dict(situation=BACK)).json()
    assert d["best"]["because"]
    assert app.post("/api/library/decide", json=dict(situation=dict(me="moon"))).status_code == 422
    assert app.post("/api/library/decide", json=dict(situation=BACK, player="nope")).status_code == 404
    assert app.post("/api/library/brief", json={}).status_code == 422
    assert app.post("/api/library/brief", json=dict(q="اللوب حقي قصير")).json()["used"]


def test_other_accounts_cannot_use_my_player_or_the_admin(tmp_path, monkeypatch):
    a = create_app(start_worker=False, with_accounts=True)
    one, two, nobody = TestClient(a), TestClient(a), TestClient(a)
    for c, e in ((one, "one@example.com"), (two, "two@example.com")):
        assert c.post("/signup", data=dict(email=e, password="long-password-1", agree="1"), follow_redirects=False).status_code == 303
    monkeypatch.setenv("PADEL_ADMIN", "one@example.com")
    with a.state.db._conn() as c:
        uid = c.execute("SELECT id FROM user WHERE email='one@example.com'").fetchone()[0]
    pid = a.state.db.add_player(uid, Profile(name="س", side="right", hand="left").model_dump())
    ask = lambda c: c.post("/api/library/decide", json=dict(situation=BACK, player=pid)).status_code
    assert ask(one) == 200 and ask(two) == 404
    assert nobody.post("/api/library/decide", json=dict(situation=BACK), follow_redirects=False).status_code == 303
    assert one.get("/admin/kb/try").status_code == 200 and two.get("/admin/kb/try").status_code == 404
    assert two.post("/admin/kb/rollback", data=dict(id="gkb.m.lob.short", revision="x")).status_code == 404
    K.overlay(set(), {})


def test_pages_open(app):
    for i in ("gkb.l.play.double_bounce", "gkb.n.bandeja", "gkb.f.split", "gkb.a.bandeja", "gkb.h.no_hit_through", "gkb.o.split", "gkb.z.service_box_left", "gkb.t.bandeja"):
        for lang in ("ar", "en"):
            app.cookies.set("lang", lang)
            assert app.get("/library/" + i).status_code == 200, i
    ind = next(i for i, x in library().items.items() if x["kind"] == "indicator")
    assert app.get("/library/" + ind).status_code == 200 and app.get("/library?c=rules").status_code == 200 and app.get("/library?c=terms").status_code == 200
    assert app.get("/admin/kb").status_code == 200
    assert "gkb.h." in app.get("/admin/kb/try", params=BACK).text and app.get("/admin/kb/try").status_code == 200
    for k in ("rule", "term", "movement", "action", "choice", "indicator", "zone", "phase"):
        assert app.get(f"/admin/kb/item?kind={k}").status_code == 200


def test_admin_restores_a_version(app):
    i, lib = "gkb.c.lob.short", app.app.state.lib
    was = lib.get(i)["body"]
    b = dict(was, cue=dict(en="New", ar="جديد"))
    assert app.post("/admin/kb/item", data=dict(id=i, kind="correction", category="lob", name_ar="أ", name_en="A", body=json.dumps(b), sources="")).status_code == 200
    h = lib.history(i)[0]["id"]
    assert "New" in app.get(f"/admin/kb/item?id={i}&old={h}").text
    app.post("/admin/kb/rollback", data=dict(id=i, revision=h))
    assert lib.get(i)["body"] == was and app.post("/admin/kb/rollback", data=dict(id=i, revision="x")).status_code == 422


def test_clip_lessons_follow_the_shot_and_do_not_judge_unknown_times(lib):
    from web.engine_pages import clip_lessons
    S = lambda **k: dict(id="s1", t=2.0, sure=True, how="ball", values={}, who=dict(signs=[])) | k
    r = dict(shot="bandeja", shots=[S(kind="bandeja", values=dict(hand_up_s=0.4)), S(kind="serve"), S(kind="volley"), S(kind="ground", who=dict(signs=[dict(key="backhand_side")]))])
    got = {x["id"]: x for x in clip_lessons(lib, r)}
    assert set(got) == {"gkb.t.bandeja", "gkb.t.serve", "gkb.t.backhand"}        # فولي بدون جهة واضحة: ما نخمّن
    assert got["gkb.t.bandeja"]["times"][0]["late"] and all(len(x["steps"]) >= 3 for x in got.values())
    for bad in (dict(how="motion"), dict(sure=False), dict(values={})):
        assert not clip_lessons(lib, dict(shot="bandeja", shots=[S(kind="bandeja", **{"values": dict(hand_up_s=0.4)} | bad)]))[0]["times"]
