import numpy as np, pandas as pd, swing as W
def D(rows, n=1):
    a = np.array(rows, float); T = len(a); f = lambda i: a[:, i:i + 1]; o = np.ones((T, 1)); return dict(o=f(0), h=f(1), l=f(2), c=f(3), raw_c=f(3), adv=o * 1e10, mc=o * 1e12, cost=o * 0., elig=o > 0, lastidx=np.array([T + 1]), haircut=np.zeros(1), dates=pd.bdate_range('2015-01-01', periods=T), meta=pd.DataFrame(dict(ticker=['X'])))
S = lambda T, i: np.where(np.arange(T)[:, None] == i, 1., np.nan)
kw = dict(K=1, level='opt', mult=0.)
def test_open_entry_and_hold(): d = D([(10, 10, 10, 10), (11, 11, 11, 11), (12, 12, 12, 12), (13, 13, 13, 13), (14, 14, 14, 14)]); t = W.run(d, S(5, 0), hold=2, **kw)['tr'].iloc[0]; assert (t.p_in, t.p_out, t.t_in, t.t_out) == (11, 13, 1, 3)
def test_limit_needs_trade_through(): d = D([(10, 10, 10, 10), (10, 10, 9.5, 10), (10, 10, 10, 10)]); assert len(W.run(d, S(3, 0), entry='limit', lim=np.full((3, 1), 9.5), **kw)['tr']) == 0 and W.run(d, S(3, 0), entry='limit', lim=np.full((3, 1), 9.6), **kw)['tr'].p_in[0] == 9.6
def test_limit_gap_fills_at_open(): d = D([(10, 10, 10, 10), (9, 9, 8.9, 9), (9, 9, 9, 9)]); assert W.run(d, S(3, 0), entry='limit', lim=np.full((3, 1), 9.5), **kw)['tr'].p_in[0] == 9
def test_no_target_on_entry_day(): d = D([(10, 10, 10, 10), (10, 20, 10, 10), (10, 11.5, 10, 10)]); t = W.run(d, S(3, 0), target=np.full((3, 1), 11.), **kw)['tr'].iloc[0]; assert (t.t_out, t.p_out, t.why) == (2, 11, 2)
def test_stop_active_on_entry_day_and_before_target(): d = D([(10, 10, 10, 10), (10, 10, 8, 9), (9, 9, 9, 9)]); t = W.run(d, S(3, 0), stop=np.full((3, 1), 9.), **kw)['tr'].iloc[0]; assert (t.t_out, t.p_out, t.why) == (1, 9, 1)
def test_sale_proceeds_wait_one_day():
    d = D([(10, 10, 10, 10)] * 6); s = np.where(np.isin(np.arange(6), [0, 1, 2])[:, None], 1., np.nan); x = np.zeros((6, 1), bool); x[1] = True; t = W.run(d, s, xsig=x, **kw)['tr']; assert t.t_in.tolist() == [1, 3] and t.t_out[0] == 2      # sold at the open of day 2, cash settles for day 3
def test_no_leverage_and_costs_reduce(): d = D([(10, 10, 10, 10)] * 5); a = W.run(d, S(5, 0), hold=2, K=1, level='base')['r']; assert (1 + a).prod() < 1
