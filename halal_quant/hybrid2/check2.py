"""ADVERSARIAL CHECK of the second hybrid (alloc2.build), written from the rules in words. Changes nothing, writes only to results/hybrid2/check2_<part>_<era>.csv and to its scratch folder.
python3 check2.py sim ERA       the final accounts on a simulator of its own: cash as dated lots, fees typed in again, every price read from the UNREPAIRED panel files (S/small_*), not from the trade tables; plus stricter accounts: costs from the day before, whole shares, 0.25% of dollar volume instead of 1%, settled money only, settlement of the time (T+3, T+2)
python3 check2.py fills ERA     are the fills possible: auction kinds, prices present, first-minute range instead of the first print, largest trades, orders against dollar volume, two styles in one name
python3 check2.py jitter ERA [n]    n random neighbours, every setting of every style, the ceilings, the cap and the model seeds moved together      loeo = two eras choose the neighbour, the third scores
python3 check2.py seeds ERA     overnight models with seeds 3-5 (needs the predictions in scratch)      years = 2004 and 2014      screen ERA = the eras without debt ratios thinned like the design era
python3 check2.py trunc ERA DATE    the exact call alloc2.build on a panel in which everything after 15:30 of DATE is false (all names, tables of the overnight models rebuilt)
python3 check2.py boot          block bootstrap of the months      trials = count of logged variants"""
import os, sys, json, time; os.environ.setdefault('OMP_NUM_THREADS', '1'); HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore'); import lab as B, account2 as A2, alloc2 as L; N, SC, W_, V2, C, E, Q, P, X = L.N, L.SC, L.W_, L.V2, L.C, L.E, L.Q, L.P, L.X
OUT = f'{B.OUT}/sceptic'; os.makedirs(OUT, exist_ok=True); CK = 'o p0935 p1000 p1030 p1200 p1530 p1550 c'.split()
def log(part, e, rows): pd.DataFrame(rows).to_csv(f'{B.RES}/check2_{part}_{e}.csv', index=False)
# ------------------------------------------------ own cash account
def fee(D, t, j, kind, usd):
    """one side as a share of the order: half-spread by dollar volume x order kind + 0.5 x daily volatility x sqrt(order / dollar volume) + $0.015 a share, at least $1.89, + 15% VAT"""
    raw, adv, mc = float(D['raw_c'][t, j]), float(D['adv'][t, j]), float(D['mc'][t, j]); adv = max(adv if adv == adv else 1e5, 5e4); sd = float(D['_sd'][t, j]); sd = sd if sd == sd else .03
    bp = 1.5 if adv >= 1e9 else 3 if adv >= 1e8 and mc >= 1e10 else 5 if adv >= 1e8 else 10; low = next(b for a, b in ((2e7, 0), (1e7, 12), (5e6, 15), (3e6, 20), (2e6, 27), (0, 35)) if adv >= a); h = max(max(bp, low) / 1e4, .005 / raw); h = max(h, .0075) if adv < 1e6 else h
    if D.get('tick_floor') is not None: h = max(h, float(D['tick_floor'][t]) / raw)
    r = h * dict(open=2, close=1, mid=1.5, stop=3, moo=1, moc=.5)[kind] + .5 * sd * (usd / adv) ** .5 + 1.15 * max(.015 * usd / raw, 1.89) / usd; return r if r == r else .01
def rawpx(D):
    """clock prices of the panel files before v1's print repairs"""
    p = f"{B.S}/{P.DIR[D['era']]}"; T = len(D['dates']); return {k: np.load(f'{p}/{k}.npy', mmap_mode='r')[:T] for k in CK}
def sim(D, tr, W, cap, band=.1, mult=1., part=.01, lagcost=False, settled_only=False, history=False, whole=False, px=None, drop=(), start=None, end=None, cash0=5e4, maxpart=None):
    """settled_only: a purchase may only use settled money. history: settlement as it was (T+3 to 2017-09-04, T+2 to 2024-05-27, then T+1), purchases with settled money only"""
    d = D['dates']; a = d.searchsorted(pd.Timestamp(start or X.WIN[D['era']][0])); b = d.searchsorted(pd.Timestamp(end or X.WIN[D['era']][1]), 'right'); T = len(d); last = np.asarray(D['lastidx']).astype(int); hc = np.asarray(D['haircut'], float); names = list(tr); M = px or {k: D[k] for k in CK}; adv = D['adv']; cl = D['c']; R = D['raw_c']
    if '_sd' not in D: D['_sd'] = pd.DataFrame(np.log(np.asarray(D['c'], float) / np.asarray(D['pc'], float))).rolling(20, min_periods=10).std().values
    lagd = lambda t: 1 if not history or d[t] >= pd.Timestamp('2024-05-28') else 2 if d[t] >= pd.Timestamp('2017-09-05') else 3; todo = {}; stat = dict(looked=0, din=0, dout=0, worst=0., miss=0)
    for i, n in enumerate(names):
        for r in tr[n].itertuples(index=False):
            if a <= r.t_in < b and r.j not in drop: todo.setdefault((int(r.t_in), int(r.s_in)), []).append((i, -float(r.score), r))
    lots = [(cash0, a, a * 8)]; book = []; eq0 = cash0; eq = []; done = []; F = lambda t, j, k, u: mult * fee(D, max(t - lagcost, 0), j, k, max(u, 1.))
    def spend(x, now, t, same):
        nonlocal lots; z = sorted((q for q in lots if q[2] <= now and (q[1] <= t or not (same or settled_only or history))), key=lambda q: -q[1]); rest = [q for q in lots if not (q[2] <= now and (q[1] <= t or not (same or settled_only or history)))]
        for v, s, f in z: u = min(v, x); x -= u; rest += [(v - u, s, f)] if v - u > 1e-9 else []
        assert x < 1e-6, 'money that is not there'; lots = rest
    for t in range(a, b):
        for s in range(8):
            now = t * 8 + s; keep = []
            for p in book:
                if (p['to'], p['so']) != (t, s): keep.append(p); continue
                g = p['sh'] * p['xo']; g *= 1 - F(min(t, last[p['j']], T - 1), p['j'], p['ko'], g); lots.append((g, t + lagd(t), now + 1)); done.append((names[p['i']], p['j'], p['t'], t, p['c'], g))
            book = keep
            for i, _, r in sorted(todo.get((t, s), ()), key=lambda z: z[:2]):
                j, same = int(r.j), r.t_out == t; free = sum(q[0] for q in lots if q[2] <= now and (q[1] <= t or not (same or settled_only or history))); lim = float(W.values[t, i]) * eq0
                if lim < 500 or any(p['i'] == i and p['j'] == j for p in book): continue
                want = min(r.w * lim, cap * eq0, part * float(adv[t - 1, j])); use = min(want, 1.001 * lim - sum(p['sh'] * p['m'] for p in book if p['i'] == i), free / 1.01, cap * eq0 - sum(p['sh'] * p['m'] for p in book if p['j'] == j))
                if maxpart and r.k_out == 'moo': use = min(use, maxpart * float(adv[t - 1, j]))
                if not (use >= 500 and use >= .25 * want): continue
                pi, k = float(M[CK[s]][t, j]), min(int(r.t_out), T - 1); po = float(cl[last[j], j]) * (1 - hc[j]) if r.t_out > last[j] else float(M[CK[int(r.s_out)]][k, j]); stat['looked'] += 1; stat['miss'] += not (pi == pi and po == po); f = lambda u, v: abs(np.log(u / v)) if u == u and v == v else 0.; stat['din'] += f(pi, r.px_in) > 1e-4; stat['dout'] += f(po, r.px_out) > 1e-4; stat['worst'] = max(stat['worst'], f(pi, r.px_in), f(po, r.px_out)); pi, po = pi if pi == pi else r.px_in, po if po == po else r.px_out
                if whole: q = float(R[t - 1, j]); use = np.floor(use / q) * q
                if use < 500: continue
                c = use * (1 + F(t, j, r.k_in, use))
                if c > free: use *= .999 * free / c; c = use * (1 + F(t, j, r.k_in, use))
                spend(c, now, t, same); book.append(dict(i=i, j=j, sh=use / pi, m=pi, t=t, to=int(r.t_out), so=int(r.s_out), xo=po, ko=r.k_out, c=c))
        for p in book: q = float(cl[t, p['j']]); p['m'] = q if q == q else p['m']
        eq0 = sum(q[0] for q in lots) + sum(p['sh'] * p['m'] for p in book); eq.append(eq0)
    r = pd.Series(eq, d[a:b]); r = r / r.shift().fillna(cash0) - 1; return dict(r=r, s=A2.stats(r, cash0), tr=pd.DataFrame(done, columns='sleeve j t_in t_out paid got'.split()), stat=stat)
def short(s): return dict(month=float(s['month']), geo=float(s['month_geo']), DD=float(s['DD']), sharpe=float(s['sharpe']), end=int(s['end']))
def do_sim(e):
    D = B.load(e); raw = rawpx(D); rows = []
    for v in L.VERSIONS:
        p = L.build(D, v); W = p['weights'].reindex(D['dates']).fillna(0.); g = p['args']
        for tag, k in {'as handed over': {}, 'costs x 2': dict(mult=2.), 'unrepaired prices': dict(px=raw), 'costs of the evening before': dict(lagcost=True), 'whole shares': dict(whole=True), 'at most 0.25% of dollar volume': dict(part=.0025), 'opening auction sale at most 0.25% of dollar volume': dict(maxpart=.0025), 'purchases with settled money only (T+1)': dict(settled_only=True), 'settlement of the time, settled money only': dict(history=True)}.items():
            if v != 'main' and tag not in ('as handed over', 'costs x 2', 'purchases with settled money only (T+1)'): continue
            q = sim(D, p['trades'], W, g['cap'], **k); m = L.run(D, v, mult=k.get('mult', 1.))['s'] if set(k) <= {'mult'} else None; rows.append(dict(version=v, variant=tag, **short(q['s']), account2=float(m['month']) if m else np.nan, n=len(q['tr']), **q['stat'])); print(e, rows[-1], flush=True)
    log('sim', e, rows)
# ------------------------------------------------ fills
def first(D, tr):
    """{(row, name): high, low, last of the 09:30 minute, split-adjusted} for the sales at the open of night and core, from the monthly minute files, matched by the day's own raw close, open, high and low"""
    k = pd.concat([v[(v.s_out == 0) & (v.t_out < len(D['dates']))][['t_out', 'j']] for n, v in tr.items() if n in ('night', 'core')]).drop_duplicates(); t, j = k.t_out.values.astype(int), k.j.values.astype(int); at = lambda q: np.asarray(D[q])[t, j].astype(float); x = pd.DataFrame(dict(t=t, j=j, day=D['dates'][t], raw=at('raw_c'), o=at('o') / at('c'), h=at('h') / at('c'), l=at('l') / at('c'), c=at('c'))); O = {}
    for m, g in x.groupby(x.day.dt.strftime('%Y-%m')):
        f = f'{B.OUT}/exec/mb/{m}.parquet'
        if not os.path.exists(f): continue
        q = pd.read_parquet(f, columns=['d', 'o', 'h', 'l', 'c', 'h0', 'l0', 'c0']); q['d'] = pd.to_datetime(q.d); q = {d: z for d, z in q[q.d.isin(g.day)].groupby('d')}
        for r in g.itertuples():
            z = q.get(r.day)
            if z is None: continue
            z = z[(np.abs(z.c / r.raw - 1) < 1e-4 + .006 / r.raw) & (np.abs(z.o / z.c - r.o) < 2e-3) & (np.abs(z.h / z.c - r.h) < 2e-3) & (np.abs(z.l / z.c - r.l) < 2e-3)]
            if len(z): z = z.iloc[0]; O[r.t, r.j] = tuple(float(z[u]) * r.c / float(z.c) for u in ('h0', 'l0', 'c0'))
    print('first minute found for', len(O), 'of', len(x)); return O
def do_fills(e):
    D = B.load(e); p = L.build(D, 'main'); q = L.run(D, 'main'); x = q['tr']; d = D['dates']; adv = np.asarray(D['adv']); raw = rawpx(D); rows = []; key = {(n, int(r.t_in), int(r.j)): r for n, z in p['trades'].items() for r in z.itertuples(index=False)}; k = [key[n, int(t), int(j)] for n, t, j in zip(x.sleeve, x.t_in, x.j)]; x = x.assign(s_in=[r.s_in for r in k], s_out=[r.s_out for r in k], k_in=[r.k_in for r in k], k_out=[r.k_out for r in k], xo=[r.t_out for r in k])
    print(e, 'orders by style, clock and kind'); print(x.groupby(['sleeve', 's_in', 'k_in', 's_out', 'k_out']).size().to_string()); bad = x[(x.k_out == 'moo') & ((x.s_out != 0) | (adv[np.minimum(x.xo, len(d)) - 1, x.j] < 1e8))]; print('opening auction sales of names under $100M:', len(bad)); print('order / dollar volume, percentiles 50 90 99 100:', np.round(1e4 * np.percentile(x.cost / adv[x.t_in - 1, x.j], [50, 90, 99, 100]), 1), 'bp; of opening auction sales', np.round(1e4 * np.percentile((x.cost / adv[x.t_in - 1, x.j])[x.k_out == 'moo'], [50, 90, 99, 100]), 1))
    o = x.sort_values('t_in'); both = 0
    for j, g in o.groupby('j'): both += sum(((g.t_in < r.t_out) & (g.t_out > r.t_in) & (g.sleeve != r.sleeve)).any() for r in g.itertuples())
    print('trades that overlap a trade of another style in the same name', both, 'of', len(x)); z = x.assign(net=x.net, day=d[x.t_in], tk=D['meta'].ticker.values[x.j]).sort_values('net'); c = ['sleeve', 'day', 'tk', 'px_in', 'px_out', 'net', 'pnl']; print(pd.concat([z[c].head(8), z[c].tail(20)]).to_string()); print('share of the profit from trades above +15%:', round(float(x.pnl[x.net > .15].sum() / x.pnl.sum()), 2), 'n', int((x.net > .15).sum()))
    f = f"{E.CL}{D['era']}"; tr = p['trades']; W = p['weights'].reindex(D['dates']).fillna(0.)
    def put(fn, tag, styles=('night', 'core')):
        t2 = {n: v.copy() for n, v in tr.items()}
        for n in styles:
            if n in t2: v = t2[n]; m = ((v.s_out == 0) & (v.t_out < len(d))).values; t, j = v.t_out.values[m].astype(int), v.j.values[m].astype(int); w = fn(t, j); g = np.isfinite(w); y = v.px_out.values.astype(float).copy(); y[np.where(m)[0][g]] = w[g]; v['px_out'] = y
        for m in (1., 2.): s = A2.run(D, t2, p['weights'], **{**p['args'], 'mult': m})['s']; rows.append(dict(variant=tag, mult=m, **short(s))); print(e, rows[-1], flush=True)
    put(lambda t, j: np.full(len(t), np.nan), 'as handed over'); M1 = first(D, tr); h0, l0, c0 = [(lambda k: lambda t, j: np.array([M1.get((int(a), int(b)), (np.nan,) * 3)[k] for a, b in zip(t, j)]))(k) for k in range(3)]
    put(lambda t, j: (h0(t, j) + l0(t, j)) / 2, 'sale at the open = middle of the first minute'); put(c0, 'sale at the open = last trade of the first minute'); put(lambda t, j: .5 * l0(t, j) + .25 * h0(t, j) + .25 * c0(t, j), 'sale at the open = between the middle and the low of the first minute')
    if os.path.exists(y := f'{B.OUT}/exec/yh_{e}.parquet'): y = pd.read_parquet(y, columns=['t', 'j', 'yo', 'f', 'e', 'o']); y = y[y.e.abs() < .005]; Y = dict(zip(zip(y.t, y.j), y.yo * y.f)); put(lambda t, j: np.array([Y.get((int(a), int(b)), np.nan) for a, b in zip(t, j)]), 'sale at the open = official opening price (Yahoo) where known'); t, j = tr['night'].t_out.values, tr['night'].j.values; r = np.array([Y.get((int(a), int(b)), np.nan) for a, b in zip(t, j)]) / tr['night'].px_out.values - 1; print('official open against the panel, night sales: known', round(float(np.isfinite(r).mean()), 2), 'mean bp', round(1e4 * float(np.nanmean(np.clip(r, -.05, .05))), 2), 'share off by more than 20 bp', round(float((np.abs(r[np.isfinite(r)]) > .002).mean()), 3))
    log('fills', e, rows)
# ------------------------------------------------ neighbours
BASE = dict(sc_mk=-.02, sc_up=.015, sc_n=5, sc_adv=1e8, b_q=.7, b_n=2, b_lo=.05, b_adv=1e7, s_pre=.09, s_opn=.08, s_hi=.9, s_adv=1e7, s_K=4, s_hold=40, s_trail=8., s_w0=.33, c_N=12, c_keep=40, c_lo=2e7, c_nm=200, c_band=.03, c_top=100, c_day=4, n_K=3, n_a=1.25, n_x=-.25, n_lo=2e7, n_pow=1., w_scalp=.5, w_burst=.25, w_swing=.4, w_core=.2, cap=.5)
def draw(g, w=.3):
    q = dict(BASE); u = lambda: float(g.uniform(1 - w, 1 + w))
    for k in ('sc_mk', 'sc_up', 'sc_adv', 'b_lo', 'b_adv', 's_pre', 's_adv', 's_trail', 's_w0', 'c_lo', 'c_band', 'n_lo', 'w_scalp', 'w_burst', 'w_swing', 'w_core'): q[k] = BASE[k] * u()
    q.update(sc_n=int(g.integers(4, 7)), b_q=float(g.uniform(.6, .8)), b_n=int(g.integers(1, 4)), s_opn=q['s_pre'] * 8 / 9, s_hi=float(g.uniform(.85, .95)), s_K=int(g.integers(3, 6)), s_hold=int(g.integers(28, 53)), c_N=int(g.integers(9, 16)), c_keep=int(g.integers(30, 51)), c_nm=int(g.integers(150, 251)), c_top=int(g.integers(70, 131)), c_day=int(g.integers(2, 5)), n_K=int(g.integers(2, 5)), n_a=float(g.uniform(1., 1.6)), n_x=float(g.uniform(-.5, 0)), n_pow=float(g.uniform(.5, 1.5)), cap=float(g.uniform(.35, .6))); return q
def preds(D, seeds=(0, 1, 2), kinds=('tree', 'wave')):
    """mean prediction of the overnight models. seeds: one tuple for both kinds or (seeds of the trees, seeds of the waves)"""
    e = D['era']; sd = seeds if isinstance(seeds[0], tuple) else (seeds,) * 2; f = lambda k, s: np.load(f'{N.W}/{e}_P_{k}{s}.npy' if s < 3 else f'{OUT}/ts/{e}_P_{k}{s}.npy'); return np.mean([np.mean([f(k, s) for s in sd[('tree', 'wave').index(k)]], 0) for k in kinds], 0)
def have(e, k): return [s for s in range(6) if s < 3 or os.path.exists(f'{OUT}/ts/{e}_P_{k}{s}.npy')]
def make(D, q, p=None):
    """alloc2.sleeves with other settings"""
    S = L.strict(D); h = L.mask(D); sc = [SC.panic(S, mk=q['sc_mk'], n=q['sc_n'], adv=q['sc_adv']), SC.rally(S, mk=q['sc_up'], n=q['sc_n'], adv=q['sc_adv'])]; sc = pd.concat([x for x in sc if len(x)], ignore_index=True).sort_values(['t_in', 's_in'], kind='stable').reset_index(drop=True); fs = V2.GHP if L.volume(D) else V2.GH; cal = V2.calendar(S); bu = V2.NONE.copy()
    if cal: a = V2.signals(S, fs, lo=q['b_lo'], adv=q['b_adv']); bu = V2.fast(S, a[a.u >= q['b_q']].assign(score=lambda x: x.u), out='n1530', nmax=q['b_n'], entry='p0935'); [S.pop(k) for k in list(S) if k.startswith('_sig_')]
    sw = E.auction(S, W_.swing(S, pre=q['s_pre'], opn=q['s_opn'], hi=q['s_hi'], adv=q['s_adv'], K=q['s_K'], hold=q['s_hold'], trail=q['s_trail'], w0=q['s_w0']), 'swing', hold=q['s_hold']); co = C.book(S, px='p1550', N=q['c_N'], keep=q['c_keep'], lo=q['c_lo'], nm=q['c_nm'], band=q['c_band'], top=q['c_top'], day=q['c_day']); ni = N.night(D, K=q['n_K'], a=q['n_a'], x=q['n_x'], lo=q['n_lo'], power=q['n_pow'], screen=False, veto=None if h is None else ~h, p=p)
    return dict(scalp=E.auction(S, sc, 'scalp'), burst=bu, swing=sw, core=co, night=ni)
def acc(D, tr, q, **k): n = [x for x in L.ORDER if len(tr[x])]; W = pd.DataFrame({x: q.get('w_' + x, 1.) for x in n}, index=D['dates']); return A2.run(D, {x: tr[x] for x in n}, W, **{**dict(reserve=0., topup=('core',), band=.1, cap=q['cap']), **k})
def tests(D, tr, q, full=True):
    b = acc(D, tr, q); r = dict(month=b['s']['month'], DD=b['s']['DD'], sharpe=b['s']['sharpe'], n=len(b['tr']), x2=acc(D, tr, q, mult=2.)['s']['month'])
    if full: r['later'] = acc(D, L.later(D, tr), q)['s']['month']; r['no5'] = acc(D, tr, q, drop=b['tr'].groupby('j').pnl.sum().nlargest(5).index)['s']['month']
    return {k: float(v) for k, v in r.items()}
def do_jitter(e, n=60):
    D = B.load(e); rows = []; hv = {k: have(e, k) for k in ('tree', 'wave')}; print(e, 'seeds available', hv)
    for i in range(int(n) + 1):
        g = np.random.default_rng(1000 + i); q = dict(BASE) if i == 0 else draw(g); s = ((0, 1, 2),) * 2 if i == 0 else tuple(tuple(int(z) for z in g.choice(hv[k], 3 if len(hv[k]) > 3 else 2, replace=False)) for k in ('tree', 'wave')); rows.append(dict(i=i, **tests(D, make(D, q, preds(D, s)), q), seeds=str(s), **q)); print(e, i, {k: rows[-1][k] for k in ('month', 'x2', 'later', 'no5', 'DD', 'sharpe')}, flush=True)
        if i % 10 == 0: log('jitter', e, rows)
    log('jitter', e, rows); x = pd.DataFrame(rows)[['month', 'x2', 'later', 'no5', 'DD', 'sharpe']]; print(x.iloc[1:].describe(percentiles=[.05, .25, .5, .75, .95]).round(2).to_string()); print('rank of the base among the neighbours', {c: round(float((x[c][1:] >= x[c][0]).mean()), 2) for c in x})
def do_loeo():
    R = {e: pd.read_csv(f'{B.RES}/check2_jitter_{e}.csv').set_index('i') for e in B.OPEN}; rows = []; i = sorted(set.intersection(*(set(r.index) for r in R.values()))); S = {e: np.log(((R[e].month + R[e].x2) / 2).clip(lower=.05)).loc[i] for e in R}
    for o in R: k = sum(S[e] for e in R if e != o); b = k.nlargest(5).index; rows.append(dict(held_out=o, base=R[o].month[0], chosen=int(b[0]), chosen_month=R[o].month[b[0]], chosen_x2=R[o].x2[b[0]], best5_month=round(R[o].month[b].mean(), 2), best5_x2=round(R[o].x2[b].mean(), 2), median_month=R[o].month[i].median(), rank_corr=round(float(k.corr(S[o], method='spearman')), 2)))
    print(pd.DataFrame(rows).to_string()); log('loeo', 'all', rows)
def do_seeds(e):
    D = B.load(e); rows = []
    for tag, s, k in (('seeds 0-2 (handed over)', (0, 1, 2), ('tree', 'wave')), ('seeds 3-5', (3, 4, 5), ('tree', 'wave')), ('all six', range(6), ('tree', 'wave')), ('trees 3-5 only', (3, 4, 5), ('tree',)), ('waves 3-5 only', (3, 4, 5), ('wave',))) + tuple((f'one seed {i}', (i,), ('tree', 'wave')) for i in range(6)): rows.append(dict(variant=tag, **tests(D, make(D, BASE, preds(D, s, k)), BASE))); print(e, rows[-1], flush=True)
    log('seeds', e, rows)
def do_years():
    """2004 (old panel, overnight models of 2003 alone) and 2014 (models of 2003-2013): never used for a choice"""
    rows = []
    for e, y in (('design', 2014), ('old', 2004)):
        w = X.WIN[e]; X.WIN[e] = (f'{y}-01-01', f'{y}-12-31'); D = B.load(e); W0 = N.W; N.W = f'{OUT}/th'; tr = make(D, BASE, preds(D))
        for v, (c, cap) in L.VERSIONS.items(): q = {**BASE, **{f'w_{k}': z for k, z in c.items()}, 'cap': cap}; q['w_night'] = c['night']; rows.append(dict(year=y, version=v, **tests(D, tr, q))); print(rows[-1], flush=True)
        for n in tr:
            z = tr[n]
            if len(z) and ((z.t_in >= D['dates'].searchsorted(pd.Timestamp(X.WIN[e][0]))) & (z.t_in < D['dates'].searchsorted(pd.Timestamp(X.WIN[e][1])))).any(): s = B.alone(D, z)['s']; rows.append(dict(year=y, version=f'only {n}', month=float(s['month']), DD=float(s['DD']), n=len(z), x2=float(B.alone(D, z, mult=2.)['s']['month']))); print(rows[-1], flush=True)
        a = D['dates'].searchsorted(pd.Timestamp(f'{y}-01-01')); s = pd.Series(np.asarray(D['SPY'], float), D['dates'])[a - 1:].pct_change()[1:]; s = s[s.index.year == y]; print(y, 'SPY average month', round(100 * float(B.months(s.fillna(0)).mean()), 2)); N.W = W0; X.WIN[e] = w
    log('years', 'all', rows)
def do_screen(e, n=12):
    """nineties and old carry no debt / cash ratios: remove whole companies at random, three years at a time, until as many stock-days are missing as the ratios take away in design (one third)"""
    D = B.load(e); h = L.mask(D); rows = []; T, M = h.shape; y = (D['dates'].year.values - D['dates'].year.values[0]) // 3; p = preds(D)
    for i in range(int(n)):
        g = np.random.default_rng(i); keep = g.random((y.max() + 1, M)) > (0 if i == 0 else 1 / 3); Q0 = Q.mask; hh = h & keep[y]; Q.mask = lambda e_: hh; D.pop('_a2s', None); D.pop('_a2t', None)
        try: rows.append(dict(i=i, **tests(D, make(D, BASE, p), BASE)))
        finally: Q.mask = Q0
        print(e, rows[-1], flush=True)
    D.pop('_a2s', None); log('screen', e, rows); print(pd.DataFrame(rows[1:]).mean().round(2).to_dict())
def do_misc(e):
    """what single assumptions are worth: the results calendar read one evening ahead, each style, dearer auctions, the hand list of 2026, one name a night less, models of the own past (nineties)"""
    D = B.load(e); S = L.strict(D); h = L.mask(D); tr = make(D, BASE); rows = []
    def add(tag, t, q=BASE, **k): rows.append(dict(variant=tag, **tests(D, t, q, **k))); print(e, rows[-1], flush=True)
    add('as handed over', tr); nk = dict(K=3, screen=False, veto=None if h is None else ~h)
    if V2.calendar(S): x = N.night(D, skip=False, **nk); y = {(a, b) for a, b in zip(tr['night'].t_in, tr['night'].j)}; z = x[[(a, b) not in y for a, b in zip(x.t_in, x.j)]]; print('   nights skipped for results of that evening or the next morning', len(z), 'mean gross bp', round(1e4 * float((z.px_out / z.px_in - 1).mean()), 1)); add('nights with results traded too (their dates are read from the releases themselves)', {**tr, 'night': x})
    for n in tr:
        if len(tr[n]): add(f'without {n}', {**tr, n: tr[n][:0]}); add(f'only {n}, at its ceiling', {k: v if k == n else v[:0] for k, v in tr.items()})
    k = dict(B.AUC); B.AUC.update(moo=2., moc=1.); add('auctions cost a full market order (2 / 1 half-spreads)', tr); B.AUC.update(k)
    if e == 'nineties': add('overnight models of the own past only', {**tr, 'night': N.night(D, p=N.predict(D, 'own'), **nk)})
    if e == 'design':
        f0 = Q.hand_ciks; Q.hand_ciks = lambda: (set(), set())
        try: h2 = Q.make(*Q.inputs(e), e)
        finally: Q.hand_ciks = f0
        m0 = Q.mask; Q.mask = lambda z: h2; D.pop('_a2s'); [D.pop(z, None) for z in ('_a2t',)]
        try: add('screen without the hand list of 2026', make(D, BASE))
        finally: Q.mask = m0; D.pop('_a2s')
    log('misc', e, rows)
# ------------------------------------------------ look-ahead: the exact call on a false future
def do_trunc(e, day, seed=11):
    """everything after 15:30 of `day` is false for every name (day's own 15:50, close, high, low, volumes, screens; every later row; index funds; releases); the nine screens of the evening too. Compared: all orders of alloc2.build up to that evening, fills already made, sales before it; plus the feature table of the overnight models"""
    import screen as Q_; D = B.load(e); d = D['dates']; c = int(d.searchsorted(pd.Timestamp(day))); g = np.random.default_rng(seed); T = len(d); n = 'cut' + e; NOW = 'o pc pre_c pre_v p0935 p1000 p1030 p1200 p1530'.split(); G = {}; real = L.build(D, 'main')['trades']; q0 = N.table(e); a = {k: np.asarray(q0[k]) for k in ('t', 'j')}; m0 = a['t'] < c; path = np.exp(np.cumsum(g.normal(0, .05, (T - c, len(D['meta']))), 0))                  # one false path per name, so that v1's repair of contradicting prints finds nothing to repair
    for k, v in D.items():
        if not isinstance(k, str) or k[0] == '_': continue
        if getattr(v, 'ndim', 0) == 2 and k != 'meta':
            b = np.array(v); s = c + 1 if k in NOW else c
            for t in range(s, T): b[t] = g.permutation(b[t]) if b.dtype == bool else (b[t] * path[t - c - (k == 'pc')]).astype(b.dtype) if k in P.PX or k == 'raw_c' else (b[t] * np.exp(.5 * g.standard_normal(b.shape[1]))).astype(b.dtype)
            v = b
        elif k in ('SPY', 'QQQ', 'SPUS') and v is not None: v = v.copy().astype(float); v.iloc[c:] *= np.exp(np.cumsum(g.normal(0, .05, T - c)))
        G[k] = v
    if D.get('ann'): z = pd.read_parquet(D['ann']); f = pd.to_datetime(z.fts); h = z.tm.astype(str).str.split(':', expand=True); mi = h[0].astype(float) * 60 + h[1].astype(float); w = (f > d[min(c + 1, T - 1)]).values; z = z.copy(); z.loc[w, 'cik'] = g.permutation(z.cik.values[w]); G['ann'] = f'{OUT}/ann_{n}.parquet'; z.to_parquet(G['ann'])
    G['era'] = n; P._C[n] = X._C[n, False] = G; X.WIN[n] = X.WIN[e]; mk = np.array(L.mask(D)); mk[c:] = g.permuted(mk[c:], axis=1); N.YEARS[n] = N.YEARS.get(e, (0, 0)); W0, w30, mw = N.W, E.W30, N.M.W; root = f'{OUT}/{n}'; [os.makedirs(f'{root}/{k}', exist_ok=True) for k in 'txm']; N.W, E.W30, N.M.W = f'{root}/t', f'{root}/x', f'{root}/m'; Q0 = Q.mask; Q.mask = lambda q: mk if q == e else Q0(q); G['mask_era'] = e; V2_p = V2.prior; V2.prior = lambda S: V2_p({**S, 'era': e})
    try:
        q1 = N.table(n, G); m1 = q1['t'] < c; assert np.array_equal(a['t'][m0], q1['t'][m1]) and np.array_equal(a['j'][m0], q1['j'][m1]), 'rows'; dz = float((np.asarray(q0['Z'])[m0] != np.asarray(q1['Z'])[m1]).mean()); df = float(np.nanmax(np.abs(np.asarray(q0['F'])[m0] - np.asarray(q1['F'])[m1]))); dg = float(np.nanmax(np.abs(q0['G'][:c] - q1['G'][:c]))); late = float((np.asarray(q0['Z'])[a['t'] == c][:1000] != np.asarray(q1['Z'])[q1['t'] == c][:1000]).mean()) if (q1['t'] == c).sum() >= 1000 else np.nan; print(e, day, 'overnight table: changed cells before the cut', dz, 'levels', df, 'market', dg, '| after the cut', round(late, 2), flush=True)
        p0 = np.mean([np.load(f'{W0}/{e}_P_{k}{s}.npy') for k in ('tree', 'wave') for s in (0, 1, 2)], 0); p1 = np.full(len(q1['t']), np.nan, 'f4'); p1[m1] = p0[m0]; pa = N.predict; N.predict = lambda D_, view='all', **k: p1
        try: fake = L.build(G, 'main')['trades']
        finally: N.predict = pa
    finally: N.W, E.W30, N.M.W, Q.mask, V2.prior = W0, w30, mw, Q0, V2_p
    bad = 0
    for s in real:
        x, y = [u[s][u[s].t_in <= c].reset_index(drop=True) for u in (real, fake)]; col = ['t_in', 's_in', 'j', 'k_in', 'score', 'w']; ok = len(x) == len(y) and all(np.allclose(x[k].astype(float), y[k].astype(float), rtol=1e-5, atol=1e-5) if k != 'k_in' else list(x[k]) == list(y[k]) for k in col)
        if ok: f = ((x.t_in < c) | (x.s_in <= 5)).values; u_ = (x.px_in / y.px_in).astype(float); same = [round(float((np.abs(u_[f] - 1) > 1e-4).sum())), 0]; f = (x.t_out < c).values; v_ = (x.px_out / y.px_out).astype(float); same[1] = int((np.abs(v_[f] / u_[f] - 1) > 1e-4).sum()); print('   fills whose level moved (v1 repairs rescale a history when a later print is false)', same[0], '| returns of closed trades that moved', same[1]); same[1] and print(pd.concat([x[f], y[f][['t_out', 's_out', 'px_in', 'px_out', 'k_out']].add_suffix('_false')], axis=1)[(np.abs(v_[f] / u_[f] - 1) > 1e-4).values].tail(6).to_string()); ok &= same[1] == 0 and np.array_equal(x.t_out[f], y.t_out[f]) and (s == 'core' or same[0] == 0)
        if not ok and len(x) == len(y): m = np.any([~np.isclose(x[k].astype(float), y[k].astype(float), rtol=1e-5) if k != 'k_in' else (x[k] != y[k]).values for k in col], 0); print('   differences in', int(m.sum()), 'orders, first day', d[int(x.t_in[m].min())].date() if m.any() else None, 'names equal', bool((x.j == y.j).all())); print(x[m].tail(3).to_string()); print(y[m].tail(3).to_string())
        bad += not ok; print('  ', e, day, s, 'orders up to the cut', len(x), 'on the day', int((x.t_in == c).sum()), 'same' if ok else f'CHANGED {len(x)} {len(y)}', '| later orders', int((real[s].t_in > c).sum()), 'of which also in the false panel', len(set(zip(real[s].t_in[real[s].t_in > c], real[s].j[real[s].t_in > c])) & set(zip(fake[s].t_in[fake[s].t_in > c], fake[s].j[fake[s].t_in > c]))), flush=True)
    import shutil; shutil.rmtree(root); D.get('ann') and os.remove(G['ann']); print(e, day, 'PASSED' if not bad else 'FAILED'); return bad
# ------------------------------------------------ luck
def do_boot(n=10000):
    r = pd.concat([pd.read_parquet(f'{B.RES}/lock2_open_daily.parquet')[f'{e}|main|base'].dropna() for e in B.OPEN]); m = {e: 100 * B.months(pd.read_parquet(f'{B.RES}/lock2_open_daily.parquet')[f'{e}|main|base'].dropna()).values for e in B.OPEN}; g = np.random.default_rng(0)
    for tag, x in {**m, 'old + design': np.r_[m['old'], m['design']]}.items():
        k = 63; o = [np.concatenate([x[(s + np.arange(6)) % len(x)] for s in g.integers(0, len(x), k // 6 + 1)])[:k].mean() for _ in range(n)]; print(tag, 'mean', round(x.mean(), 2), '| average of 63 months (2021-01..2026-03) drawn in blocks of six: 5 / 50 / 95%', np.round(np.percentile(o, [5, 50, 95]), 2), 'share >= 10%:', float((np.array(o) >= 10).mean()))
def do_trials():
    t = 0
    for f in sorted(os.listdir(B.RES)):
        if f.endswith('.csv') and not f.startswith(('check2', 'lock2', 'events2_prior', 'screen_broker')): k = len(pd.read_csv(f'{B.RES}/{f}', on_bad_lines='skip')); t += k; print(f, k)
    print('all rows', t)
if __name__ == '__main__': globals()['do_' + sys.argv[1]](*sys.argv[2:])
