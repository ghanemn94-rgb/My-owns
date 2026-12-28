"""SLOW BOOK of the second hybrid: steady climbers held for weeks to months.   import core2 as C; D = C.panel('old'); tr = C.book(D); w = C.weight(D, tr); C.run(D, tr, w)
Rule (row t = after the close of t; orders of day t+1)
  names    halal by the screen of v2, 20-day dollar volume >= $20M, price >= $5. Score = percentile of (share of up sessions, last 126) + percentile of (12-month trend: yearly growth of the log-price line x its R2)
  book     N = 12 equal places. After the last session of every week a name outside the best KEEP = 40, or no longer allowed, is sold in the next opening auction; free places go to the best names not held, bought in the closing auction of the same day (px='p1550': at 15:50)
  market   everything is sold when BOTH SPY and the equal-weight index of the 100 most traded halal names have closed 3% under their 200-day mean, and bought back when ONE of them closes 3% above its own (between the bands the state stays)
  size     weight() = share of the budget: 30% a year / volatility of the book over the last 20 sessions, between .2 and 1. The account trims or tops up at 09:35 when it moved by 0.10
book(D)    trades in account.COLS; rows of held names are offered again after every week, so an account that joins late or was short of cash catches up (it ignores what it owns)
mix(D, night, share=.5)   the book in `share` of the account WITHOUT weight(), the overnight trades in the rest: (trades, W) for run() or account.run(D, *mix, **KW)
bench(D)   average month, drawdown and years of SPY, QQQ and the 50 most traded halal names in equal parts (own account, same costs)
python3 core2.py table ERA | trunc ERA | stress ERA            Logs: results/hybrid2/core2_<era>.csv (every variant), core2_share_<era>.csv, core2_daynight_<era>.csv, core2_final_<era>.csv"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, numba as nb, lab as B, screen as Q, two_winners as G; A, P = B.A, B.P; AUC = dict(moo=1., moc=.5); B.AUC.update(AUC)
DEF = dict(N=12, keep=40, lo=2e7, raw=5., nm=200, band=.03, top=100, day=4, px='c', adv_open=1e8); VT = dict(target=.3, n=20, floor=.2); KW = dict(topup=('core',), band=.1, cap=.5)
def panel(era):
    """panel of the era on the v2 screen, registered for every module of this process"""
    return Q.use(B.load(era))
roll = lambda x, n, f, mp=None: getattr(pd.DataFrame(x).rolling(n, min_periods=mp or int(n * .8)), f)().values.astype('f4')
def rank(x, U): return pd.DataFrame(np.where(U & np.isfinite(x), x, np.nan)).rank(axis=1, pct=True).values.astype('f4')
def features(F):
    """up = share of rising sessions in 126, trend = expm1(252 x slope of the log price over 252 sessions) x R2, dv = 63-session mean dollar volume"""
    if '_c2' in F: return F['_c2']
    y = np.log(F['ff']); n = 252; i = np.arange(len(y), dtype=float); Y = pd.DataFrame(y); my = Y.rolling(n).mean().values; mxy = Y.mul(i, axis=0).rolling(n).mean().values; mi = pd.Series(i).rolling(n).mean().values[:, None]; vi = (n * n - 1) / 12; b = (mxy - my * mi) / vi; vy = Y.rolling(n).var(ddof=0).values
    F['_c2'] = dict(up=roll((F['r'] > 0).astype('f4'), 126, 'mean'), trend=(np.expm1(np.clip(b * 252, -5, 3)) * np.clip(b * b * vi / np.maximum(vy, 1e-9), 0, 1)).astype('f4'), dv=roll(F['dv'], 63, 'mean', 40)); return F['_c2']
def allowed(F, lo, raw): return F['E'] & (F['adv'] >= lo) & (F['raw'] >= raw) & np.isfinite(F['ff'])
def weeks(d, day=4):
    """last session of each week that is not later than weekday `day`"""
    wk = (d - pd.Timestamp('1990-01-01')).days.values // 7; y = d.weekday.values; n = np.r_[(wk[1:] != wk[:-1]) | (y[1:] > day), True]; return (y <= day) & n
def index(F, U, top):
    """equal-weight index of the `top` most traded allowed names, members of the evening before"""
    r_ = pd.DataFrame(np.where(U, features(F)['dv'], np.nan)).rank(axis=1, ascending=False).values; V = U & (r_ <= top); return np.cumprod(np.r_[1., 1 + np.nan_to_num(np.nanmean(np.where(V[:-1], np.clip(F['r'][1:], -.9, 2), np.nan), 1))])
def market(F, U, nm=200, band=.03, top=100):
    """True = the book may be held"""
    def one(x):
        m = pd.Series(x).rolling(nm, min_periods=int(nm * .8)).mean().values; g = np.ones(len(x), bool)
        for t in range(1, len(x)): g[t] = g[t - 1] if not np.isfinite(m[t]) else x[t] > m[t] * (1 + band) if not g[t - 1] else x[t] >= m[t] * (1 - band)
        return g
    return one(F['spy']) | one(index(F, U, top))
@nb.njit(cache=True)
def _walk(S, U, O, PX, FF, last, hc, chk, on, rep, N, keep):
    """positions (name, t_in, t_out, px_out, why: 2 rank or screen, 3 market, 5 vanished, 6 end of data) and offers (position, t_in)"""
    T, M = S.shape; held = np.full(M, -1); pend = np.zeros(M, np.int64); pos = []; ref = []
    for t in range(T):
        for q in range(M):                                                                     # opening print of t
            if held[q] < 0: continue
            p = pos[held[q]]
            if t > last[q]: p[2] = t; p[3] = FF[last[q], q] * (1 - hc[q]); p[4] = 5
            elif pend[q] > 0 and not np.isnan(O[t, q]): p[2] = t; p[3] = O[t, q]; p[4] = pend[q]
            else: continue
            held[q] = -1; pend[q] = 0
        if t + 1 >= T: break
        look = chk[t] or (on[t] and t > 0 and not on[t - 1]); rk = np.full(M, 1e9); o = np.zeros(0, np.int64); stay = 0
        if look:
            x = np.where(np.isfinite(S[t]))[0]; o = x[np.argsort(-S[t][x], kind='mergesort')]
            for a in range(len(o)): rk[o[a]] = a + 1
        for q in range(M):                                                                     # close of t
            if held[q] < 0: continue
            if pend[q] == 0:
                if not on[t]: pend[q] = 3
                elif chk[t] and (rk[q] > keep or not U[t, q]): pend[q] = 2
            if pend[q] == 0:
                stay += 1
                if rep[t] and not np.isnan(PX[t + 1, q]): ref.append((held[q], t + 1))
        if not on[t] or not look: continue
        for a in range(len(o)):
            if stay >= N: break
            q = o[a]
            if held[q] >= 0 or not U[t, q] or np.isnan(PX[t + 1, q]): continue
            pos.append(np.array([float(q), float(t + 1), -1., 0., 0.])); held[q] = len(pos) - 1; stay += 1; ref.append((held[q], t + 1))
    for q in range(M):
        if held[q] >= 0: p = pos[held[q]]; p[2] = T - 1; p[3] = FF[T - 1, q]; p[4] = 6
    return pos, ref
def book(D, parts=False, score=None, **k):
    """trades of the model book from the first day of the panel on. score = function(F, U) -> [day, name] replaces the ranking"""
    p = {**DEF, **k}; F = G.ctx(D); f = features(F); U = allowed(F, p['lo'], p['raw']); S = (rank(f['up'], U) + rank(f['trend'], U)) if score is None else score(F, U); on = market(F, U, p['nm'], p['band'], p['top']); d = F['d']; ix = F['ix']; T = len(d)
    if p['px'] == 'c': PX = F['c']
    else: PX = np.asarray(D[p['px']])[:, ix].astype('f4'); PX = np.where(np.isfinite(F['o']) & ~np.isfinite(PX), F['o'] if p['px'] == 'p0935' else F['c'], PX)
    s_, k_ = {'c': (7, 'moc'), 'p1550': (6, 'close'), 'p0935': (1, 'open')}[p['px']]; pos, ref = _walk(np.asarray(S, 'f4'), U, F['o'], PX, F['ff'], F['last'], F['hc'], weeks(d, p['day']), on, weeks(d), p['N'], p['keep'])
    if not len(pos): return pd.DataFrame(columns=A.COLS)
    z = np.array(pos); r = np.array(ref); q = z[r[:, 0].astype(int)]; j = q[:, 0].astype(int); t = r[:, 1].astype(int); to = q[:, 2].astype(int); why = q[:, 4]; big = np.nan_to_num(np.asarray(D['adv'])[np.minimum(to, T - 1) - 1, ix[j]]) >= p['adv_open']
    x = pd.DataFrame(dict(t_in=t, s_in=s_, j=ix[j], t_out=to, s_out=np.where(why == 6, 7, 0), px_in=PX[t, j].astype(float), px_out=q[:, 3], k_in=k_, k_out=np.where(why >= 5, 'close', np.where(big, 'moo', 'open')), score=np.asarray(S)[t - 1, j].astype(float), w=1. / p['N'], why=why)); x = x[x.t_out > x.t_in].reset_index(drop=True)
    return (x, on) if parts else x[A.COLS]
def weight(D, tr, target=.3, n=20, floor=.2):
    """share of its budget that the book holds on day t (known before the open of t): target / volatility of the equally weighted model book"""
    F = G.ctx(D); T = len(F['d']); at = {int(i): q for q, i in enumerate(F['ix'])}; s = np.zeros(T); m = np.zeros(T); r = np.nan_to_num(F['r']); u = tr.sort_values('t_in').drop_duplicates(['j', 't_out'])
    for a, z, j in zip(u.t_in, u.t_out, u.j): a, z = int(a), min(int(z), T - 1); s[a:z] += r[a:z, at[int(j)]]; m[a:z] += 1
    v = pd.Series(np.where(m > 0, s / np.maximum(m, 1), np.nan)).rolling(n, min_periods=min(20, n)).std() * 252 ** .5; return (target / v).clip(floor, 1.).fillna(1.).shift(1).fillna(1.).set_axis(F['d'])
def alone(D, share=1., **k):
    """(trades, W) of the book by itself, with weight()"""
    tr = book(D, **k); return {'core': tr}, pd.DataFrame({'core': share * weight(D, tr, **VT)})
def book_on(D, **k):
    """market state that the book of day t obeys (known the evening before)"""
    p = {**DEF, **k}; F = G.ctx(D); g = market(F, allowed(F, p['lo'], p['raw']), p['nm'], p['band'], p['top']); return np.r_[True, g[:-1]]
def mix(D, night, share=.5, flat=True, full=False, **k):
    """the slow book in `share` of the account, the overnight trades (account.COLS) in the rest. flat = no weight() (half the account is half the risk already). full=True: the night budget also takes what the book leaves free while the market filter is off"""
    tr = book(D, **k); w = pd.DataFrame({'core': share * (1. if flat else weight(D, tr, **VT)) * (book_on(D, **k) if full else np.ones(len(D['dates'])))}, index=D['dates']); w['night'] = 1 - w['core'] if full else 1 - share; return {'core': tr, 'night': night}, w
def run(D, tr, w, **k): return A.run(D, tr, w, **{**KW, **k}) if isinstance(tr, dict) else A.run(D, {'core': tr}, pd.DataFrame({'core': w}), **{**KW, **k})
def ew50(D):
    """the average large halal name: 50 most traded, equal parts, replaced when below rank 75, always invested"""
    return book(D, N=50, keep=75, score=lambda F, U: rank(features(F)['dv'], U), band=9., px='c')
def bench(D):
    a, b = P.X.WIN[D['era']]; o = {}
    for n in ('SPY', 'QQQ'): s = D[n].astype(float); r = s.ffill().pct_change(); r = r[(r.index >= a) & (r.index <= b)].fillna(0.); r = r[r.index > s.first_valid_index()]; o[n] = A.stats(r)
    o['EW50'] = B.alone(D, ew50(D))['s']; return o
def log(era, name, s, s2=None, n=np.nan, top5=np.nan, f='final'):
    r = dict(name=name, month=s['month'], month_x2=np.nan if s2 is None else s2['month'], geo=s['month_geo'], DD=s['DD'], sharpe=s['sharpe'], months10=s['m10'], n=n, top5=top5, **{f'y{y}': float(v) for y, v in s['years'].items()}); q = f'{B.RES}/core2_{f}_{era}.csv'; pd.DataFrame([r]).to_csv(q, mode='a', header=not os.path.exists(q), index=False)
    print(f"{era[:3]} {name:40s} {s['month']:+.2f}" + ('' if s2 is None else f" (x2 {s2['month']:+.2f})") + f" geo {s['month_geo']:+.2f} DD {s['DD']:.0f} Sh {s['sharpe']:.2f}" + (f" n {n}" if n == n else '') + (f" without best five {top5:+.2f}" if top5 == top5 else '') + ' | ' + ' '.join(f"{str(y)[2:]}:{v:+.0f}" for y, v in s['years'].items()), flush=True)
def both(D, name, tr, w, stress=True, **k):
    q = run(D, tr, w, **k); q2 = run(D, tr, w, mult=2., **k); t5 = np.nan
    if stress: b = q['tr'].groupby('j').pnl.sum().nlargest(5).index; t5 = run(D, tr, w, drop=set(b), **k)['s']['month']
    log(D['era'], name, q['s'], q2['s'], len(q['tr']), t5); return q
def table(era):
    D = panel(era)
    for n, s in bench(D).items(): log(era, n, s)
    tr = book(D); one = pd.Series(1., index=D['dates']); w = weight(D, tr, **VT); both(D, 'core2', tr, w); both(D, 'core2 without weight()', tr, one); t = book(D, band=9.); both(D, 'core2 without market filter and weight()', t, one); t = book(D, px='p1550'); both(D, 'core2 bought at 15:50', t, weight(D, t, **VT)); v = Q.v1(era)
    for n in ('momentum', 'long'): both(D, f'v1 {n}, v2 screen', v[n], one)
def stress(era):
    """weekday of the review, one day of delay, random 80% of the names, other sizes"""
    D = panel(era); F = G.ctx(D); g = np.random.default_rng(0)
    for d in range(5): t = book(D, day=d); both(D, f'review weekday {d}', t, weight(D, t, **VT), stress=False)
    m = []
    for i in range(20): z = g.random(len(F['ix'])) < .8; t = book(D, score=lambda F, U: np.where(z, rank(features(F)['up'], U) + rank(features(F)['trend'], U), np.nan)); s = run(D, t, weight(D, t, **VT))['s']; m.append((s['month'], s['DD'], s['sharpe']))
    m = np.array(m); print(era, 'random 80% of the names, 20 draws: month median', np.median(m[:, 0]).round(2), 'min', m[:, 0].min(), 'max', m[:, 0].max(), 'DD median', np.median(m[:, 1]).round(0), 'Sharpe median', np.median(m[:, 2]).round(2))
    def lag(F, U): s = rank(features(F)['up'], U) + rank(features(F)['trend'], U); return np.vstack([np.full((1, s.shape[1]), np.nan), s[:-1]])
    t = book(D, score=lag); both(D, 'ranking one day old', t, weight(D, t, **VT), stress=False)
def trunc(era, cuts=None):
    """no-look-ahead test: after the close of a day every price, dollar volume, screen flag and SPY is scrambled; the names bought and sold on the next day and weight() of the next day must not move"""
    D = Q.apply(B.load(era)); ix = np.where((np.asarray(D['elig']) & (np.nan_to_num(np.asarray(D['adv'])) >= 5e6)).any(0))[0]; g = np.random.default_rng(3); K = [k for k in 'o h l c pc p0935 p1000 p1030 p1200 p1530 p1550'.split() if k in D]; C0 = {k: np.array(np.asarray(D[k])[:, ix]) for k in K + 'raw_c adv mc dv elig halal'.split()}; C0.update(dates=D['dates'], era=era, lastidx=np.asarray(D['lastidx'])[ix], haircut=np.asarray(D['haircut'])[ix], meta=D['meta'].iloc[ix].reset_index(drop=True), SPY=D['SPY']); T = len(D['dates']); a = B.X.WIN[era]
    def go(Z): x = book(Z); return x, weight(Z, x, **VT), book_on(Z)
    x0, w0, m0 = go(dict(C0)); lo = D['dates'].searchsorted(pd.Timestamp(a[0]))
    for t in (cuts or np.linspace(lo + 60, T - 40, 6).astype(int)):
        Z = dict(C0); m = T - t - 1; e = np.exp(np.cumsum(g.normal(0, .05, (m, len(ix))), 0))
        for k in K: Z[k] = C0[k].copy(); Z[k][t + 1:] = np.where(np.isfinite(C0[k][t + 1:]), C0['c'][t:t + 1] * e, np.nan)
        for k in ('adv', 'dv', 'raw_c', 'mc'): Z[k] = C0[k].copy(); Z[k][t + 1:] *= g.lognormal(0, 1, (m, 1))
        for k in ('elig', 'halal'): Z[k] = C0[k].copy(); Z[k][t + 1:] &= g.random((m, len(ix))) > .3
        s = D['SPY'].astype(float).copy(); s.iloc[t + 1:] = s.iloc[t] * np.exp(np.cumsum(g.normal(0, .03, m))); Z['SPY'] = s; x, w, mk = go(Z); f = lambda y: (set(zip(y.t_in[y.t_in <= t + 1], y.j[y.t_in <= t + 1])), set(zip(y.t_out[y.t_out <= t + 1], y.j[y.t_out <= t + 1]))); (b0, s0), (b1, s1) = f(x0), f(x)
        assert b0 == b1 and s0 == s1, (era, t, len(b0 ^ b1), len(s0 ^ s1)); assert np.allclose(w0.iloc[:t + 2], w.iloc[:t + 2]), (era, t, 'weight'); assert (m0[:t + 2] == mk[:t + 2]).all(), (era, t, 'market'); print(era, D['dates'][t].date(), 'same: offers', len(b0), 'sales', len(s0), '| later offers that changed', len(set(zip(x0.t_in, x0.j)) ^ set(zip(x.t_in, x.j))), flush=True)
if __name__ == '__main__': globals()[sys.argv[1]](*sys.argv[2:])
