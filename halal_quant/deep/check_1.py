"""Sceptic re-code of four rules (two_clock_volsize, dip1, ml_sw_K3, ml_sw_K5_adv5M). Written from the rule text; design data only (<= 2020-12-31).
usage: python3 deep/check_1.py mom | dip | mlfeat | mlfit <seed> | mlsim ...   (one process at a time)
Own simulator: `Sim`. It differs from kit.port in one way that matters: market impact is charged on the ACTUAL order size (size='actual'), not on a fixed $50k/K order."""
import os, sys, json, gc, time; os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('NUMBA_NUM_THREADS', '1')
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import numpy as np, pandas as pd, kit as K, warnings; warnings.filterwarnings('ignore')
W = f'{K.S}/work/deep_check_1'; os.makedirs(W, exist_ok=True)
PX = 'o h l c pc pre_c p0935 p1000 p1550'.split()


def shift(x, n=1):
    y = np.full(x.shape, np.nan); y[n:] = x[:-n]; return y


class World:
    """panel with the wrong links dropped and three missed reverse splits repaired"""
    def __init__(s, repair=True, extra=()):
        D = K.load(); s.D = D; s.d = D['dates']; assert s.d[-1] <= pd.Timestamp('2020-12-31'); s.tk = D['meta'].ticker.values.astype(str); s.nm = D['meta'].name.values.astype(str)
        for k in PX: setattr(s, k, np.array(D[k], 'float64'))
        for k in extra: setattr(s, k, np.array(np.load(f'{K.S}/small_design/{k}.npy', mmap_mode='r'), 'float64'))
        s.v = np.array(D['v'], 'float64'); s.pre_v = np.array(D['pre_v'], 'float64'); s.adv = np.array(D['adv']); s.mc = np.array(D['mc']); s.raw = np.array(D['raw_c']); s.last = np.asarray(D['lastidx']).astype(int); s.hc = np.asarray(D['haircut']).astype(float)
        s.elig = np.array(D['elig']); s.elig[:, np.isin(s.tk, ['NORD', 'TYG'])] = False; s.T, s.N = s.c.shape
        if repair:
            for t, day, r in (('ARNA', '2017-06-19', 10.), ('AYTU', '2020-12-09', 10.), ('BIOC', '2020-09-08', 10.)):
                i = s.d.searchsorted(pd.Timestamp(day))
                for j in np.where(s.tk == t)[0]:
                    if not np.isfinite(s.c[i, j]): continue
                    print(f'{t}: open/prev close on {day} = {s.o[i, j] / s.pc[i, j]:.2f} before the repair')
                    for k in PX: getattr(s, k)[:i, j] *= r
                    s.pc[i, j] *= r; s.v[:i, j] /= r; s.pre_v[:i, j] /= r
        s.ff = pd.DataFrame(s.c).ffill().values
        s.vol = pd.DataFrame(np.log(s.c / s.pc)).rolling(20, min_periods=10).std().values

    def cost(s, t, j, kind, notional, level='base', mult=1.):
        """per-side cost of one order (scalar) priced at `notional` dollars; liquidity, volatility and size of the row before the fill"""
        q = max(t - 1, 0); b = level == 'base'; t = min(t, s.T - 1); px = s.raw[t, j] if np.isfinite(s.raw[t, j]) else (s.raw[q, j] if np.isfinite(s.raw[q, j]) else 10.); adv = max(s.adv[q, j], 1e5); mc = s.mc[q, j]; h = float(K.hs(px, adv, mc, level)); com = float(K.I.commission(px, notional, level)); v = s.vol[q, j]; v = v if np.isfinite(v) else .03
        return mult * (h * ({'open': 2., 'close': 1.} if b else {'open': 1.5, 'close': .7})[kind] + (.5 if b else .25) * v * (notional / adv) ** .5 + com)


def geo(r): return 100 * np.expm1(np.log1p(r).mean())
def report(r, q, expo=np.nan):
    e = (1 + r).cumprod(); return dict(day_net=round(geo(r), 4), DD=round(100 * (e / np.maximum(e.cummax(), 1) - 1).min(), 1), n=len(q), gross_bp=round(1e4 * q.gross.mean(), 1) if len(q) else np.nan, net_bp=round(1e4 * q.net.mean(), 1) if len(q) else np.nan, win=round(100 * (q.net > 0).mean(), 1) if len(q) else np.nan, expo=round(float(expo), 3), years=[round(geo(x), 3) for _, x in r.groupby(r.index.year)])


def simulate(w, tr, slots, start='2015-01-01', end='2020-12-31', size='actual', level='base', mult=1., part=.01, cash0=5e4, fixed=None):
    """plain event loop. tr: t_in, ph_in (0 before the close, 1 at 15:50/closing print), j, px_in, kind_in, t_out, ph_out, px_out, kind_out, score, w (share of equity).
    size='actual': impact and commission on the real order value; size='fixed': on `fixed` dollars. Sale money is spendable from the next session."""
    d = w.d; t0 = max(1, d.searchsorted(pd.Timestamp(start))); t1 = d.searchsorted(pd.Timestamp(end), side='right'); tr = tr[(tr.t_in >= t0) & (tr.t_in < t1) & np.isfinite(tr.px_in) & np.isfinite(tr.px_out)].sort_values(['t_in', 'ph_in', 'score'], ascending=[True, True, False], kind='stable'); by = {k: list(g.itertuples()) for k, g in tr.groupby(['t_in', 'ph_in'])}
    cash = cash0; eq = cash0; pos = []; R = []; X = []; out = []; sz = lambda x: x if size == 'actual' else fixed
    for t in range(t0, t1):
        unsettled = 0.
        for ph in (0, 1):
            for p in list(pos):
                q = p['q']
                if q.t_out == t and q.ph_out == ph:
                    val = p['sh'] * q.px_out; dead = t > w.last[q.j]; g = val * (1 - (0. if dead else w.cost(t, q.j, q.kind_out, sz(val), level, mult))); unsettled += g; out.append(dict(j=q.j, t_in=q.t_in, t_out=t, gross=q.px_out / q.px_in - 1, net=g / p['cost'] - 1, pnl=g - p['cost'], spent=p['cost'], w=p['cost'] / p['eq'], px_in=q.px_in, px_out=q.px_out, tag=getattr(q, 'tag', ''))); pos.remove(p)
            for q in by.get((t, ph), []):
                if len(pos) >= slots or any(p['q'].j == q.j for p in pos): continue
                goal = q.w * eq; ci = w.cost(t, q.j, q.kind_in, max(sz(min(goal, cash)), 100.), level, mult); x = min(goal, cash / (1 + ci), part * w.adv[t - 1, q.j])
                if x < .25 * goal or x <= 0: continue
                ci = w.cost(t, q.j, q.kind_in, max(sz(x), 100.), level, mult); x = min(x, cash / (1 + ci)); pos.append(dict(q=q, sh=x / q.px_in, cost=x * (1 + ci), eq=eq, mark=q.px_in)); cash -= x * (1 + ci)
        v = 0.
        for p in list(pos):
            j = p['q'].j
            if t > w.last[j] and p['q'].t_out > t: g = p['sh'] * p['mark'] * (1 - w.hc[j]); unsettled += g; out.append(dict(j=j, t_in=p['q'].t_in, t_out=t, gross=p['mark'] / p['q'].px_in - 1, net=g / p['cost'] - 1, pnl=g - p['cost'], spent=p['cost'], w=p['cost'] / p['eq'], px_in=p['q'].px_in, px_out=p['mark'], tag='gone')); pos.remove(p); continue
            if np.isfinite(w.c[t, j]): p['mark'] = w.c[t, j]
            v += p['sh'] * p['mark']
        cash += unsettled; ne = cash + v; R.append(ne / eq - 1); X.append(v / ne); eq = ne
    r = pd.Series(R, d[t0:t1]); q = pd.DataFrame(out, columns=['j', 't_in', 't_out', 'gross', 'net', 'pnl', 'spent', 'w', 'px_in', 'px_out', 'tag']); q['ticker'] = w.tk[q.j.astype(int)] if len(q) else []; return r, q, report(r, q, np.mean(X))


def by_kit(w, tr, slots, level='base', mult=1., notional=None, **kw):
    """the same trade list through kit.port with the kit's own cost matrices"""
    D = dict(w.D); D['c'] = w.c; D['adv'] = w.adv; m = K.cost_mats(w.D, level, notional or 5e4 / slots); x = tr.copy(); lim = np.minimum(np.minimum(x.t_out.values, w.last[x.j.values]), w.T - 1)
    x['c_in'] = [m[k][t, j] for k, t, j in zip(x.kind_in, x.t_in, x.j)]; x['c_out'] = [m[k][t, j] for k, t, j in zip(x.kind_out, lim, x.j)]; return K.port(D, x.drop(columns=['kind_in', 'kind_out', 'tag'], errors='ignore'), K=slots, mult=mult, **kw)


def extras(w, r, q, tr, fn):
    """dependence on the best days, trades and names; block bootstrap"""
    x = r.copy(); x[r.nlargest(5).index] = 0; top = q.groupby('j').pnl.sum().nlargest(5).index; r5 = fn(tr[~tr.j.isin(top)])[2]['day_net']; lr = np.log1p(r.values); g = np.random.default_rng(1); n = len(lr); B = [lr[(g.integers(0, n - 20, n // 20)[:, None] + np.arange(20)).ravel()].mean() for _ in range(4000)]
    c = np.log1p(np.clip(q.w * q.net, -.99, None)).sort_values(ascending=False); print('   without best 5 days', round(geo(x), 4), '| without best 5 names', r5, list(w.tk[top.values.astype(int)]), '| 90% bootstrap', np.round(100 * np.expm1(np.quantile(B, [.05, .5, .95])), 3), '| top-5 trades share of log growth', round(c.iloc[:5].sum() / c.sum(), 2), 'top-10', round(c.iloc[:10].sum() / c.sum(), 2))
def show(w, q, n=12):
    z = q.assign(name=[w.nm[int(j)][:28] for j in q.j], sic=[w.D['meta'].sic.values[int(j)] for j in q.j], day=w.d[q.t_in.astype(int)].date, out=w.d[q.t_out.astype(int)].date, raw=[round(float(w.raw[int(t), int(j)]), 2) for t, j in zip(q.t_in, q.j)], advM=[round(w.adv[int(t) - 1, int(j)] / 1e6, 1) for t, j in zip(q.t_in, q.j)], mcM=[round(w.mc[int(t) - 1, int(j)] / 1e6) for t, j in zip(q.t_in, q.j)]).sort_values('pnl', ascending=False)
    c = ['ticker', 'name', 'sic', 'day', 'out', 'raw', 'advM', 'mcM', 'w', 'gross', 'net', 'pnl', 'tag']; print(z[c].head(n).round(3).to_string()); print(z[c].tail(5).round(3).to_string())


# ================================================================ rule 1: two_clock_volsize
def mom_signals(w, atr_min=.035, up10=.08, up15=.10, gapmax=.15, age=500, hold=10, lo=5e6, hi=2e8, fill10='p1000', fill15='p1550', pinned=True, out='close', level_n=None):
    """all candidate trades with my own features. fill10/fill15 = attribute with the fill price (signal prices stay p1000 / p1550)"""
    ok = np.isfinite(w.c); n = np.cumsum(ok, 0); hi_ = np.maximum.accumulate(np.where(ok, w.c, -np.inf), 0) if level_n is None else pd.DataFrame(w.ff).rolling(level_n, min_periods=level_n).max().values
    tr_ = np.fmax(w.h, w.pc) - np.fmin(w.l, w.pc); atrp = pd.DataFrame(tr_).rolling(20, min_periods=10).mean().values / w.c
    L, A, NN = shift(hi_), shift(atrp), shift(n.astype(float)); E = np.vstack([np.zeros((1, w.N), bool), w.elig[:-1]]) & (shift(w.adv) >= lo) & (shift(w.adv) < hi) & (A >= atr_min) & (NN > age); gap = w.o / w.pc - 1
    sa = E & (w.p1000 > L) & (w.p1000 / w.pc - 1 >= up10) & (gap < gapmax); pin = (gap >= gapmax) & (np.abs(w.p1550 / w.p1000 - 1) < .015); sb = E & (w.p1550 > L) & (w.p1550 / w.pc - 1 >= up15) & (~pin if pinned else True); parts = []
    for s, ph, kind, f, bonus, tag in ((sa, 0, 'open', fill10, 1e3, 'A10'), (sb, 1, 'close', fill15, 0., 'B1550')):
        t, j = np.where(s); p = getattr(w, f)[t, j]; k = np.isfinite(p) & np.isfinite(A[t, j]); t, j, p = t[k], j[k], p[k]; to, xp = [], []
        for a, b in zip(t, j):
            days = np.where(ok[a:min(a + hold + 40, w.T), b])[0][:hold]
            if len(days) == hold: e = a + days[-1]; to.append(e); xp.append(w.c[e, b])
            elif a + hold + 40 <= w.T or w.last[b] < w.T - 1: e = min(w.last[b] + 1, w.T - 1); to.append(e); xp.append(w.ff[min(w.last[b], w.T - 1), b] * (1 - w.hc[b]))
            else: to.append(w.T - 1); xp.append(w.ff[-1, b])
        parts.append(pd.DataFrame(dict(t_in=t, ph_in=ph, j=j, px_in=p, kind_in=kind, t_out=to, ph_out=1, px_out=xp, kind_out='close', score=A[t, j] + bonus, w=np.minimum(1., .03 / A[t, j]), tag=tag)))
    return pd.concat(parts, ignore_index=True)


def mom():
    w = World(); tr = mom_signals(w); print('candidate signals', tr.tag.value_counts().to_dict())
    for lab, k in (('kit base', {}), ('kit opt', dict(level='opt')), ('kit x2', dict(mult=2.))): r = by_kit(w, tr, 3, **k); print(lab, {a: b for a, b in r['s'].items() if a in ('day_net', 'DD', 'trades', 'gross_bp', 'expo', 'by_year')})
    a = pd.read_parquet(f'{K.S}/work/deep_small_momentum/r_two_clock_volsize.parquet').r; r0 = by_kit(w, tr, 3)['r']; print('correlation with the author daily returns', round(np.corrcoef(a.reindex(r0.index).fillna(0), r0)[0, 1], 4))
    for lab, k in (('own fixed base', dict(size='fixed', fixed=5e4 / 3)), ('own ACTUAL size base', {}), ('own ACTUAL size opt', dict(level='opt')), ('own ACTUAL size x2', dict(mult=2.))): r, q, s = simulate(w, tr, 3, **k); print(lab, s)
    r, q, s = simulate(w, tr, 3); extras(w, r, q, tr, lambda z: simulate(w, z, 3)); show(w, q); q.to_parquet(f'{W}/q_mom.parquet'); r.rename('r').to_frame().to_parquet(f'{W}/r_two_clock_volsize.parquet')

def mom2():
    """stress of rule 1: other fills, event study of ALL signals against same-day peers, one-at-a-time and random neighbours, signals the rule never saw (age 250-500 sessions), placebo"""
    w = World(); w.p1030 = np.load(f'{K.S}/panel_design/px_p1030.npy', mmap_mode='r')[:w.T]; sid = pd.read_parquet(f'{K.S}/panel_design/meta.parquet').sid.values; col = pd.Series(np.arange(len(sid)), sid).reindex(w.D['meta'].sid).values; w.p1030 = np.array(w.p1030[:, col], 'float64'); assert np.nanmax(np.abs(np.array(np.load(f'{K.S}/panel_design/px_p1000.npy', mmap_mode='r')[:w.T][:, col]) / np.array(w.D['p1000']) - 1)) < 1e-3
    for t, day, r in (('ARNA', '2017-06-19', 10.), ('AYTU', '2020-12-09', 10.), ('BIOC', '2020-09-08', 10.)):
        for j in np.where(w.tk == t)[0]: i = w.d.searchsorted(pd.Timestamp(day)); w.p1030[:i, j] *= r
    f = lambda **k: simulate(w, mom_signals(w, **k), 3)[2]; w.on = np.vstack([w.o[1:], np.full((1, w.N), np.nan)])
    print('base               ', f()); print('10:30 / close fills', f(fill10='p1030', fill15='c')); print('A at close, B close', f(fill10='c', fill15='c'))
    tr = mom_signals(w); wait = w.p1030[tr.t_in, tr.j] / w.p1000[tr.t_in, tr.j] - 1; print('A signals: mean move 10:00 -> 10:30 bp', round(1e4 * np.nanmean(wait[tr.tag == 'A10'])), 'B: 15:50 -> close bp', round(1e4 * np.nanmean((w.c[tr.t_in, tr.j] / w.p1550[tr.t_in, tr.j] - 1)[tr.tag == 'B1550'])))
    # event study of every signal against eligible names of the same day with ATR% >= 3.5% and the same liquidity band
    E = np.vstack([np.zeros((1, w.N), bool), w.elig[:-1]]) & (shift(w.adv) >= 5e6) & (shift(w.adv) < 2e8); tr_ = np.fmax(w.h, w.pc) - np.fmin(w.l, w.pc); A = shift(pd.DataFrame(tr_).rolling(20, min_periods=10).mean().values / w.c); hv = E & (A >= .035); fwd = np.full(w.c.shape, np.nan); fwd[:-9] = w.ff[9:]; tr['gross'] = tr.px_out / tr.px_in - 1; tr['yr'] = w.d.year.values[tr.t_in]
    for key in ('p1000', 'p1550'): z = np.where(hv, np.clip(fwd / getattr(w, key) - 1, -.8, 2), np.nan); tr.loc[tr.tag == ('A10' if key == 'p1000' else 'B1550'), 'peer'] = np.nanmean(z, axis=1)[tr.t_in[tr.tag == ('A10' if key == 'p1000' else 'B1550')]]
    tr = tr.drop_duplicates(['t_in', 'j']); tr['x'] = tr.gross - tr.peer; g = tr[tr.yr >= 2015]; ts = lambda x, t: x.sum() / np.sqrt((pd.Series(x.values).groupby(t.values // 10).sum() ** 2).sum()); print('all signals n', len(g), 'gross bp', round(1e4 * g.gross.mean()), 'peers', round(1e4 * g.peer.mean()), 'excess', round(1e4 * g.x.mean()), 't(10-day clusters)', round(ts(g.x - 0, g.t_in), 2), 'median gross', round(1e4 * g.gross.median())); print(g.groupby(['tag', 'yr'])[['gross', 'peer', 'x']].mean().mul(1e4).round(0).join(g.groupby(['tag', 'yr']).size().rename('n')).T.to_string())
    print('--- one change at a time (own simulator, actual size)')
    G = dict(atr_min=[.025, .03, .04, .045, .05], up10=[.05, .06, .07, .09, .10, .12], up15=[.06, .08, .09, .11, .12, .15], gapmax=[.08, .10, .12, .2, 9.], age=[250, 375, 625, 750], hold=[5, 7, 8, 9, 11, 12, 15, 20], lo=[2e6, 8e6, 1e7, 2e7], hi=[5e7, 1e8, 3e8, 1e9], pinned=[False])
    for k, v in G.items(): print(f'{k:8s}', {x: (float((s := f(**{k: x}))['day_net']), s['n']) for x in v})
    print('--- joint random neighbours (every parameter moved to a random nearby value)'); g = np.random.default_rng(7); Z = []
    for _ in range(60): Z.append(f(atr_min=g.choice([.03, .035, .04, .045]), up10=g.choice([.06, .07, .08, .09, .10]), up15=g.choice([.08, .09, .10, .11, .12]), gapmax=g.choice([.10, .15, .2]), age=int(g.choice([400, 500, 600])), hold=int(g.choice([7, 8, 10, 12, 15])), lo=g.choice([3e6, 5e6, 8e6]), hi=g.choice([1e8, 2e8, 3e8])))
    x = np.array([s['day_net'] for s in Z]); print('60 joint neighbours: mean', x.mean().round(4), 'quantiles 10/50/90', np.quantile(x, [.1, .5, .9]).round(4), 'mean by year', np.mean([s['years'] for s in Z], 0).round(3))
    print('--- unseen signals'); a = mom_signals(w, age=250); b = mom_signals(w); key = set(zip(b.t_in, b.j)); new = a[[(t, j) not in key for t, j in zip(a.t_in, a.j)]]; new = new.assign(gross=new.px_out / new.px_in - 1, yr=w.d.year.values[new.t_in]); print('names with 250-500 sessions of history: n', len(new), 'gross bp', round(1e4 * new.gross.mean()), 'median', round(1e4 * new.gross.median()), new.groupby('yr').gross.agg(['size', 'mean']).round(3).T.to_dict()); print('portfolio on them alone', simulate(w, new, 3, start='2014-10-01')[2])
    print('252-day high instead of all-history high, any age', f(age=252, level_n=252)); print('same, from Oct 2014', simulate(w, mom_signals(w, age=252, level_n=252), 3, start='2014-10-01')[2]); print('120-day high', f(age=252, level_n=120))

# ================================================================ rule 3: dip1
def dip_signals(w, vt=.03, xt=-.03, xf=-.10, pvm=.01, advm=2e7, fill='o', hold=1, slots=3, wmax=.5, elig=None, M_=None, start=None):
    c = w.c; vol = shift(pd.DataFrame(np.log(c / w.pc)).rolling(20, min_periods=10).std().values); adv = shift(w.adv); E = np.vstack([np.zeros((1, w.N), bool), (w.elig if elig is None else elig)[:-1]]) & np.isfinite(w.o); pre = w.pre_c / w.pc - 1; v20 = shift(pd.DataFrame(w.v).rolling(20, min_periods=10).mean().values)
    M = np.nanmean(np.where(E & (adv >= 1e8), np.clip(pre, -.3, .3), np.nan), axis=1) if M_ is None else M_; x = pre - M[:, None]; s = E & (adv >= advm) & (vol >= vt) & (x <= xt) & (x > xf) & (w.pre_v / v20 < pvm); t, j = np.where(s); n = s.sum(1)[t]; p = getattr(w, fill)[t, j]; ok = np.isfinite(c); to, xp, td = [], [], []
    for a, b in zip(t, j):
        q = np.where(ok[min(a + hold, w.T):min(a + hold + 60, w.T), b])[0]
        if len(q): e = a + hold + q[0]; to.append(e); xp.append(c[e, b])
        else: e = min(w.last[b] + 1, w.T - 1); e = max(e, a); to.append(e); xp.append(w.ff[min(e, w.T - 1), b] * (1 - w.hc[b]))
    return pd.DataFrame(dict(t_in=t, ph_in=0, j=j, px_in=p, kind_in='open', t_out=to, ph_out=1, px_out=xp, kind_out='close', score=-x[t, j], w=np.maximum(1 / slots, np.minimum(wmax, 1. / n)), x=x[t, j], tag='dip'))
def fix_opens(w):
    """replace opening prints far from both the previous close and the 09:35 price"""
    g, m = w.o / w.pc - 1, w.p0935 / w.o - 1; b = (np.abs(m) > .15) & (np.abs(g) > .1) & (np.sign(m) != np.sign(g)); w.o = np.where(b, w.p0935, w.o); return int((b & w.elig).sum())
def dip():
    w = World(); print('opens repaired', fix_opens(w)); tr = dip_signals(w); print('signals', len(tr), 'per year', pd.Series(w.d.year.values[tr.t_in]).value_counts().sort_index().to_dict())
    for lab, k in (('kit base', {}), ('kit opt', dict(level='opt')), ('kit x2', dict(mult=2.))): r = by_kit(w, tr, 3, **k); print(lab, {a: b for a, b in r['s'].items() if a in ('day_net', 'DD', 'trades', 'gross_bp', 'expo', 'by_year')})
    a = pd.read_parquet(f'{K.S}/work/deep_overnight_close/r_dip1.parquet').r; r0 = by_kit(w, tr, 3)['r']; print('correlation with the author daily returns', round(np.corrcoef(a.reindex(r0.index).fillna(0), r0)[0, 1], 4))
    f = lambda z, **k: simulate(w, z, 3, **k)[2]
    for lab, k in (('own fixed base', dict(size='fixed', fixed=5e4 / 3)), ('own ACTUAL base', {}), ('own ACTUAL opt', dict(level='opt')), ('own ACTUAL x2', dict(mult=2.))): print(lab, f(tr, **k))
    r, q, s = simulate(w, tr, 3); extras(w, r, q, tr, lambda z: simulate(w, z, 3)); show(w, q); q.to_parquet(f'{W}/q_dip.parquet'); r.rename('r').to_frame().to_parquet(f'{W}/r_dip1.parquet')
    print('without 15 Feb - 30 Jun 2020', round(geo(r[(r.index < '2020-02-15') | (r.index > '2020-06-30')]), 4), '2015-19', round(geo(r[:'2019-12-31']), 4)); print('from Mar 2014', f(tr, start='2014-03-01'))
    print('fill 09:35', f(dip_signals(w, fill='p0935'))); print('fill 10:00', f(dip_signals(w, fill='p1000')))
    # event study of all signals: where is the money made, and what did same-morning high-volatility peers do
    vol = shift(w.vol); E = np.vstack([np.zeros((1, w.N), bool), w.elig[:-1]]) & (shift(w.adv) >= 2e7) & (vol >= .03); nx = np.full(w.c.shape, np.nan); nx[:-1] = w.ff[1:]; peer = np.nanmean(np.where(E, np.clip(nx / w.o - 1, -.5, 1), np.nan), 1); z = tr[tr.t_in >= w.d.searchsorted(pd.Timestamp('2015-01-01'))].copy(); t, j = z.t_in.values, z.j.values; z['g'] = z.px_out / z.px_in - 1; z['peer'] = peer[t]; z['ex'] = z.g - z.peer; z['yr'] = w.d.year.values[t]; z['open_vs_pre'] = w.o[t, j] / w.pre_c[t, j] - 1; z['m5'] = w.p0935[t, j] / w.o[t, j] - 1; z['day'] = w.c[t, j] / w.o[t, j] - 1; z['gap'] = w.o[t, j] / w.pc[t, j] - 1
    ts = lambda x: x.groupby(z.t_in).mean().pipe(lambda m: m.mean() / m.std() * len(m) ** .5); print('all signals n', len(z), 'gross', round(1e4 * z.g.mean()), 't(day)', round(ts(z.g), 2), 'peers', round(1e4 * z.peer.mean()), 'excess', round(1e4 * z.ex.mean()), 't', round(ts(z.ex), 2), 'median', round(1e4 * z.g.median())); print(z.groupby('yr')[['g', 'peer', 'ex', 'gap', 'open_vs_pre', 'm5', 'day']].mean().mul(1e4).round(0).join(z.groupby('yr').size().rename('n')).to_string())
    print('--- one change at a time'); G = dict(vt=[.02, .025, .035, .04, .05], xt=[-.02, -.025, -.035, -.04, -.05], xf=[-.07, -.15, -.3], pvm=[.0025, .005, .0075, .015, .02, .03, .05], advm=[5e6, 1e7, 1.5e7, 2.5e7, 3e7, 5e7, 1e8], hold=[2, 3, 5])
    for k, v in G.items(): print(f'{k:6s}', {x: (float((s := f(dip_signals(w, **{k: x})))['day_net']), s['n']) for x in v})
    g = np.random.default_rng(3); Z = [f(dip_signals(w, vt=g.choice([.025, .03, .035, .04]), xt=g.choice([-.025, -.03, -.035, -.04]), xf=g.choice([-.08, -.1, -.15]), pvm=g.choice([.005, .0075, .01, .015, .02]), advm=g.choice([1.5e7, 2e7, 3e7, 4e7]))) for _ in range(60)]; x = np.array([s['day_net'] for s in Z]); print('60 joint neighbours mean', x.mean().round(4), 'quantiles 10/50/90', np.quantile(x, [.1, .5, .9]).round(4), 'by year', np.mean([s['years'] for s in Z], 0).round(3))

# ================================================================ rules 2 and 4: the committee with switching
def ml_sim(w, M, slots, stay=.01, enter=0., minadv=1e6, maxhold=250, start='2015-01-01', end='2020-12-31', size='actual', level='base', mult=1., fill='o', cash0=5e4, part=.01, ban=(), allow=None, rank_cost=True, C=None):
    """policy written from the text: at the close of row x sell (next open) what has a fresh edge < stay or left the universe, then fill free slots whose cash has settled with the best (edge - round-trip cost) > enter. M = [day, stock] predicted 20-session edge known at the close of the row"""
    P = getattr(w, fill); d = w.d; t0 = d.searchsorted(pd.Timestamp(start)); t1 = d.searchsorted(pd.Timestamp(end), side='right'); C = rt_cost(w, 5e4 / slots) if C is None else C; ok = (w.adv >= minadv) & (w.raw >= 2) & np.isfinite(M); ok = ok if allow is None else ok & allow; pos = []; cash = eq = cash0; R, X, out = [], [], []
    if len(ban): ok = ok.copy(); ok[:, list(ban)] = False
    for t in range(t0, t1):
        x = t - 1; un = 0.
        for p in list(pos):                                                             # orders decided at the close of x
            j = p['j']
            if t > w.last[j]: g = p['sh'] * p['mark'] * (1 - w.hc[j]); un += g; out.append((j, p['t'], t, p['px'], p['mark'], g, p['cost'], p['eq'], 'gone')); pos.remove(p); continue
            if not np.isfinite(P[t, j]): continue
            m = M[x, j]
            if not np.isfinite(m) or m < stay or t - p['t'] >= maxhold: v = p['sh'] * P[t, j]; g = v * (1 - w.cost(t, j, 'open', v if size == 'actual' else 5e4 / slots, level, mult)); un += g; out.append((j, p['t'], t, p['px'], P[t, j], g, p['cost'], p['eq'], 'sell')); pos.remove(p)
        free = slots - len(pos) - sum(1 for o in out[-slots:] if o[2] == t)              # a slot emptied this morning is reusable next session
        if free > 0:
            v = np.where(ok[x], M[x] - (C[x] if rank_cost else 0), -9.); held = {p['j'] for p in pos} | {o[0] for o in out[-slots:] if o[2] == t}; n = 0
            for j in np.argsort(-v)[:slots * 4]:
                if n >= free or v[j] <= enter: break
                if j in held or not np.isfinite(P[t, j]): continue
                n += 1; goal = eq / slots; ci = w.cost(t, j, 'open', max(min(goal, cash), 100.) if size == 'actual' else 5e4 / slots, level, mult); y = min(goal, cash / (1 + ci), part * w.adv[x, j])
                if y < .25 * goal or y <= 0: continue
                pos.append(dict(j=j, t=t, px=P[t, j], sh=y / P[t, j], cost=y * (1 + ci), mark=P[t, j], eq=eq)); cash -= y * (1 + ci)
        v = 0.
        for p in pos:
            if np.isfinite(w.c[t, p['j']]): p['mark'] = w.c[t, p['j']]
            v += p['sh'] * p['mark']
        cash += un; ne = cash + v; R.append(ne / eq - 1); X.append(v / ne); eq = ne
    for p in pos: v = p['sh'] * p['mark']; out.append((p['j'], p['t'], t1 - 1, p['px'], p['mark'], v, p['cost'], p['eq'], 'end'))
    r = pd.Series(R, d[t0:t1]); q = pd.DataFrame(out, columns=['j', 't_in', 't_out', 'px_in', 'px_out', 'g', 'spent', 'eq', 'tag']); q['gross'] = q.px_out / q.px_in - 1; q['net'] = q.g / q.spent - 1; q['pnl'] = q.g - q.spent; q['w'] = q.spent / q['eq']; q['ticker'] = w.tk[q.j.astype(int)]; return r, q, report(r, q, np.mean(X))
_RT = {}
def rt_cost(w, notional):
    if notional not in _RT: _RT[notional] = 2 * K.cost_mats(w.D, 'base', notional)['open']
    return _RT[notional]
def author_scores(w, seeds=None, which='ABC'):
    """the author's saved predictions as [day, stock] matrix. seeds: None = all three seeds, or 0/1/2"""
    A = f'{K.S}/work/deep_ml_all'; z = np.load(f'{A}/rows.npz'); t, j = z['t'].astype(int), z['j'].astype(int); s = np.zeros(len(t)); s15 = np.zeros(len(t)); n = 0
    for h in (10, 20, 40):
        for m in ('hgb', 'hgbn', 'hgbc', 'hgbx', 'hgbnx', 'hgbcx'):
            a, b, c = (np.load(f'{A}/pred_A{h}_{m}{k}.npy') for k in ('', '@2', '@15')); u = np.r_[a, b]; u = u if seeds is None else u[[seeds]]
            if seeds is None: s += (.5 * a.mean(0) + .5 * b.mean(0)) * 20 / h
            else: s += u.mean(0) * 20 / h
            s15 += (c.mean(0) if seeds is None else c[min(seeds, 1)]) * 20 / h; n += 1
    s = np.where(np.isfinite(s), s, s15) / n; M = np.full(w.c.shape, np.nan, 'float32'); M[t, j] = s; return M
def mlrep():
    w = World(repair=False); w.elig = np.array(w.D['elig']); M = author_scores(w); g = lambda **k: ml_sim(w, M, **k)
    for nm, kk, ma in (('ml_sw_K3', 3, 1e6), ('ml_sw_K5_adv5M', 5, 5e6)):
        print('#####', nm); a = pd.read_parquet(f'{K.S}/work/deep_ml_all/r_{nm}.parquet').r
        for lab, k in (('fixed base', dict(size='fixed')), ('fixed opt', dict(size='fixed', level='opt')), ('fixed x2', dict(size='fixed', mult=2.)), ('ACTUAL base', {}), ('ACTUAL opt', dict(level='opt')), ('ACTUAL x2', dict(mult=2.))):
            r, q, s = g(slots=kk, minadv=ma, **k); print(f'{lab:12s}', s, '' if lab != 'fixed base' else f'corr with author {np.corrcoef(a.reindex(r.index).fillna(0), r)[0, 1]:.4f}')
            if lab == 'ACTUAL base': r0, q0 = r, q
        print('from 2016 only (fresh start)', g(slots=kk, minadv=ma, start='2016-01-01')[2]); x = r0.copy(); x[r0.nlargest(5).index] = 0; top = q0.groupby('j').pnl.sum().nlargest(5).index; print('ex best 5 days', round(geo(x), 4), 'ex best 5 names (banned)', g(slots=kk, minadv=ma, ban=top)[2]['day_net'], list(w.tk[top])); lr = np.log1p(r0.values); rg = np.random.default_rng(1); n = len(lr); B = [lr[(rg.integers(0, n - 20, n // 20)[:, None] + np.arange(20)).ravel()].mean() for _ in range(4000)]; print('90% bootstrap', np.round(100 * np.expm1(np.quantile(B, [.05, .5, .95])), 3)); show(w, q0, 10); q0.to_parquet(f'{W}/q_{nm}.parquet'); r0.rename('r').to_frame().to_parquet(f'{W}/r_{nm}.parquet')
def mlstress():
    w = World(repair=False); w.elig = np.array(w.D['elig']); M = author_scores(w); g = lambda M=M, **k: ml_sim(w, M, **k)[2]; seen = np.maximum.accumulate(w.adv >= 5e6, axis=0); nob = np.ones(w.c.shape, bool); nob[:, np.isin(w.tk, ['NORD', 'TYG'])] = False; sh = lambda s: (float(s['day_net']), s['n'], s['DD'])
    S = {'K3': dict(slots=3, minadv=1e6), 'K5a5': dict(slots=5, minadv=5e6)}
    for nm, b in S.items():
        print('=====', nm); print('fill 09:35', g(**b, fill='p0935')); print('fill 10:00', g(**b, fill='p1000')); print('only names whose volume had already reached $5M', g(**b, allow=seen & nob))
        x = [g(**b, start=str(w.d[w.d.searchsorted(pd.Timestamp('2015-01-01')) + k].date()))['day_net'] for k in range(0, 40, 2)]; print('20 start days: mean', np.mean(x).round(4), 'min/max', min(x), max(x), 'sd', np.std(x).round(4))
    print('===== thresholds x slots (floor $1M | $5M), actual size'); 
    for ma in (1e6, 5e6):
        G = pd.DataFrame({f'K{kk}': {st: g(slots=kk, minadv=ma, stay=st)['day_net'] for st in (0., .0025, .005, .0075, .009, .01, .011, .0125, .015, .02)} for kk in (2, 3, 4, 5, 6, 8)}); print(ma); print(G.to_string()); print('mean', G.values.mean().round(4), 'median', np.median(G.values).round(4), 'mean of the 0.5%-1.5% rows', G.loc[.005:.015].values.mean().round(4))
    print('===== single seeds of the committee')
    for sd in (0, 1, 2): Q = author_scores(w, sd); print('seed', sd, {f'{nm}|stay{st}': sh(g(Q, **b, stay=st)) for nm, b in S.items() for st in (.005, .01, .015)})

# ---------------------------------------------------------------- own features, own fits
def rl(x, n, how='mean', mp=None): return getattr(pd.DataFrame(x).rolling(n, min_periods=mp or max(2, n // 2)), how)().values
def mlfeat():
    """my own version of the ~62 + 19 inputs described in the rule text, every value at row t uses rows <= t. Wrong links dropped, missed splits repaired."""
    w = World(); T, N = w.T, w.N; D = w.D; el = w.elig.copy(); el[:45] = False; el[-1] = False; ti, ji = np.where(el); F = {}; put = lambda k, a: F.__setitem__(k, (a[ti, ji] if getattr(a, 'ndim', 1) == 2 else np.asarray(a, float)[ti]).astype('float32')); c, o, h, l, v, pc = w.c, w.o, w.h, w.l, w.v, w.pc; cf = pd.DataFrame(c).ffill(limit=5).values; rt = lambda n: cf / shift(cf, n) - 1
    for n in (1, 2, 3, 5, 10, 21, 42, 63, 126, 252): put(f'ret{n}', rt(n))
    put('mom12_1', shift(cf, 21) / shift(cf, 252) - 1); on, idr, lr = np.log(o / pc), np.log(c / o), np.log(c / pc)
    put('on1', on); put('id1', idr); put('on21', rl(on, 21, 'sum')); put('id21', rl(idr, 21, 'sum')); v20 = rl(lr, 20, 'std'); v60 = rl(lr, 60, 'std'); put('vol20', v20); put('vol60', v60); put('vol5_20', rl(lr, 5, 'std', 3) / v20); atr = rl(np.fmax(h, pc) - np.fmin(l, pc), 20); put('atrp', atr / c); put('range1', (h - l) / atr); put('closepos', (c - l) / np.where(h > l, h - l, np.nan)); put('hl20', rl(np.log(h / l), 20))
    put('vshock1', v / shift(rl(v, 20))); put('vshock5', rl(v, 5) / shift(rl(v, 60), 5)); put('hi20', cf / rl(h, 20, 'max') - 1); put('hi252', cf / rl(h, 252, 'max', 60) - 1); put('lo252', cf / rl(l, 252, 'min', 60) - 1); put('sma50', cf / rl(cf, 50) - 1); put('sma200', cf / rl(cf, 200, 'mean', 100) - 1); r1 = np.expm1(lr); put('max21', rl(r1, 21, 'max')); put('min21', rl(r1, 21, 'min'))
    adv, mc = np.maximum(w.adv, 1e5), np.maximum(w.mc, 1e6); put('ladv', np.log(adv)); put('lmc', np.log(mc)); put('lpx', np.log(w.raw)); put('turn', np.log(adv / mc)); put('illiq', np.log(rl(np.abs(lr), 20) / adv * 1e6 + 1e-6)); put('post', np.nan_to_num(np.array(D['post_c']) / np.array(D['c']) - 1))
    e = (np.abs(on) > .04) & (v > 2 * shift(rl(v, 60))); row = np.arange(T)[:, None]; age = row - pd.DataFrame(np.where(e, row, np.nan)).ffill(limit=65).values; put('gap_age', age); put('gap_ret', pd.DataFrame(np.where(e, r1, np.nan)).ffill(limit=65).values); put('gap_drift', cf / pd.DataFrame(np.where(e, c, np.nan)).ffill(limit=65).values - 1)
    g = pd.factorize(pd.to_numeric(D['meta'].sic, errors='coerce').fillna(0).astype(int) // 100)[0]; oh = np.zeros((N, g.max() + 1)); oh[np.arange(N), g] = 1
    for n in (1, 5, 21, 63): x = rt(n); k = el & np.isfinite(x); m = (np.where(k, np.clip(x, -.5, .5), 0) @ oh) / np.where(k @ oh.astype(float) >= 4, k @ oh.astype(float), np.nan); put(f'ind{n}', m[:, g]); put(f'rel{n}', x - m[:, g])
    q = K.insider(); q = q[(q.t_known > 0) & (q.val > 0) & (q.val < 1e9)]
    for code, nm in (('P', 'buy'), ('S', 'sell')): z = q[q.code == code]; B = np.zeros((T, N)); np.add.at(B, (z.t_known.values, z.j.values), z.val.values); put(f'ins_{nm}', np.log1p(rl(B, 30, 'sum', 1) / mc * 1e4))
    z = q[(q.code == 'P') & (q.val >= 5000)].drop_duplicates(['t_known', 'j', 'insider_cik']); B = np.zeros((T, N)); np.add.at(B, (z.t_known.values, z.j.values), 1.); put('ins_n', rl(B, 30, 'sum', 1))
    f = pd.read_parquet(f'{K.S}/panel_design/fund.parquet'); f = f[f.t < T].sort_values('accepted'); uc = pd.Index(np.unique(f.cik)); col = uc.get_indexer(D['meta'].cik); f['ci'] = uc.get_indexer(f.cik)
    def spread(t, i, x, lim=130):
        m = np.full((T, len(uc)), np.nan); ok = np.isfinite(x); m[t[ok], i[ok]] = x[ok]; m = pd.DataFrame(m).ffill(limit=lim).values; y = np.full((T, N), np.nan); y[:, col >= 0] = m[:, col[col >= 0]]; return y
    a = lambda x: spread(f.t.values, f.ci.values, np.asarray(x, float)); put('fil_age', row - a(f.t)); put('cash_a', a(f.cash / f.assets)); put('debt_a', a(f.debt / f.assets)); put('sp', np.log(np.maximum(a(f.rev_a), 1e4) / mc)); put('am', np.log(np.maximum(a(f.assets), 1e4) / mc)); y4 = f.groupby('cik').sh.shift(4); put('issue', a(np.clip(np.log(f.sh / y4), -2, 2)))
    spy = D['SPY'].values.astype(float)
    for n in (1, 5, 21, 63): put(f'spy{n}', np.r_[np.full(n, np.nan), spy[n:] / spy[:-n] - 1])
    put('spyvol', pd.Series(np.log(spy)).diff().rolling(20).std().values); av = lambda x: np.nanmean(np.where(el, x, np.nan), 1); put('breadth', av((cf > rl(cf, 50)).astype(float))); ew = av(np.clip(r1, -.5, .5)); put('ew1', ew); put('ew5', pd.Series(ew).rolling(5).sum().values); put('dow', w.d.dayofweek.values)
    nb = len(F); del e, age, B
    # second block: my own quarterly ratios from the first filing of each period
    G = {'NetIncomeLoss': 'ni', 'OperatingIncomeLoss': 'oi', 'GrossProfit': 'gp', 'NetCashProvidedByUsedInOperatingActivities': 'cfo', 'EarningsPerShareDiluted': 'eps', 'Assets': 'at', 'StockholdersEquity': 'eq', 'Liabilities': 'li', 'AssetsCurrent': 'ac', 'CashAndCashEquivalentsAtCarryingValue': 'ca', 'WeightedAverageNumberOfDilutedSharesOutstanding': 'ws', **{k: 'rev' for k in ('Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'RevenueFromContractWithCustomerIncludingAssessedTax', 'SalesRevenueNet')}}
    y = pd.read_parquet(f'{K.S}/panel_design/facts.parquet', columns=['tag', 'qtrs', 'value', 'cik', 'accepted', 'ddate', 'period'], filters=[('tag', 'in', list(G)), ('qtrs', 'in', [0, 1, 2, 3, 4])]); y = y[y.cik.isin(uc) & (y.ddate == y.period)]; y['k'] = y.tag.map(G); first = y.groupby(['cik', 'ddate']).accepted.transform('min'); y = y[y.accepted <= first + pd.Timedelta('1h')]; acc = y.groupby(['cik', 'ddate']).accepted.max(); p = y.groupby(['cik', 'ddate', 'k', 'qtrs']).value.max().unstack(['k', 'qtrs']).sort_index(); cik = p.index.get_level_values(0); dd = pd.Series(p.index.get_level_values(1), p.index); near = (dd - dd.groupby(level=0).shift()).dt.days.between(75, 105); yr = (dd - dd.groupby(level=0).shift(4)).dt.days.between(340, 390); val = lambda k, n: p[(k, n)] if (k, n) in p else pd.Series(np.nan, p.index); prev = lambda s, n=1: s.groupby(level=0).shift(n); Q = {}
    for k in ('ni', 'oi', 'gp', 'cfo', 'eps', 'rev'): Q[k] = val(k, 1).fillna((val(k, 4) - prev(val(k, 3))).where(near)).fillna((val(k, 3) - prev(val(k, 2))).where(near)).fillna((val(k, 2) - prev(val(k, 1))).where(near))
    at = val('at', 0); ya = lambda s: prev(s, 4).where(yr); ttm = lambda s: s + prev(s) + prev(s, 2) + prev(s, 3); ws = val('ws', 1).fillna(val('ws', 4)); X = {}
    X['gm'] = (Q['gp'] / Q['rev']).where(Q['rev'] > 1e5).clip(-3, 1); X['gpa'] = 4 * Q['gp'] / at; X['oia'] = (4 * Q['oi'] / at).clip(-5, 5); X['cfoa'] = (4 * Q['cfo'] / at).clip(-5, 5); X['accr'] = (4 * (Q['ni'] - Q['cfo']) / at).clip(-5, 5); X['ag'] = np.log(at / ya(at)).clip(-3, 3); X['shg'] = np.log(ws / ya(ws)).clip(-3, 3); X['doi'] = ((Q['oi'] - ya(Q['oi'])) / at).clip(-2, 2); X['dgp'] = ((Q['gp'] - ya(Q['gp'])) / at).clip(-2, 2); de = Q['eps'] - ya(Q['eps']); X['sue'] = (de / de.groupby(level=0).transform(lambda s: s.rolling(8, min_periods=4).std()).replace(0, np.nan)).clip(-10, 10); X['revg'] = (Q['rev'] / ya(Q['rev']) - 1).where(ya(Q['rev']) > 1e6).clip(-1, 5); X['revacc'] = X['revg'] - prev(X['revg']); X['liab'] = (val('li', 0) / at).clip(0, 5); X['cur'] = (val('ac', 0) / at).clip(0, 1); X['prof'] = (Q['ni'] > 0).astype(float).where(Q['ni'].notna()); L = dict(m_ni=ttm(Q['ni']), m_cfo=ttm(Q['cfo']), m_gp=ttm(Q['gp']), m_eq=val('eq', 0), m_ca=val('ca', 0), m_rev=ttm(Q['rev']))
    ac = pd.to_datetime(acc.reindex(p.index)); eff = ac.where(ac.dt.hour < 16, ac + pd.Timedelta('1D')).dt.normalize(); t = w.d.searchsorted(eff.values); ok = t < T; i = uc.get_indexer(cik); od = np.argsort(ac.values, kind='stable'); od = od[ok[od]]
    for k, x in {**X, **L}.items(): m = spread(t[od], i[od], x.values.astype(float)[od]); put(k, m / mc if k in L else m)
    P = np.lib.format.open_memmap(f'{W}/X.npy', 'w+', 'float32', (len(ti), len(F)))
    for z, k in enumerate(F): P[:, z] = np.where(np.isfinite(F[k]), F[k], np.nan)
    P.flush(); np.savez(f'{W}/rows.npz', t=ti.astype('int32'), j=ji.astype('int32')); json.dump(dict(names=list(F), base=nb), open(f'{W}/names.json', 'w')); print('rows', len(ti), 'inputs', len(F), 'base', nb)
    for hz in (10, 20, 40): e_, x_ = ti + 1, ti + 1 + hz; nx = pd.DataFrame(w.o).bfill(limit=10).values; ok = x_ < T; xx = np.minimum(x_, T - 1); po = nx[xx, ji]; dead = ~np.isfinite(po); po = np.where(dead, w.ff[xx, ji] * (1 - w.hc[ji]), po); y = po / w.o[e_, ji] - 1; y[~ok | (e_ > w.last[ji])] = np.nan; np.save(f'{W}/y{hz}.npy', y.astype('float32'))
def mlfit(seed='0', years='2015,2016,2017,2018,2019,2020', sub='.4', hz='10,20,40'):
    """18 specifications, one seed each, trained every January with an embargo of 2h+3 rows. saves the committee sum (20/h scaled)"""
    from sklearn.ensemble import HistGradientBoostingRegressor as GB
    seed = int(seed); sub = float(sub); z = np.load(f'{W}/rows.npz'); t, j = z['t'].astype(int), z['j'].astype(int); nm = json.load(open(f'{W}/names.json')); X = np.load(f'{W}/X.npy', mmap_mode='r'); d = pd.DatetimeIndex(np.load(f'{W}/dates.npy')) if os.path.exists(f'{W}/dates.npy') else K.load()['dates']; T = len(d); nb = nm['base']; v6 = pd.Series(np.array(X[:, nm['names'].index('vol60')])); dec = np.nan_to_num(v6.groupby(t).rank(pct=True).values * 10).clip(0, 9).astype(int); out = np.zeros(len(t)); cnt = np.zeros(len(t)); T1 = time.time()
    def mean_by(k, y, n): ok = np.isfinite(y); return (np.bincount(k[ok], np.clip(y[ok], -.5, .5), n) / np.maximum(np.bincount(k[ok], minlength=n), 1))[k]
    for Y in map(int, years.split(',')):
        a, b = d.searchsorted(pd.Timestamp(f'{Y}-01-01')), d.searchsorted(pd.Timestamp(f'{Y}-12-31'), side='right'); te = np.where((t + 1 >= a) & (t + 1 < b))[0]
        for q, h in enumerate((10, 20, 40)):
            if str(h) not in hz.split(','): continue
            y = np.load(f'{W}/y{h}.npy'); C = min(.10 + .04 * h, .30); th = .15 * (h / 20) ** .5; r1 = y - mean_by(t, y, T); r2 = y - mean_by(t * 10 + dec, y, T * 10); R = (np.clip(r1, -C, C), np.clip(r2, -C, C), np.where(np.isfinite(r1), ((r1 > th) * 1. - (r1 < -th) * 1.) * th, np.nan)); tr = np.where(np.isfinite(y) & (t + 2 * h + 3 < a))[0]
            for e, ext in enumerate((False, True)):
                for i, tg in enumerate(R):
                    g = np.random.default_rng(90000 + 1000 * seed + 10 * Y + q * 6 + e * 3 + i); s = np.sort(g.choice(tr, int((sub if Y > 2015 else .6) * len(tr)), replace=False)); nc = X.shape[1] if ext else nb; m = GB(max_iter=250, learning_rate=.04, max_leaf_nodes=31, min_samples_leaf=1000, l2_regularization=20, max_features=.4, early_stopping=False, random_state=777 + seed).fit(np.asarray(X[s])[:, :nc], tg[s]); p = np.concatenate([m.predict(np.asarray(X[te[k:k + 100000]])[:, :nc]) for k in range(0, len(te), 100000)]); out[te] += p * 20 / h; cnt[te] += 1; del m; gc.collect()
        ys = np.load(f'{W}/y20.npy')[te]; k = np.isfinite(ys); rel = pd.Series(ys[k] - mean_by(t, np.load(f'{W}/y20.npy'), T)[te][k]).clip(-.5, .5); pp = out[te][k] / cnt[te][k]; tt = t[te][k]; rk = pd.Series(-pp).groupby(tt).rank().values; print(Y, 'train', len(tr), 'IC', round(np.corrcoef(pp, rel)[0, 1], 4), 'top3 / top10 relative 20d bp', round(1e4 * rel.values[rk <= 3].mean()), round(1e4 * rel.values[rk <= 10].mean()), f'{time.time() - T1:.0f}s', flush=True)
        np.save(f'{W}/pred_s{seed}.npy', np.where(cnt > 0, out / np.maximum(cnt, 1), np.nan).astype('float32'))

# ---------------------------------------------------------------- could the fills be had? (minute cubes, names from $20M a day only)
def minute_table(w, t, j):
    """for stock-days (t, j): ratio of a 5-minute average price to the price the back-test used, and dollars traded, at 09:30, 10:00, 15:50 and the last 10 minutes"""
    P = f'{K.S}/minute_design'; sid = w.D['meta'].sid.values; q = pd.DataFrame(dict(t=np.asarray(t), j=np.asarray(j))); q['d'] = w.d[q.t.values].normalize(); q['sid'] = sid[q.j.values]; out = []
    for y, g in q.groupby(q.d.dt.year):
        if y > 2020 or not os.path.exists(f'{P}/{y}.npy'): continue
        ix = pd.read_parquet(f'{P}/{y}_ix.parquet').reset_index(drop=True); ix['row'] = np.arange(len(ix)); ix['d'] = pd.to_datetime(ix.d).dt.normalize(); m = g.merge(ix[['d', 'sid', 'row']], on=['d', 'sid'], how='inner').drop_duplicates(['t', 'j']); X = np.load(f'{P}/{y}.npy', mmap_mode='r')
        for a, b, r in m[['t', 'j', 'row']].itertuples(index=False):
            z = np.asarray(X[r], 'float64'); tp = np.nanmean(z[:, 1:4], 1); v = np.nan_to_num(z[:, 4]); dv = np.nan_to_num(tp) * v; e = dict(t=a, j=b)
            for nm, i, n in (('o', 0, 5), ('o1', 0, 1), ('t10', 30, 5), ('t1550', 380, 5)):
                k = np.where(np.isfinite(z[i:, 0]))[0]; ref = z[i + k[0], 0] if len(k) else np.nan; e[f'{nm}_vw'] = dv[i:i + n].sum() / max(v[i:i + n].sum(), 1e-9) / ref if v[i:i + n].sum() > 0 else np.nan; e[f'{nm}_usd'] = dv[i:i + n].sum(); e[f'{nm}_next'] = (z[i + 1:i + 6, 0][np.isfinite(z[i + 1:i + 6, 0])][:1].tolist() or [np.nan])[0] / ref
            k = np.where(np.isfinite(z[:, 3]))[0]; e['c_vw'] = dv[380:].sum() / max(v[380:].sum(), 1e-9) / z[k[-1], 3] if v[380:].sum() > 0 else np.nan; e['c_usd'] = dv[380:].sum(); out.append(e)
    return pd.DataFrame(out)
def fills():
    w = World(); fix_opens(w); bp = lambda x: f'{1e4 * (np.nanmean(x) - 1):.0f} bp'
    for nm in ('mom', 'dip', 'ml_sw_K3', 'ml_sw_K5_adv5M'):
        q = pd.read_parquet(f'{W}/q_{nm}.parquet'); q = q[q.tag != 'gone']; a = w.raw[q.t_out.clip(upper=w.T - 1), q.j] / w.raw[q.t_in, q.j]; b = w.c[q.t_out.clip(upper=w.T - 1), q.j] / w.c[q.t_in, q.j]; bad = np.abs(np.log(a / b)) > .05; print('=====', nm, 'trades', len(q), '| raw and adjusted price ratios differ (split or distribution while held):', q[bad].ticker.tolist()); e = q.merge(minute_table(w, q.t_in, q.j).rename(columns={'t': 't_in'}), on=['t_in', 'j'], how='left'); x = q.merge(minute_table(w, q.t_out, q.j).rename(columns={'t': 't_out'}), on=['t_out', 'j'], how='left'); print('minute data for', e.o_usd.notna().sum(), 'entries')
        kind = {'mom': None, 'dip': 'o'}.get(nm, 'o')
        for lab, key, m in ([('10:00 entries', 't10', e.tag == 'A10'), ('15:50 entries', 't1550', e.tag == 'B1550')] if nm == 'mom' else [('open entries', 'o', e.j >= 0)]):
            z = e[m & e[f'{key}_usd'].notna()]; print(f'{lab}: 5-minute average vs fill used {bp(z[key + "_vw"])}, next minute {bp(z[key + "_next"])}; order as % of the dollars traded in those 5 minutes: median {100 * (z.spent / z[key + "_usd"]).median():.1f}, 90th pct {100 * (z.spent / z[key + "_usd"]).quantile(.9):.1f}')
            if key == 'o': print('   first minute only: average vs open', bp(z.o1_vw), '| order as % of first-minute dollars: median', round(100 * (z.spent / z.o1_usd).median(), 1), '90th', round(100 * (z.spent / z.o1_usd).quantile(.9), 1), '| kit cost charged at the open about 25-60 bp')
        if nm in ('mom', 'dip'): z = x[x.c_usd.notna()]; print(f'closing-print exits: last-10-minute average vs close used {bp(z.c_vw)}; value sold as % of last 10 minutes: median {100 * ((z.spent + z.pnl) / z.c_usd).median():.1f}')
        else: z = x[x.o_usd.notna()]; print(f'open exits: 5-minute average vs fill used {bp(z.o_vw)}')
    # portfolios again with the 5-minute average price where minute bars exist (10:30 price for the others)
    w.p1030 = np.load(f'{K.S}/panel_design/px_p1030.npy', mmap_mode='r')[:w.T]; sid = pd.read_parquet(f'{K.S}/panel_design/meta.parquet').sid.values; col = pd.Series(np.arange(len(sid)), sid).reindex(w.D['meta'].sid).values; p30 = np.array(w.p1030[:, col], 'float64')
    tr = mom_signals(w); m = minute_table(w, tr.t_in, tr.j); z = tr.merge(m.rename(columns={'t': 't_in'}), on=['t_in', 'j'], how='left'); f = np.where(z.tag == 'A10', z.t10_vw, z.t1550_vw); f = np.where(np.isfinite(f), f, np.where((z.tag == 'A10') & ~z.ticker.isin(['ARNA', 'AYTU', 'BIOC']) if 'ticker' in z else z.tag == 'A10', p30[z.t_in, z.j] / w.p1000[z.t_in, z.j], w.c[z.t_in, z.j] / w.p1550[z.t_in, z.j])); f = np.where(np.isfinite(f) & (f > .5) & (f < 2), f, 1.); print('two_clock_volsize, 5-minute average fills:', simulate(w, z[tr.columns].assign(px_in=z.px_in * f), 3)[2])
    tr = dip_signals(w); m = minute_table(w, tr.t_in, tr.j); z = tr.merge(m.rename(columns={'t': 't_in'}), on=['t_in', 'j'], how='left'); f = z.o_vw.fillna(1.).values; print('dip1, 5-minute average fills:', simulate(w, z[tr.columns].assign(px_in=z.px_in * f), 3)[2], 'covered', z.o_vw.notna().mean().round(2))
def picks():
    """how much of a good number in one half of the years survives in the other half, over every cell the authors logged"""
    R = f'{os.path.dirname(HERE)}/results/deep'
    for fam in ('small_momentum', 'overnight_close', 'ml_all'):
        a = pd.read_csv(f'{R}/{fam}.csv'); Y = [2015, 2016, 2017, 2018, 2019, 2020] if fam != 'ml_all' else [2016, 2017, 2018, 2019, 2020]
        if 'by_year' in a:
            import ast; b = a.by_year.map(lambda s: {int(k): float(v) for k, v in (json.loads(s) if s.strip().startswith('{"') else ast.literal_eval(s.replace('np.float64(', '').replace(')', '').replace('nan', '0'))).items()}); b = pd.DataFrame(b.tolist())
        else: b = a[[f'y{y}' for y in Y]].rename(columns=lambda c: int(c[1:]))
        lab = a['name'].astype(str) if 'name' in a else (a.rule.astype(str) if 'rule' in a else a.cell.astype(str)); k = b[Y].notna().all(axis=1) & (a.trades >= 60) & ~lab.str.contains('FINAL|BEST') & (a.level.eq('base') & a.mult.eq(1) if 'level' in a else True); b = b[k]; e, l = b[Y[:len(Y) // 2 + len(Y) % 2]].mean(axis=1), b[Y[len(Y) // 2 + len(Y) % 2:]].mean(axis=1); n = 20; i1, i2 = e.nlargest(n).index, l.nlargest(n).index; print(f'{fam}: cells {len(b)}; mean of all: early {e.mean():.3f} late {l.mean():.3f}; top-{n} on early: {e[i1].mean():.3f} -> late {l[i1].mean():.3f}; top-{n} on late: {l[i2].mean():.3f} -> early {e[i2].mean():.3f}; rank correlation {e.corr(l, method="spearman"):.2f}; share of cells above 0: {(b[Y].mean(axis=1) > 0).mean():.2f}')
def mlown(seeds='0'):
    w = World(); z = np.load(f'{W}/rows.npz'); t, j = z['t'].astype(int), z['j'].astype(int); P = np.mean([np.load(f'{W}/pred_s{s}.npy') for s in seeds.split(',')], 0); M = np.full(w.c.shape, np.nan, 'float32'); M[t, j] = P; A = author_scores(w); a, m = A[t, j], P; k = np.isfinite(a) & np.isfinite(m); print('rank correlation of my scores with the author scores', round(pd.Series(a[k]).corr(pd.Series(m[k]), method='spearman'), 3)); seen = np.maximum.accumulate(w.adv >= 5e6, axis=0)
    for nm, kk, ma in (('K3 $1M', 3, 1e6), ('K5 $5M', 5, 5e6)):
        print('#####', nm, 'my own committee', ml_sim(w, M, kk, minadv=ma)[2]); print('   x2', ml_sim(w, M, kk, minadv=ma, mult=2.)[2]['day_net'], 'opt', ml_sim(w, M, kk, minadv=ma, level='opt')[2]['day_net'], 'seen $5M', ml_sim(w, M, kk, minadv=ma, allow=seen)[2]['day_net'], '2016 start', ml_sim(w, M, kk, minadv=ma, start='2016-01-01')[2]['day_net']); print('   both committees averaged', ml_sim(w, (M + A) / 2, kk, minadv=ma)[2])
    for ma in (1e6, 5e6): G = pd.DataFrame({f'K{kk}': {st: ml_sim(w, M, kk, minadv=ma, stay=st)[2]['day_net'] for st in (0., .005, .0075, .01, .0125, .015, .02)} for kk in (2, 3, 4, 5, 6, 8)}); print(ma, 'mine: thresholds x slots'); print(G.to_string()); print('mean', G.values.mean().round(4), 'median', np.median(G.values).round(4))

def misc():
    """level defined on a fixed look-back, names traded, benchmarks, next-day information test of the author's ML inputs, placebo picks"""
    w = World(); f = lambda **k: simulate(w, mom_signals(w, **k), 3)[2]
    for n in (504, 756, 1008): print(f'rule 1 with a {n}-session high instead of all panel history', f(level_n=n, age=min(n, 500)))
    for nm in ('mom', 'dip', 'ml_sw_K3', 'ml_sw_K5_adv5M'): q = pd.read_parquet(f'{W}/q_{nm}.parquet'); g = q.groupby('j').pnl.agg(['size', 'sum']).sort_values('sum', ascending=False); print(nm, 'names', len(g), ':', ', '.join(f'{w.tk[j]}={w.nm[j][:22]}' for j in g.index[:45]))
    d = w.d; k = d >= pd.Timestamp('2015-01-01'); r1 = np.vstack([np.full((1, w.N), np.nan), w.c[1:] / w.pc[1:] - 1]); E = np.vstack([np.zeros((1, w.N), bool), w.elig[:-1]]); vq = pd.DataFrame(np.where(E, shift(w.vol), np.nan)).rank(axis=1, pct=True).values
    B = {'QQQ': w.D['QQQ'].pct_change(fill_method=None)[k], 'SPY': w.D['SPY'].pct_change(fill_method=None)[k], 'all eligible, equal weight': pd.Series(np.nanmean(np.where(E, r1, np.nan), 1), d)[k], 'most volatile 30%, equal weight': pd.Series(np.nanmean(np.where(E & (vq > .7), r1, np.nan), 1), d)[k]}
    for a, r in B.items(): r = r.fillna(0); print(f'{a:34s} {geo(r):.3f}', [round(geo(x), 3) for _, x in r.groupby(r.index.year)], 'DD', round(100 * ((1 + r).cumprod() / (1 + r).cumprod().cummax() - 1).min(), 1))
    A = f'{K.S}/work/deep_ml_all'; nm = json.load(open(f'{A}/names.json')); X = np.load(f'{A}/X.npy', mmap_mode='r'); z = np.load(f'{A}/rows.npz'); t, j = z['t'].astype(int), z['j'].astype(int); s = np.arange(0, len(t), 7); y = (w.o[np.minimum(t + 2, w.T - 1), j] / w.o[np.minimum(t + 1, w.T - 1), j] - 1)[s]; gp = (w.o[np.minimum(t + 1, w.T - 1), j] / w.c[t, j] - 1)[s]; D_ = pd.DataFrame(np.array(X[s][:, :nm['base']]), columns=nm['names'][:nm['base']]); print('author inputs used', nm['base'], '| largest |rank IC| with the next open-to-open return:', D_.corrwith(pd.Series(y), method='spearman').abs().nlargest(5).round(4).to_dict(), '| with the coming overnight gap:', D_.corrwith(pd.Series(gp), method='spearman').abs().nlargest(5).round(4).to_dict()); print('inputs', nm['names'][:nm['base']])
    XF = np.load(f'{A}/XF.npy', mmap_mode='r'); n2 = json.load(open(f'{A}/names2.json')); D2 = pd.DataFrame(np.array(XF[s]), columns=n2); print('extra inputs, next-open-to-open |IC|', D2.corrwith(pd.Series(y), method='spearman').abs().nlargest(4).round(4).to_dict())
    # placebo: the same switching machine fed with scores that carry only the volatility preference of the committee (score shuffled inside same-day volatility deciles, one fixed permutation per month)
    M = author_scores(w); vol = w.vol; res = {3: [], 5: []}; g = np.random.default_rng(0); mth = (d.year * 12 + d.month).values; T, N = M.shape
    for rep in range(12):
        S = np.full(M.shape, np.nan, 'float32')
        for m in np.unique(mth):
            rows = np.where(mth == m)[0]; key = g.random(N)
            for x in rows:
                c = np.where(np.isfinite(M[x]))[0]
                if len(c) < 50: continue
                b = pd.Series(np.nan_to_num(vol[x, c])).rank(pct=True).mul(10).clip(upper=9.99).astype(int).values
                a = np.lexsort((key[c], b)); q = np.lexsort((M[x, c], b)); S[x, c[a]] = M[x, c[q]]
        for kk, ma in ((3, 1e6), (5, 5e6)): res[kk].append(ml_sim(w, S, kk, minadv=ma)[2]['day_net'])
    for kk in res: print(f'placebo K{kk}: mean {np.mean(res[kk]):.3f} sd {np.std(res[kk]):.3f} max {max(res[kk]):.3f}')

def placebo(reps='100'):
    """event rules: same days and clocks, random look-alike stocks; trades cut by the end of the data; halves of the names; stale pre-market prints"""
    reps = int(reps); w = World(); fix_opens(w); g = np.random.default_rng(11); sm = lambda z, k=3, **q: simulate(w, z, k, **q)[2]; q05 = lambda x: np.quantile(x, [.05, .5, .95]).round(3)
    # --- rule 1
    tr = mom_signals(w); base = sm(tr)['day_net']; late = w.d.searchsorted(pd.Timestamp('2020-12-17')); print('rule 1', base, '| without entries whose 10th session lies after the end of the data:', sm(tr[tr.t_in < late]), '| dropped candidates', int((tr.t_in >= late).sum()))
    tr_ = np.fmax(w.h, w.pc) - np.fmin(w.l, w.pc); A = shift(pd.DataFrame(tr_).rolling(20, min_periods=10).mean().values / w.c); E = np.vstack([np.zeros((1, w.N), bool), w.elig[:-1]]) & (shift(w.adv) >= 5e6) & (shift(w.adv) < 2e8) & (A >= .035); sig = set(zip(tr.t_in, tr.j)); R = []; ok = np.isfinite(w.c); pool = {}
    for i, r in enumerate(tr.itertuples()):
        P = w.p1000 if r.tag == 'A10' else w.p1550; c = np.where(E[r.t_in] & np.isfinite(P[r.t_in]) & (np.abs(np.log(A[r.t_in] / A[r.t_in, r.j])) < .2))[0]; c = [k for k in c if (r.t_in, k) not in sig]; pool[i] = c
    fwd = np.minimum(np.arange(w.T) + 9, w.T - 1)
    for _ in range(reps):
        z = tr.copy().reset_index(drop=True); jj = np.array([g.choice(pool[i]) if len(pool[i]) else -1 for i in range(len(z))]); z = z[jj >= 0]; jj = jj[jj >= 0]; z['j'] = jj; t = z.t_in.values; z['px_in'] = np.where(z.tag == 'A10', w.p1000[t, jj], w.p1550[t, jj]); e = np.minimum(fwd[t], np.minimum(w.last[jj], w.T - 1)); z['t_out'] = np.maximum(e, t); z['px_out'] = w.ff[z.t_out.values, jj]; R.append(sm(z)['day_net'])
    print(f'rule 1 placebo ({reps} draws, same days, same clock, ATR% within 20%): 5/50/95 pct', q05(R), 'max', max(R)); H = [sm(tr[g.random(w.N)[tr.j.values] < .5])['day_net'] for _ in range(reps)]; print('rule 1 on random halves of the names', q05(H)); y = w.d.year.values[tr.t_in]
    for Y in range(2015, 2021): print('   without', Y, 'days of trading:', sm(tr[y != Y])['day_net'], end='')
    print()
    # --- rule 3
    tr = dip_signals(w); vol = shift(w.vol); E = np.vstack([np.zeros((1, w.N), bool), w.elig[:-1]]) & (shift(w.adv) >= 2e7) & (vol >= .03) & np.isfinite(w.o) & np.isfinite(w.c); sig = set(zip(tr.t_in, tr.j)); R = []; tx = tr[tr.t_in + 1 < w.T].reset_index(drop=True); pool = [[k for k in np.where(E[t] & np.isfinite(w.c[t + 1]))[0] if (t, k) not in sig] for t in tx.t_in]
    for _ in range(reps): jj = np.array([g.choice(p_) if len(p_) else -1 for p_ in pool]); z = tx[jj >= 0].copy(); jj = jj[jj >= 0]; t = z.t_in.values; z['j'] = jj; z['px_in'] = w.o[t, jj]; z['t_out'] = t + 1; z['px_out'] = w.c[t + 1, jj]; R.append(sm(z)['day_net'])
    print(f'rule 3 {sm(tr)["day_net"]} placebo (same mornings, random volatile names): 5/50/95 pct', q05(R), 'max', max(R)); H = [sm(tr[g.random(w.N)[tr.j.values] < .5])['day_net'] for _ in range(reps)]; print('rule 3 on random halves of the names', q05(H))
    t, j = tr.t_in.values, tr.j.values; M = tr.px_in.values * 0; pre = w.pre_c / w.pc - 1; E1 = np.vstack([np.zeros((1, w.N), bool), w.elig[:-1]]) & (shift(w.adv) >= 1e8); go = np.nanmean(np.where(E1, np.clip(w.o / w.pc - 1, -.3, .3), np.nan), 1); xo = (w.o / w.pc - 1)[t, j] - go[t]; tr['xo'] = xo; tr['g'] = tr.px_out / tr.px_in - 1; z = tr[tr.t_in >= w.d.searchsorted(pd.Timestamp('2015-01-01'))]
    for lab, k in (('still down 3% on the market at the open', z.xo <= -.03), ('dip already gone at the open', z.xo > -.03)): print(f'   {lab}: n {int(k.sum())} gross {1e4 * z.g[k].mean():.0f} bp, 2015-19 {1e4 * z.g[k & (w.d.year.values[z.t_in] < 2020)].mean():.0f} bp; portfolio', sm(tr[(tr.xo <= -.03) if 'still' in lab else (tr.xo > -.03)])['day_net'])
    print('rule 3 signals by volume of the pre-market print: dollars traded before the open, quantiles 10/50/90', np.nanquantile((w.pre_v * w.pre_c)[t, j], [.1, .5, .9]).round(0)); lo = (w.pre_v * w.pre_c)[t, j] < 20000; print('   portfolio without signals whose pre-market dollars were under $20k', sm(tr[~lo])['day_net'], 'n', int((~lo).sum()), '; only those', sm(tr[lo])['day_net'])
    y = w.d.year.values[tr.t_in]
    for Y in range(2015, 2021): print('   without', Y, sm(tr[y != Y])['day_net'], end='')
    print()

def merge():
    """seeds 1 and 2 were fitted one year per process: put the years together"""
    yr = lambda s, y: np.load(f'{W}/pred_s{s}_{y}.npy') if os.path.exists(f'{W}/pred_s{s}_{y}.npy') else np.mean([np.load(f'{W}/pred_s{s}_{y}_h{h}.npy') for h in (10, 20, 40)], 0)      # a year split by horizon: six members in each file, so the plain mean is the same committee
    for s in (1, 2): P = np.stack([yr(s, y) for y in range(2015, 2021)]); n = np.isfinite(P).sum(0); assert n.max() <= 1; np.save(f'{W}/pred_s{s}.npy', np.where(n > 0, np.nansum(P, 0), np.nan).astype('float32'))
def table():
    """every rule and every variant in one csv: results/deep/check_1.csv"""
    rows = []; add = lambda rule, var, s: rows.append(dict(rule=rule, variant=var, day_net=s['day_net'], DD=s['DD'], trades=s['n'], gross_bp=s['gross_bp'], net_bp=s['net_bp'], expo=s['expo'], **{f'y{2015 + i}': v for i, v in enumerate(s['years'])}))
    w = World(); fix_opens(w); m, q = mom_signals(w), dip_signals(w); f = lambda z, **k: simulate(w, z, 3, **k)[2]; w.on = 0; r = {}
    for nm, z in (('two_clock_volsize', m), ('dip1', q)):
        for lab, k in (('kit-size costs', dict(size='fixed', fixed=5e4 / 3)), ('actual size base', {}), ('actual size opt', dict(level='opt')), ('actual size x2', dict(mult=2.))): add(nm, lab, f(z, **k))
        r[nm] = simulate(w, z, 3)[0]
    add('two_clock_volsize', 'signal and fill at the close for both clocks', f(mom_signals(w, fill10='c', fill15='c'))); add('two_clock_volsize', '252-day high, any age', f(mom_signals(w, age=252, level_n=252))); add('dip1', 'fill 09:35', f(dip_signals(w, fill='p0935'))); add('dip1', 'fill 10:00', f(dip_signals(w, fill='p1000')))
    # joint neighbours, both rules, wider draw than before (120 each, new random seed)
    g = np.random.default_rng(2024)
    Z = [f(mom_signals(w, atr_min=g.choice([.03, .035, .04]), up10=g.choice([.07, .08, .09, .10]), up15=g.choice([.09, .10, .11, .12]), gapmax=g.choice([.12, .15, .2]), age=int(g.choice([400, 500, 600])), hold=int(g.choice([8, 9, 10, 11, 12])), lo=g.choice([4e6, 5e6, 7e6]), hi=g.choice([1.5e8, 2e8, 3e8]))) for _ in range(60)]; x = np.array([s['day_net'] for s in Z]); print('rule 1 NARROW joint neighbours: mean', x.mean().round(3), 'quantiles 10/50/90', np.quantile(x, [.1, .5, .9]).round(3)); add('two_clock_volsize', 'mean of 60 narrow joint neighbours', {**Z[0], 'day_net': x.mean().round(4), 'DD': np.mean([s['DD'] for s in Z]).round(1), 'n': int(np.mean([s['n'] for s in Z])), 'gross_bp': np.mean([s['gross_bp'] for s in Z]).round(1), 'net_bp': np.mean([s['net_bp'] for s in Z]).round(1), 'expo': np.mean([s['expo'] for s in Z]).round(3), 'years': np.mean([s['years'] for s in Z], 0).round(3)})
    Z = [f(dip_signals(w, vt=g.choice([.028, .03, .032, .035]), xt=g.choice([-.0275, -.03, -.0325, -.035]), xf=g.choice([-.09, -.1, -.12]), pvm=g.choice([.0075, .01, .0125, .015]), advm=g.choice([1.75e7, 2e7, 2.5e7, 3e7]))) for _ in range(60)]; x = np.array([s['day_net'] for s in Z]); print('rule 3 NARROW joint neighbours: mean', x.mean().round(3), 'quantiles 10/50/90', np.quantile(x, [.1, .5, .9]).round(3)); add('dip1', 'mean of 60 narrow joint neighbours', {**Z[0], 'day_net': x.mean().round(4), 'DD': np.mean([s['DD'] for s in Z]).round(1), 'n': int(np.mean([s['n'] for s in Z])), 'gross_bp': np.mean([s['gross_bp'] for s in Z]).round(1), 'net_bp': np.mean([s['net_bp'] for s in Z]).round(1), 'expo': np.mean([s['expo'] for s in Z]).round(3), 'years': np.mean([s['years'] for s in Z], 0).round(3)})
    w2 = World(repair=False); w2.elig = np.array(w2.D['elig']); A = author_scores(w2); z = np.load(f'{W}/rows.npz'); M = np.full(w.c.shape, np.nan, 'float32'); M[z['t'].astype(int), z['j'].astype(int)] = np.mean([np.load(f'{W}/pred_s{s}.npy') for s in (0, 1, 2)], 0)
    for nm, kk, ma in (('ml_sw_K3', 3, 1e6), ('ml_sw_K5_adv5M', 5, 5e6)):
        for lab, k in (('kit-size costs', dict(size='fixed')), ('actual size base', {}), ('actual size opt', dict(level='opt')), ('actual size x2', dict(mult=2.))): add(nm, 'author scores, ' + lab, ml_sim(w2, A, kk, minadv=ma, **k)[2])
        for lab, k in (('base', {}), ('opt', dict(level='opt')), ('x2', dict(mult=2.)), ('fill 10:00', dict(fill='p1000')), ('from 2016', dict(start='2016-01-01'))): s = ml_sim(w, M, kk, minadv=ma, **k)[2]; s['years'] = ([np.nan] + s['years']) if lab == 'from 2016' else s['years']; add(nm, 'my own committee (3 seeds), ' + lab, s)
        r[nm] = ml_sim(w2, A, kk, minadv=ma)[0]
    x = pd.DataFrame(rows); os.makedirs(f'{os.path.dirname(HERE)}/results/deep', exist_ok=True); x.to_csv(f'{os.path.dirname(HERE)}/results/deep/check_1.csv', index=False); print(x[['rule', 'variant', 'day_net', 'DD', 'trades', 'gross_bp', 'expo']].to_string()); print('correlation of daily returns'); print(pd.DataFrame(r).corr().round(2).to_string())


if __name__ == '__main__': globals()[sys.argv[1]](*sys.argv[2:])
