import datetime as dt

import pytest

from conftest import utc
from desk import orders, run_daily, run_month
from desk.arms import engine
from desk.core import UTC, DeskError, cfg, is_session
from desk.data.market import LiveMarket, View
from desk.ledger import Ledger

D, ONE = dt.date, dt.timedelta(1)
C = 0.0015


@pytest.fixture
def led(tmp_path):
    return Ledger("engine", tmp_path)


def morning(d, h=3, m=30):
    return dt.datetime.combine(d, dt.time(h, m), UTC)


def run(led, market, table, d, h=3):
    return run_daily.run_engine(led, market, morning(d, h), table)


def of(led, arm="M1"):
    return [r["data"] for r in led.of("decision") if r["data"]["arm"] == arm]


def coins(market, btc, eth):
    """أسعار من دالة: رقم اليوم -> سعر."""
    ds = [d for d, _ in market.days]
    market.days, market.eth = [(d, btc(i)) for i, d in enumerate(ds)], [(d, eth(i)) for i, d in enumerate(ds)]
    market.other = dict(market.days)


def funds(market, **rate):
    for s, r in rate.items():
        p, bars = 100.0, []
        for d in market.cal:
            bars.append({"d": d.isoformat(), "o": p, "c": (p := p * (1 + r)), "v": 5e6})
        market.data[s] = (bars, {}, {})


up, down = lambda i: 100 * 1.01**i, lambda i: 1e6 * 0.99**i


def test_channel_enters_at_the_high_and_the_stop_only_rises():
    up_ = [float(x) for x in range(1, 31)]
    s = engine.channel(up_ + [25.0, 26.0, 20.0, 21.0], 20)
    assert s[:19] == [None] * 19 and s[19] == (20 + 1) / 2 and s[29] == (30 + 11) / 2
    assert s[30] == (30 + 12) / 2 and s[32] is None and s[33] is None    # 20 تحت الوقف: خروج، و21 ليس أعلى سعر: لا دخول
    assert s[19:32] == sorted(s[19:32])
    assert engine.channel([5.0] * 10, 20) == [None] * 10


def test_share_follows_open_channels():
    assert engine.share({"BTC": 3, "ETH": 1}) == {"BTC": 0.75, "ETH": 0.25}
    assert engine.share({"BTC": 0, "ETH": 1}) == {"ETH": 1.0} and engine.share({"BTC": 0}) == {}


def test_future_prices_do_not_change_the_decision(led, tmp_path, market, table):
    day = D(2027, 1, 13)
    run(led, market, table, day)
    boom = lambda rows: [(d, p * (9 if d >= day else 1)) for d, p in rows]
    market.days, market.eth = boom(market.days), boom(market.eth)
    market.other = dict(market.days)
    for s in ("SPUS", "GLD"):
        for b in market.data[s][0]:
            if b["d"] >= str(day):
                b["c"] *= 9
    other = Ledger("engine", tmp_path / "b")
    run(other, market, table, day)
    assert of(led) == of(other) and of(led, "M0") == of(other, "M0") and len(of(led)) == 1


def test_decision_uses_yesterdays_close_and_is_sealed_before_its_hour(led, market, table):
    run(led, market, table, D(2027, 1, 13))
    run(led, market, table, D(2027, 1, 13), 9)                            # التشغيل الثاني في اليوم لا يكرر
    assert [d["session"] for d in of(led)] == ["2027-01-12"]
    r = led.of("decision")[0]
    assert dt.datetime.fromisoformat(r["ts"]) < dt.datetime.fromisoformat(r["data"]["effective"]) == utc(2027, 1, 13, 4)
    assert engine.effective(utc(2027, 1, 13, 4)) == utc(2027, 1, 13, 5)


def test_backdated_row_is_refused(led):
    led.add("decision", {"arm": "M1", "session": "2027-01-12", "effective": utc(2027, 1, 13, 4).isoformat(), "weights": {}}, utc(2027, 1, 13, 5))
    with pytest.raises(DeskError):
        engine.plan_of(led, "M1")


def test_coins_first_then_funds_then_cash(led, tmp_path, market, table):
    coins(market, up, down)
    run(led, market, table, D(2027, 1, 13))
    assert of(led)[0]["weights"] == {"BTC": 1.0} and of(led)[0]["leg"] == "coins"
    coins(market, down, down)
    funds(market, SPUS=0.001, GLD=0.003)
    b = Ledger("engine", tmp_path / "b")
    run(b, market, table, D(2027, 1, 13))
    assert of(b)[0]["weights"] == {"GLD": 1.0} and of(b)[0]["signal"] == "2027-01-08"
    funds(market, SPUS=-0.001, GLD=-0.003)
    c = Ledger("engine", tmp_path / "c")
    run(c, market, table, D(2027, 1, 13))
    assert of(c)[0]["weights"] == {} and not c.of("error")


def test_broken_fund_leg_never_blocks_the_exit_from_coins(led, market, table):
    coins(market, lambda i: up(i) if i < 590 else up(589) * 0.7, down)
    turn = market.days[590][0]
    run(led, market, table, turn)
    assert of(led)[-1]["weights"] == {"BTC": 1.0}
    run(led, market, {}, turn + ONE)                                      # جدول التصنيف مفقود
    assert of(led)[-1]["weights"] == {} and "الصناديق" in led.of("error")[0]["data"]["why"]


def test_old_table_keeps_the_fund_and_a_lost_class_sells_it(led, market, table):
    coins(market, down, down)
    funds(market, SPUS=0.001, GLD=0.003)
    run(led, market, table, D(2027, 1, 13))
    for r in table.values():
        r["checked"] = "2026-11-01"
    run(led, market, table, D(2027, 1, 14))
    assert of(led)[-1]["weights"] == {"GLD": 1.0} and led.of("error")
    table["GLD"]["status"] = "NOT_HALAL"
    run(led, market, table, D(2027, 1, 15))
    assert "GLD" not in of(led)[-1]["weights"]


def test_two_sources_must_agree_and_ether_stays_paper_only(led, market, table):
    from desk import halal
    market.other = {d: p * 1.02 for d, p in market.days}
    run(led, market, table, D(2027, 1, 13))
    assert [(d["weights"], d["hold"]) for d in of(led) + of(led, "M0")] == [({"ETH": 1.0}, True), ({}, True)] and led.of("error")
    assert halal.why_not("ETH", table, D(2027, 1, 13), "crypto") and not halal.why_not("ETH", table, D(2027, 1, 13), "crypto_paper")
    assert cfg("rules")["halal"]["crypto_allowed"] == ["BTC"]


def test_missed_day_is_written_and_nothing_trades_in_it(led, market, table):
    for d in (D(2027, 1, 12), D(2027, 1, 15)):
        run(led, market, table, d)
    assert [r["data"]["session"] for r in led.of("missed")] == ["2027-01-12", "2027-01-13"]
    run(led, market, table, D(2027, 1, 15), 9)
    assert len(led.of("missed")) == 2


def plan(led, *rows):
    for d, w in rows:
        led.add("decision", {"arm": "M1", "session": str(d - ONE), "effective": morning(d, 4, 0).isoformat(), "weights": w}, morning(d))


def test_wallet_matches_a_hand_calculation(led, market, table):
    """BTC ثلاثاء، ثم إلى GLD الأربعاء: يصل السبت، ويُشترى عند افتتاح الثلاثاء لأن الاثنين 18 يناير عطلة."""
    coins(market, lambda i: 100.0 + i, lambda i: 50.0)
    funds(market, SPUS=0.0, GLD=0.01)
    a = D(2027, 1, 12)
    plan(led, (a, {"BTC": 1.0}), *[(a + ONE * k, {"GLD": 1.0}) for k in range(1, 8)])
    s = dict(engine.nav_series(led, View(market, morning(D(2027, 1, 20))), "M1"))
    p, bars = dict(market.days), {b["d"]: b for b in market.data["GLD"][0]}
    bought = (1 - C) / p[a - ONE]
    assert s[a] == pytest.approx(bought * p[a])
    cash = bought * p[a] * (1 - C)                                        # بيع الأربعاء بسعر إغلاق الثلاثاء
    for k in range(1, 7):
        assert s[a + ONE * k] == pytest.approx(cash)                      # في الطريق ثم بانتظار الافتتاح: لا ربح
    tue = D(2027, 1, 19)
    assert not is_session(D(2027, 1, 18)) and s[tue] == pytest.approx(cash * (1 - C) / bars[str(tue)]["o"] * bars[str(tue)]["c"])


def test_selling_a_fund_needs_a_settlement_day_before_the_transfer(led, market, table):
    coins(market, lambda i: 100.0 * 1.02**i, lambda i: 50.0)
    funds(market, SPUS=0.0, GLD=0.0)
    a = D(2027, 1, 4)
    plan(led, *[(a + ONE * k, {"GLD": 1.0}) for k in range(4)], *[(a + ONE * k, {"BTC": 1.0}) for k in range(4, 12)])
    s = engine.nav_series(led, View(market, morning(D(2027, 1, 16))), "M1")
    v = dict(s)
    assert v[a + ONE * 3] == pytest.approx(1 - C)                         # وصل الخميس 7 يناير واشترى
    assert v[a + ONE * 7] == pytest.approx((1 - C) ** 2)                  # باع الجمعة 8، والمال يصل الثلاثاء 12
    assert v[a + ONE * 8] > v[a + ONE * 7] * 1.01


def test_unusual_closure_does_not_end_the_series_but_a_missing_price_does(led, market, table):
    coins(market, down, down)
    funds(market, SPUS=0.0, GLD=0.001)
    a, bars = D(2027, 1, 4), market.data["GLD"][0]
    plan(led, *[(a + ONE * k, {"GLD": 1.0}) for k in range(14)])
    market.data["GLD"] = ([b for b in bars if b["d"] != "2027-01-13"], {}, {})
    v = View(market, morning(D(2027, 1, 18)))
    assert engine.nav_series(led, v, "M1")[-1][0] == D(2027, 1, 17)
    market.data["GLD"] = ([b for b in bars if b["d"] < "2027-01-13"], {}, {})
    assert engine.nav_series(led, v, "M1")[-1][0] == D(2027, 1, 12)


def test_dividend_is_received_after_withholding(led, market, table):
    coins(market, down, down)
    funds(market, SPUS=0.0, GLD=0.0)
    market.data["GLD"] = (market.data["GLD"][0], {"2027-01-13": 10.0}, {})
    a = D(2027, 1, 4)
    plan(led, *[(a + ONE * k, {"GLD": 1.0}) for k in range(12)])
    s = dict(engine.nav_series(led, View(market, morning(D(2027, 1, 16))), "M1"))
    got = s[D(2027, 1, 13)] / s[D(2027, 1, 12)] - 1
    assert 0.1 * (1 - cfg("costs")["us"]["dividend_withholding"]) == pytest.approx(got, abs=3e-4)


def test_money_is_never_created_or_borrowed(led, market, table):
    for k in range(120):
        run(led, market, table, D(2026, 11, 2) + ONE * k)
    v = View(market, morning(D(2027, 3, 2)))
    for arm in engine.ARMS:
        s, bag, px = engine.run_wallet(led, v, arm)
        assert len(s) == 121 and min(bag.cash.values()) > -1e-9 and min(bag.qty.values(), default=0) >= 0
        assert bag.nav(px) == pytest.approx(s[-1][1])


def test_drawdown_sheet_and_card(led, market, table, tmp_path):
    assert engine.drawdown([(None, 1.0), (1, 2.0), (2, 0.8), (3, 1.0)]) == (pytest.approx(-0.5), pytest.approx(-0.6))
    for k in range(80):
        run(led, market, table, D(2026, 11, 20) + ONE * k)
    v = View(market, morning(D(2027, 2, 7)))
    text = orders.engine_sheet(led, v, D(2027, 2, 6), table)
    assert "المحرّك المزدوج" in text and "ورقي فقط" in text and "القيمة منذ البداية" in text and "مطلوب منك" in text
    none = [Ledger(x, tmp_path / "x") for x in ("us", "crypto")]
    card = run_month.card(*none, v, D(2027, 1, 31), table, dual=led)
    assert "| M1 المحرّك المزدوج |" in card and "| M0" in card and "أعمق هبوط" in card and "غير نهائية" not in card


def test_command_line_dry_run(monkeypatch, tmp_path, market, table, capsys):
    monkeypatch.setattr(run_daily, "LiveMarket", lambda **k: market)
    monkeypatch.setattr(run_daily, "home", lambda: tmp_path / "home")
    monkeypatch.setattr(run_daily.halal, "load", lambda: table)
    assert run_daily.main(["engine", "--asof", "2027-01-13"]) == 0
    assert "إشارة 2027-01-12" in capsys.readouterr().out
    assert not list((tmp_path / "home").glob("*.jsonl"))


def test_live_market_asks_for_the_right_coin(monkeypatch):
    seen = []
    monkeypatch.setattr("desk.data.market.net.get_json", lambda url, **k: seen.append(url) or [])
    m = LiveMarket()
    m.coin_days("ETH"), m.btc_days(), m.coin_second_source("ETH"), m.coin_hours("ETH", utc(2026, 1, 1)), m.btc_hours(utc(2026, 1, 1))
    assert ["ETHUSDT" in seen[0], "BTCUSDT" in seen[1], "ETH-USD" in seen[2], "ETHUSDT" in seen[3], "BTCUSDT" in seen[4]] == [True] * 5


def test_source_gap_never_blocks_an_exit_but_blocks_a_purchase(led, market, table):
    coins(market, lambda i: up(i) if i < 590 else up(589) * 0.7, down)
    turn = market.days[590][0]
    run(led, market, table, turn)
    market.other = {d: p * 1.02 for d, p in market.days}
    run(led, market, table, turn + ONE)
    d = of(led)[-1]
    assert d["weights"] == {} and d["hold"] and any("لا يتطابقان" in r["data"]["why"] for r in led.of("error"))


def test_usdt_away_from_the_dollar_is_not_a_price_error(market):
    base = market.coin_second_source
    market.coin_second_source = lambda c: {d: p * 0.98 for d, p in base(c).items()}
    gap, ok = View(market, morning(D(2027, 1, 13))).coin_agrees("ETH")
    assert ok and gap == pytest.approx(0)


def test_incomplete_decision_is_retried_the_same_day(led, market, table):
    coins(market, up, down)
    good, market.other = market.other, {d: p * 1.02 for d, p in market.days}
    run(led, market, table, D(2027, 1, 13))
    market.other = good
    run(led, market, table, D(2027, 1, 13), 9)
    run(led, market, table, D(2027, 1, 13), 11)
    assert [d["weights"] for d in of(led)] == [{}, {"BTC": 1.0}]
    text = orders.engine_sheet(led, View(market, morning(D(2027, 1, 13), 11)), D(2027, 1, 12), table, begun=len(led.rows))
    assert "لا يتطابقان" not in text


def test_old_table_does_not_buy_with_money_that_lands_later(led, market, table):
    coins(market, down, down)
    funds(market, SPUS=0.0, GLD=0.001)
    for r in table.values():
        r["checked"] = "2026-12-07"
    for k in range(6):
        run(led, market, table, D(2027, 1, 10) + ONE * k)                 # ينتهي التصنيف 11 يناير والمال يصل 13
    s, bag, _ = engine.run_wallet(led, View(market, morning(D(2027, 1, 16))), "M1")
    assert not bag.qty and bag.cash["S"] == pytest.approx(1) and s[-1][1] == pytest.approx(1)


def test_lost_class_is_sold_even_when_coin_prices_are_down(led, market, table):
    coins(market, down, down)
    funds(market, SPUS=0.0, GLD=0.001)
    for k in range(10):
        run(led, market, table, D(2027, 1, 4) + ONE * k)
    rows = market.days
    market.days = [x for x in rows if x[0] < D(2027, 1, 12)]
    table["GLD"]["status"] = "NOT_HALAL"
    run(led, market, table, D(2027, 1, 14))
    assert of(led)[-1]["weights"] == {} and of(led)[-1]["hold"]
    market.days = rows
    assert not engine.run_wallet(led, View(market, morning(D(2027, 1, 16))), "M1")[1].qty


def test_sheet_arrives_when_fund_prices_are_down(led, market, table):
    coins(market, up, down)
    for k in range(3):
        run(led, market, table, D(2027, 1, 12) + ONE * k)
    market.us = lambda s: (_ for _ in ()).throw(DeskError("المصدر متوقف"))
    text = orders.engine_sheet(led, View(market, morning(D(2027, 1, 14))), D(2027, 1, 13), table)
    assert "الهدف: BTC 100%" in text and "القيمة غير متاحة اليوم" in text


def test_late_runs_still_buy_the_fund(led, market, table):
    coins(market, down, down)
    funds(market, SPUS=0.0, GLD=0.001)
    for k in range(12):
        run(led, market, table, D(2027, 1, 4) + ONE * k, 20)
    assert "GLD" in engine.run_wallet(led, View(market, morning(D(2027, 1, 16))), "M1")[1].qty


def test_short_price_history_is_an_error_not_a_wrong_value(led, market, table):
    plan(led, (D(2027, 1, 12), {"BTC": 1.0}))
    market.data["GLD"] = ([b for b in market.data["GLD"][0] if b["d"] > "2027-01-14"], {}, {})
    with pytest.raises(DeskError):
        engine.nav_series(led, View(market, morning(D(2027, 1, 20))), "M1")


def test_stop_rule_is_enforced_for_good(led, market, table):
    coins(market, lambda i: up(i) if i < 590 else up(589) * 0.4, down)
    funds(market, SPUS=0.0, GLD=0.001)
    turn = market.days[590][0]
    for k in range(6):
        run(led, market, table, turn + ONE * k)
    assert [d["leg"] for d in of(led)][-3:] == ["stopped"] * 3 and of(led)[-1]["weights"] == {}
    assert "شرط الإيقاف" in orders.engine_sheet(led, View(market, morning(turn + ONE * 5)), turn + ONE * 4, table)


def test_scheduled_run_refuses_a_public_or_empty_desk(monkeypatch, tmp_path):
    monkeypatch.setattr(run_daily, "home", lambda: tmp_path)
    with pytest.raises(DeskError):
        run_daily.main(["engine", "--scheduled"])


def test_halal_error_does_not_hide_a_missed_day(led, market, table):
    run(led, market, table, D(2027, 1, 11))
    led.add("error", {"arm": "halal", "session": "2027-01-11", "why": "x"}, morning(D(2027, 1, 11), 4))
    run(led, market, table, D(2027, 1, 13))
    assert [r["data"]["session"] for r in led.of("missed")] == ["2027-01-11"]
