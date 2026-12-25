import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, two as X, stack as S, pytest
X.WIN['t'] = ('2015-01-01', '2015-02-01')
def daily(T=6, N=3): c = np.full((T, N), 10.); return dict(era='t', c=c, pc=c, raw_c=c, adv=np.full((T, N), 1e9), mc=np.full((T, N), 1e11), lastidx=np.full(N, T + 5), haircut=np.zeros(N), dates=pd.bdate_range('2015-01-01', periods=T))
def n(t, j, po, s=1.): return dict(t_in=t, j=j, t_out=t + 1, px_in=10., px_out=po, score=s)
def y(t, j, po, w=1.): return dict(t_in=t, j=j, t_out=t, px_in=10., px_out=po, score=1., w=w)
F = pd.DataFrame; NONE_N = F([n(0, 0, 10.)]).iloc[:0]; NONE_Y = F([y(0, 0, 10.)]).iloc[:0]
@pytest.fixture(autouse=True)
def free(monkeypatch): monkeypatch.setattr(X, 'costs', lambda D, t, j, k, usd=0, level='base': np.zeros(1))
def grow(r): return (1 + r['r']).prod()
def test_night_result_lands_next_day():
    r = S.sim(daily(), F([n(1, 0, 11.)]), NONE_Y); assert r['r'].iloc[1] == 0 and r['r'].iloc[2] > 0 and abs(grow(r) - (1 + .1 / 1.01)) < 1e-9
def test_same_money_twice_only_in_no_borrow_mode():             # a stock held over night 1->2 is sold at the open of day 2; the day trade of day 2 may use that money only in 'swing' mode
    a, b = F([n(1, 0, 11.)]), F([y(2, 1, 11.)]); one = 1 + .1 / 1.01; assert abs(grow(S.sim(daily(), a, b)) - one ** 2) < 1e-3; assert abs(grow(S.sim(daily(), a, b, mode='cash')) - one) < 2e-3
def test_cash_mode_reserve():                                   # half kept back: the day trade earns on that half only
    r = S.sim(daily(), F([n(1, 0, 10.)]), F([y(2, 1, 12.)]), 2, mode='cash', share=.5); assert .05 < grow(r) - 1 < .11
def test_never_more_than_equity():
    r = S.sim(daily(), F([n(1, j, 11., 3 - j) for j in range(3)]), NONE_Y, K_=3); t = r['tr']; assert t.usd.sum() <= 5e4 and len(t) == 3
def test_order_cap():
    D = daily(); D['adv'][:] = 1e6; r = S.sim(D, F([n(1, 0, 11.)]), NONE_Y); assert abs(r['tr'].usd.iloc[0] - 1e4) < 1e-6
