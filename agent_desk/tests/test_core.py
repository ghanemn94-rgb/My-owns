import datetime as dt
import json

import pytest

from conftest import utc
from desk import halal, ledger as L, rules
from desk.core import DeskError, NY, close_at, is_session, open_at, shift
from desk.costs import us_commission
from desk.data.market import LookaheadError, View
from desk.portfolio import Book, plan

D = dt.date


def test_calendar():
    assert not is_session(D(2027, 1, 1)) and not is_session(D(2026, 12, 25)) and not is_session(D(2027, 3, 26))
    assert shift(D(2026, 12, 31), 1) == D(2027, 1, 4)
    assert close_at(D(2026, 12, 24)).hour == 13 and close_at(D(2026, 12, 30)).hour == 16
    assert open_at(D(2027, 3, 12)).astimezone(dt.UTC).hour == 14 and open_at(D(2027, 3, 15)).astimezone(dt.UTC).hour == 13


@pytest.mark.parametrize("qty,price,want", [(10, 100, 1.89 * 1.15), (1000, 20, 15 * 1.15), (1, 20, 1 * 1.15), (126, 50, 1.89 * 1.15), (200, 10, 3 * 1.15)])
def test_commission(qty, price, want):
    assert us_commission(qty, price) == pytest.approx(want)


def test_settlement_and_no_negative_cash():
    b = Book.new("us", "2027-01-04")
    b.apply({"kind": "fill", "side": "buy", "symbol": "A", "qty": 200, "price": 100, "fee": 5, "date": "2027-01-04"})
    b.apply({"kind": "fill", "side": "sell", "symbol": "A", "qty": 200, "price": 110, "fee": 5, "date": "2027-01-05"})
    assert b.settled("2027-01-05") == pytest.approx(4995) and b.settled("2027-01-06") == pytest.approx(4995 + 21995)
    with pytest.raises(DeskError):
        b.apply({"kind": "fill", "side": "buy", "symbol": "B", "qty": 100, "price": 100, "fee": 5, "date": "2027-01-05"})
    with pytest.raises(DeskError):
        b.apply({"kind": "fill", "side": "sell", "symbol": "A", "qty": 1, "price": 100, "fee": 5, "date": "2027-01-06"})
    assert plan(b, {"C": 1.0}, {"C": 100.0}, D(2027, 1, 5)) == [{"side": "buy", "symbol": "C", "qty": 49}]


def test_halal_gate(table):
    on = D(2027, 1, 4)
    assert halal.why_not("H01", table, on) is None
    assert halal.why_not("X01", table, on) and halal.why_not("NOPE", table, on)
    table["H02"]["status"] = "DOUBTFUL"
    assert halal.why_not("H02", table, on) and halal.must_exit("H02", table)
    assert halal.why_not("H01", table, D(2027, 2, 10)) == "التصنيف قديم" and not halal.must_exit("H01", table)
    table["LEV"] = {"symbol": "LEV", "name": "Bull 3X Shares", "type": "etf", "status": "HALAL", "checked": "2026-12-30"}
    assert halal.why_not("LEV", table, on) and halal.why_not("GLD", table, on) is None and halal.must_exit("GONE", table) and not halal.must_exit("GONE", {})
    assert halal.why_not("ETH", {}, on, "crypto") and halal.why_not("BTC", {}, on, "crypto") is None


def test_rules(table):
    b = Book.new("us", "2027-01-04")
    for bad in ({"A": -0.1}, {"A": 0.7, "B": 0.4}, {"A": float("nan")}):
        with pytest.raises(rules.RuleBreak):
            rules.check_targets(bad)
    for o in ({"side": "sell", "symbol": "H01", "qty": 1}, {"side": "buy", "symbol": "X01", "qty": 1}, {"side": "buy", "symbol": "H01", "qty": 9999}, {"side": "short", "symbol": "H01", "qty": 1}):
        with pytest.raises(rules.RuleBreak):
            rules.check_orders([o], b, {"H01": 100, "X01": 100}, D(2027, 1, 4), table)


def test_view_hides_future(market):
    v = View(market, open_at(D(2027, 1, 5)) - dt.timedelta(hours=1))
    assert v.closes("H01")[-1][0] == D(2027, 1, 4) and v.seen <= v.asof
    with pytest.raises(LookaheadError):
        v.open("H01", D(2027, 1, 5))
    with pytest.raises(LookaheadError):
        v.btc_hour_open(utc(2027, 1, 6))
    before = v.closes("H01")
    bars = market.data["H01"][0]
    for b in bars:
        if b["d"] >= "2027-01-05":
            b["o"] = b["c"] = 1.0
    assert v.closes("H01") == before
    assert View(market, utc(2027, 1, 5, 3, 30)).btc(1)[0][0] == D(2027, 1, 4)


def test_split_and_dividend(market):
    bars, div, split = market.data["H03"]
    day = D(2027, 1, 6)
    raw = [b["c"] for b in bars if b["d"] == "2027-01-05"][0]
    for b in bars:                                            # المصدر يعيد كتابة التاريخ بعد التجزئة
        if b["d"] < "2027-01-06":
            b["o"], b["c"] = b["o"] / 4, b["c"] / 4
    split["2027-01-06"] = 4.0
    assert View(market, open_at(day) - dt.timedelta(hours=1)).last("H03") == pytest.approx(raw)
    assert View(market, close_at(day)).last("H03") == pytest.approx([b["c"] for b in bars if b["d"] == "2027-01-06"][0])


def test_ledger_chain(tmp_path):
    x = L.Ledger("t", tmp_path)
    for i in range(4):
        x.add("n", {"i": i}, utc(2027, 1, 1, i))
    L.Ledger("t", tmp_path)
    with pytest.raises(DeskError):
        x.add("n", {}, utc(2026, 1, 1))
    rows = x.path.read_text().splitlines()
    edited = json.loads(rows[1])
    edited["data"]["i"] = 99
    for change in ([rows[0], json.dumps(edited), *rows[2:]], [rows[0], *rows[2:]], [rows[1], rows[0], *rows[2:]]):
        x.path.write_text("\n".join(change) + "\n")
        with pytest.raises(DeskError):
            L.Ledger("t", tmp_path)


def test_no_order_endpoint_in_code():
    """لا يوجد في الكود أي عنوان تداول ولا موصل وساطة ولا استيراد من الأنظمة القائمة."""
    import pathlib
    root = pathlib.Path(L.__file__).parent
    text = "\n".join(p.read_text() for p in root.rglob("*.py"))
    for bad in ("/v2/orders", "//api.alpaca.markets", "//api.binance.com", "place_order", "trading_agent", "GH_Trading"):
        assert bad not in text
