import datetime as dt, json, os
import numpy as np, pytest
from scalper import live, night as N, night_core as C, yahoo as Y


@pytest.fixture(autouse=True)
def own_files(monkeypatch, tmp_path):
    """no test touches the real account, the real decisions or the real price file"""
    monkeypatch.setattr(live, "LEDGER", str(tmp_path/"ledger.json")); monkeypatch.setattr(live, "DECISIONS", str(tmp_path/"decisions.json")); monkeypatch.setattr(N, "CACHE", str(tmp_path/"h.npz")); monkeypatch.setattr(N, "LOG", str(tmp_path/"log"))


FREE = (0, 0, 0); PLAN = (.0035, .35, .01)


def market(D=330, S=140, seed=0):
    """random stocks: (open, close, dollars) before today, today's numbers, SPY"""
    g = np.random.default_rng(seed); night, day = g.normal(0, .01, (D+1, S)), g.normal(0, .02, (D+1, S)); pc = 50*np.exp(np.cumsum(night+day, 0)); c = pc; o = c/np.exp(day); dv = np.exp(g.normal(18, 1, S)+g.normal(0, .2, (D+1, S)))
    p = [o[-1]*np.exp(np.linspace(0, 1, 5)[k]*day[-1]) for k in range(5)]; T = np.array([p[0], p[1], p[2], p[3], p[4], np.max(p, 0)*(1+g.uniform(0, .01, S)), np.min(p, 0)*(1-g.uniform(0, .01, S)), dv[-1]*.8]); spy = 400*np.exp(np.cumsum(g.normal(0, .01, D+1)))
    return np.stack([o, c, dv])[:, :-1], T, (spy[:-1]*.999, spy[:-1], spy[-1]*.998, spy[-1])


def test_weights_and_model_file():
    assert np.allclose(C.WEIGHTS, np.array([10, 9, 8, 7, 6, 5, 4, 3, 2, 1])/55)
    with np.load(C.MODEL) as z: assert z["feature"].max() < len(C.FACTS)+len(C.MARKET) and len(z["value"]) == 300*int(z["models"])


def test_tree_walk_by_hand():
    m = dict(models=1, feature=np.array([[0, 1]]), threshold=np.array([[.5, 2.]]), child=np.array([[[-1, 1], [-2, -3]]]), value=np.array([[10., 20., 30.]]))          # x0 <= .5 -> 10, else x1 <= 2 -> 20, else 30
    assert C.predict(m, [[.5, 9], [.6, 2], [.6, 2.5]]).tolist() == [10, 20, 30]


def test_rank():
    x = np.arange(30.)[None]; p = np.ones((1, 30), bool); p[0, 3] = False; r = C.rank(x, p); assert r[0, 0] == -.5 and r[0, 29] == .5 and r[0, 3] == 0; x[0, 5] = np.nan; assert C.rank(x, p)[0, 5] == 0


def test_the_order_of_the_stocks_and_the_scale_of_prices_do_not_matter():
    A, T, spy = market(); s, order = N.scores(A, T, spy); assert np.isfinite(s).sum() == 140 and s.std() > 0; p = np.random.default_rng(1).permutation(140); s2, o2 = N.scores(A[:, :, p], T[:, p], spy); assert np.allclose(s2, s[p]) and (o2 == order[p]).all()
    B, U = A.copy(), T.copy(); B[:2, :, 7] /= 4; U[:7, 7] /= 4; assert np.allclose(N.scores(B, U, spy)[0], s)          # a split that Yahoo has applied to the whole history


def test_facts_by_hand(monkeypatch):
    """all 24 numbers of today, written a second time without the shared helpers"""
    A, T, spy = market(); o, c, dv = A; got = {}; f, m = C.stock_facts, C.market_facts; monkeypatch.setattr(C, "stock_facts", lambda *a: got.setdefault("X", f(*a))); monkeypatch.setattr(C, "market_facts", lambda *a: got.setdefault("M", m(*a))); N.scores(A, T, spy)
    n = lambda v: np.argsort(np.argsort(v))/139-.5; center = lambda x: x-x.mean(1, keepdims=True); raw_on, raw_id = np.vstack([o[1:], T[0]])/c-1, c/o-1; on, i = center(np.clip(raw_on, -.1, .1)), center(np.clip(raw_id, -.1, .1))          # on[-1]: last night, i[-1]: yesterday
    want = dict(on0=on[-1], on1=on[-2], on2_4=on[-5:-2].mean(0), on5_20=on[-21:-5].mean(0), on21_62=on[-63:-21].mean(0), on63_251=on[-252:-63].mean(0), id1=i[-1], id2_4=i[-4:-1].mean(0), id5_20=i[-20:-4].mean(0), id21_62=i[-62:-20].mean(0), id63_251=i[-251:-62].mean(0), p0930=T[1]/T[0], p1000=T[2]/T[1], p1300=T[3]/T[2], p1500=T[4]/T[3],
                rangepos=(T[4]-T[6])/(T[5]-T[6]), dvshock=T[7]/np.median(dv[-21:], 0), vol=(((1+raw_on[-64:-1])*(1+raw_id[-63:])-1)**2).mean(0))
    assert list(want) == C.FACTS
    for k, (name, v) in enumerate(want.items()): assert np.allclose(got["X"][-1][:, k], n(v)), name
    so, sc, so1, sn1 = spy; r = np.r_[0, sc[1:]/sc[:-1]-1]; assert np.allclose(got["M"][-1], [so1/sc[-1]-1, sn1/so1-1, r[-5:].sum(), r[-21:].sum(), r[-21:].std(), np.std(T[4]/c[-1]-1)])
    with np.load(C.MODEL) as z: assert np.allclose(N.scores(A, T, spy)[0], sum(C.predict(dict(models=1, feature=z["feature"][q::3], threshold=z["threshold"][q::3], child=z["child"][q::3], value=z["value"][q::3]), np.column_stack([got["X"][-1], np.tile(got["M"][-1], (140, 1))])) for q in range(3))/3)


def test_only_the_most_traded_stocks_above_five_dollars_with_history():
    A, T, spy = market(); A[1, -1, 0] = 4; A[:, :-30, 1] = np.nan; T[4, 2] = np.nan; s, order = N.scores(A, T, spy); assert np.isnan(s[:3]).all() and np.isfinite(s[3:]).all()
    A[2, :, 5] = 1; assert N.scores(A, T, spy)[1][5] == 140; A, T, _ = market(); A[1:, :-59, 4] = np.nan; assert np.isnan(N.scores(A, T, spy)[0][4]); A, T, _ = market(); A[1:, :-60, 4] = np.nan; assert np.isfinite(N.scores(A, T, spy)[0][4])


DAYS = [d for d in (dt.date(2024, 8, 1)+dt.timedelta(days=i) for i in range(900)) if Y.is_session(d) and d <= dt.date(2026, 3, 20)][-330:]
TODAY = next(d for d in DAYS[::-1] if d == dt.date(2026, 3, 18))


def at(d, h, m, s=5): return dt.datetime(d.year, d.month, d.day, h, m, s, tzinfo=Y.NY)


def world(S=120, seed=3):
    """Yahoo with S stocks, both funds and SPY; answers contain only what has happened before clock['t']"""
    g = np.random.default_rng(seed); clock = {}; X = {}
    for j, s in enumerate([f"S{k:03d}" for k in range(S)]+["SPY", "TQQQ", "SOXL"]):
        v = .004 if s == "SPY" else .02; D = len(DAYS); night, path = g.normal(0, v/2, D), np.cumsum(g.normal(0, v/9, (D, 78)), 1); up = s in ("SPY", "TQQQ", "SOXL"); path = np.tile(np.linspace(0, .01, 78), (D, 1)) if up else path
        base = np.cumsum(night+np.r_[0, path[:-1, -1]]); c = 60*np.exp(base[:, None]+path); o = np.column_stack([60*np.exp(base), c[:, :-1]]); X[s] = (o, c, np.exp(g.normal(9, 1))*np.exp(g.normal(0, .1, (D, 78))))

    def fetch(s, interval="5m", rng="60d", tries=3):
        if s not in X: raise OSError("unknown "+s)
        o, c, v = X[s]; now = clock["t"].timestamp(); n = {"1d": 1, "5m": 60, "1mo": 22, "60d": 60, "2y": len(DAYS)}[rng] if interval == "5m" else len(DAYS); rows = []
        last = max(i for i, d in enumerate(DAYS) if at(d, 9, 30, 0).timestamp() <= now)
        for i in range(max(0, last+1-n), last+1):
            d = DAYS[i]; t0 = int(at(d, 9, 30, 0).timestamp())
            if interval == "1d":
                if t0 <= now: rows.append((t0, o[i, 0], c[i].max(), c[i].min(), c[i, -1], v[i].sum()))
            else: rows += [(t0+300*b, o[i, b], max(o[i, b], c[i, b]), min(o[i, b], c[i, b]), c[i, b], v[i, b]) for b in range(78) if t0+300*b <= now]
        z = list(zip(*rows)); return dict(timestamp=list(z[0]), indicators=dict(quote=[dict(zip(("open", "high", "low", "close", "volume"), map(list, z[1:])))]))
    return clock, X, fetch


@pytest.fixture
def yahoo(monkeypatch, tmp_path):
    clock, X, fetch = world(); monkeypatch.setattr(Y, "fetch", fetch); f = tmp_path/"names.txt"; f.write_text("\n".join(k for k in X if k[0] == "S" and k[1].isdigit())+"\n"); monkeypatch.setattr(N, "NAMES", str(f)); return clock, X


def test_numbers_of_today(yahoo):
    clock, X = yahoo; clock["t"] = at(TODAY, 15, 57); i = DAYS.index(TODAY); o, c, v = X["S001"]; p = N.path(Y.fetch("S001", "5m", "1d"), TODAY, clock["t"]); hi, lo = np.maximum(o, c)[i, :75].max(), np.minimum(o, c)[i, :75].min()
    assert np.allclose(p, [o[i, 0], c[i, 5], c[i, 41], c[i, 65], c[i, 74], hi, lo, (c[i, :75]*v[i, :75]).sum()])          # opening, 10:00, 13:00, 15:00, 15:45


def test_picks_need_complete_prices_and_the_right_time(yahoo, monkeypatch):
    clock, X = yahoo; clock["t"] = at(TODAY, 15, 45); assert N.picks(clock["t"]) == []
    clock["t"] = at(TODAY, 15, 57); p = N.picks(clock["t"]); i = DAYS.index(TODAY); assert len({s for s, *_ in p}) == 10 and [w for _, w, *_ in p] == C.WEIGHTS.tolist() and all(b == 77 for *_, b in p)
    for s, _, px, _ in p: assert abs(px/X[s][1][i, 77]-1) < 1e-9
    for s in list(X)[:120]: X[s][1][i, 75:] *= np.random.default_rng(int(s[1:])).uniform(.7, 1.4); X[s][0][i, 76:] = X[s][1][i, 75:77]; X[s][1][i+1:] *= .5; X[s][0][i+1:] *= .5          # nothing after 15:45 may change the choice
    assert [a[0] for a in N.picks(clock["t"])] == [a[0] for a in p]
    n = [s for s in X if s[1:].isdigit()]; j = slice(max(0, i-360), i); A = np.stack([[X[s][0][j, 0], X[s][1][j, 77], X[s][1][j, 77]*X[s][2][j].sum(1)] for s in n]).transpose(1, 2, 0); T = np.array([N.path(Y.fetch(s, "5m", "1d"), TODAY, clock["t"]) for s in n]).T; spy = X["SPY"]
    z, order = N.scores(A, T, (spy[0][j, 0], spy[1][j, 77], spy[0][i, 0], spy[1][i, 74])); assert [n[k] for k in np.argsort(-np.where(order <= 100, z, -99))[:10]] == [a[0] for a in p]          # the same list from the raw arrays, today excluded from the history
    v = {s: (X[s][1][i-21:i]*X[s][2][i-21:i]).sum() for s in list(X)[:120]}; few = sorted(v, key=v.get)[:12]; assert not {a[0] for a in p} & set(few)          # outside the 100 most traded
    half = dt.date(2025, 11, 28); clock["t"] = at(half, 12, 57); assert N.picks(clock["t"]) == [] and N.picks(at(half, 15, 57)) == []
    real = Y.fetch; monkeypatch.setattr(Y, "fetch", lambda s, *a: real(s, *a) if s == "SPY" or s > "S060" or a[0] == "1d" else {}); clock["t"] = at(TODAY, 15, 57)
    with pytest.raises(RuntimeError): N.picks(clock["t"])


def test_paper_account_buys_at_the_bell_and_sells_at_the_opening(yahoo, capsys):
    clock, X = yahoo; i = DAYS.index(TODAY); run = lambda d, h, m: (clock.__setitem__("t", at(d, h, m)), live.paper("full", 10000, clock["t"], FREE), live.read(live.LEDGER, {}))[2]
    L = run(TODAY, 15, 57); own = L["stocks"]["list"]; assert len(own) == 10 and abs(L["equity"]-10000*(1-N.SPREAD[0])) < 1e-6; again = run(TODAY, 15, 58); assert again["stocks"] == L["stocks"] and again["equity"] == L["equity"] and len(again["log"]) == len(L["log"])
    assert run(TODAY, 18, 0)["stocks"] and run(DAYS[i+1], 9, 35)["stocks"]; L = run(DAYS[i+1], 9, 45); want = sum(w*(X[s][0][i+1, 0]/X[s][1][i, 77]*(1-N.SPREAD[1])-1) for s, w, *_ in own); assert L["stocks"] is None and abs(L["equity"]/10000/(1-N.SPREAD[0])-1-want) < 1e-9
    assert run(DAYS[i+1], 11, 0)["equity"] == L["equity"]; two = run(DAYS[i+1], 15, 57); assert two["stocks"]["day"] == str(DAYS[i+1]) and len(live.read(live.DECISIONS, {})[str(DAYS[i+1])]["stocks"]) == 10


def test_an_account_that_was_off_for_days_still_sells_at_the_first_opening(yahoo):
    clock, X = yahoo; i = DAYS.index(TODAY)-1; clock["t"] = at(DAYS[i], 15, 57); live.paper("careful", 10000, clock["t"], FREE); own = live.read(live.LEDGER, {})["stocks"]["list"]; assert abs(sum(x[1] for x in own)-.5) < 1e-9
    clock["t"] = at(DAYS[i+3], 12, 0); live.paper("careful", 10000, clock["t"], FREE); L = live.read(live.LEDGER, {}); want = sum(w*(X[s][0][i+1, 0]/X[s][1][i, 77]*(1-N.SPREAD[1])-1) for s, w, *_ in own); assert abs(L["equity"]/10000/(1-.5*N.SPREAD[0])-1-want) < 1e-9


def test_a_split_overnight_is_not_a_loss_and_a_crash_is(yahoo, monkeypatch):
    clock, X = yahoo; i = DAYS.index(TODAY); clock["t"] = at(TODAY, 15, 57); s = N.picks(clock["t"])[0][0]; o, c, _ = X[s]; paid = c[i, 77]; r = o[i+1, 0]/paid; clock["t"] = at(DAYS[i+1], 10, 0); f = lambda: N.first_trade(s, (str(TODAY), paid), clock["t"]); assert abs(f()-r) < 1e-9
    o[i+1:] /= 10; c[i+1:] /= 10; assert abs(f()-r/10) < 1e-9          # -90 % without a listed split is a loss
    real = Y.fetch; ev = lambda d: dict(events=dict(splits={"1": dict(date=int(at(d, 9, 30, 0).timestamp()), numerator=10., denominator=1.)})); monkeypatch.setattr(Y, "fetch", lambda *a: {**real(*a), **ev(DAYS[i+1])}); assert abs(f()-r) < 1e-9          # listed, history not rescaled yet
    o[:i+1] /= 10; c[:i+1] /= 10; assert abs(f()-r) < 1e-9          # listed and rescaled
    monkeypatch.setattr(Y, "fetch", lambda *a: {**real(*a), **ev(TODAY)}); assert abs(f()-r/10) < 1e-9          # a split before the purchase is already in the price paid


def test_no_stocks_when_a_fund_is_bought(yahoo):
    clock, X = yahoo; i = DAYS.index(TODAY); o, c, _ = X["TQQQ"]; o[i], c[i] = o[i, 0]*np.linspace(1, .98, 78), o[i, 0]*np.linspace(1, .98, 78); o[i+1:] *= c[i, -1]/o[i+1, 0]; clock["t"] = at(TODAY, 15, 57); live.paper("full", 10000, clock["t"], FREE)
    L = live.read(live.LEDGER, {}); assert L["sleeves"]["TQQQ"]["w"] > 0 and not L.get("stocks") and "stocks" not in live.read(live.DECISIONS, {})[str(TODAY)]


def test_nothing_happens_when_the_stock_prices_fail(yahoo, monkeypatch):
    clock, X = yahoo; clock["t"] = at(TODAY, 15, 57); monkeypatch.setattr(N, "picks", lambda *a: (_ for _ in ()).throw(RuntimeError("no prices")))
    with pytest.raises(RuntimeError): live.paper("full", 10000, clock["t"], FREE)
    assert not os.path.exists(live.LEDGER)


def test_signal_shows_the_list(yahoo, monkeypatch, capsys):
    clock, X = yahoo

    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None): return clock["t"]
    monkeypatch.setattr(live.dt, "datetime", Clock); clock["t"] = at(TODAY, 15, 47); assert not live.signal("full", 50000, FREE); out = capsys.readouterr().out; assert "PREPARE" in out and out.count(" shares") == 10
    clock["t"] = at(TODAY, 15, 57); assert not live.signal("full", 50000, FREE); out = capsys.readouterr().out; assert "buy these 10 for 50000 USD" in out and out.count(" shares") == 10
    with monkeypatch.context() as m: m.setattr(N, "picks", None); clock["t"] = at(TODAY, 15, 58); assert not live.signal("full", 50000, FREE) and capsys.readouterr().out == out          # the first list of the day is kept
    clock["t"] = at(DAYS[DAYS.index(TODAY)+1], 9, 0); assert not live.signal("full", 10000, FREE); assert "sell the stocks of the last bell" in capsys.readouterr().out; 
    for t in (at(TODAY, 12, 0), at(DAYS[DAYS.index(TODAY)+1], 12, 0), at(dt.date(2026, 3, 21), 9, 0)): clock["t"] = t; live.signal("full", 10000, FREE); assert "STOCKS" not in capsys.readouterr().out          # during the day and on a Saturday there is nothing to do


def test_commission_decides(yahoo, capsys, monkeypatch):
    p = [150]*10; n = lambda c, plan: len(N.shares(c, p, plan)[0]); assert N.fee(1000, 50, (.01, 1, 0)) == 1 and N.fee(1000, 5, (.01, 1, 0)) == 2 and abs(N.fee(1000, 50, (0, 0, .1))-1) < 1e-12
    w, gain = N.shares(1e5, p, FREE); assert np.allclose(w, C.WEIGHTS) and abs(gain-9e-4) < 1e-12; w, gain = N.shares(1e4, p, (0, .35, 0)); assert np.allclose(w, .2) and len(w) == 5 and abs(gain-(9e-4-3.5/1e4)) < 1e-12
    assert n(5e4, (0, .35, 0)) == 10 and n(3000, (0, .35, 0)) == 0 and n(2e4, (.015, 1.99, 0)) == 0 and n(5e4, (.015, 1.99, 0)) == 5 and n(1e7, (0, 0, .1)) == 0
    clock, X = yahoo; clock["t"] = at(TODAY, 15, 57); assert N.picks(clock["t"], 1e4, (0, 0, .1)) == [] and [x[1] for x in N.picks(clock["t"], 1e4, (0, .35, 0))] == [.2]*5

    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None): return clock["t"]
    monkeypatch.setattr(live.dt, "datetime", Clock); assert not live.signal("full", 1e4, (0, 0, .1)) and "none tonight" in capsys.readouterr().out


def test_without_the_option_there_are_no_stocks(yahoo, monkeypatch, capsys):
    clock, X = yahoo; monkeypatch.setattr(N, "picks", None); clock["t"] = at(TODAY, 15, 57); assert not live.paper("full", 10000, clock["t"]); L = live.read(live.LEDGER, {}); assert L["equity"] == 10000 and not L.get("stocks")

    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None): return clock["t"]
    monkeypatch.setattr(live.dt, "datetime", Clock); capsys.readouterr(); live.signal("full"); assert "STOCKS" not in capsys.readouterr().out; seen = []
    monkeypatch.setattr(live, "signal", lambda *a: seen.append(a)); monkeypatch.setattr(live, "paper", lambda *a, **k: seen.append((*a, k["plan"]))); monkeypatch.setattr("sys.argv", ["live", "signal"]); live.main(); monkeypatch.setattr("sys.argv", ["live", "paper", "--stocks", "0.0035", "0.35", "0"]); live.main()
    assert seen == [("careful", 10000, None), ("careful", 10000, [.0035, .35, 0])]


def test_paper_account_pays_the_commission(yahoo):
    clock, X = yahoo; i = DAYS.index(TODAY); clock["t"] = at(TODAY, 15, 57); live.paper("full", 40000, clock["t"], PLAN); L = live.read(live.LEDGER, {}); own = L["stocks"]["list"]; f = sum(N.fee(w*40000, px, PLAN) for _, w, px, _ in own); assert f > 0 and abs(L["equity"]-(40000*(1-N.SPREAD[0])-f)) < 1e-6
    e = L["equity"]; clock["t"] = at(DAYS[i+1], 10, 0); live.paper("full", 40000, clock["t"], PLAN); want = sum(w*(X[s][0][i+1, 0]/X[s][1][i, 77]*(1-N.SPREAD[1])-1)-N.fee(w*e, px, PLAN)/e for s, w, px, _ in own); assert abs(live.read(live.LEDGER, {})["equity"]/e-1-want) < 1e-9


def test_todays_numbers_are_saved(yahoo):
    clock, X = yahoo; clock["t"] = at(TODAY, 15, 57); N.picks(clock["t"]); z = np.load(os.path.join(N.LOG, f"{TODAY}.npz")); assert z["today"].shape == (8, len(z["symbols"])) and np.isfinite(z["today"][4]).sum() > 100


def test_loop_wakes_up_for_the_list_only_with_stocks(monkeypatch):
    t = [at(TODAY, 15, 0)]; seen = []

    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None): return t[0]
    monkeypatch.setattr(live.dt, "datetime", Clock); monkeypatch.setattr(live.time, "sleep", lambda s: t.__setitem__(0, t[0]+dt.timedelta(seconds=s)))

    def signal(*a):
        seen.append(t[0].strftime("%H:%M"))
        if len(seen) == 4: raise KeyboardInterrupt
    monkeypatch.setattr(live, "signal", signal)
    for argv, want in ((["live", "signal", "--loop", "--stocks", "0", "0", "0"], ["15:00", "15:46", "15:57", "15:46"]), (["live", "signal", "--loop"], ["15:00", "15:57", "15:57", "15:57"])):
        seen.clear(); t[0] = at(TODAY, 15, 0); monkeypatch.setattr("sys.argv", argv)
        with pytest.raises(KeyboardInterrupt): live.main()
        assert seen == want
