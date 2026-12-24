import json, numpy as np, datetime as dt
from scalper import us_core as U, live, yahoo


def fake(D=60, seed=0):
    g = np.random.default_rng(seed); r = g.normal(0, .004, (D, 78)); lp = np.cumsum(r.ravel()).reshape(D, 78); c = 50*np.exp(lp)
    o = np.concatenate([[50.], c.ravel()[:-1]]).reshape(D, 78); w = np.abs(g.normal(0, .001, (D, 78))); jump = np.exp(np.cumsum(g.normal(0, .01, D)))[:, None]; o, c = o*jump, c*jump          # opening gaps
    return dict(o=o, h=np.maximum(o, c)*(1+w), l=np.minimum(o, c)*(1-w), c=c, v=g.uniform(1e4, 1e5, (D, 78)))


def flat_spy(a):
    """an SPY that never closes weak, so only the ETF's own signal matters"""
    D = len(a["o"]); up = np.tile(np.linspace(1, 1.01, 78), (D, 1)); return dict(o=up, h=up, l=up, c=up, v=np.ones((D, 78)))


def run(a, spy=None, **k): return U.run(a, spy or flat_spy(a), **k)


def test_no_lookahead():
    """changing any bar after the decision time must not change the decision"""
    a = fake(); base = run(a); d = 40
    for k in (1, 5, 9):
        b = {x: v.copy() for x, v in a.items()}; m = k*U.STEP
        for x in "ohlc": b[x][d, m:] *= 1.2; b[x][d+1:] *= .7
        assert np.allclose(run(b)["W"][d, :k+1], base["W"][d, :k+1])


def test_dip_ignores_the_last_bar():
    a = fake(); x = run(a)["ibs"]; a["c"][:, 77:] *= 1.5; a["h"][:, 77:] *= 1.5; assert np.allclose(run(a)["ibs"], x)


def test_weak_spy_close_buys_too():
    a = fake(); spy = flat_spy(a); down = np.linspace(1.01, 1, 78)
    for k in "ohlc": spy[k] = spy[k].copy(); spy[k][20] = down
    base, x = run(a), run(a, spy); assert x["dip"][21] == 1 and np.array_equal(np.delete(x["dip"], 21), np.delete(base["dip"], 21))


def test_dip_day_is_held_to_the_close_and_nothing_else_is_traded():
    x = run(fake(200, 2)); d = x["dip"] > 0; assert d.sum() > 20 and (x["W"][d] == 1).all()


def test_momentum_follows_the_gap_and_enters_once():
    a = fake(300, 4); x = run(a); g = np.r_[0, a["o"][1:, 0]/a["c"][:-1, -1]-1]; W = x["W"][x["dip"] == 0]; g = g[x["dip"] == 0]
    assert (W[g > 0] >= 0).all() and (W[g < 0] <= 0).all() and (np.abs(np.diff(np.c_[np.zeros(len(W)), W, np.zeros(len(W))], axis=1)).sum(1) <= 2).all() and np.abs(W).sum() > 0


def test_position_never_exceeds_one_and_costs_reduce_return():
    a = fake(seed=3); x = run(a); y = run(a, cost=1e-3); assert np.abs(x["W"]).max() <= 1 and (y["net"] <= x["net"]+1e-12).all()


def test_random_walk_has_no_edge_before_costs():
    m = [run(fake(400, s), cost=0)["net"] for s in range(12)]; m = np.concatenate(m); assert abs(m.mean()/m.std()*np.sqrt(len(m))) < 3


def test_split_is_not_a_loss():
    a = fake(); 
    for x in "ohlc": a[x][30:] /= 2
    b = run(a)["bh"][30]; assert abs(b) < .2


def feed(monkeypatch, a, spy, days, done):
    """yahoo stand-in: the last day has only `done` finished bars; partial=True also shows the next one"""
    def cube(raw, now=None, partial=False):
        n = min(done+partial, 78); b = {x: v.copy() for x, v in (spy if raw == "SPY" else a).items()}
        for x in "ohlcv": b[x][-1, n:] = np.nan
        return days, b, np.r_[np.full(len(days)-1, 78), n]
    monkeypatch.setattr(yahoo, "fetch", lambda s: s); monkeypatch.setattr(yahoo, "cube", cube)


def test_live_matches_backtest(monkeypatch):
    """the live path rebuilt bar by bar must equal the backtest path"""
    for seed in (7, 8, 9):
        a = fake(40, seed); days = [dt.date(2026, 1, 1)+dt.timedelta(days=i) for i in range(40)]; spy = fake(40, seed+50); bt = run(a, spy)
        for k in (2, 6, 12):
            feed(monkeypatch, a, spy, days, k*U.STEP); now = dt.datetime(2026, 2, 9, 9, 30, 20, tzinfo=yahoo.NY)+dt.timedelta(minutes=30*k); assert live.state("TQQQ", "full", now)["target"] == bt["W"][-1, k]


def test_last_look_uses_the_forming_bar_and_only_before_the_bell(monkeypatch):
    a = fake(40, 7); days = [dt.date(2026, 1, 1)+dt.timedelta(days=i) for i in range(40)]; feed(monkeypatch, a, flat_spy(a), days, 77); t = dt.datetime(2026, 2, 9, 15, 57, 5, tzinfo=yahoo.NY)
    s = live.state("TQQQ", "full", t); day = {k: a[k][-1] for k in "hlc"}; assert s["overnight_target"] == float(U.ibs(day, 78) < U.IBS_MAX) and s["price"] == a["c"][-1, 77]
    assert "overnight_target" not in live.state("TQQQ", "full", t.replace(minute=56))


def test_half_days():
    assert yahoo.close_minute(dt.date(2026, 12, 24)) == 210 and yahoo.close_minute(dt.date(2026, 11, 27)) == 210 and yahoo.close_minute(dt.date(2026, 12, 22)) == 390


STAMPS = {}


def raw(a, days, now, scale=None):
    """Yahoo-shaped 5-minute JSON of everything that has traded before `now`"""
    if (id(a), days[0]) not in STAMPS: STAMPS[id(a), days[0]] = np.array([int(dt.datetime(d.year, d.month, d.day, 9, 30, tzinfo=yahoo.NY).timestamp())+300*b for d in days for b in range(78)])
    ts = STAMPS[id(a), days[0]]; n = np.searchsorted(ts, now.timestamp(), "right"); f = np.ones(len(days)) if scale is None else scale
    return dict(timestamp=ts[:n].tolist(), indicators=dict(quote=[{q: (a[k]*(f[:, None] if k != "v" else 1)).ravel()[:n].tolist() for k, q in zip("ohlcv", ("open", "high", "low", "close", "volume"))}]))


def market(D=34, seed=0):
    """two long ETFs, their inverses and SPY; the last bar of the day is flat so that 15:57 and 16:00 prices agree with the backtest"""
    days = [d for d in (dt.date(2026, 2, 2)+dt.timedelta(days=i) for i in range(80)) if d.weekday() < 5][:D]; M = {}
    for j, (s, inv) in enumerate({**live.PAIRS, "SPY": None}.items()):
        a = fake(D, seed+10*j); x = a["c"][:, 76]
        for k in "ohlc": a[k][:, 77] = x
        M[s] = a
        if inv:
            c = np.zeros((D, 78)); lv = 40.
            for d in range(D):
                if d: lv *= 1-(a["o"][d, 0]/a["c"][d-1, -1]-1)
                op = lv
                for m in range(78):
                    base = a["o"][d, m//6*6]; seg = lv if m % 6 == 0 else seg; lv = c[d, m] = seg*(1-(a["c"][d, m]/base-1))
                M.setdefault("open"+inv, []).append(op)
            o = np.c_[M.pop("open"+inv) if d == D-1 else 0, c[:, :-1]]; M[inv] = dict(o=o, h=np.maximum(o, c), l=np.minimum(o, c), c=c, v=np.ones((D, 78)))
    return days, M


def trade(monkeypatch, path, M, days, first, skip=lambda t: False, scale=lambda s, now: None):
    """run the paper ledger at every loop time from session `first` to the end"""
    monkeypatch.setattr(live, "LEDGER", str(path)); clock = {}; monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, clock["t"], scale(s, clock["t"]))); E = []
    for d in days[first:]:
        for m in [30*k for k in range(1, 13)]+[387, 391]:
            t = dt.datetime(d.year, d.month, d.day, 9, 30, 20, tzinfo=yahoo.NY)+dt.timedelta(minutes=m)
            if skip(t): continue
            clock["t"] = t; live.paper("full", 10000, t)
        E.append(json.load(open(path))["equity"])
    return np.array(E), json.load(open(path))


def test_paper_ledger_equals_backtest_over_many_days(monkeypatch, tmp_path):
    for seed in (1, 2):
        days, M = market(seed=seed); E, L = trade(monkeypatch, tmp_path/f"{seed}.json", M, days, 23)
        x = [U.run(M[s], M["SPY"], cost=live.COST.get(s, 5e-4)) for s in live.PAIRS]; r = np.mean([z["net"] for z in x], 0)[24:]; W = np.concatenate([z["W"][24:][z["dip"][24:] == 0] for z in x])
        assert (W > 0).any() and (W < 0).any() and any(0 < np.abs(w).sum() < 10 for w in W)       # the sample contains long and short momentum with early exits
        assert np.abs(E[1:]/E[:-1]-1-r).max() < 1.5e-3 and abs(E[-1]/E[0]-np.prod(1+r)) < 4e-3


def test_ledger_survives_a_missed_bell_and_a_split(monkeypatch, tmp_path):
    days, M = market(seed=2); dip = U.run(M["TQQQ"], M["SPY"])["dip"]; i = next(i for i in range(25, 34) if dip[i]); base, _ = trade(monkeypatch, tmp_path/"a.json", M, days, 23)
    cut = days[i]; f = lambda s, now: None if s != "TQQQ" else np.array([2. if now.date() < cut else 1.]*len(days))          # 2:1 split while a dip position is held overnight: prices are twice as high before that morning, and Yahoo then halves its history
    split, _ = trade(monkeypatch, tmp_path/"b.json", M, days, 23, scale=f); assert np.allclose(split, base)
    miss = lambda t: t.date() == days[27] and t.hour >= 15; _, L = trade(monkeypatch, tmp_path/"c.json", M, days, 23, skip=miss); assert L["equity"] > 0 and str(days[27]) not in L["sleeves"]["TQQQ"]["nights"]


def test_stale_prices_stop_the_ledger(monkeypatch, tmp_path):
    days, M = market(seed=1); t = dt.datetime(days[-1].year, days[-1].month, days[-1].day, 15, 57, 5, tzinfo=yahoo.NY); monkeypatch.setattr(live, "LEDGER", str(tmp_path/"l.json"))
    monkeypatch.setattr(yahoo, "fetch", lambda s: raw(M[s], days, t-dt.timedelta(hours=2))); assert live.paper("full", 10000, t) and not json.load(open(live.LEDGER))["log"]


def test_loop_times():
    n = lambda *a: live.next_run(dt.datetime(*a, tzinfo=yahoo.NY)); assert n(2026, 12, 22, 15, 30, 25).strftime("%H:%M:%S") == "15:57:05" and n(2026, 12, 24, 12, 31).strftime("%H:%M:%S") == "12:57:05" and n(2026, 12, 22, 15, 57, 30).strftime("%H:%M:%S") == "16:00:20"


def test_yahoo_half_day_and_missing_first_bar():
    day = dt.date(2026, 11, 27); a = fake(1, 1); r = raw(a, [day], dt.datetime(2026, 11, 27, 13, 0, 1, tzinfo=yahoo.NY)); r["indicators"]["quote"][0]["open"][0] = None
    d, c, nb = yahoo.cube(r, dt.datetime(2026, 11, 28, tzinfo=yahoo.NY)); assert d == [day] and nb[0] == 42 and np.isnan(c["o"][0, 0]) and U.fill(c)["o"][0, 0] == a["o"][0, 1]


def test_missing_spy_keeps_the_etf_signal_and_crashes_are_not_splits():
    a = fake(60, 2); spy = flat_spy(a); base = run(a, spy)["dip"]
    for k in "ohlc": spy[k] = spy[k].copy(); spy[k][30] = np.nan
    assert np.array_equal(run(a, spy)["dip"], base) and U.split_adjusted_gap(60., 100.) == .6 and abs(U.split_adjusted_gap(52., 100.)-1.04) < 1e-9


def test_profiles_only_change_size():
    a = fake(60, 5); f = run(a); c = run(a, vol_target=.03, cap=.5); assert c["scale"].max() <= .5 and (c["scale"][:U.VOL_N] == 0).all()
    k = c["scale"] > 0; assert np.allclose(c["net"][k], f["net"][k]*c["scale"][k])


def test_missing_bars_do_not_poison_results():
    a = fake(60, 9)
    for x in "ohlc": a[x][30, :5] = np.nan; a[x][41, 20:60] = np.nan
    a["v"][30, :5] = np.nan; r = run(a); assert np.isfinite(r["net"]).all() and np.isfinite(r["ibs"]).all()
