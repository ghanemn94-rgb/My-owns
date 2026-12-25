"""python3 -m pytest deep/test_book.py    synthetic panels only (no market data)"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]
import numpy as np, pandas as pd, pytest, kit as K, book as B
def panel(T=60, N=12, seed=0, adv=5e7):
    g = np.random.default_rng(seed); d = pd.bdate_range('2019-01-01', periods=T); c = 20 * np.exp(np.cumsum(g.normal(0, .03, (T, N)), 0)); o = np.vstack([c[:1], c[:-1]]) * np.exp(g.normal(0, .01, (T, N))); pc = np.vstack([c[:1], c[:-1]])
    return dict(o=o, c=c, pc=pc, raw_c=c.copy(), adv=np.full((T, N), adv), mc=np.full((T, N), 1e9), lastidx=np.full(N, T - 1), haircut=np.full(N, .3), dates=d, meta=pd.DataFrame(dict(ticker=[f'S{i}' for i in range(N)])))
def trades(D, n=80, seed=1, w=.4, sleeves='CE'):
    g = np.random.default_rng(seed); T, N = D['c'].shape; r = []
    for _ in range(n):
        s = g.choice(list(sleeves)); t = int(g.integers(1, T - 8)); j = int(g.integers(N))
        r.append(dict(sleeve='E', t_in=t, j=j, t_out=t + 1, px_in=D['c'][t, j], px_out=D['o'][t + 1, j], ph_in=1, ph_out=0, kin=1, kout=0, w=w, score=g.random(), tod=0.) if s == 'E' else dict(sleeve='C', t_in=t, j=j, t_out=t + int(g.integers(1, 7)), px_in=D['o'][t, j], px_out=0., ph_in=0, ph_out=1, kin=2, kout=1, w=w, score=g.random(), tod=.3))
        if s != 'E': r[-1]['px_out'] = D['c'][r[-1]['t_out'], j]
    return pd.DataFrame(r)
KW = dict(start='2019-01-02', end='2019-12-31')
def slow(D, tr, cap, cash0=5e4, mult=1.):
    """the same account written again with plain Python dictionaries and dated settlement"""
    T = len(D['dates']); x = tr.copy(); x['rk'] = x.groupby('sleeve').score.rank(pct=True); x = x.sort_values(['t_in', 'ph_in', 'tod', 'rk'], ascending=[True, True, True, False], kind='stable'); K.cost_mats(D, 'base', 1e4); cash, pend, pos, eq, e = cash0, {}, {}, [], cash0; hm = {0: 2., 1: 1., 2: 0., 3: 3.}
    def fee(t, j, kind, usd):
        px, adv = D['raw_c'][t, j], D['adv'][t, j]; return mult * (float(K.hs(px, adv, D['mc'][t, j])) * hm[kind] + (0 if kind == 2 else .5 * np.nan_to_num(D['_vol'][t, j], nan=.03) * (usd / adv) ** .5) + max(.015 * usd / px, 1.89) * 1.15 / usd)
    for t in range(1, T):
        cash += pend.pop(t, 0.)
        for ph in (0, 1):
            for j in [j for j, p in pos.items() if p['t_out'] == t and p['ph_out'] == ph]: p = pos.pop(j); g = p['sh'] * p['px_out']; pend[t + 1] = pend.get(t + 1, 0.) + g * (1 - fee(t, j, p['kout'], g))
            for r in x[(x.t_in == t) & (x.ph_in == ph)].itertuples():
                if r.j in pos or sum(p['sleeve'] == r.sleeve for p in pos.values()) >= cap[r.sleeve]: continue
                u = min(r.w * e, cash / 1.02, .01 * D['adv'][t - 1, r.j])
                if u < .25 * r.w * e or u < 500: continue
                f = fee(t, r.j, r.kin, u); u = min(u, cash / (1 + f)); cash -= u * (1 + f); assert cash > -1e-6; pos[r.j] = dict(sh=u / r.px_in, px_out=r.px_out, t_out=r.t_out, ph_out=r.ph_out, kout=r.kout, sleeve=r.sleeve)
        e = cash + sum(pend.values()) + sum(p['sh'] * D['c'][t, j] for j, p in pos.items()); eq.append(e)
    return np.array(eq)
@pytest.mark.parametrize('seed', range(6))
def test_matches_a_second_implementation(seed):
    D = panel(seed=seed); tr = trades(D, seed=seed + 10); cap = {'C': 3, 'E': 2}
    for m in (1., 2.): assert np.allclose(B.sim(D, tr, cap, mult=m, **KW)['eq'].values, slow(D, tr, cap, mult=m), rtol=1e-9)
def test_never_more_than_the_cash():
    D = panel(seed=3); r = B.sim(D, trades(D, 300, 5, w=.9), {'C': 30, 'E': 30}, **KW); assert r['s']['expo'] <= 1 and (r['eq'] > 0).all()
def one(**k): return pd.DataFrame([dict(dict(sleeve='C', t_in=5, j=0, t_out=8, px_in=10., px_out=11., ph_in=0, ph_out=0, kin=0, kout=0, w=1., score=1., tod=0.), **k)])
def test_sale_money_waits_until_the_next_session():
    D = panel(); D['c'][:] = 10.; a = one(); same, nxt = one(t_in=8, j=1, t_out=10, ph_in=1), one(t_in=9, j=1, t_out=10); assert len(B.sim(D, pd.concat([a, same]), {'C': 5}, **KW)['tr']) == 1; assert len(B.sim(D, pd.concat([a, nxt]), {'C': 5}, **KW)['tr']) == 2
def test_vanished_stock_takes_the_haircut():
    D = panel(); D['c'][:] = 10.; D['lastidx'][0] = 6; r = B.sim(D, one(), {'C': 1}, **KW); assert abs(r['tr'].net.iloc[0] + .3) < .02
def test_double_cost_doubles_the_charge():
    D = panel(); D['c'][:] = 10.; f = lambda m: B.sim(D, one(px_out=10.), {'C': 1}, mult=m, **KW)['tr'].net.iloc[0]; assert f(2.) / f(1.) == pytest.approx(2., rel=.02) and f(1.) < 0
def test_sleeve_cap():
    D = panel(); x = pd.concat([one(j=i, w=.1) for i in range(6)]); assert len(B.sim(D, x, {'C': 2}, **KW)['tr']) == 2
