import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, account as A, pytest; X = A.X; X.WIN['th'] = ('2015-01-02', '2015-02-01')
def daily(T=8, N=4): c = np.full((T, N), 10.); return dict(era='th', c=c, o=c.copy(), p0935=c.copy(), pc=c, raw_c=c, adv=np.full((T, N), 1e9), mc=np.full((T, N), 1e11), lastidx=np.full(N, T + 5), haircut=np.zeros(N), dates=pd.bdate_range('2015-01-01', periods=T))
def T(*r): return pd.DataFrame([dict(zip('t_in s_in j t_out s_out px_in px_out w score'.split(), q)) for q in r])
@pytest.fixture
def free(monkeypatch): monkeypatch.setattr(A.Cost, '__call__', lambda s, *a: 0.)
def grow(q): return q['eq'].iloc[-1] / 5e4
def W(D, **k): return pd.DataFrame({n: float(v) for n, v in k.items()}, index=D['dates'])
def test_costs_match_reference():
    D = daily(); D['raw_c'] = np.array([[3., 20, 150, 700]] * 8); D['adv'] = np.array([[8e5, 4e6, 5e7, 3e9]] * 8); D['mc'] = np.array([[np.nan, 1e9, 2e10, 5e11]] * 8); C = A.Cost(D)
    for lv in ('base', 'opt'):
        C = A.Cost(D, lv)
        for k in ('open', 'close', 'stop', 'ah', 'limit'):
            for u in (2e3, 5e4, 4e5): np.testing.assert_allclose([C(3, j, k, u) for j in range(4)], [float(X.costs(D, np.array([3]), np.array([j]), k, u, lv)[0]) for j in range(4)], rtol=1e-9)
def test_night_result_and_reuse(free):                               # sold at the open of day 2, bought again at 15:50 of day 2: allowed because it is held overnight
    D = daily(); q = A.run(D, dict(night=T((1, 6, 0, 2, 0, 10., 11., 1., 1.), (2, 6, 1, 3, 0, 10., 11., 1., 1.))), W(D, night=1)); assert len(q['tr']) == 2 and 1.19 < grow(q) < 1.21
def test_same_day_trade_needs_settled_money(free):                   # all money spent on the night of day 1 comes back at the open of day 2 unsettled: no day trade on day 2, possible on day 3
    D = daily(); x = dict(night=T((1, 6, 0, 2, 0, 10., 10., 1., 1.)), day=T((2, 1, 1, 2, 6, 10., 12., 1., 1.), (3, 1, 2, 3, 6, 10., 12., 1., 1.))); w = pd.DataFrame({'night': [1.] * 2 + [0.] * 6, 'day': [0.] * 2 + [1.] * 6}, index=D['dates']); q = A.run(D, x, w, reserve=0.); assert list(q['tr'][q['tr'].sleeve == 'day'].t_in) == [3]
def test_day_money_cannot_day_trade_twice(free):
    D = daily(); q = A.run(D, dict(scalp=T((2, 1, 0, 2, 2, 10., 11., 1., 1.)), day=T((2, 3, 1, 2, 6, 10., 11., 1., 1.))), W(D, scalp=.5, day=.5)); assert len(q['tr']) == 2 and abs(grow(q) - 1.1) < .002
    q = A.run(D, dict(day=T((2, 1, 0, 2, 2, 10., 11., 1., 1.), (2, 3, 1, 2, 6, 10., 11., 1., 1.))), W(D, day=1)); assert len(q['tr']) == 1
def test_same_auction_money_not_reused(free):                        # sold at the open: a purchase in the same opening print cannot use it, one at 09:35 can
    D = daily(); a = (1, 1, 0, 3, 0, 10., 10., 1., 1.); q = A.run(D, dict(swing=T(a, (3, 0, 1, 5, 0, 10., 10., 1., 1.))), W(D, swing=1)); assert len(q['tr']) == 1; q = A.run(D, dict(swing=T(a, (3, 1, 1, 5, 0, 10., 10., 1., 1.))), W(D, swing=1)); assert len(q['tr']) == 2
def test_budget_cap_and_reserve(free):
    D = daily(); q = A.run(D, dict(swing=T((1, 1, 0, 6, 0, 10., 10., .5, 1.), (1, 1, 1, 6, 0, 10., 10., .5, 1.), (1, 1, 2, 6, 0, 10., 10., .5, 1.))), W(D, swing=.4)); assert len(q['tr']) == 2 and abs(q['tr'].cost.sum() - 2e4) < 50
    q = A.run(D, dict(night=T((1, 6, 0, 2, 0, 10., 10., 1., 1.)), day=T((2, 1, 1, 2, 6, 10., 12., 1., 1.))), W(D, night=.5, day=.3), idle=1., cap=1.); n = q['tr'][q['tr'].sleeve == 'night'].cost.iloc[0]; assert 3.4e4 < n < 3.51e4 and len(q['tr']) == 2          # the night leg takes the idle money but leaves tomorrow's day budget alone
def test_trim_when_weight_falls(free):
    D = daily(); w = pd.DataFrame({'long': [1.] * 4 + [.5] * 4}, index=D['dates']); q = A.run(D, dict(long=T((1, 1, 0, 7, 0, 10., 10., 1., 1.))), w, cap=1.); assert len(q['tr']) == 2 and abs(q['ex'].long.iloc[4] - .5) < .02 and abs(grow(q) - 1) < 1e-9
def test_no_leverage_and_order_cap(free):
    D = daily(); D['adv'][:] = 1e6; q = A.run(D, dict(swing=T((1, 1, 0, 3, 0, 10., 20., 1., 1.))), W(D, swing=1)); assert abs(q['tr'].cost.iloc[0] - 1e4) < 1e-6
    with pytest.raises(AssertionError): A.run(D, dict(swing=T((1, 1, 0, 3, 0, 10., 20., 1., 1.))), W(D, swing=1.2))
def test_refuses_sameday_in_overnight_sleeve():
    with pytest.raises(AssertionError): A.fix(T((1, 1, 0, 1, 6, 10., 11., 1., 1.)), 'swing')
def test_position_cut_to_cash_never_negative():
    D = daily(); g = np.random.default_rng(0); r = [(int(t), 1, int(j), int(t + k), 0, 10., 10 * float(np.exp(g.normal(0, .1))), .6, float(g.random())) for t, j, k in zip(g.integers(1, 6, 40), g.integers(0, 4, 40), g.integers(1, 3, 40)) if t + k < 8]; q = A.run(D, dict(swing=T(*r)), W(D, swing=1), cap=1.); assert (q['ex'].sum(1) <= 1 + 1e-9).all() and (q['eq'] > 0).all()
def test_costs_above_one_percent_do_not_overdraw(monkeypatch):
    monkeypatch.setattr(A.Cost, '__call__', lambda s, *a: .03); D = daily(); q = A.run(D, dict(swing=T((1, 1, 0, 3, 0, 10., 10., 1., 1.))), W(D, swing=1)); assert len(q['tr']) == 1 and .93 < grow(q) < .95
def test_name_can_be_bought_again_after_the_sleeve_was_emptied(free):
    D = daily(); w = pd.DataFrame({'long': [1.] * 3 + [0.] * 2 + [1.] * 3}, index=D['dates']); x = dict(long=T((1, 1, 0, 7, 0, 10., 10., 1., 1.), (5, 1, 0, 7, 0, 10., 10., 1., 1.))); q = A.run(D, x, w); assert q['ex'].long.iloc[3] == 0 and q['ex'].long.iloc[4] > .95
def test_1550_sale_does_not_pay_for_the_closing_auction(free):
    D = daily(); a = T((1, 1, 0, 3, 6, 10., 10., 1., 1.)); w = W(D, swing=1.); q = A.run(D, dict(swing=pd.concat([a, T((3, 7, 1, 5, 0, 20., 20., 1., 1.))])), w); assert len(q['tr']) == 1; q = A.run(D, dict(swing=pd.concat([T((1, 1, 0, 3, 5, 10., 10., 1., 1.)), T((3, 7, 1, 5, 0, 20., 20., 1., 1.))])), w); assert len(q['tr']) == 2
