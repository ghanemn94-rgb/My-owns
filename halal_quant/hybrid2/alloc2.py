"""THE SECOND HYBRID PUT TOGETHER: one $50,000 cash account, five styles, fixed ceilings.
import lab as B, account2 as A2, alloc2 as L; D = B.load(era); p = L.build(D, 'main'); q = A2.run(D, p['trades'], p['weights'], **p['args'])        or q = L.run(D, 'main', mult=1., late=False)        versions 'main', 'careful', 'simple'; the same call works for oos, fresh and lab.mirror(era) after the lock is open
styles (in this order; at one clock time the first in the list gets the money)
  scalp   s_scalp.scalp 'BC': market opens 2% down -> five weakest large names 09:35-10:30; market opens 1.5% up -> five most traded names 15:30-closing auction. Settled money only
  burst   events2.burst2: the best two results releases of the morning, bought 09:35, sold 15:30 of the next day (its money is back for the night)
  swing   s_swing.swing: results gaps of 9% and more near the high, at most four, up to 40 sessions
  core    core2.book: twelve steady climbers, weekly review, only while the market is above its trend; bought at 15:50
  night   night2.night K=3: model names from 15:50 to the next opening auction
ceilings  share of equity a style may hold: main scalp .5, burst .25, swing .4, core .2, night the rest (at most half of the account in one name); careful = every ceiling halved, at most a quarter in one name; simple = a quarter each, night the rest
How the money moves with the market: the ceilings overlap (account2.py) and never change; each style is in the market only when its own condition holds, and what it does not use is there for the night at 15:50. A style that an era cannot feed (no results calendar: burst, swing) has weight 0.
Average month % (at double cost), drawdown, Sharpe on the strict screen with the auction costs of execution.py    nineties | old | design
  main      8.46 (6.78) -12 3.58 | 4.27 (2.71) -15 2.06 | 4.19 (3.22) -19 2.23         without its best five names 7.45 | 3.27 | 2.44         one clock step later 5.54 | 3.07 | 2.50         settled money only, settlement of the time 4.26 | 2.57 | 2.60
  careful   4.99 (4.19)  -5 3.97 | 2.85 (1.71) -10 2.41 | 2.40 (1.71) -12 2.22         4.03 | 2.11 | 1.35         3.19 | 1.91 | 1.37         3.26 | 2.09 | 2.06
  simple    8.05 (6.55) -11 3.47 | 4.18 (2.53) -15 2.08 | 3.98 (3.00) -19 2.27         6.83 | 3.08 | 2.47         5.70 | 2.92 | 2.51         4.29 | 2.48 | 2.49
  v1        1.14 (0.35) -46 0.70 | 3.52 (1.49) -17 1.94 | 2.79 (1.47) -29 1.60         0.32 | 2.53 | 1.31         0.74 | 2.35 | 1.49         (universal, as frozen, strict screen);   with auction orders 1.77 (0.90) | 4.03 (2.21) | 3.21 (2.08)
  45% or more of the account in one name overnight: main 16 | 24 | 22 % of the nights, careful never, v1 4 | 43 | 32
(the held-out table and the shares of nights were made with the night style staying out of names with results that night, 4.26 | 4.02 for main in old and design; that rule used release dates only known afterwards and was removed before the freeze)
Two eras choose, the third one scores (python3 alloc2.py loeo; results/hybrid2/alloc2_loeo.csv). Held-out month for nineties | old | design and mean held-out score = log of the mean of month and month at double cost
  choice by month and drawdown    fixed shares 8.46 (6.78) | 4.26 (2.68) | 4.02 (3.05) score 1.513: in a small grid of 18 mixes every pair of eras chooses exactly main (in the finer grid of 525 mixes 8.46 (6.78) | 4.12 (2.47) | 3.46 (2.71), score 1.450: without design the burst is dropped);   market state 8.51 (6.81) | 4.20 (2.14) | 4.18 (3.13) score 1.495;   learned weights 8.26 (6.66) | 4.26 (2.30) | 4.39 (3.08) score 1.505
  choice by month alone           fixed shares 8.61 (6.80) | 4.34 (2.14) | 3.92 (2.86) score 1.479, with a finer grid of 525 mixes 1.466;   market state 8.70 (6.86) | 4.14 (2.06) | 3.94 (2.86) score 1.469;   learned weights 8.26 (6.66) | 4.27 (2.33) | 4.58 (3.23) score 1.522, a lead that comes from design alone (t 1.3), with a drawdown of 22 instead of 15, and less than main in old at double cost
  differences of .05 in the score (5% of the month) are noise: the simplest rule is kept. One state helps a little in all three eras (dispersion of the day's returns high: burst instead of core, +.1 to +.3 a month), but it is the best of eleven and is not found when the state has to be chosen without the held-out era
  burst above .25 pays in design only (old loses at double cost), so it stays at .25
Tried without a gain (rows of alloc2.csv): shares by trend, volatility, breadth, correlation, dispersion or recent success of a style (3,366 pairs of mixes), weights learned from past wealth (their lead in design goes with a larger drawdown and is gone at double cost in old), account size by its own volatility or after losses, 2, 4, 5, 8 names a night, careful night (gives less for the same drawdown), v1's day, momentum and long-term styles
Not in these numbers: nineties lives on 1999-2000 (2001 and 2002 made 4% and 12% a year) and its overnight models learned from later years; the shares were chosen on the same three eras
python3 alloc2.py loeo | drift ERA (mean move 09:30 -> 09:35, used by the youngest era) | trunc ERA [days] (no-look-ahead test) | check ERA (independent simulator)            python3 lock2.py open | dry | v1 ERA            python3 alloc2_study.py (how the variants were run)"""
import os, sys, json; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, lab as B, account2 as A2, screen as Q, execution as E, night2 as N, events2 as V2, core2 as C, s_swing as W_, s_scalp as SC; A, P, X = B.A, B.P, B.X; f4 = 'f4'
ORDER = ('scalp', 'burst', 'swing', 'core', 'night'); DRIFT = f'{B.RES}/alloc2_drift.json'; LOG = f'{B.RES}/alloc2.csv'
VERSIONS = dict(main=(dict(scalp=.5, burst=.25, swing=.4, core=.2, night=1.), .5),                # night=1: everything that is still there at 15:50
                careful=(dict(scalp=.25, burst=.125, swing=.2, core=.1, night=.5), .25),            # every ceiling halved
                simple=(dict(scalp=.25, burst=.25, swing=.25, core=.25, night=1.), .5))             # a quarter each, nothing chosen
# ------------------------------------------------ the five styles
def mask(D):
    """strict halal screen of the evening [day, stock], or None where the universe is not the halal one (mirror)"""
    e = D.get('mask_era', D['era']); return np.asarray(Q.mask(e)[:len(D['dates'])]) if e in P.DIR else None
def strict(D):
    """the panel of an era seen through the strict screen; last trade before 09:30 as pre-market price in every era (the event styles buy at 09:35)"""
    if '_a2s' not in D:
        h = mask(D); S = {k: v for k, v in D.items() if isinstance(k, str) and k[0] != '_'}
        if h is not None: S['elig'] = np.asarray(D['elig']) & h; S['halal'] = np.asarray(D['halal']) & h
        S['_p28'] = np.asarray(D['pre_c']); D['_a2s'] = S
    return D['_a2s']
def volume(D):
    """is there pre-market volume in the scored window?"""
    z = D['dates'].searchsorted(pd.Timestamp(X.WIN[D['era']][0])); return bool((np.nan_to_num(np.asarray(D['pre_v'][z::5])) > 0).any(axis=1).mean() > .5)
def styles(S, fs):
    """the four styles without overnight models, from a screened panel"""
    return dict(scalp=E.auction(S, SC.scalp(S, 'BC'), 'scalp'), burst=V2.burst2(S, entry='p0935', fs=fs, out='n1530'), swing=E.auction(S, W_.swing(S), 'swing'), core=C.book(S, px='p1550'))
def sleeves(D):
    """{style: trades in account.COLS}; what an era cannot feed (no results calendar: swing and burst) is empty and its money goes to the others"""
    if '_a2t' not in D: h = mask(D); D['_a2t'] = {**styles(strict(D), V2.GHP if volume(D) else V2.GH), 'night': N.night(D, K=3, skip=False, screen=False, veto=None if h is None else ~h)}
    return {k: D['_a2t'][k] for k in ORDER}
# ------------------------------------------------ the account
def trades(D, version='main'):
    """trades with the prices that could really be had; the three versions trade the same orders in different sizes"""
    return refill(D, sleeves(D))
def weights(D, tr, version='main'):
    """(ceiling of every style per day, arguments of account2.run). Fixed: nothing of the day's market is used"""
    w, cap = VERSIONS[version]; return pd.DataFrame({n: w[n] if len(tr[n]) else 0. for n in ORDER}, index=D['dates']), dict(reserve=0., topup=('core',), band=.1, cap=cap)
def build(D, version='main'):
    """dict(trades, weights, args): account2.run(D, p['trades'], p['weights'], **p['args'])"""
    tr = trades(D, version); W, k = weights(D, tr, version); L = [n for n in ORDER if len(tr[n])]; return dict(trades={n: tr[n] for n in L}, weights=W[L], args=k)
def run(D, version='main', mult=1., late=False, **k): p = build(D, version); return A2.run(D, later(D, p['trades']) if late else p['trades'], p['weights'], **{**p['args'], 'mult': mult, **k})
def largest(D, q):
    """(average share of the account in the largest name overnight, % of nights with 45% or more in one name)"""
    x = q['tr']; d = D['dates']; a = d.searchsorted(q['eq'].index[0]); T = len(q['eq']); H = {}; e = q['eq'].values
    for t, z, j, c in zip(x.t_in, x.t_out, x.j, x.cost):
        for u in range(int(t) - a, min(int(z) - a, T)): H.setdefault(u, {}).setdefault(j, []).append(c)
    m = np.array([max(sum(v) for v in H[u].values()) / e[u] if u in H else 0. for u in range(T)]); return round(100 * float(m.mean()), 1), round(100 * float((m >= .45).mean()), 1)
# ------------------------------------------------ prices of the youngest era
def drift():
    """mean move from the opening print to 09:35 of what every style bought at 09:35 in the open eras (python3 alloc2.py drift ERA writes the sums)"""
    q = json.load(open(DRIFT)); return {n: sum(q[e][n][0] for e in q) / max(sum(q[e][n][1] for e in q), 1) for n in ORDER}
def save_drift(e):
    D = B.load(e); o, p = np.asarray(D['o'], float), np.asarray(D['p0935'], float); q = json.load(open(DRIFT)) if os.path.exists(DRIFT) else {}; q[e] = {}
    for n, x in sleeves(D).items(): x = x[x.s_in == 1] if len(x) else x; r = (p / o - 1)[x.t_in.values.astype(int), x.j.values.astype(int)] if len(x) else np.zeros(0); r = np.clip(r[np.isfinite(r)], -.2, .2); q[e][n] = [round(float(r.sum()), 6), len(r)]
    json.dump(q, open(DRIFT, 'w')); print(e, q[e], '->', {k: round(v, 5) for k, v in drift().items()})
def young(D): return 'fill1550' in D                                                       # 2026-04 on: no 09:35 price before October, the 15:50 price is the one the rules see, not a fill
def refill(D, tr, late=False):
    """young eras only: a purchase at 09:35 gets the true price where one exists, else opening print x (1 + drift); a purchase at 15:50 gets the closing print. late: 09:35 -> the true 10:30 price"""
    if not young(D): return tr
    dr = drift(); f, p103 = np.asarray(D['fill1550']), np.asarray(D['p1030']); m5 = np.asarray(D['m5']) if 'm5' in D else np.load(f'{B.S}/small_fresh/m5_p0935.npy', mmap_mode='r') if D['era'].endswith('fresh') and os.path.exists(f'{B.S}/small_fresh/m5_p0935.npy') else np.full(f.shape, np.nan, f4); out = {}
    for n, x in tr.items():
        x = x.reset_index(drop=True).copy()
        if len(x):
            t, j = x.t_in.values.astype(int), x.j.values.astype(int); s = x.s_in.values.astype(int); q = s == 1; p = p103[t, j].astype(float) if late else np.where(np.isfinite(m5[t, j]), m5[t, j], x.px_in * (1 + dr[n])); g = q & np.isfinite(p); x['px_in'] = np.where(g, p, x.px_in.astype(float)); x['s_in'] = np.where(g & late, 3, s); x['k_in'] = np.where(g & late, 'mid', x.k_in.astype(object))
            p = f[t, j].astype(float); x['px_in'] = np.where((s == 6) & np.isfinite(p), p, x.px_in); to = np.minimum(x.t_out.values.astype(int), len(D['dates']) - 1); p = p103[to, j].astype(float); m = late & (x.s_out.values == 0) & np.isfinite(p) & (x.t_out.values < len(D['dates'])) & (x.t_out.values <= np.asarray(D['lastidx'])[j]); x['px_out'] = np.where(m, p, x.px_out.astype(float)); x['s_out'] = np.where(m, 3, x.s_out); x['k_out'] = np.where(m, 'mid', x.k_out.astype(object)); x = x[((not late) | ~q | g) & ((x.t_out > x.t_in) | (x.s_out > x.s_in)).values].reset_index(drop=True)
        out[n] = x
    return out
STEP = {0: ('p0935', 1, 'open'), 1: ('p1000', 2, 'open'), 5: ('p1550', 6, 'close'), 6: ('c', 7, 'close')}
def later(D, tr):
    """stress: every purchase one clock step later (09:35 -> 10:00, 15:30 -> 15:50, 15:50 -> closing print) and every sale in the opening print at 09:35 with a market order. Young eras: refill(late=True), purchases at 09:35 and sales at the open -> 10:30 (no clock price in between)"""
    if young(D): return refill(D, tr, late=True)
    out = {}
    for n, x in tr.items():
        x = x.reset_index(drop=True).copy()
        if len(x):
            t, j, s0 = x.t_in.values.astype(int), x.j.values.astype(int), x.s_in.values.astype(int).copy(); ok = np.ones(len(x), bool); x['s_in'] = s0; x['k_in'] = x.k_in.astype(object); x['k_out'] = x.k_out.astype(object)
            for a, (k, b, c) in STEP.items():
                q = s0 == a
                if q.any(): p = np.asarray(D[k])[t, j].astype(float); x.loc[q, 'px_in'] = p[q]; x.loc[q, 's_in'] = b; x.loc[q, 'k_in'] = c; ok &= ~q | np.isfinite(p)
            T = len(D['dates']); to = np.minimum(x.t_out.values.astype(int), T - 1); p = np.asarray(D['p0935'])[to, j].astype(float); q = (x.s_out.values == 0) & np.isfinite(p) & (x.t_out.values < T) & (x.t_out.values <= np.asarray(D['lastidx'])[j]); x.loc[q, 'px_out'] = p[q]; x.loc[q, 's_out'] = 1; x.loc[q, 'k_out'] = 'open'; x = x[ok & ((x.t_out > x.t_in) | (x.s_out > x.s_in)).values].reset_index(drop=True)
        out[n] = x
    return out
# ------------------------------------------------ choice of the shares: two eras choose, the third one scores
def loeo():
    """reads results/hybrid2/alloc2.csv (every variant that was run). score of an era = log of the mean of its month at base and at double cost; with 'fall' = minus half the log of the drawdown. Writes alloc2_loeo.csv"""
    R = pd.read_csv(LOG); ER = B.OPEN; J = {e: np.log(((R[f'{e}_month'] + R[f'{e}_month_x2']) / 2).clip(lower=.05)) for e in ER}; F = {e: J[e] - .5 * np.log(-R[f'{e}_DD']) for e in ER}; st = R.family == 'shares by market state'; fx = st & R.name.str.startswith('None'); le = R.family.eq('learned') & R.name.str.startswith('learned'); out = []
    G = {'fixed shares, 525 mixes': (R.family == 'fixed shares grid 2', J), 'fixed shares, 525 mixes, score with fall': (R.family == 'fixed shares grid 2', F), 'fixed shares, small grid': (fx, J), 'shares by market state, small grid (state and shares chosen)': (st, J), 'the same, score with fall': (st, F), 'learned weights (speed and memory chosen)': (le, J), 'learned weights, score with fall': (le, F), 'fixed shares, small grid, score with fall': (fx, F)}
    for k in sorted({n.split(':')[0] for n in R.name[st]} - {'None'}): G[f'small grid, state {k}'] = (fx | (st & R.name.str.startswith(k + ':')), J)
    f = lambda i, e: f"{R.loc[i, e + '_month']:.2f} ({R.loc[i, e + '_month_x2']:.2f}) DD {R.loc[i, e + '_DD']:.0f}"
    for n, (m, S) in G.items():
        r = dict(rule=n, variants=int(m.sum())); a = b = 0.
        for o in ER: i = sum(S[e][m] for e in ER if e != o).idxmax(); r[f'{o} held out'] = f(i, o); r[f'{o}: chosen'] = R.name[i]; a += J[o][i] / 3
        i = sum(S[e][m] for e in ER).idxmax(); r.update(held_out_score=round(a, 3), in_sample_score=round(sum(J[e][i] for e in ER) / 3, 3), in_sample=' | '.join(f(i, e) for e in ER), in_sample_choice=R.name[i]); out.append(r)
    for n, v in (('handed over: main', 'c0.2 s0.4 b0.25 z0.5'), ('handed over: simple', 'simple, night the rest'), ('handed over: careful', 'careful: others x 0.5, night n3 0.5, cap .25')): i = R.index[R.name == v][0]; out.append(dict(rule=n, variants=1, held_out_score=np.nan, in_sample_score=round(sum(J[e][i] for e in ER) / 3, 3), in_sample=' | '.join(f(i, e) for e in ER), in_sample_choice=v))
    o = pd.DataFrame(out); o.to_csv(f'{B.RES}/alloc2_loeo.csv', index=False); print(o.drop(columns=[c for c in o if 'chosen' in c or c == 'in_sample_choice']).to_string()); print(o[['rule'] + [c for c in o if 'chosen' in c or c == 'in_sample_choice']].to_string())
# ------------------------------------------------ no-look-ahead tests
NOW = ('o', 'pc', 'pre_c', 'pre_v', 'p0935', '_p28')                                         # what is known of a day at 09:35
def scramble(S, c, g):
    """panel in which everything after 09:35 of day c is false: prices follow another random path (one per name, so that the repair of contradicting prints in two_winners.ctx finds nothing to repair), volumes and screens change hands, market index, releases after 09:28"""
    R = {}; T, N = S['c'].shape; path = np.exp(np.cumsum(g.normal(0, .06, (T - c, N)), 0)).astype(f4); PX = set(P.PX) | {'_p28', 'raw_c'}
    for k, v in S.items():
        if not isinstance(k, str) or k[0] == '_' and k != '_p28': continue
        if getattr(v, 'ndim', 0) == 2 and k != 'meta':
            b = np.array(v); a = c + 1 if k in NOW else c
            for t in range(a, len(b)): b[t] = g.permutation(b[t]) if b.dtype == bool else b[t] * path[t - c - (k == 'pc')] if k in PX else b[t] * np.exp(.3 * g.standard_normal(N, f4))
            v = b
        elif k in ('SPY', 'QQQ', 'SPUS') and v is not None: v = v.copy().astype(float); v.iloc[c:] = v.iloc[c:] * np.exp(np.cumsum(g.normal(0, .05, len(v) - c)))
        R[k] = v
    if S.get('ann'):
        a = pd.read_parquet(S['ann']); d = pd.to_datetime(a.fts); h = a.tm.astype(str).str.split(':', expand=True); m = h[0].astype(float) * 60 + h[1].astype(float); day = S['dates'][c]; late = (d > day) | ((d == day) & ((a.session == 'market_hours') | ((a.session == 'pre_market') & (m >= 568)))); keep = ~late | ((d > day) & (g.random(len(a)) < .7)); a, z = a[keep].copy(), (d > day)[keep].values; a.loc[z, 'cik'] = g.permutation(a.cik.values[z]); os.makedirs(f'{B.OUT}/alloc2', exist_ok=True); R['ann'] = f"{B.OUT}/alloc2/trunc_{S['era']}.parquet"; a.to_parquet(R['ann'])
    return R
def few(S):
    """the panel with the names that were eligible at least once (everything the styles look at), to save memory"""
    N = S['c'].shape[1]; q = np.where((np.asarray(S['elig']) & (np.nan_to_num(np.asarray(S['adv'])) >= 5e6)).any(0))[0]; f = lambda k, v: v.iloc[q].reset_index(drop=True) if k == 'meta' else np.array(v[:, q]) if getattr(v, 'ndim', 0) == 2 else np.asarray(v)[q] if k in ('lastidx', 'haircut') else v
    return {k: f(k, v) for k, v in S.items() if isinstance(k, str) and (k[0] != '_' or k == '_p28') and k not in ('src',)}
def trunc(e, days=5, seed=3):
    """styles bought by day: orders up to and including day c (style, day, clock slot, name, weight, order kind; the price where it is known by 09:35) and all sales before c must stay when everything after 09:35 of c is scrambled. Account: equity up to c and weights up to c + 1 must stay when prices, exits and purchases after c change. The overnight models have their own test (night2.py trunc)"""
    D = B.load(e); days = int(days); S = few(strict(D)); fs = V2.GHP if volume(D) else V2.GH; real = styles(S, fs); [S.pop(k) for k in list(S) if k[0] == '_' and k != '_p28']; g = np.random.default_rng(seed); z0 = D['dates'].searchsorted(pd.Timestamp(X.WIN[e][0])); n = {k: 0 for k in real}; moved = 0; tr = sleeves(D); W, kw = weights(D, tr, 'main'); q0 = A2.run(D, tr2 := {k: x for k, x in tr.items() if len(x)}, W, **kw)
    pool = [np.unique(x.t_in[x.t_in > z0].values.astype(int)) for k, x in real.items() if len(x) and k != 'core']; cuts = sorted({int(p[i]) for p in pool for i in np.linspace(5, len(p) - 3, max(2, days // len(pool))).astype(int)})
    for c in cuts:
        R = scramble(S, c, g); fake = styles(R, fs)
        for k, x in real.items():
            if not len(x): continue
            x, y = [u[u.t_in <= c].reset_index(drop=True) for u in (x, fake[k])]; col = ['t_in', 's_in', 'j', 'k_in', 'score', 'w']; assert len(x) == len(y) and all(np.allclose(x[q].astype(float), y[q].astype(float)) if q != 'k_in' else list(x[q]) == list(y[q]) for q in col), (e, k, D['dates'][c]); m = ((x.t_in < c) | (x.s_in <= 1)).values; assert np.allclose(x.px_in[m].astype(float), y.px_in[m].astype(float)), (e, k, c, 'fill'); m = (x.t_out < c).values; assert np.array_equal(x.t_out[m], y.t_out[m]) and np.allclose(x.px_out[m].astype(float), y.px_out[m].astype(float)), (e, k, c, 'sale'); n[k] += int((x.t_in == c).sum()); u, v = [set(zip(q.t_in[q.t_in > c], q.j[q.t_in > c])) for q in (real[k], fake[k])]; moved += len(u ^ v)
        del R; C2 = {k: v for k, v in D.items() if isinstance(k, str) and k[0] != '_'}; t2 = {}
        for k in ('c', 'o', 'p0935', 'pc', 'adv'): b = np.array(D[k], 'f8'); b[c + 1:] *= np.exp(g.normal(0, .2, b[c + 1:].shape)); C2[k] = b
        C2['_vol'] = np.array(D['_vol']); C2['_vol'][c + 1:] *= 2; s = D['SPY'].astype(float).copy(); s.iloc[c + 1:] *= 1.3; C2['SPY'] = s
        for k, x in tr2.items(): x = x.copy(); f = (x.t_out > c).values; x['px_out'] = np.where(f, x.px_out.astype(float) * np.exp(g.normal(0, .3, len(x))), x.px_out.astype(float)); t2[k] = x[(x.t_in <= c).values | (g.random(len(x)) < .5)]
        W2, _ = weights(C2, {k: t2.get(k, tr[k]) for k in tr}, 'main'); assert np.allclose(W.values[:c + 2], W2.values[:c + 2]), 'weights'; q1 = A2.run(C2, t2, W2, **kw); m = q0['eq'].index < D['dates'][c]; assert np.allclose(q0['eq'][m], q1['eq'][m], rtol=1e-9), (e, c, 'equity'); assert not np.allclose(q0['eq'], q1['eq']), 'the scrambling had no effect'
    S.get('ann') and os.path.exists(f'{B.OUT}/alloc2/trunc_{e}.parquet') and os.remove(f'{B.OUT}/alloc2/trunc_{e}.parquet'); print(e, 'truncation test passed on', len(cuts), 'days; orders on those days', n, '; later orders that the false data changed', moved, flush=True); assert moved; return n
def check(e):
    """the three versions on the independent simulator of the first version's adversarial check (hybrid/check_hybrid.py: cash as single lots, fees written again, prices read from the panel); only the sum of the ceilings, the auction fees and the tick floor of the nineties are added"""
    import inspect, check_hybrid as H; D = B.load(e); s, f = inspect.getsource(H.simulate), inspect.getsource(H.fee); a, b = 'assert float(W.sum(axis=1).max()) <= 1 + 1e-9 and', "    k = (dict(open=2., close=1., mid=1.5, stop=3.)"; assert s.count(a) == f.count(b) == 1; exec(s.replace(a, 'assert'), H.__dict__); exec(f.replace(b, ("    h = max(h, float(D['tick_floor'][t]) / px)\n" if D.get('tick_floor') is not None else '') + b.replace('stop=3.)', f"stop=3., moo={B.AUC['moo']}, moc={B.AUC['moc']})")), H.__dict__)
    for v in VERSIONS:
        p = build(D, v); g = p['args']
        for m in (1., 2.): q = run(D, v, mult=m)['s']; x = H.simulate(D, p['trades'], p['weights'], cap=g['cap'], idle=0., reserve=0., band=g['band'], mult=m); print(e, v, f'costs x {m:.0f}', 'account2: month', q['month'], 'fall', q['DD'], 'end', round(q['end']), '| independent:', x['s']['month'], x['s']['DD'], x['s']['end'], x['diff'], flush=True); assert abs(x['s']['month'] - q['month']) < .05
if __name__ == '__main__': dict(trunc=trunc, drift=save_drift, loeo=loeo, check=check)[sys.argv[1]](*sys.argv[2:])
