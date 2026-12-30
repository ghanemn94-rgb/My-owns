"""المكتبة: الاستيراد، البحث، ملاءمة اللاعب، الكوتش، ولوحة الإدارة. بيانات المحتوى حقيقية، واللاعبين والأسئلة من عندنا."""

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from padel import db as D, knowledge as K
from padel.coach import history
from padel.db import DB
from padel.library import RELS, coach, library, plan, quality
from padel.library.store import Store
from padel.profile import Profile
from web.app import create_app

# أسئلة بكلام لاعبين، وأي عنصر من هذي يعتبر جواب صحيح في أول 5
ASK = [
    ("ليش السماش حقي يروح في الشبكة", "smash"), ("الكبسة حقتي ضعيفة", "smash"), ("كيف ادافع عن الكورة اللي تجي في الزاوية", "corner double_glass"), ("خويي ما يتكلم معي", "partner_sync pair. no_call"), ("متى اتقدم للشبكة", "net_position stay_back transition approach"),
    ("وش الفرق بين البانديخا والفيبورا", "lob_vibora_or_bandeja"), ("اللوب حقي دايم قصير", "m.lob.short"), ("الكورة تلصق في جسمي عند القزاز", "glass.too_close"), ("كيف أرد إرسال سريع", "fast_serve return"), ("وين أرسل", "serve"),
    ("معصمي يتحرك في الباكهاند", "backhand.wrist"), ("أتأخر في تجهيز المضرب", "late shadow_prep racket"), ("كل الكور تروح على شريكي", "fridge"), ("كيف ألعب التشيكيتا", "chiquita"), ("أوقف في نص الملعب", "no_mans_land"),
    ("my lob is always short", "m.lob.short"), ("when should I use the gancho", "gancho"), ("ball in the middle, who takes it", "middle"), ("how do I return a fast serve", "return"), ("my volley floats up and they attack it", "volley"),
    ("they smash hard, what do I do", "smash_coming block_smash_back smash_run defensive"), ("I run backwards for lobs", "backpedal turn_run cross_step moving_back"), ("drop shot goes into the net", "drop"), ("split step timing", "split"),
]

# أسئلة انكتبت بعد ما خلص البحث، وما عدلناه عشانها. هذي الدرجة الصادقة
NEW=[("كل ما رفعت الكورة فوق المنافس يكبسها","m.lob.short lob"),("الكورة تطلع برا الملعب إذا ضربت من فوق","smash out bandeja over vibora"),("أحس إني ثقيل وما ألحق على الكور","footwork late move split ready recovery"),("كيف ألعب لما الكورة تضرب الجدار اللي وراي","glass back_wall wall"),("شريكي قدام وأنا ورا","pair stay_back net_position partner one_up staggered"),("خصمي يعطيني كور واطية عند رجولي","low_volley low feet volley half"),("أبغى أفوز بالنقطة بهدوء بدون قوة","chiquita lob patience drop slow bandeja early point"),("إرسالي يطيح في الشبكة كثير","serve"),("يدي تتعب وكوعي يعورني","grip tight elbow"),("كيف أهدّي اللعب إذا أنا مضغوط","defen lob slow"),
("the ball dies in my feet at the net","low_volley feet low half"),("opponents keep lobbing over us","lob back moving bandeja vibora turn_run cross backpedal overhead"),("I get stuck when the ball hits two walls","double corner"),("we both go for the same ball","middle call partner"),("I swing too big at the net","volley swing punch"),("I'm always facing the net with my chest when I hit","turn chest sideways no_turn"),("where should I aim to keep them back","target deep depth aim lob"),("ball bounces too high on my serve","serve"),("we lose points right after we get to the net","net first_volley transition approach volley early"),("what shot when they are both at the net","lob chiquita both_net passing defen")]


@pytest.fixture
def lib(tmp_path):
    s = Store(DB(tmp_path / "x.db"))
    s.sync()
    yield s
    K.overlay(set(), {})


@pytest.fixture
def app(tmp_path):
    a = create_app(start_worker=False)
    a.state.pid = a.state.db.add_player("local", Profile(name="سعد", side="right", hand="right").model_dump())
    yield TestClient(a), a.state
    K.overlay(set(), {})


def test_content_is_complete_and_bilingual(lib):
    r = quality.report(lib)
    assert r["kinds"]["technique"]["n"] >= 25 and not r["untranslated"] and not r["no_source"] and not r["percent_without_source"] and not r["licence_mismatch"]
    assert not any(v for k in ("mistake", "correction", "drill", "scenario", "study") for v in r["gaps"][k].values())
    assert all(x["reviewed"] == 0 for x in r["kinds"].values())      # ما نقول انراجع وهو ما انراجع
    b = library()
    assert {(b.items[a]["kind"], rel, b.items[z]["kind"]) for a, rel, z in b.links} <= RELS
    assert {m["id"] for m in K.kb()["mistakes"]} <= set(b.items)      # المرجع القديم كامل
    V = [x for x in b.items.values() if x["kind"] == "video"]
    assert all(not x["body"]["watched"] and x["evidence"] == ("captions_read" if x["body"]["opened"] == "captions" else "title_match" if x["body"]["matched_by"] == "title" else "summary_match") for x in V)
    assert all((x["body"]["matched_by"] in ("title", "summary", "page")) for x in V)


def test_one_coach_seen_twice_is_one_source():
    b = library()
    for x in b.items.values():
        if x["evidence"] == "multi_source" and x["kind"] in ("mistake", "drill") and any(":" in s for s in x["sources"]):
            assert len({b.sources[s]["publisher"] for s in x["sources"]}) > 1, x["id"]


def test_import_twice_changes_nothing_and_owner_edits_stay(lib):
    assert lib.sync() is None
    n = lib.sync(force=True)
    assert n["unchanged"] == len(library().items) and not n["added"] and not n["updated"]
    x = lib.get("gkb.m.smash.contact_low")
    assert not lib.save(dict(x, name=dict(ar="اسم جديد", en="New name"), sources=[s["id"] for s in x["sources"]]), "owner")
    assert K.get(x["id"])["name"]["ar"] == "اسم جديد"      # يوصل لتقرير المقطع
    assert lib.sync(force=True)["kept"] == 1 and lib.get(x["id"])["name"]["en"] == "New name" and lib.get(x["id"])["version"] == 2
    assert [h["action"] for h in lib.history(x["id"])] == ["edit"]


def test_old_database_gets_the_tables_and_keeps_its_data(tmp_path, monkeypatch):
    p = tmp_path / "old.db"
    monkeypatch.setattr(D, "MIGRATIONS", D.MIGRATIONS[:1])
    old = DB(p)
    pid = old.add_player("a", dict(name="x"))
    monkeypatch.undo()
    new = DB(p)
    assert new.player("a", pid)["profile"]["name"] == "x"
    assert Store(new).sync()["added"] > 600
    with sqlite3.connect(p) as c:
        assert c.execute("PRAGMA user_version").fetchone()[0] == len(D.MIGRATIONS) and not c.execute("PRAGMA foreign_key_check").fetchall()


def test_database_refuses_wrong_links(lib):
    with lib.db._conn() as c:
        for bad in [("gkb.d.lob.tap", "drill", "caused_by", "gkb.r.rushes", "cause"), ("gkb.m.lob.short", "mistake", "caused_by", "gkb.r.nope", "cause"), ("gkb.m.lob.short", "drill", "trains", "gkb.t.serve", "technique")]:
            with pytest.raises(sqlite3.IntegrityError):
                c.execute("INSERT INTO kb_link(src,src_kind,rel,dst,dst_kind) VALUES (?,?,?,?,?)", bad)
    assert not lib.link("gkb.m.lob.short", "trains", "gkb.t.serve", True, "o") and lib.link("gkb.m.lob.short", "caused_by", "gkb.r.rushes", True, "o")


def test_player_questions_find_the_right_page(lib):
    miss = [q for q, want in ASK if not any(w in x["id"] for x in lib.search(q, ("mistake", "technique", "scenario", "drill"), 5) for w in want.split())]
    assert len(miss) <= 2, miss
    assert lib.search("", ()) == [] and lib.search('"*) OR 1=1 --', ()) is not None and lib.search("كيف وش", ()) == []


def test_questions_the_search_was_not_built_on(lib):
    hit = sum(any(w in x["id"] for x in lib.search(q, ("mistake", "technique", "scenario", "drill"), 5) for w in want.split()) for q, want in NEW)
    assert hit >= 16      # 16 من 20 يوم انكتب


def test_rejected_disappears_everywhere(lib):
    i = "gkb.m.smash.contact_behind"
    assert i in {m["id"] for m in K.mistakes("smash")} and not lib.review(i, "approved", "o") and lib.review(i, "rejected", "o")
    assert not lib.get(i) and i not in {x["id"] for x in lib.search("hitting the ball behind the head smash")} and i not in {m["id"] for m in K.mistakes("smash")}
    assert K.get(i)["name"]["en"]      # التقرير القديم يبقى يفتح
    assert lib.review(i, "approved", "o", "مدرب") and lib.get(i)["reviewer"] == "مدرب" and i in {m["id"] for m in K.mistakes("smash")}


def test_drills_respect_injury_people_and_court(lib):
    for inj in ("elbow", "knee", "shoulder", "back"):
        p = dict(people=4, court=True, injuries=[inj])
        for m in library().items.values():
            if m["kind"] == "mistake":
                for d in coach.drills_for(lib, m["id"], p):
                    assert inj not in (d["body"].get("hurts") or []), (inj, d["id"])
    alone = [d for i in ("gkb.m.lob.short", "gkb.m.glass.too_close", "gkb.m.move.late_split") for d in coach.drills_for(lib, i, dict(people=1, court=False))]
    assert alone and all(d["body"]["players"] == 1 for d in alone)


@pytest.mark.parametrize("size,total", [("s10", 10), ("s20", 20), ("s30", 30), ("s45", 45), ("s60", 60)])
def test_sessions_add_up(lib, size, total):
    for prof in (dict(people=4), dict(people=1, court=False), dict(people=2, injuries=["knee"])):
        s = plan.session(lib, prof, ["gkb.m.forehand.no_turn"], "gkb.p." + size)
        assert not s or sum(x["minutes"] for x in s) == total and len({x["drill"]["id"] for x in s if x["drill"]}) == sum(bool(x["drill"]) for x in s)
    assert plan.session(lib, dict(people=4, pain_now=True), ["gkb.m.lob.short"], "gkb.p." + size) == []


def test_packet_marks_what_was_seen_and_how_sure(lib):
    text, ids, _ = coach.packet(lib, "ليش السماش حقي في الشبكة؟", dict(people=2, injuries=["elbow"]), ["gkb.m.smash.contact_behind"])
    assert ids["k1"] == "gkb.m.smash.contact_behind" and text.count("SEEN IN THEIR CLIPS") == 1 and "not checked in their clips" in text and "check:" in text
    assert "No certified coach" in text and len(text) < 7000 and "not watched by us" in text
    assert coach.packet(lib, "كم الساعة في الرياض", {})[0] == ""
    # سؤال ناقص يرجع للي قبله
    assert "gkb.t.chiquita" in coach.packet(lib, "وكيف أتمرن؟", {}, (), ["كيف ألعب التشيكيتا"])[1].values()


def test_injury_and_mind_questions_get_studies(lib):
    for q, want in (("كيف أتجنب إصابة الكوع", "gkb.e."), ("هل التعب الذهني يأثر على لعبي", "gkb.e.mental_fatigue"), ("التواء الكاحل", "gkb.e.ankle_saudi"), ("وش أكثر إصابات البادل", "gkb.e.injury_review")):
        text, ids, _ = coach.packet(lib, q, {})
        assert any(i.startswith(want) for i in ids.values()) and "abstract only" in text and "Limits:" in text, q


def test_non_commercial_papers_are_not_marked_reusable():
    assert not [s for s in library().sources.values() if s["cls"] in ("A", "B") and "-N" in s["licence"]]


def test_library_marks_become_links():
    s = history.pin("ارفعها أعلى [k1]. وتقدم [k9] [c1].", {"k1": "gkb.m.lob.short"})
    assert s == "ارفعها أعلى [gkb.m.lob.short]. وتقدم [c1]."
    parts = history.paint(s, {"c1": "abc"})
    assert dict(lib="gkb.m.lob.short") in parts and dict(clip="abc", n="1") in parts and "[" not in "".join(p.get("text", "") for p in parts)
    assert history.pin_off(s) == "ارفعها أعلى. وتقدم [c1]."


def test_coach_gets_the_library_and_links_back(app, monkeypatch):
    c, st = app
    monkeypatch.setattr("web.clip_pages.available", lambda: True)
    seen = []

    class Say:
        def __init__(self, b): self.b = b
        def say(self, system, turns, *a):
            seen.append((system, turns))
            return "ارفعها أعلى وكمّل بالمضرب [k1]."

    st.chat = Say
    r = c.post(f"/players/{st.pid}/coach", data=dict(q="ليش اللوب حقي قصير؟")).json()
    assert "<library>" in seen[0][0] and "Short lob" in seen[0][0] and {"lib": "gkb.m.lob.short"} in r["parts"] and not r["odd"]
    assert "/library/gkb.m.lob.short" in c.get(f"/players/{st.pid}/coach").text
    c.post(f"/players/{st.pid}/coach", data=dict(q="وكيف أصلحه؟"))
    assert "gkb." not in json.dumps(seen[1][1]) and "Short lob" in seen[1][0]


def test_player_pages_open(app):
    c, st = app
    for u in ("/library", "/library?q=لوب", "/library?c=glass", "/library/gkb.t.bandeja", "/library/gkb.m.glass.too_close", "/library/gkb.s.back.corner_double", "/library/gkb.e.courel_2017", "/library/gkb.c.lob.short", f"/players/{st.pid}/session?size=block6&shot=gkb.t.vibora", f"/players/{st.pid}/plan"):
        for g in ("ar", "en"):
            c.cookies.set("lang", g)
            r = c.get(u)
            assert r.status_code == 200 and "None" not in r.text, u
    assert c.get("/library/gkb.b.serve").status_code == c.get("/library?c=zz").status_code == 404 and c.get(f"/players/{st.pid}/session?size=zz").status_code == 422
    x = c.get("/library?q=<script>alert(1)</script>").text
    assert "<script>alert" not in x


def test_admin_adds_reviews_links_and_moves_files(app):
    c, st = app
    body = json.dumps(dict(fix=dict(ar="سو كذا", en="Do this"), cue=dict(ar="كذا", en="This")))
    new = dict(id="gkb.c.mine", kind="correction", category="lob", name_ar="تصحيحي", name_en="Mine", body=body)
    assert c.post("/admin/kb/item", data=new | dict(body="{bad")).status_code == 422 and c.post("/admin/kb/item", data=new | dict(sources="nope")).status_code == 422
    assert c.post("/admin/kb/item", data=new, follow_redirects=False).status_code == 303
    assert st.lib.get("gkb.c.mine") is None and st.lib.get("gkb.c.mine", hidden=True)["status"] == "draft"      # مسودة ما يشوفها اللاعب
    assert c.post("/admin/kb/link", data=dict(a="gkb.c.mine", rel="practised_by", b="gkb.d.lob.tap")).status_code == 200
    assert c.post("/admin/kb/link", data=dict(a="gkb.c.mine", rel="trains", b="gkb.d.lob.tap")).status_code == 422
    assert c.post("/admin/kb/review", data=dict(id="gkb.c.mine", status="approved")).status_code == 422
    assert c.post("/admin/kb/review", data=dict(id="gkb.c.mine", status="approved", who="أحمد")).status_code == 200 and st.lib.get("gkb.c.mine")
    raw = c.get("/admin/kb/export").content
    n = st.lib.load(raw, "x.json", "o")
    assert n["added"] == n["differs"] == n["invalid"] == 0 and n["same"] > 700
    d = json.loads(raw)
    one = dict(d["items"][0], id="gkb.r.from_file", kind="cause", category="general", body=dict(check=dict(ar="افحص", en="Check")), sources=[])
    changed = next(dict(x, body={}) for x in d["items"] if x["id"] == "gkb.m.lob.short")
    n = st.lib.load(json.dumps(dict(items=[one, changed, dict(id="bad")], links=[dict(src="gkb.m.lob.short", rel="caused_by", dst="gkb.r.from_file")])).encode(), "y.json", "o")
    assert (n["added"], n["differs"], n["invalid"], n["links"]) == (1, 1, 1, 1) and st.lib.get("gkb.m.lob.short")["body"]
    csv = c.get("/admin/kb/export?as=csv&kind=cause").text
    n = sum(x["kind"] == "cause" for x in library().items.values()) + 1      # أسبابنا والسبب اللي انضاف فوق
    assert csv.count("\n") >= n and st.lib.load(csv.encode(), "z.csv", "o")["same"] == n
    assert c.post("/admin/kb/import", files=dict(file=("a.json", b"[1]"))).status_code == 422
    assert c.get("/admin/kb?said=<b>x").status_code == 200 and "<b>x" not in c.get("/admin/kb?said=<b>x").text


def test_only_the_named_admin_opens_the_dashboard(tmp_path, monkeypatch):
    a = create_app(start_worker=False, with_accounts=True)
    who = lambda: TestClient(a)
    boss, other = who(), who()
    for c, e in ((boss, "boss@example.com"), (other, "other@example.com")):
        assert c.post("/signup", data=dict(email=e, password="long-password-1", agree="1"), follow_redirects=False).status_code == 303
    urls = ("/admin/kb", "/admin/kb/item", "/admin/kb/export")
    assert all(c.get(u).status_code == 404 for c in (boss, other) for u in urls)      # بدون PADEL_ADMIN ما يفتح لأحد
    monkeypatch.setenv("PADEL_ADMIN", " Boss@example.com ")
    assert all(boss.get(u).status_code == 200 and other.get(u).status_code == 404 for u in urls)
    assert other.post("/admin/kb/review", data=dict(id="gkb.m.lob.short", status="rejected")).status_code == 404 and a.state.lib.get("gkb.m.lob.short")
    assert who().get("/library", follow_redirects=False).status_code == 303
    K.overlay(set(), {})


def test_csv_cells_cannot_run_as_formulas(lib):
    x = lib.get("gkb.r.rushes")
    lib.save(dict(x, name=dict(ar="=1+1", en="=HYPERLINK(1)"), sources=[]), "o")
    assert "'=HYPERLINK" in lib.dump_csv("cause") and lib.load(lib.dump_csv("cause").encode(), "a.csv", "o")["differs"] == 0


def test_link_check_stays_outside_our_network(monkeypatch):
    monkeypatch.setattr(quality.urllib.request, "getproxies", dict)
    assert quality.probe("http://example.com/") is None and quality.probe("https://127.0.0.1/") is None and quality.probe("https://localhost/x") is None and quality.probe("file:///etc/passwd") is None
