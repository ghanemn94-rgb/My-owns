import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, kit as K, pytest
D = K.load()
def daily(c, o=None):
    T, N = c.shape; o = c if o is None else o; return dict(o=o, c=c, h=np.fmax(o, c), l=np.fmin(o, c), adv=np.full((T, N), 1e9), lastidx=np.full(N, T + 5), haircut=np.zeros(N), dates=pd.bdate_range('2015-01-01', periods=T), meta=pd.DataFrame({'ticker': [f'S{i}' for i in range(N)]}), raw_c=c, mc=np.full((T, N), 1e11), elig=np.ones((T, N), bool))
def T_(**k): return pd.DataFrame({**dict(c_in=[0.], c_out=[0.], score=[1.]), **k})
def test_single_trade():
    c = np.array([[10.], [10], [11], [12], [12]]); D_ = daily(c); r = K.port(D_, T_(t_in=[1], j=[0], t_out=[3], px_in=[10.], px_out=[12.]), K=1, end='2015-02-01'); assert abs(r['r'].add(1).prod() - 1.2) < 1e-9
def test_cost():
    c = np.full((5, 1), 10.); r = K.port(daily(c), T_(t_in=[1], j=[0], t_out=[2], px_in=[10.], px_out=[10.], c_in=[.01], c_out=[.01]), K=1, end='2015-02-01'); assert abs(r['r'].add(1).prod() - .99 / 1.01) < 1e-9
def test_settlement():                                            # money from a sale on day 2 cannot buy on day 2, only on day 3
    c = np.full((6, 2), 10.); t = pd.DataFrame(dict(t_in=[1, 2, 3], j=[0, 1, 1], t_out=[2, 4, 4], px_in=10., px_out=[20., 20., 10.], c_in=0., c_out=0., score=1.)); t['ph_in'] = [0, 1, 0]; r = K.port(daily(c), t, K=1, end='2015-02-01'); assert len(r['tr']) == 2 and list(r['tr'].t_in) == [1, 3]
def test_unfilled_reserves():
    c = np.full((5, 2), 10.); t = pd.DataFrame(dict(t_in=[1, 1], j=[0, 1], t_out=[1, 2], px_in=10., px_out=10., c_in=0., c_out=0., score=[2., 1.], fill=[False, True])); assert len(K.port(daily(c), t, K=1, end='2015-02-01')['tr']) == 0; assert len(K.port(daily(c), t, K=2, end='2015-02-01')['tr']) == 1
def test_no_leverage():
    c = np.full((6, 3), 10.); t = pd.DataFrame(dict(t_in=[1, 1, 1], j=[0, 1, 2], t_out=[3, 3, 3], px_in=10., px_out=20., c_in=0., c_out=0., score=[3., 2., 1.], w=.6)); r = K.port(daily(c), t, K=3, end='2015-02-01'); assert abs(r['r'].add(1).prod() - 2.) < 1e-9
def test_matches_swing():                                         # random signal, buy at the open, sell at the open 5 sessions later: both simulators must agree
    g = np.random.default_rng(1); s = np.where(D['elig'], g.random(D['c'].shape), np.nan); s[s < .995] = np.nan; a = K.limit_run(D, s, K=5, entry='open', hold=5); m = K.cost_mats(D, 'base', 1e4)['open']; t, j = np.where(np.isfinite(s)); ok = (t + 6 < len(D['dates'])); t, j = t[ok], j[ok]; e = t + 1; x = e + 5; o = D['o']; k = np.isfinite(o[e, j]) & np.isfinite(o[x, j]) & (x <= D['lastidx'][j]); t, j, e, x = t[k], j[k], e[k], x[k]
    b = K.port(D, pd.DataFrame(dict(t_in=e, j=j, t_out=x, px_in=o[e, j], px_out=o[x, j], c_in=m[e, j], c_out=m[x, j], score=s[t, j])), K=5); print(a['s'], b['s']); assert abs(np.corrcoef(a['r'], b['r'])[0, 1]) > .8
