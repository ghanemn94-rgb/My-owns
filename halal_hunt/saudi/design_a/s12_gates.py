"""Gates, comparisons and look-ahead check of candidates_a.py on the design period."""
from common import *
import candidates_a as K, warnings; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); T, C = U.shape; iB = int(np.searchsorted(P.dates[P.i0:], SPLIT))
def parts(R): e = R['equity'] if isinstance(R, dict) else R; N = len(e) - 1; f = lambda i, j: 100 * (np.exp(np.log(e[j] / e[i]) / (j - i)) - 1); return [round(float(f(*a)), 4) for a in ((0, N), (0, iB - 1), (iB - 1, N))]
def wo(R, n=10):
    e, tr = R['equity'], R['trades']; g = (tr.got - tr.paid) / e[np.maximum(tr.entry_row.values - P.i0 - 1, 0)]; b = np.sort(g.values)[::-1]; N = len(e) - 1; return 100 * (np.exp((np.log(e[-1] / e[0]) - np.log1p(b[:n]).sum()) / N) - 1), b[:n].sum()
def simple(e): return 100 * float(np.mean(e[1:] / e[:-1] - 1))
rg = np.random.default_rng(11); near = [dict(slots=int(rg.choice([8, 10, 15, 20])), look=int(rg.choice([15, 20, 25, 30])), up=float(rg.choice([.01, .02, .03])), panic=float(rg.choice([-.04, -.05, -.06])), panic_days=int(rg.choice([40, 60, 80])), keep=float(rg.choice([.5, .6, .7])), min_value=float(rg.choice([1e6, 2e6, 5e6]))) for _ in range(40)]
one = [dict(slots=v) for v in (6, 8, 10, 15, 20)] + [dict(look=v) for v in (10, 15, 25, 30)] + [dict(up=v) for v in (.0, .01, .03, .04)] + [dict(panic=v) for v in (-.04, -.06, -.99)] + [dict(panic_days=v) for v in (20, 40, 80, 120)] + [dict(keep=v) for v in (.5, .7, .8)] + [dict(min_value=v) for v in (2e6, 5e6)]
for k in K.CANDIDATES:
    print('\n=====', k, ' look-ahead check passed:', check_causal(lambda Q: K.signals(Q, k), P, rows=12, seed=3)); R = K.run(P, k); M = metrics(R); st = M.pop('stats'); print({a: (round(b, 3) if isinstance(b, float) else b) for a, b in M.items()}); print({a: round(b) for a, b in st.items()})
    tr = R['trades']; print('all / 2010-16 / 2017-20 % per session', parts(R), 'simple average', round(simple(R['equity']), 4), 'trades', len(tr), 'mean trade %', round(100 * tr.ret.mean(), 2), 'won', round((tr.ret > 0).mean(), 2), 'held', round((tr.exit_row - tr.entry_row).mean(), 1)); d = wo(R); print('without best 10 trades', round(d[0], 4), ' without best 30', round(wo(R, 30)[0], 4))
    print('double cost', parts(K.run(P, k, cost=.004)), ' zero cost', parts(K.run(P, k, cost=0.)), ' worst fill', parts(K.run(P, k, fill='worst')), ' worst fill and double cost', parts(K.run(P, k, fill='worst', cost=.004)))
    A = {str(v): parts(K.run(P, k, **v)) for v in one}; print('one change at a time:', {a: b[0] for a, b in A.items()}, ' median', np.median([b[0] for b in A.values()]).round(4)); Z = np.array([parts(K.run(P, k, **v)) for v in near]); print('40 random neighbours: median', np.median(Z, 0).round(4), 'min', Z[:, 0].min(), 'max', Z[:, 0].max())
    s, x = K.signals(P, k); on = K.phase(P); q = []
    for sd in range(20):
        g = np.random.default_rng(sd).random((T, C)); w = np.where(U & on[:, None], g, np.nan); q.append(parts(simulate_slots(P, w, np.repeat(~on[:, None], C, 1), slots=12, hold=20)))
    print('random picks, same phase, 12 places, 20 sessions, 20 seeds: median', np.median(q, 0).round(4), 'best', np.max(q, 0)[0])
    j = np.flatnonzero(np.diff(np.r_[0, on.astype(int)])); print('share of days on', round(on[P.i0:].mean(), 2), 'switches', int(np.abs(np.diff(on[P.i0:].astype(int))).sum()))
W = np.full((T, C), np.nan); mo = pd.DatetimeIndex(P.dates).month.values; reb = np.r_[False, mo[1:] != mo[:-1]]; reb[P.i0] = True; W[reb] = np.where(U[reb], 1, 0) / U[reb].sum(1)[:, None]; E = simulate_weights(P, W); print('\nequal-weight halal, monthly', parts(E), 'dd', round(metrics(E)['max_dd_pct'], 1), metrics(E)['by_year'])
on = K.phase(P); W2 = np.full((T, C), np.nan); ch = np.r_[True, on[1:] != on[:-1]] | reb; W2[ch] = np.where(U[ch] & on[ch][:, None], 1, 0) / U[ch].sum(1)[:, None]; W2[ch & ~on] = 0; E2 = simulate_weights(P, W2); print('equal-weight halal, only while the phase is on', parts(E2), 'dd', round(metrics(E2)['max_dd_pct'], 1), metrics(E2)['by_year'])
I = load_index(dates=P.dates).close.values[P.i0:]; print('TASI without dividends', parts(I), 'dd', round(100 * (I / np.maximum.accumulate(I) - 1).min(), 1))
m = K._base(P, U)[2]; b = m < -.05; z = [str(P.dates[t]) for t in np.flatnonzero(b) if t >= P.i0 and not b[max(0, t - 20):t].any()]; print('panics (first day of each)', z)
