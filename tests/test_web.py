"""التطبيق من الرفع للحذف، مع محلل صور وهمي وبدون نت."""

import json
import re
import time

import pytest
from fastapi.testclient import TestClient

from padel.storage import MatchFiles
from web import app as webapp
from web import jobs, md


@pytest.fixture
def ctx(tmp_path, monkeypatch):
    monkeypatch.setattr("padel.config.DATA_DIR", tmp_path)
    monkeypatch.delenv("PADEL_PASSCODE", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    a = webapp.create_app(start_worker=False)
    with TestClient(a) as c:
        yield c, a.state.db, a.state.worker


def player(c, **kw):
    r = c.post("/players/new", data=dict(name="سالم", side="right", hand="right") | kw, follow_redirects=False)
    assert r.status_code == 303, r.text
    return r.headers["location"].split("player=")[1]


def match(c, pid):
    r = c.post(f"/new?player={pid}", data=dict(kind="friendly", side="left", consent="1"), follow_redirects=False)
    assert r.status_code == 303, r.text
    return r.headers["location"].split("/")[-1]


def test_only_three_questions_are_required(ctx):
    c, db, _ = ctx
    page = c.get("/players/new").text
    assert set(re.findall(r'name="(\w+)"[^>]*required', page)) == {"name", "side", "hand"}
    pid = player(c)
    assert c.get("/").status_code == 200 and "سالم" in c.get("/").text
    r = c.post("/players/new", data=dict(name="س", side="right"), follow_redirects=False)
    assert r.status_code == 422 and "بأي يد تلعب" in r.text
    r = c.post(f"/players/{pid}", data=dict(name="سالم", side="left", hand="right", injuries=["knee", "elbow"], pain_now="1", weight_kg="82"), follow_redirects=False)
    p = db.player("local", pid)["profile"]
    assert r.status_code == 303 and p["side"] == "left" and p["pain_now"] is True and set(p["injuries"]) == {"knee", "elbow"}
    assert re.search(r'value="knee" checked', c.get(f"/players/{pid}").text)


def test_consent_is_required(ctx):
    c, *_ = ctx
    r = c.post(f"/new?player={player(c)}", data=dict(kind="friendly", side="left"))
    assert r.status_code == 422 and "موافقة" in r.text


def test_upload_resumes_and_delete_wipes_everything(ctx, tmp_path):
    c, db, _ = ctx
    mid = match(c, player(c))
    body = bytes(range(256)) * 40
    assert c.put(f"/m/{mid}/chunk?offset=0&total={len(body)}", content=body[:4000]).json() == {"offset": 4000, "done": False}
    r = c.put(f"/m/{mid}/chunk?offset=0&total={len(body)}", content=body[:4000])        # نفس القطعة مرتين بعد انقطاع
    assert r.status_code == 409 and r.json()["offset"] == 4000
    assert c.get(f"/m/{mid}/offset").json() == {"offset": 4000}
    assert c.put(f"/m/{mid}/chunk?offset=4000&total={len(body)}", content=body[4000:]).json()["done"]
    f = MatchFiles("local", mid, tmp_path)
    assert f.path("original").read_bytes() == body and db.match("local", mid)["status"] == "queued"
    assert c.put(f"/m/{mid}/chunk?offset=0&total=5", content=b"12345").status_code == 409
    d = f.dir
    assert c.post(f"/m/{mid}/delete", follow_redirects=False).status_code == 303
    assert not d.exists() and c.get(f"/m/{mid}").status_code == 404


def test_bad_video_gives_a_clear_message(ctx, tmp_path):
    c, db, w = ctx
    mid = match(c, player(c))
    c.put(f"/m/{mid}/chunk?offset=0&total=5", content=b"12345")
    w.run(db.next_job())
    m = db.match("local", mid)
    assert m["status"] == "failed" and re.search("[ء-ي]", m["error"]) and "Traceback" not in m["error"]
    page = c.get(f"/m/{mid}").text
    assert m["error"] in page and "ارفع فيديو ثاني" in page
    c.post(f"/m/{mid}/restart")
    assert db.match("local", mid)["status"] == "uploading" and c.get(f"/m/{mid}/offset").json()["offset"] == 0


def test_drive_links():
    fid = "1AbCdEfGhIjKlMnOpQrStUvWxYz012345"
    assert jobs.drive_id(f"https://drive.google.com/file/d/{fid}/view?usp=sharing") == fid
    assert jobs.drive_id(f"https://drive.google.com/open?id={fid}") == fid
    for bad in (f"https://evil.example/file/d/{fid}", f"http://169.254.169.254/drive.google.com/file/d/{fid}", "file:///etc/passwd", ""):
        assert jobs.drive_id(bad) is None


def test_other_sites_and_unknown_ids_are_refused(ctx):
    c, *_ = ctx
    pid = player(c)
    assert c.post(f"/players/{pid}/delete", headers={"Origin": "https://evil.example"}).status_code == 403
    assert c.get("/m/zzz").status_code == 404 and c.get("/m/..%2f..%2fetc/video").status_code == 404
    assert c.get("/players/nope").status_code == 404


def test_passcode_protects_everything(tmp_path, monkeypatch):
    monkeypatch.setattr("padel.config.DATA_DIR", tmp_path)
    monkeypatch.setenv("PADEL_PASSCODE", "s3cret-code")
    with TestClient(webapp.create_app(start_worker=False)) as c:
        assert c.get("/", follow_redirects=False).headers["location"] == "/login"
        assert c.post("/login", data=dict(passcode="x")).status_code == 401
        c.post("/login", data=dict(passcode="s3cret-code"))
        assert c.get("/", follow_redirects=False).status_code == 200
    monkeypatch.setenv("PADEL_PASSCODE", "123")
    with pytest.raises(SystemExit):
        webapp.safe_host("0.0.0.0")
    webapp.safe_host("127.0.0.1")


def test_setup_is_validated_and_restart_resumes(ctx, tmp_path):
    c, db, w = ctx
    mid = match(c, player(c))
    f = MatchFiles("local", mid, tmp_path)
    f.write_json("view.json", dict(size=[1920, 1080], duration=600.0, fixed=True, court=None, court_conf=0.0, notes=["الإضاءة ضعيفة"], pick_time=60))
    db.update_match("local", mid, status="setup")
    page = c.get(f"/m/{mid}/setup")
    data = json.loads(re.search(r'id="data">(.*?)</script>', page.text, re.S).group(1))
    assert page.status_code == 200 and len(data["points"]) == 4 and "الإضاءة ضعيفة" in page.text
    line = {k: [100 * (i + 1), 100] for i, k in enumerate(data["points"])}
    assert c.post(f"/m/{mid}/setup", json=dict(court_points=line, tap=dict(t=60, x=.5, y=.5))).status_code == 422
    assert c.post(f"/m/{mid}/setup", json=dict(court_points=data["points"], tap=dict(t=60, x=5, y=.5))).status_code == 422
    r = c.post(f"/m/{mid}/setup", json=dict(court_points=data["points"], tap=dict(t=60, x=.5, y=.5)))
    assert r.status_code == 200 and db.match("local", mid)["status"] == "queued"
    db.update_match("local", mid, status="running")
    db.requeue_running()
    m = db.next_job()
    assert m["id"] == mid and m["stage"] == "analyze"


def test_guide_renders():
    h = str(md.render("# عنوان\n- **أ** <script>\n- ب\n\n| س | ص |\n|---|---|\n| 1 | 2 |\n"))
    assert "<h1>عنوان</h1>" in h and "<b>أ</b> &lt;script&gt;" in h and h.count("<tr>") == 2 and "<th>س</th>" in h and "<td>1</td>" in h
