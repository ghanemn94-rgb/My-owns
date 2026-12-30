"""اختبار لكل خطأ أثبتته المراجعة المستقلة."""
import datetime as dt
import urllib.error

import pytest

from conftest import HALAL, OTHER, FakeMarket, utc
from desk import paper, run_daily, run_month, score
from desk.arms import US
from desk.core import NY, DeskError, close_at, open_at, shift
from desk.data import market as M, news
from desk.data.market import View
from desk.ledger import Ledger
from desk.portfolio import Book, plan
from test_rehearsal import fake_model, fake_news

D = dt.date
at = lambda d, h=8, m=5: dt.datetime.combine(d, dt.time(h, m), NY)
arms = lambda led, s: {r["data"]["arm"] for r in led.of("decision") if r["data"]["session"] == str(s)}
orders = lambda led, s, arm: [r["data"] for r in led.of("order") if r["data"]["session"] == str(s) and r["data"]["arm"] == arm]


def go(led, market, table, *days, **kw):
    for d in days:
        run_daily.run_us(led, market, at(d), table, kw.get("news", fake_news), kw.get("model", fake_model))


@pytest.fixture
def led(tmp_path):
    return Ledger("us", tmp_path)


def test_no_decision_outside_window(led, market, table):
    for when in (at(D(2027, 1, 1)), at(D(2027, 1, 2)), at(D(2027, 1, 4), 9, 26), at(D(2027, 1, 4), 12), at(D(2027, 1, 4), 20)):
        run_daily.run_us(led, market, when, table, fake_news, fake_model)
    assert not led.rows


def test_slow_run_never_writes_after_open(led, market, table):
    t = [at(D(2027, 1, 4), 9, 20)]

    def clock():
        t[0] += dt.timedelta(minutes=3)
        return t[0]
    run_daily.run_us(led, market, t[0], table, clock=clock)
    assert led.of("missed") and all(r["ts"] < open_at(D(2027, 1, 4)).astimezone(dt.UTC).isoformat() for r in led.of("order"))


def test_one_dead_symbol_does_not_stop_the_desk(led, market, table):
    market.data["H07"] = ([], {}, {})
    go(led, market, table, D(2027, 1, 4))
    assert arms(led, D(2027, 1, 4)) >= {"S", "U1", "G1", "U3", "U5"} and not led.of("error")


def test_outage_hits_only_its_arms_and_rerun_completes(led, market, table):
    real, d = market.us, D(2027, 1, 4)
    market.us = lambda s: real(s) if s in ("SPUS", "GLD") else (_ for _ in ()).throw(DeskError("429"))
    go(led, market, table, d)
    assert {"S", "G1"} <= arms(led, d) and "U1" not in arms(led, d) and led.of("error")
    market.us = real
    n = len(orders(led, d, "S"))
    run_daily.run_us(led, market, at(d, 8, 40), table, fake_news, fake_model)
    assert "U1" in arms(led, d) and len(orders(led, d, "S")) == n


def test_live_market_errors(monkeypatch):
    boom = lambda code: lambda *a, **k: (_ for _ in ()).throw(urllib.error.HTTPError("u", code, "x", {}, None))
    monkeypatch.setattr(M.net, "get_json", boom(404))
    assert M.LiveMarket(cache=False).us("ZZZ") == ([], {}, {})
    monkeypatch.setattr(M.net, "get_json", boom(429))
    with pytest.raises(DeskError):
        M.LiveMarket(cache=False).us("ZZZ")
    with pytest.raises(DeskError):
        M.LiveMarket(cache=False).btc_days()
    monkeypatch.setattr(news.net, "get", boom(429))
    with pytest.raises(DeskError):
        news.rss(utc(2027, 1, 1), utc(2027, 1, 2), HALAL)


def test_rebalance_completes_next_day():
    s1, s2 = D(2027, 1, 4), D(2027, 1, 5)
    b, px = Book.new("us", s1), {k: 100.0 for k in "ABCDE"}
    b.apply({"kind": "fill", "side": "buy", "symbol": "A", "qty": 200, "price": 100, "fee": 0, "date": str(s1)})
    b.apply({"kind": "fill", "side": "buy", "symbol": "B", "qty": 20, "price": 100, "fee": 0, "date": str(s1)})
    aim = dict.fromkeys("ABCDE", 0.2)
    for d, kw in ((s1, {"rebalance": True}), (s2, {"topup": True})):
        for o in plan(b, aim, px, d, **kw):
            b.apply({"kind": "fill", "price": 100, "fee": 0, "date": str(d), **o})
    w = {s: p["qty"] / 250 for s, p in b.pos.items()}
    assert len(w) == 5 and min(w.values()) > 0.15 and b.total_cash < 1000


def test_settlement_is_idempotent(led, market, table):
    go(led, market, table, D(2027, 1, 4), D(2027, 1, 5))
    market.data["SPUS"][1]["2027-01-05"] = 1.0
    market.data["SPUS"][2]["2027-01-05"] = 2.0
    have = paper.rebuild(led, "S", "us").pos["SPUS"]["qty"]
    real, fails = market.us, [3]

    def flaky(s):
        if s == "SPUS" and fails[0]:
            fails[0] -= 1
            raise DeskError("429")
        return real(s)
    market.us = flaky
    for m in (5, 10, 15, 20, 25):
        run_daily.run_us(led, market, at(D(2027, 1, 6), 8, m), table)
    ev = [r["data"]["kind"] for r in led.of("event") if r["data"]["arm"] == "S" and r["data"]["date"] == "2027-01-05"]
    assert ev.count("split") == 1 and ev.count("dividend") == 1 and paper.rebuild(led, "S", "us").pos["SPUS"]["qty"] == 2 * have


def test_dividend_before_split_in_one_gap(led, market, table):
    go(led, market, table, D(2027, 1, 4), D(2027, 1, 5))
    q = paper.rebuild(led, "S", "us").pos["SPUS"]["qty"]
    market.data["SPUS"][1]["2027-01-06"], market.data["SPUS"][2]["2027-01-07"] = 0.25, 4.0
    go(led, market, table, D(2027, 1, 8))
    got = next(r["data"]["amount"] for r in led.of("event") if r["data"]["arm"] == "S" and r["data"]["kind"] == "dividend")
    assert got == pytest.approx(q * 1.0 * 0.7)


def test_late_price_waits_and_dead_stock_is_closed(led, market, table):
    go(led, market, table, D(2027, 1, 4), D(2027, 1, 5))
    bars = market.data["SPUS"][0]
    late = next(b for b in bars if b["d"] == "2027-01-05")
    bars.remove(late)
    go(led, market, table, D(2027, 1, 6))
    assert "S" not in arms(led, D(2027, 1, 6)) and led.of("alert") and not [r for r in led.of("mark") if r["data"]["arm"] == "S" and r["data"]["date"] == "2027-01-05"]
    bars.append(late)
    bars.sort(key=lambda b: b["d"])
    go(led, market, table, D(2027, 1, 7))
    assert "S" in arms(led, D(2027, 1, 7))
    dead = next(iter(paper.rebuild(led, "U1", "us").pos))
    market.data[dead] = ([b for b in market.data[dead][0] if b["d"] <= "2027-01-07"], {}, {})
    d = D(2027, 1, 8)
    while d < D(2027, 1, 27):
        go(led, market, table, d)
        d = shift(d, 1)
    assert dead not in paper.rebuild(led, "U1", "us").pos and any(dead in r["data"]["why"] for r in led.of("alert"))


def test_lost_halal_status_always_sells(led, market, table):
    go(led, market, table, D(2027, 1, 4), D(2027, 1, 5), D(2027, 1, 6))
    u5, u1 = (next(iter(paper.rebuild(led, a, "us").pos)) for a in ("U5", "U1"))
    table[u5]["status"] = "NOT_HALAL"
    if u1 != u5:
        del table[u1]                                         # اختفى من الجدول = ليس حلالاً
    broken = lambda *a, **k: (_ for _ in ()).throw(OSError("down"))
    go(led, market, table, D(2027, 1, 11), D(2027, 1, 12), news=broken)
    assert u5 not in paper.rebuild(led, "U5", "us").pos and u1 not in paper.rebuild(led, "U1", "us").pos


def test_no_readers_still_exits_on_time(led, market, table):
    go(led, market, table, D(2027, 1, 4), D(2027, 1, 5))
    assert paper.rebuild(led, "U3", "us").pos
    for d in (D(2027, 1, 6), D(2027, 1, 7)):
        run_daily.run_us(led, market, at(d), table)
    assert not paper.rebuild(led, "U3", "us").pos


def test_stale_table_blocks_buys_but_keeps_portfolio(led, market, table):
    go(led, market, table, D(2027, 1, 4), D(2027, 1, 5))
    run_daily.run_us(led, market, at(D(2027, 1, 29)), table)
    held = set(paper.rebuild(led, "U1", "us").pos)
    for d in (D(2027, 2, 5), D(2027, 2, 8)):                  # عمر الجدول 37 يوماً
        go(led, market, table, d)
    assert set(paper.rebuild(led, "U1", "us").pos) == held and not [o for d in (D(2027, 2, 5), D(2027, 2, 8)) for a in US for o in orders(led, d, a) if o["side"] == "buy"]
    for r in table.values():
        r["checked"] = "2027-02-08"
    go(led, market, table, D(2027, 2, 9))
    assert any(r["data"]["arm"] == "U1" and "targets" in r["data"] and r["data"]["session"] == "2027-02-09" for r in led.of("decision"))


def test_missing_table_settles_only(led, market, table):
    go(led, market, table, D(2027, 1, 4), D(2027, 1, 5))
    held = set(paper.rebuild(led, "U1", "us").pos)
    go(led, market, {}, D(2027, 1, 6), D(2027, 1, 7))
    assert set(paper.rebuild(led, "U1", "us").pos) >= held - {"none"} and not orders(led, D(2027, 1, 7), "S")


def test_failed_readers_and_silent_critic(led, market, table):
    go(led, market, table, D(2027, 1, 4), model=lambda s, t, tier: ("no", "m1") if "p_fail" in s else fake_model(s, t, tier))
    assert not orders(led, D(2027, 1, 4), "U3")               # ناقد لم يرد = لا شراء
    go(led, market, table, D(2027, 1, 5), model=lambda *a: (_ for _ in ()).throw(DeskError("login")))
    assert any("news" in r["data"]["arm"] for r in led.of("error"))


def test_earnings_window_survives_a_missed_day(led, market, table):
    asked = []

    def source(a, b, sy, c):
        asked.append((a, b))
        return fake_news(a, b, sy)
    go(led, market, table, D(2027, 1, 5), D(2027, 1, 7), news=source)
    assert min(a for a, b in asked[-2:] if b == news.window(D(2027, 1, 7))[1]) == news.window(D(2027, 1, 5))[1]
    assert [r["data"]["session"] for r in led.of("missed")] == ["2027-01-06"]


def test_versions_late_forecasts_and_past_status(led, market, table):
    d, days = D(2027, 1, 4), []
    for i in range(8):
        days.append(d)
        go(led, market, table, d, model=lambda s, t, tier, i=i: (fake_model(s, t, tier)[0], "m1" if i < 4 else "m2"))
        d = shift(d, 1)
    view = View(market, close_at(days[-1]))
    s1 = run_month.reader_stats(led, view)[0]
    news_keys = [k for k in s1 if k[0] == "news"]
    assert len(news_keys) == 2 and any("عدّاد" in r["data"]["why"] for r in led.of("alert"))
    for r in table.values():
        r["status"] = "NOT_HALAL"
    s2 = run_month.reader_stats(led, view)[0]
    assert [s1[k]["halal"] for k in news_keys] == [s2[k]["halal"] for k in news_keys]
    row = next(r for r in led.rows if r["type"] == "forecast" and r["data"]["kind"] == "news")
    row["ts"] = "2027-01-04T20:00:00+00:00"
    assert run_month.reader_stats(led, view)[0][news_keys[0]]["n"] < s1[news_keys[0]]["n"]


def test_month_card_flags_unpriced_last_day(tmp_path, market, table):
    us, crypto = Ledger("us", tmp_path), Ledger("crypto", tmp_path)
    d = D(2027, 1, 25)
    while d <= D(2027, 1, 29):
        run_daily.run_us(us, market, at(d), table)
        d = shift(d, 1)
    view = View(market, utc(2027, 2, 1, 17))
    assert "غير نهائية" in run_month.card(us, crypto, view, D(2027, 1, 31), table)
    paper.settle_us(us, view, US, utc(2027, 2, 1, 17))
    assert "غير نهائية" not in run_month.card(us, crypto, view, D(2027, 1, 31), table)


def test_stamp_is_kept(tmp_path, monkeypatch):
    from desk import ledger as L
    x = L.Ledger("t", tmp_path)
    x.add("n", {}, utc(2027, 1, 1))
    f = tmp_path / "stamps" / "t-000000.tsr"
    f.parent.mkdir()
    f.write_text("good")
    monkeypatch.setattr(L, "verify_stamp", lambda p, h: "T0" if p.read_text() == "good" else (_ for _ in ()).throw(DeskError("bad")))
    monkeypatch.setattr(L.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("down")))
    assert x.stamp()["time"] == "T0" and f.read_text() == "good"


def test_ledger_moves_with_private_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(run_daily, "ROOT", tmp_path)
    monkeypatch.setattr(run_daily, "PRIVATE", tmp_path / "private")
    Ledger("us", run_daily.home()).add("n", {}, utc(2027, 1, 1))
    monkeypatch.setattr(run_daily, "cfg", lambda n: {"privacy": {"repo_private": True}})
    assert len(Ledger("us", run_daily.home()).rows) == 1 and run_daily.home() == tmp_path / "ledger"


def test_slow_reader_cannot_stop_rule_arms_or_exits(led, market, table):
    go(led, market, table, D(2027, 1, 4), D(2027, 1, 5))
    paper.settle_us(led, View(market, at(D(2027, 1, 6), 8, 0)), US, at(D(2027, 1, 6), 8, 0))
    lost = next(iter(paper.rebuild(led, "U5", "us").pos))
    table[lost]["status"] = "NOT_HALAL"
    t = [at(D(2027, 1, 6))]

    def slow(*a):
        t[0] += dt.timedelta(minutes=1)
        raise DeskError("بطيء")
    run_daily.run_us(led, market, t[0], table, fake_news, slow, clock=lambda: t[0])
    assert arms(led, D(2027, 1, 6)) >= {"S", "U1", "G1", "U3"} and any(o["symbol"] == lost for o in orders(led, D(2027, 1, 6), "U5"))


def test_monthly_failure_keeps_daily_news(led, market, table):
    def source(a, b, sy, content):
        if not content:
            raise DeskError("429")
        return fake_news(a, b, sy)
    go(led, market, table, D(2027, 1, 4), news=source)
    assert orders(led, D(2027, 1, 4), "U3") and [r["data"]["arm"] for r in led.of("error")] == ["U2"]


def test_earnings_of_a_failed_day_are_read_next_day(led, market, table):
    s = D(2027, 1, 6)
    when = news.window(s)[1] - dt.timedelta(hours=1)
    item = {"id": "x", "at": when.isoformat(), "edited": when.isoformat(), "symbols": ["H11"], "head": "H11 Reports fourth quarter results", "body": ""}
    source = lambda a, b, sy, c: [item] if a < when <= b else []
    go(led, market, table, D(2027, 1, 5), news=source)
    go(led, market, table, s, news=source, model=lambda *a: (_ for _ in ()).throw(DeskError("login")))
    go(led, market, table, D(2027, 1, 7), news=source)
    last = [r["data"] for r in led.of("forecast") if r["data"]["kind"] == "earnings"][-1]
    assert [r["symbol"] for r in last["rows"]] == ["H11"]


def test_two_runs_cannot_break_the_chain(tmp_path):
    from desk.ledger import lock
    a, b = Ledger("us", tmp_path), Ledger("us", tmp_path)
    a.add("n", {}, utc(2027, 1, 1))
    with pytest.raises(DeskError):
        b.add("n", {}, utc(2027, 1, 1))
    Ledger("us", tmp_path)
    with lock(tmp_path), pytest.raises(DeskError):
        with lock(tmp_path):
            pass


def test_rewritten_ledger_is_caught_by_old_stamps(tmp_path, monkeypatch):
    from desk import ledger as L
    x = L.Ledger("t", tmp_path)
    for i in range(3):
        x.add("n", {"i": i}, utc(2027, 1, 1, i))
    (tmp_path / "stamps").mkdir()
    (tmp_path / "stamps" / "t-000002.tsr").write_text(x.head)
    monkeypatch.setattr(L, "imprint", lambda f: f.read_text())
    assert L.Ledger("t", tmp_path).audit()
    x.path.unlink()
    y = L.Ledger("t", tmp_path)
    with pytest.raises(DeskError):
        y.audit()                                             # مقطوع
    for i in range(3):
        y.add("n", {"i": i * 9}, utc(2027, 1, 1, i))
    with pytest.raises(DeskError):
        y.audit()                                             # مُعاد كتابته
    with pytest.raises(DeskError):
        y.stamp()


def test_dead_reader_falls_to_zero(led, market, table, monkeypatch):
    """مهارة قوية ثم سالبة: المستوى ينزل درجة كل شهر ولا يصعد أثناء الهبوط."""
    import random
    r, d, truth = random.Random(5), D(2027, 1, 4), {}
    while d <= D(2027, 9, 30):
        rows, sign = [], 0.5 if d < D(2027, 5, 1) else -0.5
        for s in HALAL[:30]:
            z = r.gauss(0, 1)
            truth[s, d] = 0.02 * z
            rows.append({"symbol": s, "score": sign * z + r.gauss(0, 0.8), "model": "m1", "halal": True})
        led.add("forecast", {"kind": "news", "tier": "A", "session": str(d), "version": "v", "rows": rows, "failed": []}, at(d))
        led.add("decision", {"arm": "S", "session": str(d)}, at(d))
        d = shift(d, 1)
    monkeypatch.setattr(run_month, "returns", lambda view: lambda s, x: truth.get((s, x)))
    level = lambda until, now: next(iter(run_month.ladder(led, Ledger("none", led.folder), View(market, now), until)[1].values()))
    up = [level(D(2027, m, 28), utc(2027, 10, 5)) for m in (2, 4, 6, 7, 8, 9)]
    assert max(up) >= 1 and up[-1] == 0 and up[2:] == sorted(up[2:], reverse=True)


def test_first_partial_month_is_not_counted():
    s = [(None, 100.0), (D(2026, 12, 30), 101.0), (D(2027, 1, 29), 107.0)]
    q = score.month_stats(score.months(s), partial=True)
    assert (q["n"], q["ge5"]) == (1, 1) and q["mean"] == pytest.approx(107 / 101 - 1) and q["total"] == pytest.approx(0.07)


def test_halal_table_moves_with_private_repo(tmp_path, monkeypatch):
    from desk import halal
    monkeypatch.setattr(halal, "ROOT", tmp_path)
    monkeypatch.setattr(halal, "PRIVATE", tmp_path / "private")
    halal.save([{"symbol": "H01", "name": "x", "type": "stock", "status": "HALAL", "checked": "2027-01-01", "impure": 0}])
    monkeypatch.setattr(halal, "cfg", lambda n: {"privacy": {"repo_private": True}})
    assert "H01" in halal.load() and (tmp_path / "ledger" / "universe_us.csv").exists()


@pytest.mark.parametrize("hour,want", [(16, 54.68), (15, None)])
def test_official_close_is_used_while_daily_bar_is_empty(monkeypatch, hour, want):
    ts = lambda h, m=0: int(dt.datetime(2026, 12, 29, h, m, tzinfo=NY).timestamp())
    reply = {"chart": {"result": [{"meta": {"regularMarketPrice": 54.68, "regularMarketTime": ts(hour)}, "timestamp": [ts(9, 30)], "indicators": {"quote": [{"open": [54.9], "close": [None], "volume": [100]}]}}]}}
    monkeypatch.setattr(M.net, "get_json", lambda *a, **k: reply)
    bars = M.LiveMarket(cache=False).us("SPUS")[0]
    assert (bars[-1]["c"] if bars else None) == want
