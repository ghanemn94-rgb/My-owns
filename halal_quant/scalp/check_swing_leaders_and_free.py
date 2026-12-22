"""Independent re-code (sceptic) of group swing_leaders_and_free, from the exact_rule texts only. 2015-2020 design data only.
stages: feat (minute features per stock-day, cached) | trig (W6 minute triggers) | run (books, stress tests)."""
import sys, os, gc, numpy as np, pandas as pd, numba as nb
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import lib, intra as I
W = '/tmp/claude-0/s/634671056335/scratchpad/work/chkslf_'; YRS = range(2015, 2021); nan = np.nan

@nb.njit(cache=True)
def good_mask(X, r, ok, m1, scramble_after=-1):
    """causal bad-print rule: a bar whose high or low is >20% from the last accepted close is ignored; if the NEXT bar's close is within 5% of the odd bar's close the new level is accepted from that next bar on. First bar of the day is accepted."""
    lg = np.nan; pend = np.nan
    for m in range(0, m1 + 1):
        ok[m] = False
        if np.isnan(X[r, m, 0]): continue
        h, l, c = X[r, m, 1], X[r, m, 2], X[r, m, 3]
        if np.isnan(lg): ok[m] = True; lg = c; continue
        if abs(h / lg - 1) > .2 or abs(l / lg - 1) > .2:
            if not np.isnan(pend) and abs(c / pend - 1) < .05: ok[m] = True; lg = c; pend = np.nan
            else: pend = c
            continue
        ok[m] = True; lg = c; pend = np.nan

@nb.njit(cache=True, parallel=False)
def feats(X, rows, mS):
    """per stock-day: first open, last close / high / low / cum volume / last bar through bar mS, then first print at or after mS+2 (open, minute) and the one after it, last close of the day, day low and high (good bars)"""
    n = len(rows); A = np.full((n, 13), np.nan); ok = np.zeros(390, np.bool_)
    for i in range(n):
        r = rows[i]; good_mask(X, r, ok, 389); v = 0.; hi = -1.; lo = 1e18
        for m in range(390):
            if not ok[m]: continue
            o, h, l, c, q = X[r, m, 0], X[r, m, 1], X[r, m, 2], X[r, m, 3], X[r, m, 4]
            if np.isnan(A[i, 0]): A[i, 0] = o
            hi = max(hi, h); lo = min(lo, l)
            if m <= mS: v += q; A[i, 1] = c; A[i, 2] = hi; A[i, 3] = lo; A[i, 4] = v; A[i, 5] = m
            if m == mS - 5 or (m < mS - 5): A[i, 12] = c
            if m >= mS + 2:
                if np.isnan(A[i, 6]): A[i, 6] = o; A[i, 7] = m
                elif np.isnan(A[i, 8]): A[i, 8] = o; A[i, 9] = m
            A[i, 10] = c; A[i, 11] = lo
    return A

@nb.njit(cache=True)
def w6_trig(X, r, E, rng, first_only, shift):
    """5-minute reclaim trigger. returns signal bar, entry bar, entry price, stop, then intraday stop result (bar, price) or (-1,nan), last close; E = three EMAs in raw units"""
    ok = np.zeros(390, np.bool_); good_mask(X, r, ok, 389); fo = np.nan; S = np.nan; lo = 1e18; pv = 0.; vv = 0.; last = np.nan
    for m in range(0, 240):
        if ok[m]:
            o, h, l, c, q = X[r, m, 0], X[r, m, 1], X[r, m, 2], X[r, m, 3], X[r, m, 4]
            if np.isnan(fo):
                fo = o
                for k in range(3):
                    if E[k] < fo and (np.isnan(S) or E[k] > S): S = E[k]
                if np.isnan(S): return -1, -1, np.nan, np.nan, -1, np.nan, np.nan, fo
            lo = min(lo, l); pv += (h + l + c) / 3 * q; vv += q; last = c
        if m >= 9 and m % 5 == 4 and not np.isnan(last) and vv > 0 and lo < S and last > S and last > pv / vv:
            e = -1; left = shift
            for k in range(m + 1, 390):
                if ok[k]:
                    if left == 0: e = k; break
                    left -= 1
            if e < 0: return -1, -1, np.nan, np.nan, -1, np.nan, np.nan, fo
            p = X[r, e, 0]; st = lo - .01
            if (p - st) / p > min(.03, rng / 2) or p <= st:
                if first_only: return -1, -1, np.nan, np.nan, -1, np.nan, np.nan, fo
                continue
            for k in range(e, 390):
                if ok[k]:
                    if X[r, k, 2] <= st: return m, e, p, st, k, (min(p, st) if k == e else min(X[r, k, 0], st)), np.nan, fo
                    last = X[r, k, 3]
            return m, e, p, st, -1, np.nan, last, fo
    return -1, -1, np.nan, np.nan, -1, np.nan, np.nan, fo

def daily(D):
    c, h, l = D['c'], D['h'], D['l']; f = pd.DataFrame(c).ffill(limit=5); ema = {n: f.ewm(span=n, adjust=False, min_periods=n).mean().values for n in (9, 21, 50)}
    mom6 = lib.rank(lib.ret(c, 126), D['liq']); rng = pd.DataFrame(h / l - 1).rolling(20, min_periods=15).mean().values; s50 = lib.sma(c, 50)
    hh = lib.rmax(h, 10); ago = pd.DataFrame(h).rolling(10, min_periods=7).apply(lambda a: len(a) - 1 - (len(a) - 1 - np.nanargmax(a[::-1])), raw=True, engine='cython').values
    e = D['elig']; br = np.where(e.sum(1) > 0, (e & (c > s50)).sum(1) / np.maximum((e & ~np.isnan(s50)).sum(1), 1), nan)
    return dict(ema=ema, mom6=mom6, rng=rng, s50=s50, hh=hh, ago=ago, br=br)

def setup_w6(D, Q, floor=.05):
    c, l, a = D['c'], D['l'], D['atr']; E = Q['ema']; near = np.zeros(c.shape, bool)
    for n in (9, 21, 50): near |= np.abs(l - E[n]) <= .5 * a
    return D['elig'] & (Q['rng'] >= floor) & (Q['mom6'] >= .8) & (E[9] > E[21]) & (E[21] > E[50]) & (c <= .97 * Q['hh']) & (Q['ago'] >= 3) & (Q['ago'] <= 7) & near

def stage_feat():
    D = lib.load(design=True)
    for y in YRS:
        if os.path.exists(f'{W}f{y}.parquet'): continue
        Y = I.year(y, D); rows = np.where(Y.el)[0]; X = np.asarray(Y.X); A = feats(X, rows, 378); A2 = feats(X, rows, 377)[:, 1]
        F = pd.DataFrame(A, columns=['fo', 'x', 'hi', 'lo', 'v', 'mx', 'pe', 'me', 'pe2', 'me2', 'last', 'dlo', 'x5']); F['x377'] = A2; F['t'] = Y.t[rows]; F['j'] = Y.j[rows]; F['row'] = rows; F.to_parquet(f'{W}f{y}.parquet'); print(y, len(F), F.isna().mean().round(4).to_dict(), flush=True); del X, Y; gc.collect()

def stage_trig():
    D = lib.load(design=True); Q = daily(D); S = {fl: setup_w6(D, Q, fl) for fl in (.05, .04)}; out = []; fr = D['raw_c'] / D['c']
    for y in YRS:
        Y = I.year(y, D); X = np.asarray(Y.X)
        for fl in S:
            q = np.where(S[fl][Y.t - 1, Y.j] & (Y.j >= 0))[0]
            for fo in (True, False):
                for sh in (0, 1, 5):
                    for r in q:
                        t, j = Y.t[r], Y.j[r]; E = np.array([Q['ema'][n][t - 1, j] for n in (9, 21, 50)]) * fr[t, j]; z = w6_trig(X, r, E, Q['rng'][t - 1, j], fo, sh)
                        if z[1] >= 0: out.append((fl, fo, sh, y, t, j, r) + tuple(z))
        print(y, len(out), flush=True); del X, Y; gc.collect()
    pd.DataFrame(out, columns=['floor', 'first', 'shift', 'y', 't', 'j', 'row', 'ms', 'me', 'pe', 'stop', 'mx', 'px', 'last', 'fo']).to_parquet(W + 'trig.parquet')

# ---------- candidate orders ----------
def cands(D, Q, F, when='x', ent='pe', em='me'):
    """GAP and LEAD candidate orders from features through bar 378 (when='x') or 377; best 15 a day of each"""
    t, j = F.t.values, F.j.values; fr = (D['raw_c'] / D['c'])[t, j]; g = lambda a: a[t - 1, j]; F = F.copy(); F['f'] = fr; pc = D['pc'][t, j] * fr; atr = g(D['atr']) * fr; v50 = g(lib.sma(D['v'], 50)) / fr; F['atrp'] = atr / pc; F['adv'] = g(D['adv']); F['mc'] = g(D['mc']); F['pc'] = pc
    c = pd.DataFrame(D['c']).ffill(limit=5).values; c126 = np.full(len(F), nan); ok = t >= 126; c126[ok] = c[t[ok] - 126, j[ok]]; x = F[when].values / fr; F['mom'] = x / c126 - 1; F['gap'] = F.fo / pc - 1; F['ahalf'] = F.groupby('t').atrp.rank(pct=True); s50 = g(Q['s50'])
    gp = F[(F.gap >= .05) & (F.v >= 2 * v50) & (F[when] > F.fo) & ((F[when] - F.lo) / (F.hi - F.lo) >= .5) & F[ent].notna()].copy(); gp['score'] = gp.gap / gp.atrp; gp['rule'] = 'GAP'
    ld = F[(x > s50) & (F.ahalf > .5) & F.mom.notna() & F[ent].notna()].copy(); ld['score'] = ld.mom; ld['rule'] = 'LEAD'; o = []
    for q in (gp, ld): q = q.sort_values(['t', 'score'], ascending=[True, False]); q = q[q.groupby('t').cumcount() < 15]; o.append(pd.DataFrame(dict(t=q.t, j=q.j, m=q[em], p=q[ent] / q.f, praw=q[ent], score=q.score, rule=q.rule, adv=q.adv, mc=q.mc, stop=nan, sm=-1, sp=nan, play=False)))
    return o
def w6_orders(D, Q, G, floor=.05, first=True, shift=0, regime=True):
    G = G[(G.floor == floor) & (G['first'] == first) & (G['shift'] == shift)]; t, j = G.t.values, G.j.values; fr = (D['raw_c'] / D['c'])[t, j]; pc = D['pc'][t, j] * fr
    o = pd.DataFrame(dict(t=t, j=j, m=G.me.values, p=G.pe.values / fr, praw=G.pe.values, score=Q['mom6'][t - 1, j], rule='W6', adv=D['adv'][t - 1, j], mc=D['mc'][t - 1, j], stop=G.stop.values / fr, sm=G.mx.values, sp=G.px.values / fr, play=(np.abs(G.fo.values / pc - 1) >= .04)))
    return o[Q['br'][t - 1] > .5] if regime else o

# ---------- one cash account ----------
def account(D, Q, O, size, cap={}, hold=20, exit_ma={}, level='base', mult=1., t0=None, t1=None, ban=(), comm=None, sortkey=('t', 'm', 'score'), maxhold={}, minfrac=.25, drop=0., seed=0, cash0=5e4):
    """size[rule] = ('w', weight) or ('risk', risk, max weight). exit_ma[rule] = ema array -> sell next open after a close below; otherwise closing print of session hold"""
    d = D['dates']; t0 = d.searchsorted(pd.Timestamp('2015-01-01')) if t0 is None else t0; t1 = len(d) if t1 is None else t1; O = O[(O.t >= t0) & (O.t < t1) & ~O.j.isin(ban)]
    if drop: O = O[np.random.default_rng(seed).random(len(O)) >= drop]
    O = O.sort_values(list(sortkey), ascending=[True, True, False]); by = {t: list(g.itertuples(index=False)) for t, g in O.groupby('t')}; o_, h_, l_, c_ = D['o'], D['h'], D['l'], D['c']; fr = D['raw_c'] / D['c']; ff = pd.DataFrame(fr).ffill().values
    cash = eqp = cash0; P = {}; eq = np.full(t1, nan); dep = np.zeros(t1); TR = []; lo_cash = 1e18; gross = 0.
    def cost(praw, adv, mc, m, order, notl, play=False): return float(I.side_cost(praw, adv, mc, m, order, 'base' if level == 'gross' else level, notl, play)) * (0 if level == 'gross' else mult)
    def close(j, t, px, order, m, why):
        nonlocal new
        q = P.pop(j); c = cost(px * ff[t, j], D['adv'][t - 1, j], D['mc'][t - 1, j], m, order, q['n']); g = q['sh'] * px * (1 - c); new += g; TR.append((q['t'], t, j, q['rule'], q['p'], px, q['c'], g, why, q['m'], m, q['praw']))
    for t in range(t0, t1):
        new = 0.; settled = cash; heldtoday = set(P)
        for j in list(P):                                            # start of day: averages exits at the open, delistings
            q = P[j]
            if t > D['lastidx'][j]: px = q['last'] * (1 - D['haircut'][j]); q2 = P.pop(j); new += q2['sh'] * px; TR.append((q2['t'], t, j, q2['rule'], q2['p'], px, q2['c'], q2['sh'] * px, 9, q2['m'], 0, q2['praw'])); continue
            if q['pend'] and not np.isnan(o_[t, j]): close(j, t, o_[t, j], 'open', 5, 3)
        for r in by.get(t, ()):
            if r.j in P or r.j in heldtoday: continue
            sz = size[r.rule]; notl_w = sz[1] if sz[0] == 'w' else min(sz[1] / ((r.p - r.stop) / r.p), sz[2]); want = notl_w * eqp
            if settled < minfrac * want: continue                       # no cash: cannot pass the 25% rule whatever the cost
            n = 1e4 if sz[0] == 'w' else max(notl_w * 5e4, 500.); n = comm or n; c = cost(r.praw, r.adv, r.mc, r.m, 'market', n, r.play); room = 1e18
            if r.rule in cap: room = cap[r.rule] * eqp - sum(q['sh'] * q['last'] for q in P.values() if q['rule'] == r.rule)
            amt = min(want, settled / (1 + c), .01 * r.adv, room)
            if amt < minfrac * want: continue
            settled -= amt * (1 + c); lo_cash = min(lo_cash, settled); P[r.j] = dict(t=t, p=r.p, praw=r.praw, sh=amt / r.p, c=amt * (1 + c), stop=r.stop, rule=r.rule, last=r.p, pend=False, n=n, m=r.m)
            if r.sm >= 0: close(r.j, t, r.sp, 'stop', r.sm, 1)
        for j in list(P):
            q = P[j]; cl = c_[t, j]
            if q['t'] < t and not np.isnan(cl):
                if q['stop'] == q['stop'] and l_[t, j] <= q['stop']: gapd = o_[t, j] <= q['stop']; close(j, t, min(o_[t, j], q['stop']), 'stop', 5 if gapd else 60, 1); continue
            if not np.isnan(cl): q['last'] = cl
            if q['rule'] in exit_ma: q['pend'] = bool(cl < exit_ma[q['rule']][t, j])
            elif t - q['t'] >= hold and not np.isnan(cl): close(j, t, cl, 'close', 389, 4)
        cash = settled + new; v = sum(q['sh'] * q['last'] for q in P.values()); eqp = cash + v; eq[t] = eqp; dep[t] = v / eqp
    for j in list(P): q = P[j]; TR.append((q['t'], t1 - 1, j, q['rule'], q['p'], q['last'], q['c'], q['sh'] * q['last'], 8, q['m'], 389, q['praw']))
    r = pd.Series(eq[t0:t1], d[t0:t1]).pct_change(); r.iloc[0] = eq[t0] / cash0 - 1; T = pd.DataFrame(TR, columns=['t', 'tx', 'j', 'rule', 'p', 'px', 'cost', 'proc', 'why', 'm', 'mx', 'praw']); T['tk'] = D['meta'].ticker.values[T.j.astype(int)]; T['pnl'] = T.proc - T.cost; T['gross'] = T.px / T.p - 1; T['net'] = T.proc / T.cost - 1
    e = (1 + r).cumprod(); L = np.log1p(r); s = dict(day=100 * (np.exp(L.mean()) - 1), CAGR=100 * (np.exp(252 * L.mean()) - 1), DD=100 * (e / e.cummax() - 1).min(), n=len(T), win=100 * (T.net > 0).mean(), gbp=1e4 * T.gross.mean(), nbp=1e4 * T.net.mean(), dep=dep[t0:t1].mean(), min_cash=lo_cash, ex20=100 * (np.exp(L[L.index.year < 2020].mean()) - 1), exFA=100 * (np.exp(L[(L.index < '2020-02-01') | (L.index > '2020-04-30')].mean()) - 1), yr={y: round(100 * (np.exp(g.sum()) - 1), 1) for y, g in L.groupby(L.index.year)}); return r, T, s
def show(k, s): print(f"{k:44s} day {s['day']:.4f} CAGR {s['CAGR']:.1f} DD {s['DD']:.1f} n {s['n']} win {s['win']:.0f} g {s['gbp']:.0f} n {s['nbp']:.0f} dep {s['dep']:.2f} exFA {s['exFA']:.4f} ex20 {s['ex20']:.4f} {s['yr']}", flush=True)
STACK = dict(size={'W6': ('risk', .01, .34), 'GAP': ('w', .2), 'LEAD': ('w', .2)}, cap={'GAP': .35, 'LEAD': .35})

def load_all():
    D = lib.load(design=True); Q = daily(D); F = pd.concat([pd.read_parquet(f'{W}f{y}.parquet') for y in YRS], ignore_index=True); G = pd.read_parquet(W + 'trig.parquet'); return D, Q, F, G
def stage_run():
    D, Q, F, G = load_all(); gp, ld = cands(D, Q, F); w = w6_orders(D, Q, G); print('orders', len(gp), len(ld), len(w))
    for lv in ('base', 'opt', 'gross'):
        show('STACK ' + lv, account(D, Q, pd.concat([w, gp, ld]), level=lv, **STACK)[2])
        show('W6 EMA21 .5% ' + lv, account(D, Q, w, size={'W6': ('risk', .005, .25)}, exit_ma={'W6': Q['ema'][21]}, level=lv)[2])
        show('W6 EMA21 1% ' + lv, account(D, Q, w, size={'W6': ('risk', .01, .34)}, exit_ma={'W6': Q['ema'][21]}, level=lv)[2])
        show('W6 h20 1% ' + lv, account(D, Q, w, size={'W6': ('risk', .01, .34)}, level=lv)[2])
        show('GAP K3 ' + lv, account(D, Q, gp, size={'GAP': ('w', 1 / 3)}, level=lv, comm=5e4 / 3)[2])
        show('GAP K5 ' + lv, account(D, Q, gp, size={'GAP': ('w', 1 / 5)}, level=lv)[2])
        show('LEAD K5 ' + lv, account(D, Q, ld, size={'LEAD': ('w', 1 / 5)}, level=lv)[2])
    r, T, s = account(D, Q, pd.concat([w, gp, ld]), **STACK); T.to_parquet(W + 'stackT.parquet'); T2 = account(D, Q, w, size={'W6': ('risk', .005, .25)}, exit_ma={'W6': Q['ema'][21]})[1]; T2.to_parquet(W + 'w6T.parquet')
    w1 = w6_orders(D, Q, G, first=False); show('W6 .5% keep trying after skip', account(D, Q, w1, size={'W6': ('risk', .005, .25)}, exit_ma={'W6': Q['ema'][21]})[2]); show('STACK keep trying', account(D, Q, pd.concat([w1, gp, ld]), **STACK)[2])

def stage_cmp():
    """trade-by-trade comparison with the author's book (his module is imported read-only: its csv writer is switched off)"""
    sys.path.insert(0, HERE + '/scalp'); import swing_leaders_and_free as A; A.flush = lambda *a, **k: None; md5 = pd.util.hash_pandas_object(pd.read_csv(A.OUT)).sum()
    D, Q, F, G = load_all(); gp, ld = cands(D, Q, F); w = w6_orders(D, Q, G); P = A.pieces(D); P['W6'] = None; ZX = A.w6_trig(D); A._COL = []; A.w6_cell(D, ZX, 'EMA21', 'breadth>50%', .05, 0); P['W6'] = A._COL[0]; A._COL = None
    f380 = lambda o: o.assign(m=np.where(o.rule == 'W6', o.m, 380)); O = pd.concat([w, gp, ld])
    mine = {'STACK': account(D, Q, O, **STACK), 'STACK, sort minute 380 for all': account(D, Q, f380(O), **STACK), 'LEAD20': account(D, Q, ld, size={'LEAD': ('w', .2)}), 'LEAD20, sort minute 380': account(D, Q, f380(ld), size={'LEAD': ('w', .2)}), 'GAP20 K5': account(D, Q, gp, size={'GAP': ('w', .2)}), 'W6': account(D, Q, w, size={'W6': ('risk', .005, .25)}, exit_ma={'W6': Q['ema'][21]}), 'W6h20 1%': account(D, Q, w, size={'W6': ('risk', .01, .34)})}
    his = {'STACK': [(k, c) for k, c in A.BEST], 'LEAD20': [('LEAD20', 10.)], 'GAP20 K5': [('GAP20', 10.)], 'W6': [('W6', 10.)], 'W6h20 1%': [('W6h20_5%', 10.)]}
    for k, (r, T, s) in mine.items():
        sp = his[k.split(',')[0]]; B = A.mbook(D, pd.concat([P[q]('base').assign(rid=i) for i, (q, _) in enumerate(sp)]), capx=[c for _, c in sp]); H = B['G']; a = {(x, y): (p, q, z) for x, y, p, q, z in zip(T.t, T.j, T.p, T.px, T.tx)}; b = {(int(x), int(y)): (p, q, int(z)) for x, y, p, q, z in zip(H.t_in, H.j, H.p_in, H.p2, H.t2)}; c = set(a) & set(b); show(k + ' (mine)', s); dp = np.array([abs(a[q][0] / b[q][0] - 1) for q in c]); dx = np.array([abs(a[q][1] / b[q][1] - 1) for q in c]); print(f"   his {B['s']['day_net']:.4f} n {len(b)} | mine n {len(a)} | same (day,stock) {len(c)} | entry price differs {(dp > 1e-6).sum()} exit price differs {(dx > 1e-6).sum()} exit day differs {sum(a[q][2] != b[q][2] for q in c)} | corr of daily returns {np.corrcoef(r.values, B['r'].values)[0, 1]:.4f}", flush=True)
    for nm, mineO, h in (('W6 orders', w, P['W6']('base')), ('GAP', gp, P['GAP20']('base')), ('LEAD', ld, P['LEAD20']('base'))): a = set(zip(mineO.t, mineO.j)); b = set(zip(h.t_in.astype(int), h.j.astype(int))); print(nm, 'candidates mine', len(a), 'his', len(b), 'both', len(a & b))
    assert md5 == pd.util.hash_pandas_object(pd.read_csv(A.OUT)).sum()

@nb.njit(cache=True)
def _nullw6(X, rows, m0, dist, n):
    """buy row at the first good bar >= m0 (open), stop dist below; intraday walk. returns m, p, stop, exit bar, exit price"""
    A = np.full((n, 5), np.nan); ok = np.zeros(390, np.bool_)
    for i in range(n):
        r = rows[i]
        if r < 0: continue
        good_mask(X, r, ok, 389); e = -1
        for k in range(m0[i], 390):
            if ok[k]: e = k; break
        if e < 0: continue
        p = X[r, e, 0]; st = p * (1 - dist[i]); A[i, 0] = e; A[i, 1] = p; A[i, 2] = st; A[i, 3] = -1
        for k in range(e, 390):
            if ok[k] and X[r, k, 2] <= st: A[i, 3] = k; A[i, 4] = min(p, st) if k == e else min(X[r, k, 0], st); break
    return A
def stage_nullw6(ND=60):
    D, Q, F, G = load_all(); w = w6_orders(D, Q, G); fr = D['raw_c'] / D['c']; E = Q['ema']; el = D['elig'] & (Q['rng'] >= .05); pools = dict(vol5=el, leader5=el & (Q['mom6'] >= .8) & (E[9] > E[21]) & (E[21] > E[50])); rng = np.random.default_rng(1); out = []
    for y in YRS:
        Y = I.year(y, D); X = np.asarray(Y.X); q = w[D['dates'][w.t].year == y]; ro = {}
        for r in range(len(Y.t)): ro.setdefault(Y.t[r], []).append(r)
        for nm, pl in pools.items():
            for k in range(ND):
                R = np.full(len(q), -1)
                for i, (t, j) in enumerate(zip(q.t, q.j)):
                    c = [r for r in ro[t] if pl[t - 1, Y.j[r]] and Y.j[r] != j]
                    if c: R[i] = rng.choice(c)
                di = 1 - (q.stop / q.p).values; A = _nullw6(X, R, q.m.values.astype('int64'), di, len(q)); g = ~np.isnan(A[:, 0]); rr = R[g]; t, j = Y.t[rr], Y.j[rr]; f = fr[t, j]; A = A[g]
                out.append(pd.DataFrame(dict(pool=nm, k=k, t=t, j=j, m=A[:, 0].astype(int), p=A[:, 1] / f, praw=A[:, 1], score=q.score.values[g], rule='W6', adv=D['adv'][t - 1, j], mc=D['mc'][t - 1, j], stop=A[:, 2] / f, sm=A[:, 3].astype(int), sp=A[:, 4] / f, play=q.play.values[g])))
        print(y, flush=True); del X, Y; gc.collect()
    pd.concat(out).to_parquet(W + 'nullw6.parquet')

_G = {}
def _run(a): nm, O, kw = a; r, T, s = account(_G['D'], _G['Q'], O, **kw); return nm, s, r
def par(jobs, n=2):
    import multiprocessing as mp
    with mp.get_context('fork').Pool(n) as p: return p.map(_run, jobs, chunksize=1)
def rules(D, Q, F, G, **sh):
    gp, ld = cands(D, Q, F, **{k: v for k, v in sh.items() if k in ('when', 'ent', 'em')}); w = w6_orders(D, Q, G, shift=sh.get('wshift', 0)); e21 = {'W6': Q['ema'][21]}
    return dict(STACK=(pd.concat([w, gp, ld]), STACK), W6_half=(w, dict(size={'W6': ('risk', .005, .25)}, exit_ma=e21)), W6_1pct=(w, dict(size={'W6': ('risk', .01, .34)}, exit_ma=e21)), W6h20_1pct=(w, dict(size={'W6': ('risk', .01, .34)})), GAP_K3=(gp, dict(size={'GAP': ('w', 1 / 3)}, comm=5e4 / 3)), GAP_K5=(gp, dict(size={'GAP': ('w', .2)})), LEAD_K5=(ld, dict(size={'LEAD': ('w', .2)}))), gp, ld, w
def q3(x): return '5%% %.3f | median %.3f | mean %.3f | 95%% %.3f' % (np.percentile(x, 5), np.median(x), np.mean(x), np.percentile(x, 95))
def stage_stress():
    D, Q, F, G = load_all(); _G.update(D=D, Q=Q); d = D['dates']; t0 = d.searchsorted(pd.Timestamp('2015-01-01')); R, gp, ld, w = rules(D, Q, F, G); jobs = []
    for k, (O, kw) in R.items():
        jobs += [((k, 'base'), O, kw), ((k, 'opt'), O, dict(kw, level='opt')), ((k, 'x2'), O, dict(kw, mult=2.))]; jobs += [((k, 'start', i, lv), O, dict(kw, t0=t0 + i, level=lv)) for i in range(20) for lv in ('base', 'opt')]; jobs += [((k, 'drop', i), O, dict(kw, drop=.3, seed=i)) for i in range(40)]
    for nm, sh in (('signal one bar older, enter one print later', dict(when='x377', ent='pe2', em='me2', wshift=1)), ('W6 entry 5 bars later', dict(wshift=5))):
        for k, (O, kw) in rules(D, Q, F, G, **sh)[0].items(): jobs.append(((k, nm), O, kw))
    for c in (.25, .3, .4, .45, .5, 1.): jobs.append((('STACK', f'caps {c}'), R['STACK'][0], dict(STACK, cap={'GAP': c, 'LEAD': c})))
    for c in (.05, .1, .15, .2, .3, .35, .4, .5):
        for k in R: jobs.append(((k, f'skip-below {c}'), R[k][0], dict(R[k][1], minfrac=c)))
    res = par(jobs); base = {k[0]: r for k, s, r in res if k[1] == 'base'}; pd.to_pickle([(k, s, r) for k, s, r in res], W + 'stress.pkl')
    el = np.vstack([np.zeros((1, D['c'].shape[1]), bool), D['elig'][:-1]]); ew = pd.Series(np.nan_to_num(np.nanmean(np.where(el, D['c'] / D['pc'] - 1, np.nan), axis=1)), d); at = np.vstack([np.full((1, D['c'].shape[1]), nan), (D['atr'] / D['c'])[:-1]]); hv = pd.Series(np.nan_to_num(np.nanmean(np.where(el & (lib.rank(at, el) > .5), D['c'] / D['pc'] - 1, np.nan), axis=1)), d)
    for k in R:
        g = lambda f: [s['day'] for a, s, r in res if a[0] == k and f(a)]; print('=====', k)
        for a, s, r in res:
            if a[0] == k and len(a) == 2: show(' ' + a[1], s) if not a[1].startswith(('skip', 'caps')) else None
        print('  caps', {a[1]: round(s['day'], 3) for a, s, r in res if a[0] == k and a[1].startswith('caps')}, 'skip rule', {a[1][11:]: round(s['day'], 3) for a, s, r in res if a[0] == k and a[1].startswith('skip')})
        print('  start shift 0-19 base:', q3(g(lambda a: a[1] == 'start' and a[3] == 'base')), '\n  start shift 0-19 opt :', q3(g(lambda a: a[1] == 'start' and a[3] == 'opt')), '\n  30% missed base     :', q3(g(lambda a: a[1] == 'drop'))); e = [s['ex20'] for a, s, r in res if a[0] == k and a[1] == 'start' and a[3] == 'base']; print('  ex-2020 over start shifts:', q3(e))
        r = base[k]
        for bn, x in (('EW eligible', ew), ('EW eligible, ATR top half', hv)):
            for lab, q in (('all', r.index.year > 0), ('ex2020', r.index.year < 2020)): b = x.reindex(r.index)[q].values; y = r[q].values; X = np.c_[np.ones(len(b)), b]; c = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X @ c; se = np.sqrt(np.linalg.inv(X.T @ X)[0, 0] * (e ** 2).sum() / (len(y) - 2)); print(f'  vs {bn} {lab}: bench {100*np.expm1(np.log1p(b).mean()):.3f} beta {c[1]:.2f} alpha {100*c[0]:.3f} t {c[0]/se:.1f}')
        L = np.log1p(r); print('  without 5 best days %.4f, 10 best days %.4f; best month share of log growth: %s' % (100 * np.expm1(L.drop(L.nlargest(5).index).mean()), 100 * np.expm1(L.drop(L.nlargest(10).index).mean()), (L.groupby(L.index.to_period('M')).sum().nlargest(5) / L.sum()).round(2).to_dict()), flush=True)
    jobs = []
    for k in R:
        T = account(D, Q, R[k][0], **R[k][1])[1]; T['ret'] = T.pnl / T.cost; e = (1 + base[k]).cumprod() * 5e4; e0 = e.shift().fillna(5e4).values; T['c'] = T.pnl / e0[T.t.values - t0]; top = T.groupby('tk').c.sum().nlargest(10); buy = T.groupby('t').cost.sum(); print(k, 'max bought in a day / equity %.3f' % (buy.values / e0[buy.index.values - t0]).max(), 'same-day trades >15%:', int(((T.t == T.tx) & (T.gross > .15)).sum()), '| contribution top5 stocks', top.head(5).round(2).to_dict(), 'of', round(T.c.sum(), 2)); js = T.groupby('j').c.sum().nlargest(10).index.tolist(); jobs += [((k, f'ban top {n}'), R[k][0], dict(R[k][1], ban=js[:n])) for n in (1, 3, 5, 10)]
        if k in ('STACK', 'W6_half'): print(T.sort_values('gross', ascending=False).head(20).assign(d=lambda q: d[q.t].date, dx=lambda q: d[q.tx].date)[['tk', 'rule', 'd', 'dx', 'p', 'px', 'gross', 'c', 'why']].round(3).to_string())
        # fills inside the day's official range
        lo, hi = D['l'][T.t, T.j], D['h'][T.t, T.j]; print('   entries outside the daily low-high by >0.5%:', int(((T.p < lo * .995) | (T.p > hi * 1.005)).sum()), 'of', len(T))
    for a, s, r in par(jobs): show(' '.join(a), s)
def stage_null(ND=60):
    D, Q, F, G = load_all(); _G.update(D=D, Q=Q); R, gp, ld, w = rules(D, Q, F, G); N = pd.read_parquet(W + 'nullw6.parquet'); rng = np.random.default_rng(2); jobs = []; F['fr'] = (D['raw_c'] / D['c'])[F.t, F.j]; F['adv'] = D['adv'][F.t - 1, F.j]; F['mc'] = D['mc'][F.t - 1, F.j]; F['atrp'] = D['atr'][F.t - 1, F.j] / D['pc'][F.t, F.j]; F['ah'] = F.groupby('t').atrp.rank(pct=True); F['up'] = F.x / F.fr > Q['s50'][F.t - 1, F.j]; B = F[F.pe.notna()]
    def rnd(pool, n, rule):   # n per day random names at 15:50
        q = pool.assign(score=rng.random(len(pool))).sort_values(['t', 'score']); q = q[q.groupby('t').cumcount() < (n if np.isscalar(n) else n.reindex(q.t).fillna(0).values)]; return pd.DataFrame(dict(t=q.t, j=q.j, m=q.me, p=q.pe / q.fr, praw=q.pe, score=q.score, rule=rule, adv=q.adv, mc=q.mc, stop=nan, sm=-1, sp=nan, play=False))
    ng = gp.groupby('t').size(); e21 = {'W6': Q['ema'][21]}
    for k in range(ND):
        gr = rnd(B[B.ah > .5], ng, 'GAP'); gu = rnd(B[(B.ah > .5) & B.up], ng, 'GAP'); lr = rnd(B, 15, 'LEAD'); lu = rnd(B[(B.ah > .5) & B.up], 15, 'LEAD'); wn = {p: N[(N.pool == p) & (N.k == k)].drop(columns=['pool', 'k']) for p in ('vol5', 'leader5')}
        jobs += [(('LEAD_K5', 'random eligible'), lr, R['LEAD_K5'][1]), (('LEAD_K5', 'random from same pool (above SMA50, ATR top half)'), lu, R['LEAD_K5'][1]), (('GAP_K3', 'random ATR-top-half names on the same days'), gr, R['GAP_K3'][1]), (('GAP_K5', 'random ATR-top-half names on the same days'), gr, R['GAP_K5'][1])]
        for p in wn: jobs += [(('W6h20_1pct', f'random {p}, same minute and stop %'), wn[p], R['W6h20_1pct'][1]), (('W6_half', f'random {p}, same minute and stop %'), wn[p], R['W6_half'][1]), (('W6_1pct', f'random {p}, same minute and stop %'), wn[p], R['W6_1pct'][1])]
        jobs += [(('STACK', 'random: W6 vol5 + GAP rand + LEAD same pool'), pd.concat([wn['vol5'], gr, lu]), STACK), (('STACK', 'random: W6 leader5 + GAP rand + LEAD same pool'), pd.concat([wn['leader5'], gr, lu]), STACK), (('STACK', 'real W6, random GAP and LEAD'), pd.concat([w, gr, lu]), STACK), (('STACK', 'random W6 leader5, real GAP+LEAD'), pd.concat([wn['leader5'], gp, ld]), STACK)]
    res = par(jobs); pd.to_pickle(res, W + 'null.pkl'); base = {k: account(D, Q, O, **kw)[2] for k, (O, kw) in R.items()}; Z = {}
    for a, s, r in res: Z.setdefault(a, []).append((s['day'], s['ex20']))
    for a, v in sorted(Z.items()): v = np.array(v); b = base[a[0]]; print(f"{a[0]:11s} {a[1]:56s} null {q3(v[:, 0])} | real {b['day']:.3f}, share of nulls >= real {np.mean(v[:, 0] >= b['day']):.2f} || ex2020 null median {np.median(v[:, 1]):.3f} real {b['ex20']:.3f} share {np.mean(v[:, 1] >= b['ex20']):.2f}", flush=True)

if __name__ == '__main__':
    for a in sys.argv[1:]: globals()['stage_' + a]()
