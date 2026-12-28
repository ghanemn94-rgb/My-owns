"""Step 4: the frozen b2 with other fills and costs. Orders and choices are the frozen ones; only the price paid, the cost and the cash that may be used change.
All variants were run AFTER seeing the sealed result: checks of tradability, not candidates."""
from base import *
from numba import njit
import inspect, re, warnings; warnings.filterwarnings('ignore')
A = pd.read_pickle(TMP + '/A.pkl')['1h']; T, C = P.close.shape; D = pd.DatetimeIndex(P.dates); y = D.year.values
G = scores(); S = cb.rules(P, G, timing=True); O = P.open; V = np.where(np.isfinite(P.vwap), P.vwap, O)
r1 = np.full((T, C), np.nan); r1[A.row, A.j] = A.h1; a24 = int(A.row.min()); U = lib.universe(P)
have = np.isfinite(r1); m1 = np.array([np.nanmean(r1[t][U[t]]) if (have[t] & U[t]).any() else 1. for t in range(T)]); H1 = O * np.where(have, r1, m1[:, None])      # first-hour average, day mean where the bar is missing
# copy of lib._run_s in which a buy in the auction may use only the cash that was there before the sales of the same auction; the rest is bought later at B2
src = inspect.getsource(lib._run_s.py_func); src = src[src.index('def '):].replace('def _run_s(SC, EX, O, B, S,', 'def run2(SC, EX, O, B, S, B2, mode,')
src = src.replace("    for t in range(i0, i1):\n", "    fr = np.zeros(4)\n    for t in range(i0, i1):\n        early = cash\n", 1)
src = src.replace("            for c in range(C):\n                if od[c] < 0:", "            early = cash\n            for c in range(C):\n                if od[c] < 0:", 1)
old = "                        v = min(v, cash / (1 + cost) * O[t, c] / B[t, c])\n                        if v >= minfill * val[c] and v > 0:\n                            y = v / O[t, c]; x = y * B[t, c]; cash -= x * (1 + cost)"
assert old in src
new = """                        fr[0] += min(v, cash / (1 + cost)); a = min(v, max(early, 0.) / (1 + cost) * O[t, c] / B[t, c]); fr[1] += a
                        if mode == 1: v = a
                        px = B[t, c]
                        if mode == 2: px = (a * B[t, c] + (v - a) * B2[t, c]) / v if v > 0 else B[t, c]
                        v = min(v, cash / (1 + cost) * O[t, c] / px)
                        if v >= minfill * val[c] and v > 0:
                            y = v / O[t, c]; x = y * px; cash -= x * (1 + cost); early -= min(a, v) / O[t, c] * B[t, c] * (1 + cost)"""
src = src.replace(old, new).replace('return eq, trn, npos, st, TR[:nt], q, cash', 'return eq, trn, npos, st, TR[:nt], q, cash, fr').replace('epx[c] = B[t, c]', 'epx[c] = px')
ns = {'np': np, 'njit': njit, '_sell': lib._sell}; exec('@njit\n' + src, ns); run2 = ns['run2']
def sim(B=O, Sx=O, cost=.002, a=None, b=None, cap=lib.CAPITAL, B2=None, mode=0):
    a = i0 if a is None else a; b = i1 if b is None else b
    r = run2(np.asarray(S[0], float), np.asarray(S[1], bool), O, B, Sx, B if B2 is None else B2, mode, P.close_ff, P.div, P.tradable, P.lu_open, P.ld_open, P.med20, P.exit_row, P.exit_pay, float(cap), cost, .01, a, b, 5, 10**6, np.inf, np.inf, 5, .1)
    e = r[0][a:b]; return e, r
yr = lambda e, a, cap=lib.CAPITAL: {int(k): round(100 * (np.exp(v) - 1), 3) for k, v in pd.Series(np.diff(np.log(np.r_[cap, e])), y[a:a + len(e)]).groupby(level=0).mean().items()}
def show(nm, e, a, cap=lib.CAPITAL): print(f'{nm:88s} {perday(e, cap):7.4f}', yr(e, a, cap), flush=True)
if __name__ == '__main__':
    e, r = sim(); show('A. official open, 0.20% (lead 0.0859)', e, i0); print('buys that need money from sales of the same auction, share of value', round(1 - r[7][1] / r[7][0], 3), ' share of sessions with buys', '')
    k = [('day average price, both sides', V, V), ('buys at the day average, sales at the open', V, O), ('buys at the open, sales at the day average', O, V), ("worse of the two each time (lead -0.1835)", np.fmax(O, V), np.fmin(O, V)), ('better of the two each time (mirror of the lead\'s stress)', np.fmin(O, V), np.fmax(O, V))]
    for nm, B, Sx in k: show('B. ' + nm, sim(B, Sx)[0], i0)
    show('C. auction only with cash already there, rest never bought that day', sim(mode=1)[0], i0); show('C. auction with cash already there, rest at the day average', sim(B2=V, mode=2)[0], i0)
    print('\n2024-01-23 on, fresh $50,000'); f = lambda nm, *z, **q: show(nm, sim(*z, a=a24, **q)[0], a24)
    f('open'); f('first-hour average both sides', H1, H1); f('first-hour average buys, open sales', H1, O); f('day average both sides', V, V); f('auction with cash there, rest at first-hour average', B2=H1, mode=2)
    kk = [.5, .75, 1.]; [f(f'open moved {q:.2f} of the way to the day average, both sides', O * (V / O) ** q, O * (V / O) ** q) for q in kk]
    print('\ncost grid, % a side'); cs = [0, .0006, .001, .0015, .002, .0025, .003, .0035, .004, .005]
    X = {'open 2021-26': (O, O, i0), 'half way to day average 2021-26': (O * (V / O) ** .5, O * (V / O) ** .5, i0), '3/4 to day average 2021-26': (O * (V / O) ** .75, O * (V / O) ** .75, i0), 'day average 2021-26': (V, V, i0), 'open 2024-26': (O, O, a24), 'first-hour average 2024-26': (H1, H1, a24)}
    print(pd.DataFrame({n: {100 * c: perday(sim(B, Sx, cost=c, a=a)[0]) for c in cs} for n, (B, Sx, a) in X.items()}).round(3).to_string())
    a23 = int(np.searchsorted(P.dates, np.datetime64('2024-01-01'))); print('2021-23 only'); print(pd.DataFrame({n: {100 * c: perday(sim(B, Sx, cost=c, a=i0, b=a23)[0]) for c in cs} for n, (B, Sx, a) in list(X.items())[:4]}).round(3).to_string())
    W = O * 1.; mk = {n: v for n, v in ()}
