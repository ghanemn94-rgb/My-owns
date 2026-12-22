import numpy as np, datetime as dt
from scalper import us_core as U, live, yahoo


def fake(D=60, seed=0):
    g = np.random.default_rng(seed); r = g.normal(0, .004, (D, 78)); lp = np.cumsum(r.ravel()).reshape(D, 78); c = 50*np.exp(lp)
    o = np.concatenate([[50.], c.ravel()[:-1]]).reshape(D, 78); w = np.abs(g.normal(0, .001, (D, 78)))
    return dict(o=o, h=np.maximum(o, c)*(1+w), l=np.minimum(o, c)*(1-w), c=c, v=g.uniform(1e4, 1e5, (D, 78)))


def test_no_lookahead():
    """changing any bar after the decision time must not change the decision"""
    a = fake(); base = U.run(a); d = 40
    for k in (1, 5, 9):
        b = {x: v.copy() for x, v in a.items()}; m = k*U.STEP
        for x in "ohlc": b[x][d, m:] *= 1.2; b[x][d+1:] *= .7
        assert np.allclose(U.run(b)["W"][d, :k+1], base["W"][d, :k+1])


def test_dip_uses_only_bars_until_1550():
    a = fake(); x = U.run(a)["ibs"]; a["c"][:, 76:] *= 1.5; a["h"][:, 76:] *= 1.5; assert np.allclose(U.run(a)["ibs"], x)


def test_position_never_exceeds_one_and_costs_reduce_return():
    a = fake(seed=3); x = U.run(a); y = U.run(a, cost=1e-3); assert np.abs(x["W"]).max() <= 1 and (y["net"] <= x["net"]+1e-12).all()


def test_random_walk_has_no_edge_before_costs():
    m = [U.run(fake(400, s), cost=0)["net"] for s in range(12)]; m = np.concatenate(m); assert abs(m.mean()/m.std()*np.sqrt(len(m))) < 3


def test_split_is_not_a_loss():
    a = fake(); 
    for x in "ohlc": a[x][30:] /= 2
    b = U.run(a)["bh"][30]; assert abs(b) < .2


def test_live_matches_backtest(monkeypatch):
    """the live path rebuilt bar by bar must equal the backtest path"""
    a = fake(40, 7); days = [dt.date(2026, 1, 1)+dt.timedelta(days=i) for i in range(40)]; bt = U.run(a)
    for k in (2, 6, 12):
        b = {x: v.copy() for x, v in a.items()}; done = k*U.STEP
        for x in "ohlcv": b[x][-1, done:] = np.nan
        now = dt.datetime(2026, 2, 9, 9, 30, 20, tzinfo=yahoo.NY)+dt.timedelta(minutes=30*k)
        monkeypatch.setattr(yahoo, "fetch", lambda s: None); monkeypatch.setattr(yahoo, "cube", lambda r, n, b=b, done=done: (days, b, np.r_[np.full(39, 78), done]))
        assert live.state("TQQQ", "full", now)["target"] == bt["W"][-1, k]


def test_paper_ledger_round_trip(monkeypatch, tmp_path):
    """open a position, mark it, and check equity = position return minus cost"""
    monkeypatch.setattr(live, "LEDGER", str(tmp_path/"l.json")); q = dict(target=1.0, price=100.)
    monkeypatch.setattr(live, "state", lambda s, p, n: dict(symbol=s, time="t", price=q["price"], target=q["target"], momentum=0, dip_from_yesterday=False, ibs_prev=.5, scale=1, levels=None))

    class T(dt.datetime):
        @classmethod
        def now(c, tz=None): return dt.datetime(2026, 12, 22, 11, 0, tzinfo=tz)
    monkeypatch.setattr(live.dt, "datetime", T)
    live.paper("full", 10000); q.update(price=110., target=0.0); live.paper("full", 10000)
    import json; L = json.load(open(live.LEDGER)); assert abs(L["equity"] - 10000*(1-5e-4)*1.1*(1-5e-4)) < 1e-6 and len(L["log"]) == 4


def test_half_days():
    assert live.close_minute(dt.date(2026, 12, 24)) == 210 and live.close_minute(dt.date(2026, 11, 27)) == 210 and live.close_minute(dt.date(2026, 12, 22)) == 390


def test_cash_rule_allows_one_funded_position_per_day():
    assert list(U.cash_rule([0, 1, 1, 0, 1, -1], 0)) == [0, 1, 1, 0, 0, 0]          # re-entry after a sale is blocked
    assert list(U.cash_rule([1, 1, 0, 1], 1)) == [1, 1, 0, 0]                       # the overnight position counts as the funded one
    assert list(U.cash_rule([0, -1, 1, 1], 0)) == [0, -1, 0, 0]                     # a flip closes, it does not reverse


def test_profiles_only_change_size():
    a = fake(60, 5); f = U.run(a); c = U.run(a, vol_target=.03, cap=.5); assert c["scale"].max() <= .5 and (c["scale"][:U.VOL_N] == 0).all()
    k = c["scale"] > 0; assert np.allclose(c["net"][k], f["net"][k]*c["scale"][k])


def test_missing_bars_do_not_poison_results():
    a = fake(60, 9)
    for x in "ohlc": a[x][30, :5] = np.nan; a[x][41, 20:60] = np.nan
    a["v"][30, :5] = np.nan; r = U.run(a); assert np.isfinite(r["net"]).all() and np.isfinite(r["ibs"]).all()
