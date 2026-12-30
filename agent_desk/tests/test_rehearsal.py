"""إعادة تشغيل متتابعة لثلاثة أشهر حتى بطاقة الشهر: عطل، تغيير التوقيت الصيفي، يوم فاشل، وتجزئة وتوزيع."""
import datetime as dt
import json
import random
import re

import pytest

from conftest import HALAL, OTHER, FakeMarket, utc
from desk import freeze, paper, run_daily, run_month, score
from desk.core import NY, UTC, close_at, is_session, open_at, shift
from desk.data.market import View
from desk.ledger import Ledger

D = dt.date
FIRST, LAST = D(2026, 12, 31), D(2027, 3, 31)
FAIL_DAY = D(2027, 1, 20)


def fake_news(start, end, symbols, content=False):
    t = end - dt.timedelta(minutes=1)
    r = random.Random(str(end))
    names = r.sample([s for s in symbols if s not in ("SPUS", "GLD")], 30)
    head = lambda i: "Reports fourth quarter results" if i < 6 else "Wins new contract"
    return [{"id": f"{s}{end:%m%d%H}", "at": t.isoformat(), "edited": t.isoformat(), "symbols": [s], "head": f"{s} {head(i)}", "body": "Text."} for i, s in enumerate(names)]


def fake_model(system, text, tier):
    if "p_fail" in system:
        return '{"p_fail": 0.4, "reason": "x"}', "m1"
    if "positions" in system:
        syms = re.findall(r"^(H\d\d),", text, re.M)[:5]
        return json.dumps({"positions": [{"symbol": s, "weight": 0.4, "expected_excess_pct": 1, "confidence": 0.5, "reason": "x"} for s in syms]}), "m1"
    r = random.Random(text)
    return json.dumps({"direction": r.choice([-2, -1, 0, 1, 2]), "surprise": 0.5, "priced_in": 0.2, "confidence": round(r.random(), 2), "reason": "x"}), "m1"


@pytest.fixture(scope="module")
def desk(tmp_path_factory):
    market, folder = FakeMarket(HALAL + OTHER), tmp_path_factory.mktemp("led")
    for s in ("SPUS", "H05"):                                 # توزيع وتجزئة في المنتصف
        market.data[s][1]["2027-02-10"] = 1.0
    market.data["SPUS"][2]["2027-02-17"] = 2.0                # السلسلة بوحدات ما بعد التجزئة، والسعر الفعلي قبلها ضعفها
    d = FIRST
    while d <= LAST:
        table = {s: {"symbol": s, "name": s, "type": "etf" if s in ("SPUS", "GLD") else "stock", "status": "HALAL" if s in HALAL else "NOT_HALAL", "checked": d.replace(day=1).isoformat()} for s in HALAL + OTHER}
        c = Ledger("crypto", folder)
        run_daily.run_crypto(c, market, dt.datetime.combine(d, dt.time(3, 30), UTC))
        if d.weekday() < 5 and d != FAIL_DAY:                 # يشمل العطل، ومعها تشغيل زائد بعد الافتتاح ومساءً
            u = Ledger("us", folder)
            for h, m in ((8, 5), (10, 0), (18, 0)):
                run_daily.run_us(u, market, dt.datetime.combine(d, dt.time(h, m), NY), table, fake_news, fake_model)
        d += dt.timedelta(1)
    return market, Ledger("us", folder), Ledger("crypto", folder), table


def test_no_errors(desk):
    _, us, crypto, _ = desk
    assert not us.of("error", "alert") and not crypto.of("error", "alert", "missed")
    assert [r["data"]["session"] for r in us.of("missed")] == [str(FAIL_DAY)]
    news = [r["data"]["session"] for r in us.of("forecast") if r["data"]["kind"] == "news"]
    want = [str(x) for x in (FIRST + dt.timedelta(i) for i in range((LAST - FIRST).days + 1)) if is_session(x) and x != FAIL_DAY]
    assert news == want                                       # العطلة لا تحرق جلسة اليوم التالي
    assert {r["data"]["arm"] for r in us.of("start")} == {"S", "U1", "G1", "U2", "U3", "U4", "U5"}


def test_every_order_written_before_its_fill(desk):
    _, us, crypto, _ = desk
    n = 0
    for led in (us, crypto):
        for e in led.of("event"):
            if e["data"]["kind"] != "fill":
                continue
            o = led.rows[e["data"]["order"]]
            wrote = dt.datetime.fromisoformat(o["ts"])
            at = open_at(D.fromisoformat(o["data"]["session"])) if led is us else dt.datetime.fromisoformat(o["data"]["at"])
            assert wrote < at <= dt.datetime.fromisoformat(e["ts"])
            n += 1
    assert n > 100
    settled = {D.fromisoformat(r["data"]["session"]) for r in us.of("order")}
    assert FAIL_DAY not in settled


def test_nav_recomputed_independently(desk):
    """حساب ثانٍ مستقل عن portfolio.py: نقد وكميات من الأحداث فقط."""
    market, us, crypto, _ = desk
    checked = 0
    for led in (us, crypto):
        for arm in {r["data"]["arm"] for r in led.of("start")}:
            cash, qty = 25000.0, {}
            ev = [r["data"] for r in led.of("event") if r["data"]["arm"] == arm]
            for m in [r["data"] for r in led.of("mark") if r["data"]["arm"] == arm]:
                while ev and ev[0]["date"] <= m["date"]:
                    e = ev.pop(0)
                    s, sign = e["symbol"], 1 if e.get("side") == "buy" else -1
                    if e["kind"] == "fill":
                        qty[s] = qty.get(s, 0) + sign * e["qty"]
                        cash -= sign * e["qty"] * e["price"] + e["fee"]
                    elif e["kind"] == "dividend":
                        cash += e["amount"]
                    else:
                        qty[s] *= e["ratio"]
                assert cash > -1e-6 and all(q > -1e-6 for q in qty.values())
                if led is us:
                    px = {s: next(b["c"] for b in market.data[s][0] if b["d"] == m["date"]) * (2 if s == "SPUS" and m["date"] < "2027-02-17" else 1) for s in qty if qty[s]}
                else:
                    px = {"BTC": dict(market.days)[D.fromisoformat(m["date"])]}
                assert m["nav"] == pytest.approx(cash + sum(q * px[s] for s, q in qty.items() if q), rel=1e-7)
                checked += 1
    assert checked > 400


def test_only_halal_was_bought(desk):
    _, us, crypto, _ = desk
    assert {o["data"]["symbol"] for o in us.of("order")} <= set(HALAL) and {o["data"]["symbol"] for o in crypto.of("order")} == {"BTC"}


def test_hold_limits(desk):
    _, us, _, _ = desk
    for arm, most in (("U3", 3), ("U4", 40)):
        book = paper.rebuild(us, arm, "us")
        assert len(book.pos) <= {"U3": 5, "U4": 8}[arm]
        for p in book.pos.values():
            n, d = 0, D.fromisoformat(p["since"])
            while d < LAST:
                d, n = shift(d, 1), n + 1
            assert n <= most + 1


def test_rerun_same_day_changes_nothing(desk):
    market, us, _, table = desk
    n = len(us.rows)
    run_daily.run_us(us, market, dt.datetime.combine(LAST, dt.time(8, 20), NY), table, fake_news, fake_model)
    assert len(us.rows) == n


def test_month_card(desk):
    market, us, crypto, table = desk
    text = run_month.card(us, crypto, View(market, utc(2027, 3, 31, 22)), D(2027, 2, 28), table)
    assert "الخليط 70%" in text and "بلا نص" in text and "غير نهائية" not in text and "تثبت المستوى 0" in text
    s = score.nav_series(us, "S")
    feb = [v for d, v in s[1:] if d.month == 2][-1] / [v for d, v in s[1:] if d.month == 1][-1] - 1
    assert abs(feb) < 0.25                                    # التجزئة لا تصنع ربحاً
    assert f"{feb:+.1%}" in next(x for x in text.splitlines() if x.startswith("| S "))
    print(text)


def test_freeze_blocks_silent_change(tmp_path, monkeypatch):
    led = Ledger("us", tmp_path)
    freeze.check(led, utc(2027, 1, 4))
    freeze.check(led, utc(2027, 1, 5))
    old = freeze.current()
    monkeypatch.setattr(freeze, "current", lambda: {**old, "config/arms.toml": "x"})
    with pytest.raises(Exception, match="arms.toml"):
        freeze.check(led, utc(2027, 1, 6))
    freeze.check(led, utc(2027, 1, 6), "سبب")
