import numpy as np, pandas as pd, engine as E
def mk(T=60, N=3, px=100.0):
    c = np.full((T, N), px); d = pd.bdate_range('2015-01-01', periods=T)
    return dict(o=c.copy(), h=c * 1.0, l=c * 1.0, c=c.copy(), atr=np.full((T, N), 2.0), cost=np.full((T, N), .001), adv=np.full((T, N), 1e9), elig=np.ones((T, N), bool), spsk=np.zeros(T), lastidx=np.full(N, T + 1), haircut=np.zeros(N), dates=d, meta=pd.DataFrame({'ticker': list('ABC')[:N]}))
def sc(D, *pts): s = np.full(D['c'].shape, np.nan); [s.__setitem__((t, j), v) for t, j, v in pts]; return s
R = dict(start='2015-01-01', end='2030-01-01', park=False)
def test_next_open_fill_and_costs():
    D = mk(); D['o'][11, 0] = 101; r = E.Book(D).run(sc(D, (10, 0, 1)), [dict(hold=5)], K=1, **R); t = r.tr.iloc[0]
    assert t.t_in == 11 and t.p_in == 101 and t.t_out == 16 and t.p_out == 100                  # signal at close 10 -> open 11; 5th close -> open 16
    n = 50_000 / 1.001 / 101; assert abs(r.eq.iloc[-1] - n * 100 * .999) < 1e-6
def test_stop_gap_fills_at_open():
    D = mk(); D['o'][15, 0] = 80; D['l'][15, 0] = 78; D['c'][15, 0] = 79; st = np.full(D['c'].shape, 95.0); r = E.Book(D).run(sc(D, (10, 0, 1)), [{}], stop0=st, K=1, slip_stop=0, **R); assert r.tr.iloc[0].p_out == 80
def test_stop_intraday_fills_at_stop():
    D = mk(); D['l'][15, 0] = 90; r = E.Book(D).run(sc(D, (10, 0, 1)), [{}], stop0=np.full(D['c'].shape, 95.0), K=1, slip_stop=0, **R); assert r.tr.iloc[0].p_out == 95
def test_stop_before_target_same_bar():
    D = mk(); D['l'][15, 0] = 90; D['h'][15, 0] = 200; r = E.Book(D).run(sc(D, (10, 0, 1)), [dict(tp=.1)], stop0=np.full(D['c'].shape, 95.0), K=1, slip_stop=0, **R); assert r.tr.iloc[0].why == 1
def test_delisting_and_haircut():
    D = mk(); D['lastidx'][0] = 20; D['haircut'][0] = .3
    for k in 'ohlc': D[k][21:, 0] = np.nan
    r = E.Book(D).run(sc(D, (10, 0, 1)), [{}], K=1, **R); assert r.tr.iloc[0].why == 9 and abs(r.tr.iloc[0].p_out - 70) < 1e-9
def test_no_leverage_no_negative_cash():
    rng = np.random.default_rng(0); T, N = 400, 30; D = mk(T, N); c = 100 * np.exp(np.cumsum(rng.normal(0, .03, (T, N)), 0)); D['meta'] = pd.DataFrame({'ticker': [str(i) for i in range(N)]})
    D['c'] = c; D['o'] = c * np.exp(rng.normal(0, .01, (T, N))); D['h'] = np.maximum(D['o'], c) * 1.01; D['l'] = np.minimum(D['o'], c) * .99
    r = E.Book(D).run(rng.random((T, N)), [dict(hold=7, trail=2)], K=5, **R); assert r.ex.max() <= 1 + 1e-9 and np.isfinite(r.eq).all()
    assert abs(r.eq.iloc[-1] - 50_000 - r.tr.pnl.sum()) < 1e-3 * r.eq.iloc[-1]                   # trade ledger reconciles to equity
def test_future_perturbation_does_not_change_past():
    rng = np.random.default_rng(1); T, N = 300, 20; D = mk(T, N); D['meta'] = pd.DataFrame({'ticker': [str(i) for i in range(N)]}); c = 100 * np.exp(np.cumsum(rng.normal(0, .02, (T, N)), 0))
    for k in 'ohlc': D[k] = c.copy()
    s = rng.random((T, N)); a = E.Book(D).run(s, [dict(hold=5)], K=3, **R).eq
    for k in 'ohlc': D[k][200:] *= rng.uniform(.5, 2, (100, N))
    s[200:] = rng.random((100, N)); b = E.Book(D).run(s, [dict(hold=5)], K=3, **R).eq; assert np.allclose(a[:199], b[:199])
def test_regime_blocks_entries_and_parks():
    D = mk(); D['spsk'][:] = .001; g = np.zeros(60); r = E.Book(D).run(sc(D, (10, 0, 1)), [dict(reg=1)], regime=g, K=1, start='2015-01-01', end='2030-01-01', park=True); assert len(r.tr) == 0 and r.eq.iloc[-1] > 50_000


def test_no_lookahead_truncation():
    """Signals for dates <= X must be identical whether or not data after X exists (run on the real design panel)."""
    import os, pytest, frozen, lib
    if not os.path.exists(f'{lib.ROOT}/panel_design/screen.npz'): pytest.skip('panel not built')
    full = lib.load(design=True); X = full['dates'].searchsorted(pd.Timestamp('2018-06-29'), side='right'); T = len(full['dates'])
    cut = {k: (v[:X].copy() if isinstance(v, np.ndarray) and v.shape[0] == T else v[:X] if isinstance(v, (pd.Series, pd.DatetimeIndex)) and len(v) == T else v) for k, v in full.items()}
    for n in frozen.SPEC['architectures']:
        a, b = frozen.build(full, n), frozen.build(cut, n)
        for k in ('score', 'stop0', 'typ', 'regime'):
            if a.get(k) is not None: np.testing.assert_allclose(np.asarray(a[k], float)[:X - 6], np.asarray(b[k], float)[:X - 6], rtol=1e-9, err_msg=f'{n} {k}')       # last 5 rows: "is this the last session of the week" needs the calendar
        for p, q in zip(a['types'], b['types']):
            if p.get('exit') is not None: assert (p['exit'][:X - 6] == q['exit'][:X - 6]).all()
