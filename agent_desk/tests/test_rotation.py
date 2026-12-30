import datetime as dt

import pytest

from conftest import HALAL, utc
from desk import orders, run_daily, run_month
from desk.arms import rotation
from desk.core import NY, DeskError, close_at, is_session, shift
from desk.data.market import LookaheadError, View
from desk.ledger import Ledger

D = dt.date
FRI = D(2027, 1, 8)


@pytest.fixture
def led(tmp_path):
    return Ledger("rotation", tmp_path)


def at(d, h=17, m=0):
    return dt.datetime.combine(d, dt.time(h, m), NY)


def run(led, market, table, when):
    return run_daily.run_rotation(led, market, when, table)


def paths(market, **rate):
    """أسعار بعائد يومي ثابت لكل أصل."""
    for s in ("SPUS", "GLD"):
        p, bars = 100.0, []
        for d in market.cal:
            p *= 1 + rate[s]
            bars.append({"d": d.isoformat(), "o": p, "c": p, "v": 5e6})
        market.data[s] = (bars, {}, {})
    p, market.days = 50000.0, list(market.days)
    for i, (d, _) in enumerate(market.days):
        p *= 1 + rate["BTC"]
        market.days[i] = (d, p)
    market.other = dict(market.days)


@pytest.mark.parametrize("now,want", [(at(FRI, 15, 59), D(2026, 12, 31)), (at(FRI, 16, 0), FRI), (at(D(2027, 1, 13)), FRI), (at(D(2027, 3, 25), 17), D(2027, 3, 25)), (at(D(2027, 3, 24)), D(2027, 3, 19))])
def test_signal_is_last_closed_session_of_a_full_week(now, want):
    assert rotation.last_signal(now) == want                     # 26 مارس عطلة، فالإشارة الخميس


def test_decision_is_sealed_five_sessions_ahead_and_once(led, market, table):
    run(led, market, table, at(FRI))
    run(led, market, table, at(D(2027, 1, 12)))
    (r,) = led.of("decision")
    assert r["data"]["session"] == str(FRI) and r["data"]["effective"] == str(shift(FRI, 5)) and not led.of("error")
    assert dt.datetime.fromisoformat(r["ts"]) < close_at(shift(FRI, 5))
    assert sum(r["data"]["weights"].values()) <= 1.00001


def test_late_run_gives_the_same_weights(tmp_path, market, table):
    w = []
    for i, when in enumerate((at(FRI, 16, 1), at(D(2027, 1, 14), 9))):
        x = Ledger("rotation", tmp_path / str(i))
        run(x, market, table, when)
        w.append(x.of("decision")[0]["data"])
    assert w[0] == w[1]                                          # أسعار ما بعد الإشارة لا تدخل


def test_future_prices_do_not_change_the_decision(led, tmp_path, market, table):
    run(led, market, table, at(FRI, 16, 1))
    for s in ("SPUS", "GLD"):
        for b in market.data[s][0]:
            if b["d"] > str(FRI):
                b["c"] *= 9
    market.days = [(d, p * (9 if d > FRI else 1)) for d, p in market.days]
    market.other = dict(market.days)
    other = Ledger("rotation", tmp_path / "b")
    run(other, market, table, at(FRI, 16, 1))
    assert other.of("decision")[0]["data"] == led.of("decision")[0]["data"]
    with pytest.raises(LookaheadError):
        View(market, at(FRI, 15)).btc_at_close([FRI])


def test_strongest_wins_and_nothing_rising_means_cash(led, tmp_path, market, table):
    paths(market, BTC=0.001, SPUS=0.0005, GLD=0.004)
    run(led, market, table, at(FRI))
    assert led.of("decision")[0]["data"]["weights"] == {"GLD": 1.0}
    paths(market, BTC=-0.001, SPUS=-0.001, GLD=-0.001)
    x = Ledger("rotation", tmp_path / "b")
    run(x, market, table, at(FRI))
    assert x.of("decision")[0]["data"]["weights"] == {}


def test_bitcoin_price_is_taken_at_the_us_close(market):
    v = View(market, at(FRI))
    assert v.btc_at_close([FRI])[FRI] == dict(market.days)[FRI]          # الفخ: 1.5 ضعف بعد الإغلاق
    assert v.btc_at_close([D(2026, 7, 6)])[D(2026, 7, 6)] == dict(market.days)[D(2026, 7, 6)]


def test_fund_that_lost_its_class_leaves_at_next_close(led, market, table):
    paths(market, BTC=0.001, SPUS=0.0005, GLD=0.004)
    for d in (FRI, D(2027, 1, 15)):
        run(led, market, table, at(d))
    table["GLD"]["status"] = "NOT_HALAL"
    when = at(D(2027, 1, 19), 10)
    run(led, market, table, when)
    run(led, market, table, when)
    out = [r["data"] for r in led.of("decision") if "exit" in r["data"]]
    assert [(d["effective"], d["weights"]) for d in out] == [("2027-01-19", {}), ("2027-01-25", {})]
    run(led, market, table, at(D(2027, 1, 22)))
    assert led.of("decision")[-1]["data"]["weights"] == {"BTC": 1.0}     # والقرار الجديد يستبعده


def test_old_table_or_missing_table_changes_nothing(led, market, table):
    for t in ({}, {s: r | {"checked": "2026-11-01"} for s, r in table.items()}):
        run(led, market, t, at(FRI))
    assert not led.of("decision") and len(led.of("error")) == 2


def test_disagreeing_bitcoin_sources_stop_the_decision(led, market, table):
    market.other = {d: p * 1.02 for d, p in market.other.items()}
    run(led, market, table, at(FRI))
    assert not led.of("decision") and led.of("error")


def test_value_matches_hand_calculation(led, market, table):
    paths(market, BTC=0.0, SPUS=0.01, GLD=0.0)
    days = [D(2027, 1, 15), D(2027, 1, 19), D(2027, 1, 20), D(2027, 1, 21)]
    row = lambda d, w: {"arm": "R1", "session": "x", "effective": str(d), "weights": w}
    led.add("decision", row(days[0], {"SPUS": 0.5}), at(FRI))
    led.add("decision", row(days[2], {"GLD": 1.0}), at(days[1]))
    close = {b["d"]: b["c"] for b in market.data["SPUS"][0]}
    market.data["SPUS"][1][str(days[1])] = close[str(days[0])] * 0.10     # توزيع 10%، يصل منه 70%
    got = dict(rotation.nav_series(led, View(market, at(days[3])))[1:])
    a = 1 - 0.5 * 0.0015
    b = a * (0.5 + 0.5 * (1.01 + 0.07))
    c = b - a * 0.5 * 1.08 + a * 0.5 * 1.08 * 1.01
    c -= (a * 0.5 * 1.08 * 1.01 + c) * 0.0015
    assert list(got) == days and list(got.values()) == pytest.approx([a, b, c, c])


def test_missing_close_stops_the_series_before_it(led, market, table):
    led.add("decision", {"arm": "R1", "session": "x", "effective": "2027-01-15", "weights": {"SPUS": 1.0}}, at(FRI))
    bars = market.data["SPUS"][0]
    bars[:] = [b for b in bars if b["d"] < "2027-01-20"]
    assert rotation.nav_series(led, View(market, at(D(2027, 1, 22))))[-1][0] == D(2027, 1, 19)


@pytest.mark.parametrize("back", [0, 90, 199])
def test_unscheduled_market_closure_is_survived(led, market, table, back):
    gone = shift(FRI, -back) if back else D(2027, 1, 20)          # 199: أول يوم في النافذة
    for s in ("SPUS", "GLD"):
        market.data[s][0][:] = [b for b in market.data[s][0] if b["d"] != str(gone)]
    run(led, market, table, at(FRI))
    assert led.of("decision") and not led.of("error")
    assert rotation.nav_series(led, View(market, at(D(2027, 1, 22))))[-1][0] == D(2027, 1, 22)


def test_decision_written_after_its_time_is_refused(led, market, table):
    led.add("decision", {"arm": "R1", "session": "x", "effective": str(FRI), "weights": {}}, at(FRI, 16))
    with pytest.raises(DeskError):
        rotation.plan_of(led)


def test_month_card_has_the_rotation_row(led, tmp_path, market, table):
    d = D(2027, 1, 8)
    while d <= D(2027, 2, 26):
        for r in table.values():
            r["checked"] = str(d)
        run(led, market, table, at(d)) if is_session(d) else None
        d += dt.timedelta(1)
    assert len(led.of("decision")) == 8 and not led.of("error")
    us, crypto = Ledger("us", tmp_path), Ledger("crypto", tmp_path)
    text = run_month.card(us, crypto, View(market, at(D(2027, 3, 1))), D(2027, 2, 28), table, None, led)
    assert "| R1 التنقّل |" in text and "غير نهائية" not in text
    late = run_month.card(us, crypto, View(market, at(D(2027, 2, 25))), D(2027, 2, 28), table, None, led)
    assert "غير نهائية" in late


def test_command_line_dry_run(monkeypatch, tmp_path, market, table, capsys):
    monkeypatch.setattr(run_daily, "home", lambda: tmp_path)
    monkeypatch.setattr(run_daily, "LiveMarket", lambda **k: market)
    monkeypatch.setattr(run_daily.halal, "load", lambda: table)
    assert run_daily.main(["rotation", "--dry", "--asof", str(D(2027, 1, 11))]) == 0
    assert "إشارة 2027-01-08" in capsys.readouterr().out


def test_skipped_week_is_recorded_once(led, market, table):
    for d in (FRI, D(2027, 1, 22), D(2027, 1, 25)):
        run(led, market, table, at(d))
    assert [r["data"]["session"] for r in led.of("missed")] == ["2027-01-15"] and len(led.of("decision")) == 2


def test_sheet_hides_the_order_an_exit_replaced(led, market, table):
    paths(market, BTC=0.001, SPUS=0.0005, GLD=0.004)
    run(led, market, table, at(D(2027, 1, 15)))
    table["GLD"]["status"] = "NOT_HALAL"
    run(led, market, table, at(D(2027, 1, 19), 10))
    text = orders.sheet(led, "rotation", D(2027, 1, 15))
    assert "GLD 100%" not in text and "خروج إلزامي: GLD" in text


def test_exit_written_across_the_close_stays_valid(led, market, table):
    paths(market, BTC=0.001, SPUS=0.0005, GLD=0.004)
    run(led, market, table, at(FRI))
    run(led, market, table, at(D(2027, 1, 15)))
    table["GLD"]["status"] = "NOT_HALAL"
    start, ticks = at(D(2027, 1, 19), 15, 59), iter(range(0, 6000, 59))
    run_daily.run_rotation(led, market, start, table, lambda: start + dt.timedelta(seconds=next(ticks)))
    assert rotation.plan_of(led)


def test_resolved_error_stops_alerting(monkeypatch, tmp_path, market, table, capsys):
    monkeypatch.setattr(run_daily, "home", lambda: tmp_path)
    monkeypatch.setattr(run_daily, "LiveMarket", lambda **k: market)
    monkeypatch.setattr(Ledger, "stamp", lambda self: (tmp_path / "stamps").mkdir(exist_ok=True))
    now = [at(D(2027, 1, 9), 10)]

    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return now[0].astimezone(tz)
    monkeypatch.setattr(run_daily.dt, "datetime", Clock)

    def go(when, t):
        now[0] = when
        monkeypatch.setattr(run_daily.halal, "load", t)
        return run_daily.main(["rotation"]), capsys.readouterr().out

    def gone():
        raise DeskError("جدول التصنيف غير موجود")
    old = {s: r | {"checked": "2026-11-01"} for s, r in table.items()}
    assert go(at(D(2027, 1, 9), 10), lambda: old)[0] == 1
    code, text = go(at(D(2027, 1, 11), 10), lambda: table)
    assert code == 0 and "تنبيه" not in text
    code, text = go(at(D(2027, 1, 12), 10), gone)                 # الجدول اختفى بعد القرار
    assert code == 1 and "غير موجود" in text


def test_closure_on_the_signal_day_recovers_and_banned_fund_needs_no_price(led, tmp_path, market, table):
    for s in ("SPUS", "GLD"):
        market.data[s][0][:] = [b for b in market.data[s][0] if b["d"] != str(FRI)]
    run(led, market, table, at(FRI))
    assert led.of("error") and not led.of("decision")
    run(led, market, table, at(D(2027, 1, 11)))
    assert led.of("decision")[0]["data"]["session"] == str(FRI)
    table["GLD"]["status"], market.data["GLD"] = "NOT_HALAL", ([], {}, {})
    x = Ledger("rotation", tmp_path / "b")
    run(x, market, table, at(D(2027, 1, 15)))
    assert x.of("decision") and not x.of("error")
