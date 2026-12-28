"""python3 -m pytest -q test_hybrid2.py        checks of the second hybrid's account, versions and locks on the smallest open eras (nineties, design; about 2 GB). No-look-ahead: python3 alloc2.py trunc ERA, python3 night2.py trunc; code paths of the locked eras: python3 lock2.py dry"""
import os, sys; os.environ.setdefault('OMP_NUM_THREADS', '1'); HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, pytest, lab as B, account2 as A2, alloc2 as L; A = B.A
def toy(T=40, N=6, seed=0, gap=None):
    """small panel with 2005 dates: liquid, cheap to trade"""
    g = np.random.default_rng(seed); d = pd.bdate_range('2005-01-03', periods=T); c = 50 * np.exp(np.cumsum(g.normal(0, .01, (T, N)), 0)); D = dict(dates=d, c=c, o=c * 1.001, p0935=c * 1.002, p1000=c * 1.003, p1030=c * 1.003, p1550=c * .999, raw_c=c.copy(), pc=np.vstack([c[:1], c[:-1]]), adv=np.full((T, N), 5e8), mc=np.full((T, N), 1e10), lastidx=np.full(N, T + 1), era='toy'); B.X.WIN['toy'] = (str(d[0].date()), str(d[-1].date())); return D
def one(t, s, j, u, z, D, w=1., k=('close', 'open'), score=1.):
    n = {v: q for q, v in A.SLOT.items()}; return dict(t_in=t, s_in=s, j=j, t_out=u, s_out=z, px_in=float(D[n[s]][t, j]), px_out=float(D[n[z]][min(u, len(D['dates']) - 1), j]), k_in=k[0], k_out=k[1], score=score, w=w)
F = lambda *x: pd.DataFrame(list(x))[A.COLS]; W = lambda D, **k: pd.DataFrame({n: float(v) for n, v in k.items()}, index=D['dates'])
@pytest.fixture(scope='module')
def nin(): return B.load('nineties')
@pytest.fixture(scope='module')
def des(): return B.load('design')
def test_same_as_the_old_account(des):
    """with budgets that sum to 1 the new account is the old one, number for number, on real trades"""
    p = L.build(des, 'main'); w = p['weights'].copy(); w[:] = [[.1, .1, .3, .2, .3]]; kw = {**p['args'], 'idle': 1.}; a, b = A.run(des, p['trades'], w, **kw), A2.run(des, p['trades'], w, **kw); assert np.array_equal(a['eq'].values, b['eq'].values) and a['tr'].equals(b['tr']) and len(a['tr']) > 500
def test_new_ability():
    D = toy(); tr = dict(a=F(one(5, 1, 0, 9, 7, D)), night=F(one(6, 6, 1, 7, 0, D))); w = W(D, a=.6, night=1.)
    with pytest.raises(AssertionError): A.run(D, tr, w)
    q = A2.run(D, tr, w); assert len(q['tr']) == 2 and .38 < q['ex'].night.max() < .41 and q['ex'].sum(1).max() <= 1.0001
    with pytest.raises(AssertionError): A2.run(D, tr, w * 1.3)
    with pytest.raises(AssertionError): A2.run(D, tr, w * -1.)
def test_never_borrows():
    """500 random trades, every ceiling at 100%: cash never below zero (assertion inside run), never more than 100% invested, no name above the cap when bought"""
    for seed in range(4):
        g = np.random.default_rng(seed); D = toy(120, 8, seed); L_ = {n: [] for n in ('scalp', 'x', 'y', 'night')}
        for _ in range(500):
            t = int(g.integers(1, 110)); j = int(g.integers(8)); n = list(L_)[g.integers(4)]; L_[n].append(one(t, *((1, j, t, 3) if n == 'scalp' else (6, j, t + 1, 0) if n == 'night' else (1, j, t + int(g.integers(1, 9)), 7)), D, w=float(g.uniform(.2, 1)), score=g.random()))
        tr = {n: F(*v) for n, v in L_.items()}; q = A2.run(D, tr, W(D, scalp=1., x=1., y=1., night=1.), cap=.5, reserve=0.); e = q['eq'].values; x = q['tr']; assert q['ex'].sum(1).max() <= 1.0001 and (x.cost.values <= .53 * np.r_[5e4, e][np.maximum(x.t_in.values - D['dates'].searchsorted(q['eq'].index[0]), 0)]).all() and len(x) > 100
def test_day_trades_only_with_settled_money():
    """money of a sale of the same day may buy something held overnight, never a same-day round trip; what is sold at 15:50 cannot pay for the closing auction"""
    D = toy(); a = F(one(3, 1, 0, 6, 0, D)); s = F(one(6, 1, 1, 6, 3, D)); n = F(one(6, 1, 2, 8, 0, D)); w = W(D, a=1., scalp=1., b=1.)
    assert set(A2.run(D, dict(a=a, scalp=s, b=n.iloc[:0]), w).get('tr').sleeve) == {'a'}; assert set(A2.run(D, dict(a=a, scalp=s.iloc[:0], b=n), w)['tr'].sleeve) == {'a', 'b'}
    b7 = F(one(6, 7, 2, 8, 0, D)); a6 = F(one(3, 1, 0, 6, 6, D)); assert set(A2.run(D, dict(a=a6, b=b7), W(D, a=1., b=1.))['tr'].sleeve) == {'a'}
def test_order_of_styles():
    """at one clock time the style that stands first in the dict gets the money; the overnight style takes what is left"""
    D = toy(); c, n = F(one(5, 6, 0, 12, 0, D)), F(one(5, 6, 1, 6, 0, D)); q = A2.run(D, dict(core=c, night=n), W(D, core=.6, night=1.)); x = q['tr'].set_index('sleeve').cost / 5e4; assert abs(x.core - .6) < .01 and .37 < x.night < .4; q = A2.run(D, dict(night=n, core=c), W(D, core=.6, night=1.)); assert set(q['tr'].sleeve) == {'night'}
@pytest.mark.parametrize('v', list(L.VERSIONS))
def test_versions(nin, des, v):
    w, cap = L.VERSIONS[v]; assert set(w) == set(L.ORDER) and L.ORDER[-1] == 'night'; p = L.build(nin, v); assert set(p['trades']) == {'scalp', 'core', 'night'}, 'no results calendar before 2003: no swing, no burst'
    for D in (nin, des):
        p = L.build(D, v); assert list(p['trades']) == [n for n in L.ORDER if n in p['trades']] and ((p['weights'] >= 0) & (p['weights'] <= 1)).values.all(); q = L.run(D, v); e = q['ex']; assert e.sum(1).max() <= 1.0001; x = q['tr']; i = D['dates'].searchsorted(q['eq'].index[0]); prev = np.r_[5e4, q['eq'].values][x.t_in.values - i]; assert (x.cost / prev <= cap * 1.03).groupby([x.j, x.t_in, x.sleeve]).sum().max() <= 1; h = np.asarray(L.mask(D)) & np.asarray(D['elig']); t = x.t_in.values.astype(int); assert h[t - 1, x.j.values.astype(int)].all(), 'a name that did not pass the screen on the evening before was bought'
def test_costs_and_delay_hurt(des):
    a = [L.run(des, 'main', **k)['s']['month'] for k in ({}, dict(mult=2.), dict(late=True))]; assert a[0] > a[1] and a[0] > a[2] > 0
def test_young_era(des):
    """no 09:35 price: the opening print x (1 + drift) or the true price where it exists; 15:50 = closing print; one step later = true 10:30 price; no purchase before the price it needs"""
    D = {k: v for k, v in des.items() if isinstance(k, str) and k[0] != '_'}; m5 = np.array(D['p0935'], 'f8'); m5[:, ::2] = np.nan; D.update(fill1550=np.asarray(D['c']), m5=m5, p0935=np.asarray(D['o'])); x = L.strict(des); tr = dict(swing=L.W_.swing(L.strict({**D, 'era': 'design'})), core=L.C.book(x, px='p1550')); tr = {**{n: tr['swing'].iloc[:0] for n in L.ORDER}, **tr}; y = L.refill(D, tr); s, z = tr['swing'], y['swing']; t, j = s.t_in.values.astype(int), s.j.values.astype(int); true = m5[t, j]; est = s.px_in.values * (1 + L.drift()['swing']); assert np.allclose(z.px_in.astype(float), np.where(np.isfinite(true), true, est)) and np.isfinite(true).any() and (~np.isfinite(true)).any(); c = y['core']; f = np.asarray(D['c'])[c.t_in.values.astype(int), c.j.values.astype(int)]; assert np.allclose(c.px_in.astype(float), np.where(np.isfinite(f), f, tr['core'].px_in.astype(float))); z = L.refill(D, tr, late=True)['swing']; assert (z.s_in == 3).all() and np.allclose(z.px_in.astype(float), np.asarray(D['p1030'])[z.t_in.values.astype(int), z.j.values.astype(int)]); assert L.volume(des) and not L.volume({**D, 'pre_v': np.full(m5.shape, np.nan)})
def test_later(des):
    tr = L.trades(des); y = L.later(des, tr)
    for n in L.ORDER: a, b = tr[n], y[n]; assert len(b) <= len(a) and set(b.s_in) <= {2, 6, 7} and not (b.s_out == 0).sum() > .05 * len(b) and len(b) > .9 * len(a)
def test_locks():
    """2021 and later and the mirror universe refuse to open before the rules are frozen"""
    if os.path.exists(B.FROZEN2): pytest.skip('the rules are frozen: the lock is open')
    import lock2 as K
    for f in (lambda: B.load('oos'), lambda: B.load('fresh'), lambda: B.mirror('design'), lambda: B.mirror('oos'), lambda: K.main('oos'), lambda: K.main('fresh'), lambda: K.main('mirror')):
        with pytest.raises(SystemExit): f()
def test_settlement_modes():
    """settle='T+1': money of a sale buys nothing on the same day; 'then': it comes back after three (to 2017-09-04), two (to 2024-05-27) or one session"""
    D = toy(); a = F(one(3, 1, 0, 6, 0, D)); w = W(D, a=1., b=1.); got = lambda t, m: 'b' in set(A2.run(D, dict(a=a, b=F(one(t, 6, 2, t + 2, 0, D))), w, settle=m)['tr'].sleeve)
    assert [got(6, m) for m in (None, 'T+1', 'then')] == [True, False, False] and [got(t, 'T+1') for t in (7, 8)] == [True, True] and [got(t, 'then') for t in (7, 8, 9)] == [False, False, True]
    assert [A2.lag(pd.Timestamp(d), 'then') for d in ('2017-09-01', '2017-09-05', '2024-05-24', '2024-05-28')] == [3, 2, 2, 1]
