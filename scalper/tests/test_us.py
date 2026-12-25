import json, pytest, numpy as np, datetime as dt
from scalper import us_core as U, live, yahoo


@pytest.fixture(autouse=True)
def own_files(monkeypatch, tmp_path):
    """no test touches the real account or the real decisions"""
    monkeypatch.setattr(live, "LEDGER", str(tmp_path/"ledger.json")); monkeypatch.setattr(live, "DECISIONS", str(tmp_path/"decisions.json"))


def fake(D=60, seed=0, vol=.004):
    g = np.random.default_rng(seed); r = g.normal(0, vol, (D, 78)); lp = np.cumsum(r.ravel()).reshape(D, 78); c = 50*np.exp(lp)
    o = np.concatenate([[50.], c.ravel()[:-1]]).reshape(D, 78); w = np.abs(g.normal(0, .001, (D, 78))); jump = np.exp(np.cumsum(g.normal(0, .01, D)))[:, None]; o, c = o*jump, c*jump          # opening gaps
    return dict(o=o, h=np.maximum(o, c)*(1+w), l=np.minimum(o, c)*(1-w), c=c, v=g.uniform(1e4, 1e5, (D, 78)))


def flat_spy(a):
    """an SPY that never closes weak, so only the ETF's own signal matters"""
    D = len(a["o"]); up = np.tile(np.linspace(1, 1.01, 78), (D, 1)); return dict(o=up, h=up, l=up, c=up, v=np.ones((D, 78)))


def run(a, spy=None, **k): return U.run(a, spy or flat_spy(a), **k)


def test_no_lookahead():
    """whatever happens after the decision (the 15:55 close) must not change that decision or an earlier one"""
    a = fake(seed=1); base = run(a)["w_next"]; assert 5 < (base > 0).sum() < 55
    for d in range(25, 50):
        b = {x: v.copy() for x, v in a.items()}
        for x in "ohlc": b[x][d, 77:] *= 1.2; b[x][d+1:] *= .7
        assert np.array_equal(run(b)["w_next"][:d+1], base[:d+1])


def test_rule_by_hand():
    """weak close of the ETF or of SPY -> min(1, 6 % / volatility), otherwise cash; return and cost of a hand-made day"""
    a = fake(60, 3, .009); spy = fake(60, 53); x = run(a, spy, cost=0); f = lambda m, d: (m["c"][d, 76]-m["l"][d, :77].min())/(m["h"][d, :77].max()-m["l"][d, :77].min()); px = a["c"][:, 76]; n = 0
    for d in range(21, 59):
        weak = min(f(a, d), f(spy, d)) < .3; r = px[d-19:d+1]/px[d-20:d]-1; w = min(1, .06/r.std()) if weak else 0; n += 0 < w < 1; assert abs(x["w_next"][d]-w) < 1e-12 and abs(x["net"][d+1]-w*(a["c"][d+1, 77]/a["c"][d, 77]-1)) < 1e-12
    assert n > 5
    c = run(a, spy, cost=1e-3)["costs"]; d = next(d for d in range(25, 58) if x["w"][d] == 0 and x["w_next"][d] > 0); assert abs(c[d]-1e-3*x["w_next"][d]) < 1e-15
    d = next(d for d in range(25, 58) if x["w"][d] > 0 and x["w_next"][d] == 0); q = x["w"][d]*(1+x["bh"][d])/(1+x["w"][d]*x["bh"][d]); assert abs(c[d]-1e-3*q) < 1e-15
    x = run(fake(60, 3), spy, cost=1e-3); d = next(d for d in range(25, 58) if x["w"][d] == 1 and x["w_next"][d] == 1); assert abs(x["costs"][d]) < 1e-15          # a repeated full-size signal trades nothing


def test_the_last_bar_does_not_decide():
    a = fake(); x = run(a)["position"]; a["c"][:, 77:] *= 1.5; a["h"][:, 77:] *= 1.5; assert np.allclose(run(a)["position"], x)


def test_weak_spy_close_buys_too():
    a = fake(); spy = flat_spy(a); down = np.linspace(1.01, 1, 78); base = run(a); d = next(d for d in range(20, 50) if base["w_next"][d] == 0)
    for k in "ohlc": spy[k] = spy[k].copy(); spy[k][d] = down
    x = run(a, spy); assert x["w_next"][d] > 0 and np.array_equal(np.delete(x["w_next"], d), np.delete(base["w_next"], d))


def test_size_is_a_risk_budget():
    r = np.r_[np.full(10, .1), np.full(10, -.1)]; f = lambda x: U.weight(.1, .9, x); assert abs(f(r)-.6) < 1e-12 and f(r/10) == 1 and f(r[:5]) == 1 and abs(f(np.r_[[5.]*9, r])-.6) < 1e-12 and U.weight(.3, .3, r) == 0 and U.weight(np.nan, np.nan, r) == 0 and U.weight(np.nan, .2, r) > 0


def test_never_more_than_all_and_costs_reduce_return():
    a = fake(seed=3); x = run(a); y = run(a, cost=1e-3); assert x["w"].min() == 0 and x["w"].max() <= 1 and (y["net"] <= x["net"]+1e-12).all() and np.allclose(run(a, size=.5, cost=0)["net"], .5*run(a, cost=0)["net"])


def test_random_walk_has_no_edge_before_costs():
    m = np.concatenate([run(fake(400, s), cost=0)["net"] for s in range(12)]); assert abs(m.mean()/m.std()*np.sqrt(len(m))) < 3


def test_split_is_not_a_loss():
    a = fake(); base = run(a)
    for x in "ohlc": a[x][30:] /= 2
    b = run(a); assert np.allclose(b["net"], base["net"], atol=.2) and abs(b["bh"][30]) < .2 and U.split_adjusted_gap(60., 100.) == .6 and abs(U.split_adjusted_gap(52., 100.)-1.04) < 1e-9


def test_missing_bars_do_not_poison_results():
    a = fake(60, 9); spy = flat_spy(a); base = run(a, spy)["w_next"]
    for k in "ohlc": spy[k] = spy[k].copy(); spy[k][30] = np.nan
    assert np.array_equal(run(a, spy)["w_next"], base)
    for x in "ohlc": a[x][30, :5] = np.nan; a[x][41, 20:60] = np.nan
    r = run(a); assert np.isfinite(r["net"]).all() and np.isfinite(r["position"]).all()


def test_half_days():
    assert yahoo.close_minute(dt.date(2026, 12, 24)) == 210 and yahoo.close_minute(dt.date(2026, 11, 27)) == 210 and yahoo.close_minute(dt.date(2026, 12, 22)) == 390 and list(U.decision_bars([42, 78, 30])) == [41, 77, 41]


def test_yahoo_missing_bars_and_live_price():
    day = dt.date(2026, 11, 27); a = fake(1, 1); r = raw(a, [day], dt.datetime(2026, 11, 27, 13, 0, 1, tzinfo=yahoo.NY)); q = r["indicators"]["quote"][0]; late = dt.datetime(2026, 11, 28, tzinfo=yahoo.NY)
    q["open"][0] = None; d, c, nb = yahoo.cube(r, late); assert d == [day] and nb[0] == 42 and np.isnan(c["o"][0, 0]) and U.fill(c)["o"][0, 0] == a["o"][0, 1] and c["c"][0, 41] == a["c"][0, 41]
    for k in q: q[k][40] = q[k][41] = None                 # what Yahoo sends for SOXL and SPY on a half day: the last bars are empty, the row at the bell opens at the official close
    q["open"][42] = 77.; d, c, nb = yahoo.cube(r, late); assert nb[0] == 42 and c["c"][0, 41] == 77 and np.isnan(c["c"][0, 40])
    t = dt.datetime(2026, 11, 27, 12, 57, 20, tzinfo=yahoo.NY); r["timestamp"] = r["timestamp"][:42]+[int(t.timestamp())-7]; [q[k].__setitem__(slice(42, None), [80. if k != "volume" else 0]) for k in q]          # live: only the separate row with the current price
    d, c, nb = yahoo.cube(r, t, True); assert nb[0] == 42 and c["c"][0, 41] == 80 and yahoo.newest(r, t) == int(t.timestamp())-7 and yahoo.cube(r, t)[2][0] == 40
    slow = t-dt.timedelta(seconds=30); assert yahoo.newest(r, slow) == int(t.timestamp())-7 and yahoo.cube(r, slow, True)[1]["c"][0, 41] == 80          # the computer's clock is 30 seconds slow
    slow = t-dt.timedelta(minutes=5); assert yahoo.newest(r, slow) < slow.timestamp() and yahoo.cube(r, slow, True)[2][0] == 40          # a price that is not used does not count as fresh either
    q["open"][41], q["high"][41], q["low"][41], q["close"][41], q["volume"][41] = 79, 85, 70, 81, 5; r["timestamp"].append(r["timestamp"][-1]); r["timestamp"][41] = int(dt.datetime(2026, 11, 27, 12, 55, tzinfo=yahoo.NY).timestamp()); [q[k].append(80. if k != "volume" else 0) for k in q]          # the forming bar and the live row together
    c = yahoo.cube(r, t, True)[1]; assert [c[k][0, 41] for k in "ohlcv"] == [79, 85, 70, 80, 5] and yahoo.cube(r, t)[2][0] == 40


def test_trading_calendar():
    D = dt.date; assert yahoo.holidays(2024) == {D(2024, 1, 1), D(2024, 1, 15), D(2024, 2, 19), D(2024, 3, 29), D(2024, 5, 27), D(2024, 6, 19), D(2024, 7, 4), D(2024, 9, 2), D(2024, 11, 28), D(2024, 12, 25)}
    assert D(2026, 7, 3) in yahoo.holidays(2026) and D(2021, 12, 31) not in yahoo.holidays(2021) | yahoo.holidays(2022) and D(2023, 1, 2) in yahoo.holidays(2023) and not yahoo.is_session(D(2026, 12, 26)) and yahoo.is_session(D(2026, 12, 28))


STAMPS = {}


def raw(a, days, now, scale=None):
    """Yahoo-shaped 5-minute JSON of everything that has traded before `now`. The bar that is still forming has gone half of its way"""
    if (id(a), days[0]) not in STAMPS: STAMPS[id(a), days[0]] = np.array([int(dt.datetime(d.year, d.month, d.day, 9, 30, tzinfo=yahoo.NY).timestamp())+300*b for d in days for b in range(78)])
    ts = STAMPS[id(a), days[0]]; n = np.searchsorted(ts, now.timestamp(), "right"); f = np.ones(len(days)) if scale is None else scale
    q = {q: (a[k]*(f[:, None] if k != "v" else 1)).ravel()[:n].tolist() for k, q in zip("ohlcv", ("open", "high", "low", "close", "volume"))}
    if n and now.timestamp() < ts[n-1]+300: x = q["close"][-1] = (q["open"][-1]+q["close"][-1])/2; q["high"][-1], q["low"][-1] = max(x, q["open"][-1]), min(x, q["open"][-1])
    return dict(timestamp=ts[:n].tolist(), indicators=dict(quote=[q]))


HOLIDAY = dt.date(2026, 2, 16)


def market(D=36, seed=0, start=dt.date(2026, 2, 2)):
    """both ETFs and SPY from 2 February 2026 (a holiday on the 16th); the last bar of a day is flat so that 15:57 and 16:00 prices agree with the backtest"""
    days = [d for d in (start+dt.timedelta(days=i) for i in range(80)) if yahoo.is_session(d)][:D]; M = {}
    for j, s in enumerate((*live.COST, "SPY")):
        a = fake(D, seed+10*j, .009 if s == "SOXL" else .004); x = a["c"][:, 76]
        for k in "ohlc": a[k][:, 77] = x
        M[s] = a
    return days, M


def at(d, h, m, s=5): return dt.datetime(d.year, d.month, d.day, h, m, s, tzinfo=yahoo.NY)


def trade(monkeypatch, path, M, days, first, skip=(), scale=lambda s, now: None, times=((10, 0), (13, 55), (15, 57), (16, 1))):
    """run the paper account at several times a day, from session `first` to the end. only the run at 15:57 may trade"""
    monkeypatch.setattr(live, "LEDGER", str(path)); monkeypatch.setattr(live, "DECISIONS", str(path)+".d"); clock = {}; monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, clock["t"], scale(s, clock["t"]))); E = []
    for d in days[first:]:
        for h, m in times:
            if (d, h) in skip: continue
            clock["t"] = at(d, h, m); n = len(json.load(open(path))["log"]) if path.exists() else 0; live.paper("full", 10000, clock["t"]); assert (h, m) == (15, 57) or len(json.load(open(path))["log"]) == n
        E.append(json.load(open(path))["equity"])
    return np.array(E), json.load(open(path))


def backtest(days, M, first): x = [U.run(M[s], M["SPY"], cost=c) for s, c in live.COST.items()]; return np.mean([z["net"] for z in x], 0)[first:], x


def test_paper_account_equals_backtest_over_many_days(monkeypatch, tmp_path):
    seen = np.zeros(3)
    for seed in (1, 2, 3, 4):
        days, M = market(seed=seed); r, x = backtest(days, M, 24); w = np.concatenate([z["w"][24:] for z in x]); seen += [(w == 0).any(), (w == 1).any(), ((w > 0) & (w < 1)).any()]
        for keep, day, total in ((0, 1e-4, 2e-4), (.05, 7e-3, 7e-3)):          # with KEEP = 0 both are the same account; the rule "leave it if it is off by less than 5 %" is the only difference
            monkeypatch.setattr(live, "KEEP", keep); E, L = trade(monkeypatch, tmp_path/f"{seed}{keep}.json", M, days, 23); assert np.abs(E[1:]/E[:-1]-1-r).max() < day and abs(E[-1]/E[0]-np.prod(1+r)) < total and len(L["log"]) > 5
    assert (seen > 0).all()


def test_paper_account_uses_the_prices_it_paid(monkeypatch, tmp_path):
    """the last bar moves after the decision at 15:57: the account must follow the prices of its own trades, not the close of the day"""
    days, M = market(seed=4); g = np.random.default_rng(0); monkeypatch.setattr(live, "KEEP", 0)
    for s in live.COST:
        a = M[s]; x = a["c"][:, 77]*(1+g.normal(0, .01, len(days))); a["h"][:, 77] = np.maximum(a["o"][:, 77], x); a["l"][:, 77] = np.minimum(a["o"][:, 77], x); a["c"][:, 77] = x
    E, L = trade(monkeypatch, tmp_path/"a.json", M, days, 23, times=((15, 57),)); P = {s: (M[s]["o"][:, 77]+M[s]["c"][:, 77])/2 for s in live.COST}; W = {(x["time"][:10], x["etf"]): (x["to"], x["price"]) for x in L["log"]}; eq = dict.fromkeys(P, 5000.); w = dict.fromkeys(P, 0.); n = 0
    monkeypatch.setattr(live, "DECISIONS", str(tmp_path/"other"))
    for i, d in enumerate(days[23:], 23):
        have = {}
        for s in P: m = P[s][i]/P[s][i-1]; have[s] = eq[s]*w[s]*m; eq[s] *= 1+w[s]*(m-1)
        total = sum(eq.values())
        for s, c in live.COST.items():
            monkeypatch.setattr(yahoo, "fetch", lambda k: raw(M[k], days, at(d, 15, 57))); w[s] = live.state(s, "full", at(d, 15, 57))["weight"]; eq[s] = total/2*(1-abs(w[s]-2*have[s]/total)*c); n += w[s] > 0
            if (str(d), s) in W: assert abs(W[str(d), s][1]-P[s][i]) < 1e-9 and abs(W[str(d), s][0]-w[s]) < .006
        assert abs(E[i-23]/sum(eq.values())-1) < 1e-9
    assert n > 5


def test_account_survives_a_missed_bell_a_restart_and_a_split(monkeypatch, tmp_path, capsys):
    days, M = market(seed=2); w = U.run(M["TQQQ"], M["SPY"])["w"]; i = next(i for i in range(25, 34) if w[i] > 0); base, _ = trade(monkeypatch, tmp_path/"a.json", M, days, 23); cut = days[i]
    f = lambda s, now: None if s != "TQQQ" else np.full(len(days), 2. if now.date() < cut else 1.)          # 2:1 split overnight while TQQQ is held: Yahoo then halves its history
    split, _ = trade(monkeypatch, tmp_path/"b.json", M, days, 23, scale=f); assert np.allclose(split, base) and np.allclose(trade(monkeypatch, tmp_path/"d.json", M, days, 23, times=((15, 57), (15, 58), (15, 59)))[0], trade(monkeypatch, tmp_path/"e.json", M, days, 23, times=((15, 57),))[0])
    g = lambda s, now: None if s != "TQQQ" else np.array([2. if d < cut else 1. for d in days])          # the same split, but Yahoo never rescales its history
    assert np.allclose(trade(monkeypatch, tmp_path/"f.json", M, days, 23, scale=g)[0][:i-22], base[:i-22])
    capsys.readouterr(); d = days[30]; _, L = trade(monkeypatch, tmp_path/"c.json", M, days, 23, skip={(d, 15)}); out = capsys.readouterr().out; assert not any(x["time"].startswith(str(d)) for x in L["log"]) and "no decision was taken since "+str(days[29]) in out and out.count("no decision was taken") <= 3


def test_state_has_three_phases(monkeypatch):
    days, M = market(seed=3); clock = {}; monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, clock["t"])); bt = {s: U.run(M[s], M["SPY"])["w_next"] for s in live.COST}; seen = set()

    def ask(t, s="SOXL", p="full"): clock["t"] = t; x = live.state(s, p, t); live.describe(x); return x
    for i in range(24, 36):
        for s in live.COST:
            for keep in (True, False):                     # with and without the saved decision of the bell
                a, b, c = ask(at(days[i], 9, 30, 30), s), ask(at(days[i], 15, 56, 59), s), ask(at(days[i], 15, 57), s); seen |= {c["weight"] == 0, c["weight"] == 1}
                if not keep: live.write(live.DECISIONS, {})
                m = ask(at(days[i], 16, 1), s); assert a["phase"] == b["phase"] == "wait" and a["decided"] == b["decided"] == str(days[i-1]) and abs(a["weight"]-bt[s][i-1]) < 1e-9 and abs(b["weight"]-bt[s][i-1]) < 1e-9
                assert c["phase"] == "decide" and m["phase"] == "closed" and c["decided"] == m["decided"] == str(days[i]) and abs(m["weight"]-bt[s][i]) < 1e-9 and abs(c["weight"]-bt[s][i]) < 1e-9
    assert seen == {True, False}; i = next(i for i in range(24, 36) if bt["SOXL"][i] > 0); t = at(days[i], 15, 57); assert ask(t)["weight"] == 2*ask(t, p="careful")["weight"] and "NOW" in live.describe(ask(t)) and "do not buy late" in live.describe(ask(at(days[i], 16, 30)))
    f = dt.date(2026, 3, 6); assert ask(at(dt.date(2026, 3, 7), 15, 57))["phase"] == "closed" and ask(at(dt.date(2026, 3, 9), 9, 0))["decided"] == str(f)


def test_messages(monkeypatch):
    days, M = market(seed=3); s = dict(symbol="SOXL", price=40., phase="decide", decided="2026-12-23", position=[.1, .5], weight=.29, profile="careful", stale=False, kept=True, next="Thu 24 Dec 12:57"); f = lambda **k: live.describe({**s, **k})
    assert "NOW, before the bell: hold 29% of this half in SOXL (size 'careful' = 50% of the rule) until Thu 24 Dec 12:57" in f() and "hold CASH until" in f(weight=0) and "price shown" not in f() and "first decision of today; the price shown here is old" in f(stale=True) and "NOW" in f(stale=True)
    assert "NO DECISION" in f(stale=True, kept=False) and "NOW" not in f(stale=True, kept=False); w = f(phase="wait"); assert "decision of 2026-12-23: 29%" in w and "ESTIMATE" not in w and "nothing to do before Thu 24 Dec 12:57" in w and "do not buy late" in w and "late" not in f(phase="wait", weight=0) and "ESTIMATE for 2026-12-23 (nothing was run" in f(phase="closed", kept=False)
    t = at(days[10], 15, 57); n = lambda *a: live.next_decision(dt.datetime(*a, tzinfo=yahoo.NY)).strftime("%d %H:%M"); assert n(2026, 12, 22, 9, 0) == "22 15:57" and n(2026, 12, 24, 12, 31) == "24 12:57" and n(2026, 12, 24, 12, 57) == "28 15:57" and n(2026, 12, 23, 15, 57) == "24 12:57" and n(2026, 3, 6, 16, 0) == "09 15:57"


def test_the_first_decision_of_a_day_is_kept(monkeypatch):
    days, M = market(seed=3); clock = {}; monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, clock["t"])); a = M["TQQQ"]; spy = M["SPY"]

    def last(m, x):
        for k in "ohlc": m[k][-1, 77] = x                   # the forming bar stands at x
    last(spy, spy["h"][-1].max())

    def ask(h, m, d=days[-1]): clock["t"] = at(d, h, m); return live.state("TQQQ", "full", clock["t"])
    last(a, a["l"][-1].min()*.99); x = ask(15, 57); assert x["position"][0] == 0 and x["weight"] > 0 and x["price"] == a["c"][-1, 77]          # the forming bar counts
    last(a, a["h"][-1].max()*1.01); a["c"][-1, 76] = a["h"][-1].max(); assert ask(15, 58)["weight"] == ask(16, 5)["weight"] == ask(15, 58)["weight"] == x["weight"] and live.read(live.DECISIONS, {})[str(days[-1])]["TQQQ"][0] == x["weight"]
    old = clock["t"]; monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, at(days[-1], 15, 30))); y = live.state("TQQQ", "full", at(days[-1], 15, 59)); assert y["stale"] and y["kept"] and y["weight"] == x["weight"] and "NOW" in live.describe(y) and live.paper("full", 10000, at(days[-1], 15, 59)) and not live.read(live.LEDGER, {})["log"]          # Yahoo stops after the decision: it stays, but the account buys nothing at an old price
    monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, clock["t"])); open(live.DECISIONS, "w").close(); assert ask(15, 58)["weight"] == 0 and str(days[-1]) in live.read(live.DECISIONS, {})          # an empty file is replaced


def test_no_decision_without_fresh_prices(monkeypatch):
    """the fund or SPY frozen, or no bar at all today: nothing is traded, nothing is saved, try again. On a holiday there is simply no session"""
    days, M = market(seed=1); t = at(days[-1], 15, 57); log = lambda: live.read(live.LEDGER, {})["log"]
    for old in ("TQQQ", "SPY"):
        for lag in (dt.timedelta(minutes=12), dt.timedelta(hours=3), dt.timedelta(hours=20)):
            monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, t-(lag if s == old else dt.timedelta(0)))); assert live.paper("full", 10000, t) and not log() and "TQQQ" not in live.read(live.DECISIONS, {}).get(str(days[-1]), {}) and "NO DECISION" in live.describe(live.state("TQQQ", "full", t))
    def late_start(s): r = raw(M[s], days, t); return dict(timestamp=r["timestamp"][:-78]+r["timestamp"][-70:], indicators=dict(quote=[{k: v[:-78]+v[-70:] for k, v in r["indicators"]["quote"][0].items()}]))
    for who in (("TQQQ", "SOXL", "SPY"), ("SPY",), ("TQQQ", "SOXL")): live.write(live.DECISIONS, {}); monkeypatch.setattr(yahoo, "fetch", lambda s: late_start(s) if s in who else raw(M[s], days, t)); assert live.paper("full", 10000, t) and not log() and not live.read(live.DECISIONS, {})          # the first 40 minutes of the day are missing: the day's range is unknown
    monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, t)); assert not live.paper("full", 10000, t) and str(days[-1]) in live.read(live.DECISIONS, {})
    days, M = market(40, start=dt.date(2025, 12, 26)); h = at(HOLIDAY, 15, 57); monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, at(dt.date(2026, 2, 13), 16, 0))); x = live.state("TQQQ", "full", h)
    assert x["phase"] == "closed" and x["next"] == "Tue 17 Feb 15:57" and x["decided"] == "2026-02-13" and not live.paper("full", 10000, h)


def test_yesterdays_decision_is_never_shown_as_todays(monkeypatch):
    days, M = market(seed=1); t = at(days[-1], 15, 57); clock = [at(days[-2], 15, 57)]; monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, clock[0])); live.write(live.DECISIONS, {f"2025-01-{d:02d}": {} for d in range(1, 29)}); live.state("TQQQ", "full", clock[0]); clock[0] = at(days[-2], 16, 0)
    assert list(live.read(live.DECISIONS, {}))[-1] == str(days[-2]) and len(live.read(live.DECISIONS, {})) == 10; x = live.state("TQQQ", "full", t); assert not x["kept"] and x["stale"] and "NO DECISION" in live.describe(x)          # nothing from today in the feed


def test_a_stopped_program_does_not_destroy_the_account(monkeypatch, tmp_path):
    p = str(tmp_path/"x.json"); live.write(p, {"a": 1})
    with pytest.raises(TypeError): live.write(p, {"a": object()})
    assert live.read(p, 0) == {"a": 1}; live.write(p, {"a": 2}); assert live.read(p, 0) == {"a": 2} and not list(tmp_path.glob("*.new"))


def test_loop_retries_only_when_needed(monkeypatch):
    """a failed or stale run is repeated every 20 seconds until the bell, a good one waits for the next bell"""
    t = [at(dt.date(2026, 12, 22), 15, 57, 0)]; seen = []

    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None): return t[0]
    monkeypatch.setattr(live.dt, "datetime", Clock); monkeypatch.setattr(live.time, "sleep", lambda s: t.__setitem__(0, t[0]+dt.timedelta(seconds=s))); monkeypatch.setattr("sys.argv", ["live", "paper", "--loop"])

    def paper(p, c, plan):
        seen.append(t[0].strftime("%d %H:%M:%S"))
        if len(seen) == 1: return True
        if len(seen) == 2: raise OSError("network")
        if len(seen) == 4: t[0] = at(dt.date(2026, 12, 24), 12, 58); return False          # a run that took until after the next bell time: go again at once
        if len(seen) == 6: raise KeyboardInterrupt
    monkeypatch.setattr(live, "paper", paper)
    try: live.main()
    except KeyboardInterrupt: pass
    assert seen == ["22 15:57:00", "22 15:57:20", "22 15:57:40", "23 15:57:05", "24 12:58:05", "28 15:57:05"]


def test_signal_asks_for_another_try(monkeypatch, capsys):
    days, M = market(seed=1); t = [at(days[-1], 15, 57)]; lag = [dt.timedelta(minutes=30)]

    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None): return t[0]
    monkeypatch.setattr(live.dt, "datetime", Clock); monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, t[0]-lag[0])); assert live.signal("full") and capsys.readouterr().out.count("NO DECISION") == 2
    lag[0] *= 0; assert not live.signal("full") and capsys.readouterr().out.count("NOW") == 2; lag[0] = dt.timedelta(minutes=30); assert not live.signal("full") and "NO DECISION" not in capsys.readouterr().out
