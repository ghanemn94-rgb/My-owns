"""التعلم من التصحيحات. أرقام مصنوعة، مو ضربات حقيقية."""

import numpy as np
import pytest

from padel import config, learn
from padel.db import DB
from padel.storage import MatchFiles

R = np.random.default_rng(3)


def shot(kind, far=0.0):
    """نوعين واضح الفرق بينهم في الأرقام، والقواعد دايم تقول bandeja."""
    f = (np.full(17, 1.0 if kind == "ground" else -1.0) + R.normal(0, 0.25, 17) + far).round(3).tolist()
    return dict(facts=f, rule="bandeja", truth=kind)


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ACCOUNTS", False)
    d = DB(tmp_path / "padel.db")
    d.pid = d.add_player("local", dict(name="x"))
    return d


def clip(db, kinds, owner="local", pid=None):
    m = db.add_match(owner, pid or db.pid, dict(kind="clip"))
    S = [dict(id=f"s{i * 200:07d}", t=i * 2.0) | shot(k) for i, k in enumerate(kinds, 1)]
    f = MatchFiles(owner, m, db.path.parent)
    f.ensure()
    f.write_json("clip.json", dict(shots=[{k: s[k] for k in ("id", "t", "facts", "rule")} for s in S]))
    for s in S:
        db.add_correction(owner, m, s["id"], "kind", "bandeja", s["truth"])
    return m


def test_nothing_is_learned_without_consent_or_from_few(db):
    one = learn.Learner(db)
    for _ in range(3):
        clip(db, ["ground", "bandeja"])
    assert one.confirmed() == [] and one.step(force=True) is None
    db.add_consent("local", "training", True)
    r = one.step(force=True)
    assert r["shots"] == 6 and not r["ok"] and r["why"] == "few" and one.current() == (0, [])


def test_better_version_goes_in_and_can_be_undone_and_deleted_clips_leave_it(db):
    one = learn.Learner(db)
    db.add_consent("local", "training", True)
    ms = [clip(db, ["ground", "bandeja", "ground"]) for _ in range(12)]
    r = one.step()
    assert r["ok"] and r["before"] == 12 and r["after"] > 30 and r["broke"] == 0
    v, E = one.current()
    assert v and len(E) == 36 and learn.guess(E, shot("ground")["facts"], "bandeja") == "ground" and learn.guess(E, shot("bandeja")["facts"], "bandeja") is None
    assert learn.guess(E, shot("ground", far=9)["facts"], "bandeja") is None        # ما تشبه شيء نعرفه
    assert one.step() is None                       # ما فيه تصحيحات جديدة
    db.add_consent("local", "training", False)      # سحب موافقته
    assert one.current()[1] == []
    db.add_consent("local", "training", True)
    with db._conn() as c:
        c.execute("DELETE FROM match WHERE id=?", (ms[0],))
    assert len(one.current()[1]) == 33
    assert one.undo() == 0 and one.current() == (0, [])


def test_version_that_breaks_a_type_is_refused():
    good = [dict(clip=f"c{i}", **shot("ground")) for i in range(12) for _ in range(3)]
    # بانديخا قليلة أرقامها مثل الأرضية: التعلم يخربها
    bad = [dict(clip=f"c{i}", facts=shot("ground")["facts"], rule="bandeja", truth="bandeja") for i in range(4)]
    r = learn.trial(good + bad, [])
    assert r["after"] > r["before"] and not r["ok"] and r["why"] == "worse"


def test_other_owner_needs_their_own_consent(db, monkeypatch):
    monkeypatch.setattr(config, "ACCOUNTS", True)
    a, b = db.add_user("a@x.test", "h", "ar"), db.add_user("b@x.test", "h", "ar")
    db.update_user(a, train_ok=1)
    for u in (a, b):
        clip(db, ["ground"], u, db.add_player(u, dict(name=u)))
    assert {e["owner"] for e in learn.Learner(db).confirmed()} == {a}
