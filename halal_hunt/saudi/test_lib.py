"""Self-test of the simulators with hand-made bars. python3 test_lib.py"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from types import SimpleNamespace
import lib

def mk(o, c, value=1e9, vwap=None, traded=None, div=None, dead=None):
    """panel from opens and closes (T x C), limits 10% around the last close, tick 0.01"""
    o = np.array(o, float); c = np.array(c, float); T, C = o.shape; tr = np.isfinite(c) if traded is None else np.array(traded, bool)
    ff = pd.DataFrame(c).ffill().values; ref = np.vstack([np.full(C, np.nan), ff[:-1]]); d = pd.bdate_range('2015-01-04', periods=T).values.astype('datetime64[D]')
    Z = dict(open=o, high=np.fmax(o, c), low=np.fmin(o, c), close=c, vwap=(o + c) / 2 if vwap is None else np.array(vwap, float), value=np.where(tr, value, np.nan), raw=c, ref=ref, up=np.floor(ref * 110 + 1e-6) / 100,
             dn=np.ceil(ref * 90 - 1e-6) / 100, tick=np.full((T, C), .01), div=np.zeros((T, C)) if div is None else np.array(div, float), traded=tr, synth=np.zeros((T, C), bool), age=np.arange(T)[:, None] + np.zeros((1, C), int) + 500, main=np.ones((T, C), bool), dates=d, codes=np.arange(C) + 1)
    U = pd.DataFrame(dict(code=np.arange(C) + 1, name='x', sector='s', halal=True, type='equity', dead=['' if not dead else dead.get(j, '') for j in range(C)]))
    P = lib._finish(Z, U); P.i0 = 0; P.med20 = np.full((T, C), float(value)); return P

def eq(a, b, what, tol=1e-9):
    assert abs(a - b) <= tol * max(1, abs(b)), f'{what}: {a} against {b}'; print('ok  ', what)

nan = np.nan; k = lib.COST; E0 = 1000.
# 1 plain round trip: decision at close 0, bought at open 1 (10), sold at open 3 (12)
P = mk([[10], [10], [10.5], [11.5], [12]], [[10], [10.4], [11], [12], [12]]); W = np.full((5, 1), nan); W[0] = 1; W[2] = 0
r = lib.simulate_weights(P, W, capital=E0); q = E0 / (10 * (1 + k)); eq(r['equity'][0], E0, 'no trade on the day of the decision'); eq(r['equity'][1], q * 10.4, 'bought at the next open, valued at the close'); eq(r['equity'][-1], q * 11.5 * (1 - k), 'sold at the open after the decision, cost on both sides'); eq(r['npos'][-1], 0, 'flat at the end')
# 2 buy refused at the upper limit, waits, then filled
P = mk([[10], [11], [11.5], [12]], [[10], [11], [11.5], [12]]); W = np.full((4, 1), nan); W[0] = 1; r = lib.simulate_weights(P, W, capital=E0)
eq(r['equity'][1], E0, 'no buy when the open is at the upper limit'); eq(r['equity'][2], E0 / (1 + k), 'the order waits and fills the next day at that open'); eq(r['stats']['buy refused, open at upper limit'], 1, 'refusal counted')
r = lib.simulate_weights(P, W, capital=E0, buy_wait=1); eq(r['equity'][-1], E0, 'buy_wait=1 cancels the order')
# 3 sale refused at the lower limit for two days
P = mk([[10], [10], [9], [8.1], [8.5]], [[10], [10], [9], [8.1], [8.5]]); W = np.full((5, 1), nan); W[0] = 1; W[1] = 0; r = lib.simulate_weights(P, W, capital=E0); q = E0 / (10 * (1 + k))
eq(r['equity'][3], q * 8.1, 'locked at the lower limit: the loss is taken'); eq(r['equity'][4], q * 8.5 * (1 - k), 'sold at the first open that is not at the limit'); eq(r['stats']['sale refused, open at lower limit'], 2, 'two refusals counted')
# 4 suspension: no bar for two sessions
P = mk([[10], [10], [nan], [nan], [9.5]], [[10], [10], [nan], [nan], [9.5]]); r = lib.simulate_weights(P, W, capital=E0); eq(r['equity'][3], q * 10, 'suspended share is valued at the last close'); eq(r['equity'][4], q * 9.5 * (1 - k), 'sold when trading resumes')
# 5 the 1% rule: median value 20,000 -> 200 a day
P = mk([[10]] * 8, [[10]] * 8, value=20_000.); W = np.full((8, 1), nan); W[0] = 1; W[3] = 0; r = lib.simulate_weights(P, W, capital=E0, cost=0.)
eq(r['turnover'][1], 200, 'a buy is at most 1% of the median value'); eq(r['turnover'][1:4].sum(), 600, 'the rest of the order goes on the next days'); eq(r['turnover'][4:7].sum(), 600, 'sales are cut in the same way')
# 6 dividend goes to the holder of the evening before, not to the buyer of the ex-date
D = [[0], [0], [.5], [0]]; P = mk([[10], [10], [9.5], [9.5]], [[10], [10], [9.5], [9.5]], div=D); W = np.full((4, 1), nan); W[0] = 1; r = lib.simulate_weights(P, W, capital=E0, cost=0.); eq(r['equity'][-1], 1000., 'dividend paid to the holder')
W = np.full((4, 1), nan); W[1] = 1; r = lib.simulate_weights(P, W, capital=E0, cost=0.); eq(r['stats']['dividends SAR'], 0, 'a buyer on the ex-date gets none')
# 7 end of life
c = [[10, 10]] * 3 + [[nan, 10]] * 12; P = mk(c, c, dead={0: 'failure'}); W = np.full((15, 2), nan); W[0] = [.5, .5]; r = lib.simulate_weights(P, W, capital=E0, cost=0.); eq(r['equity'][2], 1000, 'before the last trade'); eq(r['equity'][3], 500, 'failed company is written off right after its last trade')
P = mk(c, c, dead={0: 'merger'}); r = lib.simulate_weights(P, W, capital=E0, cost=0.); eq(r['equity'][3], 1000, 'merged company is paid at the last close')
# 8 cash: sale and buy at the same open, no leverage
P = mk([[10, 20]] * 4, [[10, 20]] * 4); W = np.full((4, 2), nan); W[0] = [1, 0]; W[1] = [0, 1]; r = lib.simulate_weights(P, W, capital=E0); eq(r['equity'][-1], E0 / (1 + k) * (1 - k) / (1 + k), 'switch pays three sides, cash never negative'); assert r['cash'] >= 0
# 9 worst fill
P = mk([[10], [10], [10]], [[10], [11], [10]], vwap=[[10], [10.5], [9.8]]); W = np.array([[1.], [0.], [nan]]); r = lib.simulate_weights(P, W, capital=E0, fill='worst', cost=0.); eq(r['equity'][-1], E0 / 10.5 * 9.8, "fill='worst' takes the worse of open and average price")
# 10 slots: the same rules
P = mk([[10, 10], [10, 10], [11, 9.5], [12, 9], [12, 9]], [[10, 10], [10.5, 9.8], [11.5, 9.2], [12, 9], [12, 9]]); SC = np.full((5, 2), nan); SC[0] = [2, 1]
r = lib.simulate_slots(P, SC, slots=1, hold=2, capital=E0); q = E0 / (10 * (1 + k)); eq(r['equity'][-1], q * 12 * (1 - k), 'slot: best score bought at open 1, sold at the open after two sessions'); eq(len(r['trades']), 1, 'one trade'); eq(r['trades'].ret[0], (12 * (1 - k)) / (10 * (1 + k)) - 1, 'return of the trade after cost')
r = lib.simulate_slots(P, SC, slots=2, stop=.07, capital=E0, cost=0.); eq(r['equity'][-1], 500 / 10 * 12 + 500 / 10 * 9, 'stop measured on the close, executed at the next open'); eq(list(r['trades'].why)[0] == 'stop', True, 'reason of the exit')
P = mk([[10], [11], [11.2], [11.2]], [[10], [11], [11.2], [11.2]]); SC = np.full((4, 1), nan); SC[0] = 1; r = lib.simulate_slots(P, SC, slots=1, capital=E0, cost=0.); eq(r['trades'].shape[0] + r['npos'][-1], 1, 'slot order waits after a limit-up open'); eq(r['equity'][1], E0, 'not filled at the limit')
# 11 the two simulators agree on random data with refusals, suspensions and cuts
rng = np.random.default_rng(1); T, C = 300, 6; ret = np.clip(rng.normal(0, .04, (T, C)), -.1, .1); c = 20 * np.exp(np.cumsum(np.log1p(ret), 0)); c = np.round(c, 2); pc = np.vstack([c[:1], c[:-1]]); o = np.round(np.clip(pc * (1 + rng.normal(0, .05, (T, C))), pc * .9, pc * 1.1), 2)
o[11, 3] = c[10, 3]      # same size in both simulators (weights are sized on the close, slots on the money)
P = mk(o, c); W = np.full((T, C), nan); SC = np.full((T, C), nan); EX = np.zeros((T, C), bool); SC[10, 3] = 1; EX[60, 3] = True; W[10] = 0; W[10, 3] = 1; W[60] = 0
a = lib.simulate_weights(P, W, capital=E0); b = lib.simulate_slots(P, SC, EX, slots=1, capital=E0, buy_wait=10**6); assert np.allclose(a['equity'], b['equity']); print('ok   both simulators give the same equity curve')
# 12 brute force: a slow separate account in plain python against the numba one, random weights
def slow(P, W, cost, part, cap):
    T, C = P.close.shape; q = [0.] * C; od = [0.] * C; cash = cap; out = []
    for t in range(T):
        if t:
            for i in range(C):
                if od[i] < 0 and P.tradable[t, i] and not P.ld_open[t, i]:
                    y = min(-od[i], q[i], part * P.med20[t - 1, i] / P.open[t, i]); cash += y * P.open[t, i] * (1 - cost); q[i] -= y; od[i] += y
            f = [min(od[i], part * P.med20[t - 1, i] / P.open[t, i]) if od[i] > 0 and P.tradable[t, i] and not P.lu_open[t, i] else 0. for i in range(C)]
            need = sum(f[i] * P.open[t, i] * (1 + cost) for i in range(C)); s = min(1., cash / need) if need > 0 else 1.
            for i in range(C):
                if f[i] > 0: cash -= f[i] * s * P.open[t, i] * (1 + cost); q[i] += f[i] * s; od[i] -= f[i]; od[i] = 0. if od[i] * P.open[t, i] < 1 else od[i]
        e = cash + sum(q[i] * P.close_ff[t, i] for i in range(C)); out.append(e)
        if np.isfinite(W[t]).any(): od = [(-q[i] if not W[t, i] > 0 else W[t, i] * e / P.close_ff[t, i] - q[i]) for i in range(C)]
    return np.array(out)
W = np.full((T, C), nan)
for t in range(0, T - 1, 3): w = rng.random(C) * (rng.random(C) < .5); W[t] = w / max(1, w.sum())
P.med20[:] = 30_000.; a = lib.simulate_weights(P, W, capital=E0)['equity']; b = slow(P, W, lib.COST, .01, E0); assert np.allclose(a, b, rtol=1e-6), np.abs(a / b - 1).max(); print('ok   numba account = slow account on 300 random sessions, refusals', lib.simulate_weights(P, W, capital=E0)['stats'])
# 13 the lock
os.environ.pop('HUNT_UNLOCK', None)
for f in (lib.load_panel, lib.load_index):
    try: f(sealed=True); raise SystemExit('the sealed data opened without the key')
    except PermissionError: print('ok   sealed data refused:', f.__name__)
if os.path.exists(lib.ROOT + '/panel_design.npz'):
    P = lib.load_panel(); assert P.dates.max() < lib.SEAL and P.i1 == len(P.dates); print('ok   design panel', P.close.shape, 'from', P.dates[0], 'to', P.dates[-1], 'first scoring row', P.i0, P.dates[P.i0])
    f = lambda Q: pd.DataFrame(Q.close_ff).pct_change(20).values * lib.universe(Q); assert lib.check_causal(f, P); g = lambda Q: pd.DataFrame(Q.close_ff).shift(-1).values
    print('ok   a causal signal passes'); assert not lib.check_causal(g, P, rows=2); print('ok   a signal with look-ahead is caught')
print('ALL TESTS PASSED')
