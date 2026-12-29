"""الحذف التلقائي، والنسخ الاحتياطي، واسترجاع كلمة السر، وسجل الموافقات."""

import re
import socketserver
import sqlite3
import threading
import time

import pytest
from fastapi.testclient import TestClient

from padel import care, cli, config, mail
from padel.db import DB
from padel.storage import MatchFiles
from web import app as webapp, auth

DAY = 86400


@pytest.fixture
def two(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    for k in ("PADEL_PASSCODE", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    a = webapp.create_app({}, start_worker=False, with_accounts=True)
    with TestClient(a) as x, TestClient(a) as y:
        yield x, y, a.state.db


def join(c, e):
    c.post("/signup", data=dict(email=e, password="long-enough-1", agree="1"))


def old_match(db, owner, days, status="done", kind="clip"):
    pid = db.add_player(owner, dict(name="س"))
    mid = db.add_match(owner, pid, dict(kind=kind))
    f = MatchFiles(owner, mid, db.path.parent).ensure()
    for n in ("video.mp4", "person.npz", "fix-ar.mp4", "poster.jpg", "report.json", "original"):
        f.path(n).write_bytes(b"{}")
    db.update_match(owner, mid, status=status)
    with sqlite3.connect(db.path) as c:
        c.execute("UPDATE match SET created_at=? WHERE id=?", (time.time() - days * DAY, mid))
    return mid, f


def test_old_videos_go_and_the_report_stays(two):
    x, y, db = two
    join(x, "a@b.co"), join(y, "c@d.co")
    a, c = db.user(email="a@b.co")["id"], db.user(email="c@d.co")["id"]
    _, old = old_match(db, a, 40)
    _, new = old_match(db, a, 5)
    _, busy = old_match(db, a, 40, "queued")
    half, up = old_match(db, a, 40, "setup")
    _, other = old_match(db, c, 400)
    assert care.sweep(db) == 0 and old.has("video.mp4")          # ما اختار أحد شيء
    r = x.post("/account/keep", data=dict(days=30))
    assert db.user(email="a@b.co")["keep_days"] == 0 and "<bdi>2</bdi>" in r.text        # يسأل قبل
    x.post("/account/keep", data=dict(days=30, sure="1"))
    assert care.sweep(db) == 2
    assert not any(old.has(n) for n in ("video.mp4", "person.npz", "fix-ar.mp4", "original")) and old.has("report.json") and old.has("poster.jpg")
    assert new.has("video.mp4") and busy.has("video.mp4") and other.has("video.mp4")
    assert not up.has("video.mp4") and db.match(a, half)["status"] == "uploading"
    assert care.sweep(db) == 0
    assert x.post("/account/keep", data=dict(days=7, sure="1")).status_code == 422


def test_backup_restores_and_never_overwrites(tmp_path):
    db = DB(tmp_path / "data" / "padel.db")
    mid, _ = old_match(db, "local", 1)
    to = tmp_path / "copies"
    got = care.backup(db, to)
    assert not list(got.rglob("*.mp4")) and list(got.rglob("report.json"))
    assert care.restore(got, tmp_path / "back") == dict(player=1, match=1)
    assert DB(tmp_path / "back" / "padel.db").match("local", mid)["id"] == mid
    with pytest.raises(ValueError):
        care.restore(got, tmp_path / "back")
    with pytest.raises(ValueError):
        care.backup(db, tmp_path / "data" / "in")
    (got / "padel.db").write_bytes((got / "padel.db").read_bytes()[:3000])
    with pytest.raises(ValueError):
        care.restore(got, tmp_path / "bad")
    assert not (tmp_path / "bad").exists()


def test_backup_keeps_the_newest_and_leaves_other_folders(tmp_path, monkeypatch):
    db, to = DB(tmp_path / "data" / "padel.db"), tmp_path / "copies"
    (to / "mine").mkdir(parents=True)
    names = iter(f"grow-20260101-00000{i}" for i in range(4))
    monkeypatch.setattr(care.time, "strftime", lambda *_: next(names))
    for _ in range(4):
        care.backup(db, to, keep=2)
    assert sorted(p.name for p in to.iterdir()) == ["grow-20260101-000002", "grow-20260101-000003", "mine"]


class Box(socketserver.StreamRequestHandler):
    """سيرفر إيميل صغير على هذا الجهاز، عشان نجرب الإرسال نفسه."""
    got: list = []

    def handle(self):
        say = lambda s: self.wfile.write((s + "\r\n").encode())
        say("220 hi")
        while line := self.rfile.readline().decode().strip():
            if line[:4].upper() in ("EHLO", "HELO"):
                say("250 ok")
            elif line.upper() == "DATA":
                say("354 go")
                body = b""
                while (x := self.rfile.readline()) != b".\r\n":
                    body += x
                self.got.append(body)
                say("250 ok")
            elif line.upper() == "QUIT":
                say("221 bye")
                return
            else:
                say("250 ok")


def test_forgotten_password_by_email(two, monkeypatch):
    import email
    x, y, db = two
    join(x, "a@b.co")
    assert "مو مشغّل" in y.get("/forgot").text and y.post("/forgot", data=dict(email="a@b.co")).status_code == 503
    Box.got.clear()
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Box) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        monkeypatch.setattr(config, "MAIL", f"smtp://127.0.0.1:{s.server_address[1]}")
        monkeypatch.setattr(config, "MAIL_FROM", "app@example.com")
        monkeypatch.setattr(config, "URL", "https://app.example")
        assert mail.ready()
        a = y.post("/forgot", data=dict(email="nobody@b.co"))
        b = y.post("/forgot", data=dict(email="A@b.co"), headers={"host": "testserver"})
        assert a.status_code == b.status_code == 200 and a.text == b.text        # ما ينعرف مين عنده حساب
        for _ in range(100):
            if Box.got:
                break
            time.sleep(0.05)
        s.shutdown()
    assert len(Box.got) == 1
    m = email.message_from_bytes(Box.got[0])
    link = re.search(r"https://app\.example(/reset\?k=\S+)", m.get_payload(decode=True).decode()).group(1)
    k = link.split("k=")[1]
    assert k not in " ".join(str(r) for r in sqlite3.connect(db.path).execute("SELECT * FROM reset").fetchall())
    assert 'name="password"' in y.get(link).text
    assert y.post("/reset", data=dict(k=k, password="short")).status_code == 422
    assert y.post("/reset", data=dict(k=k, password="brand-new-pass"), follow_redirects=False).status_code == 303
    assert y.get("/account").status_code == 200 and x.get("/account", follow_redirects=False).status_code == 303
    assert y.post("/reset", data=dict(k=k, password="again-again-1")).status_code == 410
    y.post("/logout")
    assert y.post("/login", data=dict(email="a@b.co", password="brand-new-pass"), follow_redirects=False).status_code == 303


def test_reset_link_expires_and_new_one_cancels_old(two):
    x, _, db = two
    join(x, "a@b.co")
    u = db.user(email="a@b.co")["id"]
    k = lambda s: auth.reset_link(db, u, s).split("k=")[1]
    assert not db.reset_ok(auth.token_hash(k(-1)))
    a, b = k(60), k(60)
    assert not db.reset_ok(auth.token_hash(a)) and db.reset_ok(auth.token_hash(b))


def test_forgot_is_limited(two, monkeypatch):
    _, y, _ = two
    monkeypatch.setattr(mail, "ready", lambda: True)
    monkeypatch.setattr(mail, "send", lambda *a: None)
    assert [y.post("/forgot", data=dict(email=f"u{i}@b.co")).status_code for i in range(11)] == [200] * 10 + [429]


def test_consents_are_logged_and_exported(two):
    x, _, db = two
    join(x, "a@b.co")
    x.post("/account/training", data=dict(ok="1")), x.post("/account/training", data={})
    c = x.get("/account/export").json()["consents"]
    assert [(q["kind"], q["agreed"]) for q in c] == [("terms", 1), ("training", 1), ("training", 0)] and all(q["version"] == config.TERMS for q in c)
    x.post("/account/delete", data=dict(password="long-enough-1"))
    assert not sqlite3.connect(db.path).execute("SELECT COUNT(*) FROM consent").fetchone()[0]


def test_commands_work(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    db = DB()
    db.add_user("a@b.co", "x", "ar")
    run = lambda *a: (monkeypatch.setattr("sys.argv", ["padel", *map(str, a)]), cli.main())
    run("backup", tmp_path / "c")
    run("restore", care.copies(tmp_path / "c")[0], tmp_path / "r")
    run("account", "link", "a@b.co")
    assert "/reset?k=" in capsys.readouterr().out
