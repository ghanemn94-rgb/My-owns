"""INDEPENDENT CHECK of the hybrid (written from the rules in words, not from account.run / s_alloc.weights, which are only called to be compared with).
simulate(D, trades, W, ...)   the cash account as a list of cash lots: every lot has a day on which it is settled and the first (day, slot) at which it may be spent. A same-day round trip can only take settled lots, a purchase held overnight takes unsettled lots first.
        Prices are NOT taken from the trades: entry and exit are looked up in the panel at the clock slot of the trade, vanished names get last close x (1 - haircut); differences to the trade table are counted.
        strict=True: costs use the volume and volatility of the day BEFORE the order, the reserve uses today's weights only and money from a 15:50 sale cannot pay for a closing-auction order of the same day.
universal(R, days)            Cover's portfolio over all 210 splits, recomputed from the words in s_alloc.
events(D)                     own table of results releases; swing, burst, gapday (scalp and part 1 of day), night, mldays, momentum, longterm re-derive the sleeves' trades from the written rules (the two machine-learning sleeves from their cached predictions)
later(...)                    the same trades filled one clock step later      draw(...) random joint neighbour of a sleeve      boot(...) block bootstrap
python3 check_hybrid.py account | sleeves | later | years | luck | trunc      own account against account.run; trades against s_*.py; one step later, costs x2, without the five best names; 2004 and 2014; allocator against equal weights; panel physically cut
Results and variants: results/hybrid/check.csv"""
import os, sys; os.environ.setdefault('OMP_NUM_THREADS', '1'); HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import itertools, pickle, numpy as np, pandas as pd, panel as P; X = P.X; S = X.K.S; OUT = f'{S}/work/hyb_check'; os.makedirs(OUT, exist_ok=True)
CK = 'o p0935 p1000 p1030 p1200 p1530 p1550 c'.split(); SAME = {'scalp', 'day'}; ORDER = ['scalp', 'day', 'swing', 'burst', 'night', 'momentum', 'long']
# ------------------------------------------------ costs, written again from the text of account.py / intra.py / kit.py
def fee(D, t, j, kind, usd, level='base'):
    """one side, fraction of the order"""
    px, adv, mc = float(D['raw_c'][t, j]), float(D['adv'][t, j]), float(D['mc'][t, j]); vol = float(volatility(D)[t, j]); vol = .03 if vol != vol else vol; adv = max(1e5 if adv != adv else adv, 5e4); b = level == 'base'
    bp = (1.5, 3., 5., 10.) if b else (.7, 1., 2.5, 5.); h = bp[0] if adv >= 1e9 else bp[1] if adv >= 1e8 and mc >= 1e10 else bp[2] if adv >= 1e8 else bp[3]; small = 0 if adv >= 2e7 else 12 if adv >= 1e7 else 15 if adv >= 5e6 else 20 if adv >= 3e6 else 27 if adv >= 2e6 else 35
    h = max(h, small * (1 if b else .5)) / 1e4; h = max(h, (.005 if b else .0018) / px); h = max(h, .0075 if b else .004) if adv < 1e6 else h
    k = (dict(open=2., close=1., mid=1.5, stop=3.) if b else dict(open=1.5, close=.7, mid=1., stop=1.5))[kind]; sh = usd / px; com = max(.015 * sh, 1.89) * 1.15 if b else max(.005 * sh, 1.)
    r = h * k + (.5 if b else .25) * vol * np.sqrt(usd / adv) + com / usd; return r if r == r else .01
def volatility(D):
    if '_cv' not in D: c, p = np.asarray(D['c'], float), np.asarray(D['pc'], float); D['_cv'] = pd.DataFrame(np.log(c / p)).rolling(20, min_periods=10).std().values
    return D['_cv']
# ------------------------------------------------ the account
def look(D, k, t, j): return float(D[k][t, j])
def simulate(D, trades, W, start=None, end=None, cap=.5, idle=1., reserve=1., level='base', mult=1., part=.01, cash0=5e4, band=.05, strict=False, own_px=True, drop=(), log=False):
    d = D['dates']; a = d.searchsorted(pd.Timestamp(start or X.WIN[D['era']][0])); b = d.searchsorted(pd.Timestamp(end or X.WIN[D['era']][1]), 'right'); names = [n for n in trades if len(trades[n])]; W = W.reindex(columns=names).fillna(0.); L = np.asarray(D['lastidx']).astype(int); hc = np.asarray(D['haircut'], float); cl = D['c']; adv = D['adv']; drop = set(drop); assert float(W.sum(axis=1).max()) <= 1 + 1e-9 and float(W.min().min()) >= 0
    book = {}; diff = dict(px_in=0, px_out=0, n=0, worst=0.)
    for n in names:
        x = trades[n]; x = x[(x.t_in >= a) & (x.t_in < b)]
        for r in x.sort_values('score', ascending=False, kind='stable').itertuples(): (book.setdefault((int(r.t_in), int(r.s_in)), []).append((n, r)) if int(r.j) not in drop else None)
    lots = [[cash0, a, (a, 0)]]; pos = []; equity = cash0; curve = []; expo = []; done = []; flow = []; last = {n: 0. for n in names}
    def cost(t, j, kind, usd): q = min(t - 1 if strict else t, L[j]); return mult * fee(D, q, j, kind, max(usd, 1.), level)
    def money(t, s, settled): return sum(q[0] for q in lots if q[2] <= (t, s) and (q[1] <= t or not settled) and not (strict and s == 7 and q[2] == (t, 7)))
    def pay(x, t, s, settled):
        use = [q for q in lots if q[2] <= (t, s) and (q[1] <= t or not settled) and not (strict and s == 7 and q[2] == (t, 7))]; use.sort(key=lambda q: -q[1])                                 # unsettled lots first
        for q in use: y = min(q[0], x); q[0] -= y; x -= y
        assert x < 1e-6, 'a dollar was spent that is not there'
    def sale(p, t, s, px, kind, f=1.): usd = p['sh'] * f * px; got = usd * (1 - cost(min(t, L[p['j']], len(d) - 1), p['j'], kind, usd)); lots.append([got, t + 1, (t, s + 1) if s < 7 else (t + 1, 0)]); done.append((p['n'], p['j'], p['t'], t, p['paid'] * f, got)); flow.append((t, s, p['n'], got)); p['sh'] *= 1 - f; p['paid'] *= 1 - f
    for t in range(a, b):
        E0 = equity; w = W.loc[d[t]]; hold = reserve * sum(w[n] for n in names if n in SAME); lots = [q for q in lots if q[0] > 1e-9]
        for s in range(8):
            for p in [p for p in pos if p['out'] == (t, s)]: sale(p, t, s, p['px_out'], p['kind']); pos.remove(p)
            if s == 1:
                for n in names:
                    if n in SAME or abs(w[n] - last[n]) <= band: continue
                    last[n] = w[n]; mine = [p for p in pos if p['n'] == n and p['out'][0] > t]; v = sum(p['sh'] * p['mark'] for p in mine)
                    if v > 1.02 * w[n] * E0 and v > 0:
                        for p in mine:
                            q = look(D, 'p0935', t, p['j']); q = q if q == q else look(D, 'o', t, p['j']); f = 1 - w[n] * E0 / v
                            if q == q and p['sh'] * q * f >= 500: sale(p, t, s, q, 'open', f)
                pos = [p for p in pos if p['sh'] > 1e-9]
            for n, r in sorted(book.get((t, s), ()), key=lambda z: names.index(z[0])):
                j = int(r.j); same = r.t_out == t; free = money(t, s, same); B = w[n] * E0
                if n == 'night' and idle: B = min(max(B, B + idle * max(0., free - hold * E0 - B)), E0)
                if n == 'night': free -= hold * E0
                if B < 500 or any(p['n'] == n and p['j'] == j for p in pos): continue
                want = min(r.w * B, cap * E0, part * float(adv[t - 1, j])); usd = min(want, 1.001 * B - sum(p['sh'] * p['mark'] for p in pos if p['n'] == n), free / 1.01, cap * E0 - sum(p['sh'] * p['mark'] for p in pos if p['j'] == j))
                if not usd >= max(500., .25 * want): continue
                pi, po = float(r.px_in), float(r.px_out)
                if own_px:
                    k = min(int(r.t_out), len(d) - 1); qi = look(D, CK[int(r.s_in)], t, j); dead = r.t_out > L[j]; qo = look(D, 'c', L[j], j) * (1 - hc[j]) if dead else look(D, CK[int(r.s_out)], k, j); diff['n'] += 1; diff['px_in'] += not abs(qi / pi - 1) < 1e-4; diff['px_out'] += not abs(qo / po - 1) < 1e-4; diff['worst'] = max(diff['worst'], abs(np.log(qo / po)) if qo == qo else 9.); pi = qi if qi == qi else pi; po = qo if qo == qo else po
                c = usd * (1 + cost(t, j, r.k_in, usd))
                if c > free: usd *= .999 * free / c; c = usd * (1 + cost(t, j, r.k_in, usd))
                pay(c, t, s, same); flow.append((t, s, n, -c)); pos.append(dict(n=n, j=j, sh=usd / pi, mark=pi, t=t, out=(int(r.t_out), int(r.s_out)), px_out=po, kind=r.k_out, paid=c))
        for p in pos: q = float(cl[t, p['j']]); p['mark'] = q if q == q else p['mark']
        v = {n: sum(p['sh'] * p['mark'] for p in pos if p['n'] == n) for n in names}; equity = sum(q[0] for q in lots) + sum(v.values()); curve.append(equity); expo.append(v)
    eq = pd.Series(curve, d[a:b]); r = eq / eq.shift().fillna(cash0) - 1; tr = pd.DataFrame(done, columns='sleeve j t_in t_out paid got'.split()); return dict(eq=eq, r=r, ex=pd.DataFrame(expo, d[a:b]).div(eq, axis=0), tr=tr, diff=diff, flow=pd.DataFrame(flow, columns='t s sleeve usd'.split()), s=summary(r))
def summary(r):
    m = (1 + r).groupby([r.index.year, r.index.month]).prod() - 1; e = (1 + r).cumprod(); return dict(day=round(100 * np.expm1(np.log1p(r).mean()), 4), month=round(100 * m.mean(), 2), DD=round(100 * (e / np.maximum(e.cummax(), 1) - 1).min(), 1), sharpe=round(r.mean() / r.std() * 252 ** .5, 2) if r.std() > 0 else 0., m10=round(100 * (m >= .1).mean(), 0), end=round(5e4 * e.iloc[-1]))
def line(tag, q): s = q['s'] if 's' in q else q; print(f"{tag[:62]:62s} day {s['day']:+.3f} month {s['month']:+.2f} DD {s['DD']:.0f} Sh {s['sharpe']:.2f} >=10%: {s['m10']:.0f}% end {s['end']:,}", flush=True)
# ------------------------------------------------ the allocator, from its words
def universal(R, days, eta=2., steps=4):
    """R: paper returns [day x sleeve] (nan = no history). Weights of the first session of a month hold until the next month; they use rows of R before that session only"""
    names = [n for n in ORDER if n in R and R[n].notna().any()]; V = np.array([v for v in itertools.product(range(steps + 1), repeat=len(names)) if sum(v) == steps]) / steps; H = R[names]; out = {}; last = None; w = None
    fill = H.apply(lambda r: r.fillna(r.mean() if r.notna().any() else 0.), axis=1); G = np.log1p(fill.values @ V.T)
    for t in days:
        if (t.year, t.month) != last: last = (t.year, t.month); lw = eta * G[(R.index < t)].sum(0); z = np.exp(lw - lw.max()); w = (z[:, None] * V).sum(0) / z.sum()
        out[t] = w
    return pd.DataFrame(out, index=names).T.reindex(columns=ORDER).fillna(0.)
def papers(D, tr, **k):
    """every sleeve alone at weight 1, its free money lent to the night sleeve"""
    d = D['dates']; R = {}
    for n in ORDER:
        if not len(tr.get(n, ())): continue
        W = pd.DataFrame({n: 1., 'night': 0. if n != 'night' else 1.}, index=d); t = {n: tr[n], 'night': tr['night']}; r = simulate(D, t, W, d[1], d[-1], cap=1., idle=0. if n == 'night' else 1., **k)['r']; r[r.index < d[int(tr[n].t_in.min())]] = np.nan; R[n] = r
    return pd.DataFrame(R)
def chain(tr, eras=('old', 'design'), k={}, pk={}):
    """trades of both eras -> own paper returns -> own weights -> own equity"""
    R = {e: papers(P.load(e), tr[e], **pk) for e in eras}; q = {}
    for e in eras: H = R[e] if e == 'old' else pd.concat([R['old'], R[e][R[e].index > R['old'].index[-1]]]) if 'old' in R else R[e]; W = universal(H, P.load(e)['dates']); q[e] = simulate(P.load(e), tr[e], W, **k); q[e].update(W=W, R=H)
    return q
# ------------------------------------------------ the sleeves, from the written rules
def base(D):
    """last valid close, highest close of 252 days, mean volume of 50 days, name allowed at the close (eligible and $5M a day reached at some time so far)"""
    if '_cb' not in D:
        c = pd.DataFrame(np.asarray(D['c'], 'f8')); ff = c.ffill(); D['_cb'] = dict(ff=ff.values.astype('f4'), top=ff.rolling(252, min_periods=120).max().values.astype('f4'), v50=pd.DataFrame(np.asarray(D['v'], 'f4')).rolling(50, min_periods=20).mean().values.astype('f4'), ok=np.asarray(D['elig']) & (np.fmax.accumulate(np.nan_to_num(np.asarray(D['adv'], 'f8')), axis=0) >= 5e6))
        r = np.diff(np.log(ff.values), axis=0, prepend=np.nan); D['_cb']['sd'] = pd.DataFrame(r).rolling(60, min_periods=30).std().values.astype('f4')
    return D['_cb']
def events(D):
    """results releases (8-K item 2.02, before 2004 item 12) public before 09:30 of R. R is worked out here from the date and the clock time of the release, not from the column fts"""
    if '_ce' in D: return D['_ce']
    a = pd.read_parquet(D['ann']); it = a['items'].fillna('').str.split(','); a = a[(a.form == '8-K') & it.map(lambda z: '2.02' in [q.strip() for q in z] or '12' in [q.strip() for q in z])].dropna(subset=['cik']); d = D['dates']; day = pd.to_datetime(a.announced_date_et); h = a.tm.astype(str).str.split(':'); mi = h.str[0].astype(float) * 60 + h.str[1].astype(float); trading = d.searchsorted(day) < len(d); a, day, mi = a[trading], day[trading], mi[trading]
    p = d.searchsorted(day); isday = d[np.minimum(p, len(d) - 1)] == day.values; R = np.where(isday, np.where(mi.values >= 960, p + 1, p), p); during = isday & (mi.values >= 570) & (mi.values < 960); x = pd.DataFrame(dict(cik=a.cik.astype('int64').values, R=R, during=during, mi=mi.values, day=day.values)); x = x[(x.R > 1) & (x.R < len(d))]
    g = pd.DataFrame(dict(cik=D['meta'].cik.values.astype('int64'), j=np.arange(len(D['meta'])))); x = x.merge(g, on='cik'); c = np.asarray(D['c']); x = x[np.isfinite(c[x.R.values, x.j.values])]; x['adv'] = np.nan_to_num(np.asarray(D['adv'])[x.R.values - 1, x.j.values]); x = x.sort_values(['cik', 'R', 'day', 'mi', 'adv'], ascending=[True, True, True, True, False], kind='stable').drop_duplicates(['cik', 'R']); gap = x.groupby('cik').R.diff(); x = x[~(gap <= 20) & ~x.during]
    B = base(D); r, j = x.R.values, x.j.values; f = B['ff'][r - 1, j].astype(float); x['pre'] = np.asarray(D['pre_c'])[r, j] / f - 1; x['gap'] = np.asarray(D['o'])[r, j] / f - 1; x['prv'] = np.nan_to_num(np.asarray(D['pre_v'])[r, j].astype(float)) / B['v50'][r - 1, j]; x['top'] = f / B['top'][r - 1, j]; x = x[B['ok'][r - 1, j]]; D['_ce'] = x.sort_values(['R', 'pre'], ascending=[True, False], kind='stable').reset_index(drop=True); return D['_ce']
def leave(D, t, j, k):
    """price and row of a sale planned for row t at clock k: no price -> the next day that has one (10 tries), vanished -> last close x (1 - haircut) on the day after"""
    L = int(D['lastidx'][j]); T = len(D['dates'])
    for q in range(t, min(t + 11, T)):
        if q > L: break
        p = float(D[k][q, j])
        if p == p: return p, q, False
    return (base(D)['ff'][min(L, T - 1), j] * (1 - float(D['haircut'][j])), min(L + 1, T - 1), True) if L < T - 1 and q > L else (float(base(D)['ff'][T - 1, j]), T - 1, False)
def row(t, s, j, to, so, pi, po, ki, ko, sc, w): return dict(t_in=t, s_in=s, j=j, t_out=to, s_out=so, px_in=pi, px_out=po, k_in=ki, k_out=ko, score=sc, w=w)
def gapday(D, pre=.06, prv=.01, hi=.9, adv=1e7, nmax=3, wmax=1., out='p1550', ent='o'):
    """scalp A (pre=.10, nmax=2, out='p1030') and part 1 of the day sleeve"""
    x = events(D); x = x[(x.pre >= pre) & (x.pre < 1) & (x.prv >= prv) & (x.top >= hi) & (x.adv >= adv)]; L = []
    for t, g in x.groupby('R'):
        g = g.head(nmax)
        for j, s in zip(g.j, g.pre): L.append(row(t, CK.index(ent), j, t, CK.index(out), float(D[ent][t, j]), float(D[out][t, j]), 'open', 'close' if out in ('p1550', 'c') else 'mid', s, min(1 / len(g), wmax)))
    x = pd.DataFrame(L); return x[np.isfinite(x.px_in) & np.isfinite(x.px_out)].reset_index(drop=True)
def swing(D, pre=.09, opn=.08, hi=.9, adv=1e7, K=4, hold=40, trail=8., w0=.33, ent='p0935'):
    B = base(D); x = events(D); x = x[(x.pre >= pre) & (x.pre < .6) & (x.gap.abs() < 1.5) & (x.top >= hi) & (x.adv >= adv)]; T = len(D['dates']); live = []; L = []; c, m, E, o = D['c'], D['p1550'], D[ent], D['o']
    for t, j, p, g in zip(x.R, x.j, x.pre, x.gap):
        live = [z for z in live if z['t_out'] > t or z['t_out'] == t and z['s_out'] == 7]
        if t >= T - 1 or not np.isfinite(E[t, j]) or any(z['j'] == j for z in live): continue
        if len(live) >= K:
            old = [z for z in live if z['t_in'] < t and np.isfinite(o[t, z['j']])]
            if not old: continue
            z = min(old, key=lambda z: (z['t_in'], z['score'])); z.update(t_out=t, s_out=0, px_out=float(o[t, z['j']]), k_out='open'); live.remove(z)
        if not g >= opn: continue
        po, to, dead = leave(D, t + hold, j, 'c') if t + hold < T else (float(B['ff'][T - 1, j]), T - 1, False); top = float(B['ff'][t, j]); lim = 1 - min(.5, trail * (float(B['sd'][t - 1, j]) if np.isfinite(B['sd'][t - 1, j]) else .03))
        if hold + t >= T and int(D['lastidx'][j]) < T - 1: po, to, dead = leave(D, T - 1, j, 'c')
        for q in range(t + 1, min(to, T - 1, int(D['lastidx'][j]) + 1)):
            if float(m[q, j]) < top * lim and np.isfinite(c[q, j]): po, to, dead = float(c[q, j]), q, False; break
            top = max(top, float(B['ff'][q, j]))
        if to <= t: continue
        z = row(t, CK.index(ent), j, to, 0 if dead else 7, float(E[t, j]), po, 'open', 'close', p, min(1., w0 * float(np.clip(p / .12, .5, 2)))); live.append(z); L.append(z)
    return pd.DataFrame(L)
def burst(D, pre=.1, opn=.09, hi=.8, adv=1e7, prv=.03, ent='p0935'):
    x = events(D); x = x[(x.pre >= pre) & (x.pre < .6) & (x.gap.abs() < 1.5) & (x.top >= hi) & (x.adv >= adv) & (x.prv >= prv)]; days = set(x.R); T = len(D['dates']); L = []
    for t, g in x[x.gap >= opn].groupby('R'):
        g = g[[np.isfinite(D[ent][t, j]) for j in g.j]]
        if t + 2 >= T or not len(g): continue
        j, p = int(g.j.iloc[0]), float(g.pre.iloc[0]); po, to, dead = leave(D, t + 1, j, 'c'); s, k = (0, 'close') if dead else (7, 'close')
        if not dead and np.isfinite(D['p1530'][to, j]): po, s, k = float(D['p1530'][to, j]), 5, 'mid'
        n = [q for q in range(t + 1, to + 1) if q in days]
        if n and not dead and np.isfinite(D['o'][n[0], j]): po, to, s, k = float(D['o'][n[0], j]), n[0], 0, 'open'
        L.append(row(t, CK.index(ent), j, to, s, float(D[ent][t, j]), po, 'open', k, p, 1.))
    return pd.DataFrame(L)
def wide(D):
    """share of the screened stocks above their 50-day average at the close"""
    if '_cw' not in D: a = np.nan_to_num(np.asarray(D['adv'], 'f8')); E = np.asarray(D['elig']) & (a >= 2e6) & (np.asarray(D['raw_c']) >= 3) & (np.fmax.accumulate(a, axis=0) >= 5e6); c = pd.DataFrame(np.asarray(D['c'], 'f4')).ffill(limit=5); up = (c > c.rolling(50, min_periods=30).mean()).values; D['_cw'] = (up & E).sum(1) / np.maximum(E.sum(1), 1)
    return D['_cw']
def night_rows(D, pred=None):
    """predicted overnight edge per (evening t, name): half mean of five boosted-tree models, half mean of three ridges, from the cached files"""
    W = f'{S}/work/hyb_ml'; e = D['era']; g = lambda n: np.load(f'{W}/{e}_P_{n}_N0.npy').astype('f4'); t = np.load(f'{W}/{e}_t.npy').astype(int); j = np.load(f'{W}/{e}_j.npy').astype(int)
    if pred is None: tr = np.stack([g(n) for n in ('gb10s_0', 'gb10s_1', 'gb20seTruei200l0.04n600000_4', 'gb20seTruei200l0.04n600000_5', 'gb50seTrue_2')]); rl = np.stack([g(f'relu20l0.03_{k}') for k in range(3)]).mean(0); pred = (np.nanmean(tr, 0) + rl) / 2
    return t + 1, j, pred
def night(D, K=1, a=1., lo=2e7, lim=14, win=20, skip=True, pred=None, out='o', ent='c', gate=None):
    """gate = .5: only when more than half of the screened stocks closed above their 50-day average the evening before (the careful version)"""
    t, j, p = night_rows(D, pred); T = len(D['dates']); p = np.where(wide(D)[t - 1] > gate, p, np.nan) if gate else p; L = np.asarray(D['lastidx']).astype(int); m = np.isfinite(p) & (p > 0) & (t < T - 1) & (t <= L[j]); t, j, p = t[m], j[m], p[m].astype(float); m = np.asarray(D['adv'])[t - 1, j] >= lo; t, j, p = t[m], j[m], p[m]; net = np.array([q - a * (fee(D, s - 1, i, 'close', 2.5e4) + fee(D, s - 1, i, 'open', 2.5e4)) if q > .0004 * a else -1 for s, i, q in zip(t, j, p)]); m = net > 0; t, j, net = t[m], j[m], net[m]; res = {}; hist = {}; L_ = []
    if skip: ev = releases(D)
    for s, g in pd.DataFrame(dict(t=t, j=j, net=net)).sort_values(['t', 'net'], ascending=[True, False], kind='stable').groupby('t'):
        n = 0; took = []
        for i, e in zip(g.j, g.net):
            if skip and (s + 1, i) in ev: continue
            if n >= K: break
            if sum(1 for q in hist.get(i, ()) if q > s - win) >= lim: continue
            n += 1; hist.setdefault(i, []).append(s); took.append((i, e))
        for i, e in took:
            pi = float(D['c'][s, i]); pi = pi if pi == pi else float(D['p1550'][s, i]); po, to, dead = leave(D, s + 1, i, 'o')
            if ent == 'p1550': pi = float(D['p1550'][s, i])
            if out != 'o' and not dead and np.isfinite(D[out][to, i]): po = float(D[out][to, i])
            if np.isfinite(pi) and np.isfinite(D['p1550'][s, i]): L_.append(row(s, CK.index(ent), i, to, 0 if dead else CK.index(out), pi, po, 'close', 'open', e, e ** 2 / sum(q ** 2 for _, q in took)))
    return pd.DataFrame(L_)
def releases(D):
    """(session, name) of every release outside trading hours, for all names: the night before is skipped"""
    if '_cr' not in D: k = {q: D.pop(q) for q in ('_ce',) if q in D}; ok = base(D)['ok']; base(D)['ok'] = np.ones_like(ok); x = events(D); D['_cr'] = set(zip(x.R, x.j)); base(D)['ok'] = ok; D.pop('_ce'); D.update(k)
    return D['_cr']
def same(a, b, tag=''):
    """share of common trades (entry row, slot, name) and the largest differences of weight, price and exit"""
    k = ['t_in', 's_in', 'j']; m = a[k + ['t_out', 's_out', 'px_in', 'px_out', 'w']].astype(float).merge(b[k + ['t_out', 's_out', 'px_in', 'px_out', 'w']].astype(float), on=k, suffixes=('', '_')); print(f"{tag:26s} delivered {len(a)}, re-derived {len(b)}, common {len(m)}, other exit {int(((m.t_out != m.t_out_) | (m.s_out != m.s_out_)).sum())}, max |weight diff| {(m.w - m.w_).abs().max():.4f}, price diffs in/out {int(((m.px_in / m.px_in_ - 1).abs() > 1e-4).sum())}/{int(((m.px_out / m.px_out_ - 1).abs() > 1e-4).sum())}", flush=True); return m
def mldays(D, taken, K=2, a=1.5, b=.001, vt=.02, adv=1e7, ent='p0935', out='p1550', pred=None):
    """part 2 of the day sleeve from the cached predictions of the 09:35 -> 15:50 return; taken = (day, name) already bought at the opening print"""
    W = f'{S}/work/hyb_day/r3'; e = D['era']; z = np.load(f'{W}/{e}_Y.npz'); t, j = z['t'].astype(int), z['j'].astype(int); g = lambda n: np.load(f'{W}/{e}_{n}.npy').astype('f4'); q = 'p0935_p0935'; rl = lambda tag: np.stack([g(f'R_{tag}_{q}_l0.1_m600_c0.12_kTrue_zTrue_aTrue_{k}') for k in range(3)]).mean(0)
    if pred is None: gen = np.stack([g(f'P_o3_{q}_{c}zTrue_{k}') for c in ('', 'iters300_leaf1000_leaves7_') for k in (0, 1)]).mean(0) / 2 + rl('o3') / 2; res = np.stack([g(f'P_resq_{q}_iters300_leaf300_leaves5_zTrue_{k}') for k in (0, 1)]).mean(0) / 2 + rl('resq') / 2; pred = np.where(np.isfinite(res), (np.where(np.isfinite(gen), gen, res) + res) / 2, gen)
    m = np.isfinite(pred) & (pred > b); m[m] = np.asarray(D['adv'])[t[m] - 1, j[m]] >= adv; t, j, p = t[m], j[m], pred[m].astype(float); v = np.clip(np.nan_to_num(base(D)['sd'][t - 1, j].astype(float), nan=.03), .008, .08); net = p - v ** 2 / 2 - a * np.array([fee(D, s - 1, i, 'open', 5e4 / K) + fee(D, s - 1, i, 'close', 5e4 / K) for s, i in zip(t, j)]); m = net > b; L = []
    for s, g_ in pd.DataFrame(dict(t=t[m], j=j[m], net=net[m], v=v[m])).sort_values(['t', 'net'], ascending=[True, False], kind='stable').groupby('t'):
        g_ = g_.head(K)
        for i, e_, v_ in zip(g_.j, g_.net, g_.v):
            pi, po = float(D[ent][s, i]), float(D[out][s, i]); so, k = CK.index(out), 'close'
            if po != po: po, so = float(D['c'][s, i]), 7
            if (s, i) not in taken and pi == pi and po == po: L.append(row(s, CK.index(ent), i, s, so, pi, po, 'open' if ent in ('o', 'p0935', 'p1000') else 'mid', k, e_, min(1 / len(g_), vt / v_ / np.sqrt(len(g_)))))
    return pd.DataFrame(L)
def frame(D):
    """float32 columns of the names that were ever allowed"""
    if '_cf' in D: return D['_cf']
    B = base(D); ix = np.where(B['ok'].any(0))[0]; g = lambda k: np.asarray(D[k][:, ix], 'f4'); ff = B['ff'][:, ix]; s = pd.Series(np.asarray(D['SPY'].astype(float).ffill())); p5, o, c = g('p0935'), g('o'), g('c'); p5 = np.where(np.isfinite(p5), p5, o); D['_cf'] = dict(ix=ix, ff=ff, ok=B['ok'][:, ix], halal=np.asarray(D['halal'][:, ix]), adv=np.nan_to_num(g('adv')), raw=g('raw_c'), o=o, p5=p5, dv=g('dv'), sic=np.nan_to_num(pd.to_numeric(D['meta'].sic, errors='coerce').values[ix]).astype(int) // 10, spy=s.values, up=(s > s.rolling(200).mean()).values, last=np.asarray(D['lastidx']).astype(int)[ix], hc=np.asarray(D['haircut'], float)[ix]); return D['_cf']
def back(x, n): y = np.full_like(x, np.nan); y[n:] = x[n:] / x[:-n] - 1; return y
def leaders(D, look=126, npeer=10):
    """rank (1 = best) by the mean percentile of the 126-day return of the industry, of the ten most similar names and of the name itself"""
    F = frame(D); k = '_cl', look, npeer
    if k in F: return F[k]
    ff = F['ff']; T, N = ff.shape; m = back(ff, look); U = F['ok'] & (F['adv'] >= 2e7) & (F['raw'] >= 5) & np.isfinite(ff); ind = np.full_like(m, np.nan); th = np.full_like(m, np.nan)
    for g in np.unique(F['sic']): q = np.where(F['sic'] == g)[0]; z = pd.DataFrame(np.where(F['ok'][:, q], m[:, q], np.nan)); n = z.notna().sum(axis=1); ind[:, q] = z.mean(axis=1).where(n >= 4).values[:, None]
    r = np.nan_to_num(back(ff, 1))
    for t in range(131, T, 5):
        q = np.where(F['ok'][t] & (F['adv'][t] >= 1e7) & np.isfinite(ff[t - 126]))[0]
        if len(q) < 60: continue
        x = np.clip(r[t - 125:t + 1, q], -.15, .15); x = x - x.mean(1, keepdims=True); C_ = np.corrcoef(x.T); np.fill_diagonal(C_, -9); pe = np.argsort(-C_, axis=1)[:, :npeer]
        for s in range(t, min(t + 5, T)): th[s, q] = np.nanmean(m[s][q[pe]], axis=1)
    R = np.full((T, N), np.inf, 'f4')
    for t in range(T):
        q = np.where(U[t])[0]
        if not len(q): continue
        z = sum(pd.Series(a[t, q]).rank(pct=True).values for a in (ind, th, m)); o = np.argsort(-np.where(np.isfinite(z), z, -9), kind='stable'); o = o[np.isfinite(z[o])]; R[t, q[o]] = np.arange(1, len(o) + 1)
    F[k] = R; return R
def weekdays(d):
    """check day of every slot in every week: the session on that weekday, otherwise the next one, otherwise the last of the week"""
    w = (d - pd.Timestamp('1990-01-01')).days.values // 7; c = np.zeros((len(d), 5), bool)
    for k in np.unique(w): z = np.where(w == k)[0]; y = d[z].weekday; [c.__setitem__((z[np.where(y >= g)[0][0]] if (y >= g).any() else z[-1], g), True) for g in range(5)]
    return c, np.r_[w[1:] != w[:-1], False]
def keepbook(D, K, slot_check, slot_fill, bad, choose, buyok, trail):
    """model book: returns rows (name, bought, sold, exit price, kind of exit), and the trades with the weekly repeats"""
    F = frame(D); d = D['dates']; T = len(d); _, eow = weekdays(d); cur = [None] * K; L = []; pend = [0] * K; hi = [0.] * K; rep = []
    for t in range(T):
        for k in range(K):
            p = cur[k]
            if p is None: continue
            j = p['j']
            if t > F['last'][j]: p.update(out=t, po=F['ff'][F['last'][j], j] * (1 - F['hc'][j]), so=0, ko='close'); cur[k] = None; pend[k] = 0
            elif pend[k] and np.isfinite(F['o'][t, j]): p.update(out=t, po=float(F['o'][t, j]), so=0, ko='open'); cur[k] = None; pend[k] = 0
        if t + 1 == T: break
        for k in range(K):
            p = cur[k]
            if p is None or pend[k]: continue
            j = p['j']; hi[k] = max(hi[k], F['ff'][t, j]); pend[k] = int(F['ff'][t, j] < hi[k] * (1 - trail) or slot_check[t, k] and bad(t, j))
        for k in range(K):
            if not buyok[t]: continue
            p = cur[k]
            if p is not None and not pend[k]:
                if eow[t] and np.isfinite(F['p5'][t + 1, p['j']]): rep.append((p, t + 1))
                continue
            if not slot_fill[t, k] or p is not None and not np.isfinite(F['o'][t + 1, p['j']]): continue
            j = choose(t, {q['j'] for q in cur if q is not None})
            if j is None: continue
            if p is not None: p.update(out=t + 1, po=float(F['o'][t + 1, p['j']]), so=0, ko='open'); pend[k] = 0
            cur[k] = dict(j=j, t=t + 1, k=k); hi[k] = F['p5'][t + 1, j]; L.append(cur[k]); rep.append((cur[k], t + 1))
    for p in cur:
        if p is not None: p.update(out=T - 1, po=float(F['ff'][T - 1, p['j']]), so=7, ko='close')
    x = pd.DataFrame([row(t, 1, int(F['ix'][p['j']]), p['out'], p['so'], float(F['p5'][t, p['j']]), p['po'], 'open', p['ko'], 0., 1 / K) for p, t in rep]); return x[x.t_out > x.t_in].reset_index(drop=True)
def momentum(D, K=5, nout=30, trail=.3, look=126):
    F = frame(D); R = leaders(D, look); c, _ = weekdays(D['dates']); c = c[:, np.arange(K) % 5]
    def pick(t, held): o = np.argsort(R[t], kind='stable')[:K + 2]; o = [j for j in o if R[t, j] <= K and j not in held and np.isfinite(F['p5'][t + 1, j])]; return o[0] if o else None
    return keepbook(D, K, c, c, lambda t, j: R[t, j] > nout or not F['halal'][t, j], pick, F['up'], trail)
def longterm(D, K=12, top=100, nout=48):
    F = frame(D); d = D['dates']; T = len(d); U = F['ok'] & (F['adv'] >= 2e7) & (F['raw'] >= 5) & np.isfinite(F['ff']); dv = pd.DataFrame(F['dv']).rolling(126, min_periods=63).mean().values; R = pd.DataFrame(np.where(U, dv, np.nan)).rank(axis=1, ascending=False, method='first').fillna(np.inf).values; m = back(F['ff'], 252); s = pd.Series(F['spy']).pct_change(252).values; me = np.r_[d.month[1:] != d.month[:-1], False]; mo = d.year.values * 12 + d.month.values; c = np.stack([me & ((mo + g % 6) % 6 == 0) for g in range(K)], 1)
    def pick(t, held): q = np.where((R[t] <= top) & (m[t] > s[t]) & np.isfinite(F['p5'][t + 1]))[0]; q = [j for j in q[np.argsort(R[t, q])] if j not in held]; return q[0] if q else None
    return keepbook(D, K, c, np.repeat(me[:, None], K, 1), lambda t, j: not (F['halal'][t, j] and R[t, j] <= min(2 * top, nout)), pick, np.ones(T, bool), 1.)
# ------------------------------------------------ tests
def dayboth(D, ev={}, ml={}, we=.5, ent=('o', 'p0935')): g = gapday(D, wmax=we, ent=ent[0], **ev); m = mldays(D, set(zip(g.t_in, g.j)), ent=ent[1], **ml); return pd.concat([g.assign(score=g.score + 10), m], ignore_index=True)
def made(D, name, k={}):
    """trades of a sleeve from the rules of this file"""
    return dict(scalp=lambda: gapday(D, **{**dict(pre=.10, nmax=2, out='p1030'), **k}), day=lambda: dayboth(D, **k), swing=lambda: swing(D, **k), burst=lambda: burst(D, **k), night=lambda: night(D, **k), momentum=lambda: momentum(D, **k), long=lambda: longterm(D, **k))[name]()
def shift(D, x, slot):
    """the same trades filled at a later clock price of the entry day (no price: not traded); weekly repeats of slow books too"""
    p = np.asarray(D[slot])[x.t_in.values.astype(int), x.j.values.astype(int)].astype(float); y = x.assign(px_in=p, s_in=CK.index(slot)); return y[np.isfinite(p)].reset_index(drop=True)
def later(D, tr):
    """one clock step later: opening print -> 09:35, 09:35 -> 10:00; the night sleeve cannot buy after the closing print, it sells at 09:35 instead of the opening print"""
    o = {n: pd.concat([shift(D, x[x.s_in == 0], 'p0935'), shift(D, x[x.s_in == 1], 'p1000')]).sort_values(['t_in', 's_in', 'score'], ascending=[True, True, False]).reset_index(drop=True) for n, x in tr.items() if n != 'night'}; x = tr['night'].copy(); p = np.asarray(D['p0935'])[x.t_out.values.astype(int), x.j.values.astype(int)].astype(float); g = np.isfinite(p) & (x.t_out.values <= np.asarray(D['lastidx'])[x.j.values.astype(int)]); x['px_out'] = np.where(g, p, x.px_out); x['s_out'] = np.where(g, 1, x.s_out); o['night'] = x; return {n: o[n] for n in tr}
def alone(D, n, x, **k): return simulate(D, {n: x}, pd.DataFrame({n: 1.}, index=D['dates']), cap=1., idle=0., **k)
def best5(q): return list(q['tr'].assign(p=q['tr'].got - q['tr'].paid).groupby('j').p.sum().sort_values(ascending=False).index[:5])
JIT = dict(scalp=dict(pre=[.08, .10, .12], prv=[.005, .01, .02], hi=[.85, .9, .95], adv=[7e6, 1e7, 2e7], nmax=[1, 2, 3], out=['p1000', 'p1030', 'p1200']), swing=dict(pre=[.08, .09, .10], opn=[.07, .08, .09], hi=[.85, .9, .95], adv=[7e6, 1e7, 2e7], K=[3, 4, 5], hold=[30, 40, 50], trail=[6., 8., 10.], w0=[.25, .33, .4]), burst=dict(pre=[.09, .10, .12], opn=[.08, .09, .10], hi=[.75, .8, .85], adv=[7e6, 1e7, 2e7], prv=[.02, .03, .05]), night=dict(a=[.75, 1., 1.25], lo=[1e7, 2e7, 5e7], lim=[10, 14, 17], K=[1, 1, 2]), momentum=dict(K=[4, 5, 6], nout=[20, 30, 40], trail=[.25, .3, .35], look=[105, 126, 147]), long=dict(K=[10, 12, 16], nout=[36, 48, 72], top=[75, 100, 150]))
JD = dict(ev=dict(pre=[.05, .06, .08], prv=[.005, .01, .02], hi=[.85, .9, .95], adv=[7e6, 1e7, 2e7], nmax=[2, 3, 4]), ml=dict(K=[1, 2, 3], a=[1., 1.5, 2.], b=[0., .001, .002], vt=[.015, .02, .03], adv=[7e6, 1e7, 2e7]), we=[.34, .5, 1.])
def draw(g, name): p = lambda c: {k: v[g.integers(3)] for k, v in c.items()}; return dict(ev=p(JD['ev']), ml=p(JD['ml']), we=JD['we'][g.integers(3)]) if name == 'day' else p(JIT[name])
def boot(x, B=5000, b=21, seed=0):
    """moving-block bootstrap of the daily mean (in % a day): 5 / 50 / 95% and share of samples <= 0"""
    g = np.random.default_rng(seed); v = np.asarray(x, float); n = len(v); k = int(np.ceil(n / b)); s = g.integers(0, n - b + 1, (B, k)); m = 100 * v[(s[:, :, None] + np.arange(b)).reshape(B, -1)[:, :n]].mean(1); return [round(float(q), 4) for q in np.percentile(m, [5, 50, 95])] + [round(float((m <= 0).mean()), 4)]
def delivered(D): import s_alloc as L; return L.sleeves_for(D)
def main(what, eras=('old', 'design')):
    D = {e: P.load(e) for e in eras}; T = {e: delivered(D[e]) for e in eras}; eq = {e: pd.DataFrame(1 / 7, index=D[e]['dates'], columns=ORDER) for e in eras}
    if what == 'sleeves':
        for e in eras:
            for n in ORDER: same(T[e][n], made(D[e], n), f'{e} {n}')
        return
    q = chain(T); W = {e: q[e]['W'] for e in eras}
    if what == 'account':
        import account as A
        for e in eras: a = A.run(D[e], T[e], W[e], idle=1., cap=.5); line(f'{e} account.run', a); line(f'{e} own account', q[e]); print('   largest difference of the equity', f"{float((q[e]['eq'] / a['eq'] - 1).abs().max()):.4%}", 'prices that differ from the panel', q[e]['diff']); line(f'{e} own account, strict', simulate(D[e], T[e], W[e], strict=True))
    for e in eras:
        if what == 'later':
            l = later(D[e], T[e])
            for n in ORDER: b = alone(D[e], n, T[e][n], strict=True); line(f'{e} {n}', b); line('   costs x2', alone(D[e], n, T[e][n], strict=True, mult=2.)); line('   one step later', alone(D[e], n, l[n], strict=True)); line('   without its five best names', alone(D[e], n, T[e][n], strict=True, drop=best5(b)))
            b = simulate(D[e], T[e], W[e], strict=True); line(f'{e} HYBRID', b); line('   costs x2', simulate(D[e], T[e], W[e], strict=True, mult=2.)); line('   one step later', simulate(D[e], l, W[e], strict=True)); line('   without its five best names', simulate(D[e], T[e], W[e], strict=True, drop=best5(b)))
        if what == 'years': y = dict(old=2004, design=2014)[e]; k = dict(start=f'{y}-01-01', end=f'{y}-12-31', strict=True); [line(f'{y} {n}', alone(D[e], n, T[e][n], **k)) for n in ORDER if len(T[e][n])]; line(f'{y} HYBRID', simulate(D[e], T[e], W[e], **k)); line(f'{y} equal weights', simulate(D[e], T[e], eq[e], **k))
        if what == 'luck': a, b = simulate(D[e], T[e], W[e], strict=True), simulate(D[e], T[e], eq[e], strict=True); x = np.log1p(a['r']) - np.log1p(b['r']); line(f'{e} universal', a); line(f'{e} equal', b); print('   difference % a day', round(100 * x.mean(), 4), '5/50/95% and P(<=0)', boot(x), 'by year', (100 * x.groupby(x.index.year).sum()).round(1).to_dict())
        if what == 'trunc':
            for day in dict(old=('2006-05-09', '2011-08-05'), design=('2017-05-10', '2020-03-13'))[e]:
                n = int(D[e]['dates'].searchsorted(pd.Timestamp(day))) + 1; Q = {k: v[:n] if getattr(v, 'ndim', 0) == 2 and k != 'meta' or k == 'dates' else v.iloc[:n] if k in ('SPY', 'SPUS', 'QQQ') else np.where(np.asarray(v) >= n, n + 1, v) if k == 'lastidx' else v for k, v in D[e].items() if isinstance(k, str) and k[0] != '_'}; import s_scalp as Sc, s_swing as Sw, s_trend as Tr
                for m, f in dict(scalp=Sc.leaders, swing=Sw.swing, burst=Sw.burst, momentum=Tr.momentum, long=Tr.longterm).items(): z = [set(map(tuple, x[x.t_in <= n - 3][['t_in', 's_in', 'j']].astype(int).values)) for x in (T[e][m], f(Q))]; print(e, day, m, len(z[0]), 'purchases', 'same' if z[0] == z[1] else 'DIFFERENT', flush=True)
if __name__ == '__main__': main(sys.argv[1])
