import datetime as dt
import json
import random

import pytest

from conftest import FakeMarket, utc
from desk import readers
from desk.arms import rotation
from desk.core import NY, DeskError, cfg, close_at, shift
from desk.data import macro
from desk.data.market import View
from desk.ledger import Ledger
from desk.replay import weekly

D = dt.date
LATE = utc(2026, 12, 30, 12)


class FakeSources:
    def __init__(self):
        self.days = [D(2025, 6, 2) + dt.timedelta(i) for i in range(600)]
        self.level = {d: 20 + i / 100 for i, d in enumerate(self.days)}
        self.said = [(dt.datetime(2026, m, 17, 14, tzinfo=NY), f"statement {m}") for m in range(1, 13)]
        self.asked, self.stale = [], dt.timedelta(hours=1)

    def series(self, sym):
        return self.level

    def mvrv(self):
        return self.level

    def fed(self):
        return self.said

    def events(self, d, asof):
        self.asked.append((d, asof))
        return asof - self.stale, f"'''Business and economy'''\n*[[Bank|The bank]] acts on {d}. [https://x.y (Z)]\n'''Sports'''\n*Match"


@pytest.fixture
def market():
    return FakeMarket(["SPUS", "GLD"])


@pytest.fixture
def desk(tmp_path, monkeypatch, market):
    monkeypatch.setattr(weekly, "DIR", tmp_path / "w")
    monkeypatch.setattr(Ledger, "stamp", lambda self: "stamp")
    monkeypatch.setattr(Ledger, "stamped", lambda self, row: "t")
    led = Ledger("weekly", tmp_path / "l")
    weekly.archive(led, market, FakeSources())
    return led


def model(pick=None, name="m1"):
    def call(system, text, tier):
        r = random.Random(text)
        c = pick(text) if pick else r.choice(readers.CHOICES)
        return json.dumps({x: 0.7 if x == c else 0.1 for x in readers.CHOICES} | {"reason": "r"}), name
    return call


def pack(market, src, d=D(2026, 10, 2)):
    return macro.packet(View(market, close_at(d)), src, d)


def test_weeks_are_the_last_sessions_and_do_not_overlap():
    w = weekly.periods()
    assert len(w) == 21 and w[0] == (D(2026, 7, 24), D(2026, 7, 31), D(2026, 8, 7)) and w[-1][2] == D(2026, 12, 28)
    assert all(b == a2 and s < a for (s, a, b), (_, a2, _) in zip(w, w[1:]))
    assert all(rotation.last_signal(close_at(s)) == s for s, _, _ in w)


def test_packet_ignores_everything_after_the_decision(market):
    src, d = FakeSources(), D(2026, 10, 2)
    before = pack(market, src)
    assert all(f"Holding week: close of {a} to close of {b}\n" in pack(market, src, s) for s, a, b in weekly.periods())
    src.asked.clear()
    for s in ("SPUS", "GLD"):
        for b in market.data[s][0]:
            if b["d"] > str(d):
                b["o"] = b["c"] = b["c"] * 9
    market.days = [(x, p * (9 if x > d else 1)) for x, p in market.days]
    src.level = {x: v * (9 if x >= d else 1) for x, v in src.level.items()}      # حتى قيمة يوم الإشارة نفسه
    src.said = [(t, x if t <= close_at(d) else "LEAK") for t, x in src.said]
    assert pack(market, src) == before
    assert "statement 9" in before and "statement 10" not in before and "The bank acts on 2026-10-02." in before and "Match" not in before and "https" not in before
    assert all(a == close_at(d) for _, a in src.asked)
    src.stale = -dt.timedelta(minutes=1)
    with pytest.raises(DeskError, match="أحدث من وقت القرار"):
        pack(market, src)


def test_packet_uses_the_price_at_the_decision(market):
    src, d = FakeSources(), D(2026, 10, 2)
    before = pack(market, src)
    next(b for b in market.data["GLD"][0] if b["d"] == str(d))["c"] *= 2
    assert pack(market, src) != before


def test_wiki_text_is_cleaned():
    x = "{{Current events|content=\n<!-- c -->\n'''Business and economy'''\n*[[A (b)|A]] cuts [[C]]. [http://q (''W'')]\n**''Sub'' item\n;Politics and elections\n*Vote &amp; count\n'''Sports'''\n*Goal\n}}"
    assert macro.plain(x, 500) == "Business and economy: A cuts C. / Sub item\nPolitics and elections: Vote & count"
    assert macro.plain(x, 8) == "Business and economy: A cuts …\nPolitics and elections: Vote & …"       # القسم الطويل لا يحذف ما بعده


def test_fed_statement_is_kept_whole_or_stops():
    body = "Policymakers voted to raise rates. " + "Economic activity is solid. " * 20
    page = f"<h3>Federal Reserve issues FOMC statement</h3><p>For release at 2:00 p.m. EDT</p><!-- a > b --><a>Share</a> --> <p>{body}</p><p>For media inquiries, x</p>"
    at, text = macro.statement("20260729a", page)
    assert at == dt.datetime(2026, 7, 29, 14, tzinfo=NY) and text == body.strip()
    with pytest.raises(DeskError, match="صيغة"):
        macro.statement("20260729a", page.replace("For release at", "Released"))


@pytest.mark.parametrize("bad", ['{"BTC": 0.5, "SPUS": 0.5, "GLD": 0.5, "CASH": 0}', '{"BTC": 1.2, "SPUS": -0.2, "GLD": 0, "CASH": 0}', '{"BTC": 1, "SPUS": 0, "GLD": 0}', "no"])
def test_bad_probabilities_are_rejected(bad):
    with pytest.raises((DeskError, KeyError)):
        readers.parse("allocator", bad)


def test_order_is_enforced_and_runs_once(desk, market, monkeypatch, tmp_path):
    m = model()
    monkeypatch.delenv("DESK_TIER_A", raising=False)
    with pytest.raises(DeskError, match="التجميد أولاً"):
        weekly.read(desk, m)
    with pytest.raises(DeskError, match="pilot"):
        weekly.freeze(desk, "2026-06-30")
    with pytest.raises(DeskError, match="DESK_TIER_A"):
        weekly.pilot(desk)
    weekly.pilot(desk, m)
    with pytest.raises(DeskError, match="تاريخ تدريب"):
        weekly.freeze(desk, "2026-07-31")
    weekly.freeze(desk, "2026-06-30")
    with pytest.raises(DeskError):
        weekly.archive(desk, market, FakeSources())
    with pytest.raises(DeskError, match="غير مختومة"):
        weekly.judge(desk, market, LATE)
    with pytest.raises(DeskError, match="ليس القارئ"):
        weekly.read(desk, model(name="m2"))
    with pytest.raises(DeskError, match="فشلت"):
        weekly.read(desk, lambda *a: ("nothing", "m1"))
    assert not weekly.reads(desk).exists() and len(desk.of("weekly_abort")) == 2
    real = weekly.packs().read_text()
    weekly.packs().write_text(real.replace("statement 7", "statement x"))
    with pytest.raises(DeskError, match="تغيّر شيء"):
        weekly.read(desk, m)
    weekly.packs().write_text(real)
    weekly.read(desk, m)
    assert len(weekly.rows_of(weekly.reads(desk))) == 105
    with pytest.raises(DeskError, match="مختومة"):
        weekly.read(desk, m)
    with pytest.raises(DeskError, match="لم ينته"):
        weekly.judge(desk, market, close_at(D(2026, 12, 28)))
    us, market.us = market.us, lambda s: (_ for _ in ()).throw(DeskError("429"))
    with pytest.raises(DeskError, match="429"):
        weekly.judge(desk, market, LATE)
    assert not desk.of("weekly_open")                        # عطل الأسعار لا يحرق الاختبار
    market.us = us
    weekly.judge(desk, market, LATE)
    with pytest.raises(DeskError, match="مرة واحدة"):
        weekly.judge(desk, market, LATE)
    other = Ledger("weekly", tmp_path / "second")
    weekly.pilot(other, m)
    with pytest.raises(DeskError, match="من قبل"):
        weekly.freeze(other, "2026-06-30")


def test_missing_stamp_blocks_the_next_step(desk, market, monkeypatch):
    weekly.pilot(desk, model())
    weekly.freeze(desk, "2026-06-30")
    monkeypatch.setattr(Ledger, "stamped", lambda self, row: None)
    with pytest.raises(DeskError, match="التجميد الخارجي"):
        weekly.read(desk, model())
    monkeypatch.setattr(Ledger, "stamped", lambda self, row: "t")
    weekly.read(desk, model())
    monkeypatch.setattr(Ledger, "stamped", lambda self, row: None)
    with pytest.raises(DeskError, match="التوقعات الخارجي"):
        weekly.judge(desk, market, LATE)
    assert not desk.of("weekly_open")


@pytest.mark.parametrize("when", ["before", "after"])
def test_crash_around_a_batch_is_recoverable(desk, market, monkeypatch, when):
    weekly.pilot(desk, model())
    weekly.freeze(desk, "2026-06-30")
    real = Ledger.add

    def crash(self, type_, data, now=None):
        if type_ == "weekly_batch" and data["k"] == 1:
            if when == "after":
                real(self, type_, data, now)
            raise KeyboardInterrupt
        return real(self, type_, data, now)
    monkeypatch.setattr(Ledger, "add", crash)
    with pytest.raises(KeyboardInterrupt):
        weekly.read(desk, model())
    monkeypatch.setattr(Ledger, "add", real)
    weekly.read(desk, model())
    rows = weekly.rows_of(weekly.reads(desk))
    assert len(rows) == 105 == len({(r["session"], r["k"]) for r in rows})
    assert weekly.judge(desk, market, LATE)["weeks"] == 21


def test_cost_limit_stops_before_the_next_batch(desk, monkeypatch):
    weekly.pilot(desk, model())
    weekly.freeze(desk, "2026-06-30")
    real = weekly.ask
    monkeypatch.setattr(weekly, "ask", lambda rows, call=None: (*real(rows, call)[:2], 11.0))
    with pytest.raises(DeskError, match="سؤال المالك"):
        weekly.read(desk, model())
    assert len(desk.of("weekly_batch")) == 2 and not desk.of("weekly_seal")


def run(desk, market, pick):
    weekly.pilot(desk, model())
    weekly.freeze(desk, "2026-06-30")
    weekly.read(desk, model(pick))
    return weekly.judge(desk, market, LATE)


def by_hand(market):
    """عوائد كل أسبوع من الأسعار الخام مباشرة، بلا كود الاختبار."""
    p = {s: {b["d"]: b["c"] for b in market.data[s][0]} for s in ("SPUS", "GLD")} | {"BTC": {str(d): x for d, x in market.days}}
    return {str(s): {k: v[str(b)] / v[str(a)] - 1 for k, v in p.items()} | {"CASH": 0.0} for s, a, b in weekly.periods()}


def test_a_perfect_reader_passes_and_matches_hand_arithmetic(desk, market):
    r = by_hand(market)
    best = {s: max(x, key=x.get) for s, x in r.items()}
    out = run(desk, market, lambda text: best.get(text[15:25], "CASH"))
    nav, prev = 1.0, "CASH"
    for s, x in r.items():
        c = best[s]
        if c != prev:
            nav *= 1 - 0.0015 * ((prev != "CASH") + (c != "CASH"))
        nav, prev = nav * (1 + x[c]), c
    assert out["hits"] == 21 and out["pass"] and out["picked"] == out["best"]
    assert out["total"]["agent"] == pytest.approx(nav - 1, abs=3e-3)
    assert out["brier"] == pytest.approx(0.3**2 + 3 * 0.1**2)


def test_all_cash_is_flat_and_missing_answers_count_as_wrong(desk, market):
    first = str(weekly.signals()[0])
    weekly.pilot(desk, model())
    weekly.freeze(desk, "2026-06-30")
    weekly.read(desk, lambda s, t, tier: ("no", "m1") if f"Decision date: {first}" in t else model(lambda x: "CASH")(s, t, tier))
    out = weekly.judge(desk, market, LATE)
    r = by_hand(market)
    assert out["total"]["agent"] == 0 and not out["detail"][0][1] and out["no_answer"] == 1
    assert out["hits"] == sum(max(x, key=x.get) == "CASH" for s, x in r.items() if s != first)


def test_baseline_weights_equal_the_live_arm(desk, market, table, monkeypatch):
    seen, real = [], weekly.Plan
    monkeypatch.setattr(weekly, "Plan", lambda x: (seen.append(x), real(x))[1])
    for r in table.values():
        r["checked"] = "2026-10-01"
    run(desk, market, lambda t: "GLD")
    d = D(2026, 10, 2)
    live = rotation.decide(View(market, close_at(d)), d, table)
    assert next(w for s, _, w in seen[1] if s == d) == live["weights"]
    assert next(e for s, e, _ in seen[1] if s == d) == shift(d, cfg("arms")["R1"]["delay_sessions"])


def test_tie_goes_to_the_safer_choice():
    rows = [{"session": str(d), "p": {c: 0.25 for c in readers.CHOICES}} for d in weekly.signals() for _ in range(5)]
    assert {p for p, _ in weekly.choices(rows).values()} == {"CASH"}
