import datetime as dt
import json
import random

import pytest

from conftest import FakeMarket, HALAL, OTHER, utc
from desk import gates, readers, score
from desk.core import DeskError, open_at, shift
from desk.data import news
from desk.data.market import View
from desk.ledger import Ledger
from desk.replay import __main__ as replay

D = dt.date


def sessions(skill, seed=1, days=60, n=40):
    r, out, truth, d = random.Random(seed), {}, {}, D(2027, 1, 4)
    for _ in range(days):
        rows = []
        for i in range(n):
            z = r.gauss(0, 1)
            truth[f"H{i:02d}", d] = 0.02 * z
            rows.append({"symbol": f"H{i:02d}", "score": skill * z + (1 - skill**2) ** 0.5 * r.gauss(0, 1), "halal": i % 4 > 0})
        out[d] = rows
        d = shift(d, 1)
    return out, lambda s, x: truth[s, x]


def test_ic_finds_skill_and_not_noise(table):
    s, ret = sessions(0.15)
    x = score.summary(score.ic_days(s, ret))
    assert x["ic"] > 0.08 and x["t"] > 3
    hits = sum(score.summary(score.ic_days(*sessions(0, seed=k)))["t"] > 2 for k in range(100))
    assert hits <= 8


def test_random_books(table):
    s, ret = sessions(0.3)
    assert score.top_book(s, ret, books=200)["pct_vs_random"] > 0.99
    s, ret = sessions(-0.3)
    assert score.top_book(s, ret, books=200)["pct_vs_random"] < 0.05


def test_ladder():
    good = {"days": 60, "ic": 0.03, "t": 2.5}
    ok = dict(halal_only={"ic": 0.03, "t": 2.0}, book={"pct_vs_random": 0.95, "mean_bps": 3}, holm_ok=True)
    assert gates.level(good, **ok)[0] == 0                                    # بلا استعادي يلزم t = 3
    assert gates.level(good, pooled={"ic": 0.03, "t": 3.1}, **ok)[0] == 1
    assert gates.level({**good, "t": 3.2}, **ok)[0] == 1
    assert gates.level({**good, "t": 3.2}, pooled={"ic": 0.028, "t": 4.0}, **ok)[0] == 1     # الاستعادي لا يخفض المستوى
    assert [gates.step(1, 2, True), gates.step(1, 3, False), gates.step(2, 3, False, False), gates.step(0, 3, True)] == [0, 2, 2, 0]
    assert gates.level({**good, "t": 3.2}, **{**ok, "holm_ok": False})[0] == 0
    assert gates.level({"days": 200, "ic": 0.09, "t": 5}, **ok)[0] == 3
    assert gates.stock_needed(1, 5) == pytest.approx(75000) and gates.stock_needed(3, 5) == 22500
    assert gates.holm({"a": 1.8, "b": 1.7}) == set() and gates.holm({"a": 3.0, "b": 1.7}) == {"a", "b"}
    assert gates.holm({"a": 1.8}) == {"a"} and gates.holm({"a": 1.8, "b": 0, "c": 0}) == set()


def test_lock_and_mix():
    d = [D(2027, 1, 4) + dt.timedelta(i) for i in range(20)]
    c = [(None, 100.0)] + [(x, 100.0 + (10 if i == 5 else 0)) for i, x in enumerate(d)]
    u = [(None, 100.0)] + [(x, 100.0) for x in d]
    assert score.months(score.mix(c, u, 0.7))[2027, 1] == pytest.approx(0)
    assert score.months(score.mix(c, u, 0.7, 0.05))[2027, 1] == pytest.approx(0.07 - 0.0012)


def test_parse_rejects_bad_answers():
    ok = '{"direction": 1, "surprise": 0.5, "priced_in": 0.5, "confidence": 0.8, "reason": "r"}'
    assert readers.parse("news", "text " + ok)["score"] == 0.4
    for bad in ("no json", ok.replace("1,", "9,", 1), ok.replace("0.8", "NaN"), '{"direction": 1}'):
        with pytest.raises((DeskError, KeyError, ValueError)):
            readers.parse("news", bad)
    good, failed = readers.read("news", [{"symbol": "A", "text": "t"}], call=lambda *a: ("oops", "m"))
    assert not good and failed[0]["symbol"] == "A"


def test_packets_window():
    s = D(2027, 1, 5)
    a, b = news.window(s)
    assert a.day == 4 and b == open_at(s) - dt.timedelta(minutes=90)
    x = lambda i, t, e=None, sy=("H01",), h="Head": {"id": i, "at": t.isoformat(), "edited": (e or t).isoformat(), "symbols": list(sy), "head": h, "body": ""}
    items = [x("ok", b), x("early", a), x("late", b + dt.timedelta(minutes=1)), x("edited", b, b + dt.timedelta(hours=1)), x("roundup", b, sy=[f"H{i:02d}" for i in range(9)]), x("dup", b, h="HEAD!")]
    p = news.packets(items, ["H01"], a, b, 1000)
    assert len(p) == 1 and p[0]["text"].count("Head") == 1 and "HEAD!" not in p[0]["text"]


@pytest.fixture
def replay_desk(tmp_path, monkeypatch, table):
    monkeypatch.setattr(replay, "START", D(2026, 8, 3))
    monkeypatch.setattr(replay, "END", D(2026, 10, 30))
    for k, f in (("DIR", tmp_path), ("PACKS", tmp_path / "p")):
        monkeypatch.setattr(replay, k, f)
    monkeypatch.setattr(Ledger, "stamp", lambda self: None)
    monkeypatch.setattr(Ledger, "stamped", lambda self, row: "t")
    market = FakeMarket(HALAL + OTHER)
    src = lambda a, b, sy, c: [{"id": s, "at": b.isoformat(), "edited": b.isoformat(), "symbols": [s], "head": s, "body": ""} for s in sy]
    replay.archive(src, sorted(table), 25)
    return market, Ledger("replay", tmp_path), View(market, utc(2027, 1, 4))


def model(system, text, tier, name="m1"):
    r = random.Random(text)
    return json.dumps({"direction": r.choice([-1, 0, 1]), "surprise": 0, "priced_in": 0, "confidence": round(r.random(), 3)}), name


def test_replay_order_is_enforced(replay_desk, table, tmp_path):
    market, led, view = replay_desk
    with pytest.raises(DeskError):
        replay.read(led, 10, model)                           # قبل التجميد
    with pytest.raises(DeskError, match="تاريخ تدريب"):
        replay.freeze(led, table, "2026-10-31", "alpaca", model)
    with pytest.raises(DeskError, match="DESK_TIER_A"):
        replay.freeze(led, table, "2026-06-30", "alpaca")
    replay.freeze(led, table, "2026-06-30", "alpaca", model)
    with pytest.raises(DeskError):
        replay.judge(led, view)                               # قبل ختم التوقعات
    replay.read(led, 120, model)
    with pytest.raises(DeskError, match="ليس القارئ"):
        replay.read(led, 120, lambda *a: model(*a, name="m2"))
    kept, packs = replay.reads(led).read_text(), replay.PACKS.read_text()
    replay.reads(led).unlink()
    with pytest.raises(DeskError, match="ملف القراءات"):      # حذف القراءات لإعادتها ينكشف
        replay.read(led, 120, model)
    replay.reads(led).write_text(kept)
    replay.PACKS.unlink()
    with pytest.raises(DeskError, match="archive"):
        replay.read(led, 120, model)
    replay.PACKS.write_text(packs)                            # أرشيف أُعيد بناؤه مطابقاً يُكمل
    stubborn = lambda s, t, tier: ("I cannot help", "m1") if "H07" in t and "2026-08-1" in t else model(s, t, tier)
    replay.read(led, 10**6, stubborn)
    assert led.of("replay_seal")[0]["data"]["failed"] > 0     # الفاشل يُعدّ ولا يمنع الختم

    real, market.us = market.us, lambda s: (_ for _ in ()).throw(DeskError("429"))
    with pytest.raises(DeskError, match="429"):
        replay.judge(led, view)
    assert not led.of("replay_open")                          # عطل الأسعار لا يحرق الاختبار
    market.us = lambda s: ([], {}, {}) if s == "X03" else real(s)
    out = replay.judge(led, view)
    assert out["ic"]["days"] > 50 and abs(out["ic"]["t"]) < 3.5 and out["no_price"] > 0
    for other in (led, Ledger("replay", tmp_path / "second")):
        with pytest.raises(DeskError):
            replay.PACKS.write_text("different archive\n") if other is not led else None
            replay.judge(other, view) if other is led else replay.freeze(other, table, "2026-06-30", "alpaca", model)
