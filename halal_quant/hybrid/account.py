"""One plain CASH account shared by all sleeves of the hybrid (no borrowing, no shorting, idle cash earns 0).

run(D, trades, W, ...)   trades: {sleeve: DataFrame}. Columns: t_in s_in j t_out s_out px_in px_out k_in k_out score w
    t_*  panel row, s_* clock slot (SLOT below), px_* split-adjusted fill, k_* cost kind ('open' 'close' 'stop' 'ah' 'limit' 'mid'), w = share of the sleeve's budget for this position
W: DataFrame [date x sleeve] target share of equity. Row t may only use information known before the open of day t.
Rules of the account
  * settlement T+1. Money from a sale of day t is unsettled until t+1. It may buy something held at least overnight, never a same-day round trip. A same-day round trip needs settled money.
  * proceeds of a slot can be spent from the NEXT slot of the day on, never in the same auction; what is sold at 15:50 cannot pay for the closing auction either.
  * a purchase is cut to the sleeve's budget, the cash at hand, `part` of the 20-day dollar volume and `cap` of equity per name over all sleeves; orders under $500 or under a quarter of the wanted size are skipped.
  * long holdings are trimmed (or topped up if the sleeve is in `topup`) at 09:35 of a day on which the sleeve's weight moved by more than `band`.
  * night sleeve may also use `idle` of the cash nobody else needs that evening. `reserve` = share of the same-day sleeves' budget that is always left in cash overnight for the next morning.
Costs: two.costs at the real order size (half-spread by liquidity x kind, impact 0.5 x vol x sqrt(order / dollar volume), $0.015 a share min $1.89 + 15% VAT)."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import numpy as np, pandas as pd, two as X; K = X.K
SLOT = dict(o=0, p0935=1, p1000=2, p1030=3, p1200=4, p1530=5, p1550=6, c=7); SAME = ('scalp', 'day'); COLS = 't_in s_in j t_out s_out px_in px_out k_in k_out score w'.split()
def geo(r): return 100 * np.expm1(np.log1p(r).mean())
class Cost:
    """scalar version of two.costs (test_hybrid.py checks that both agree)"""
    def __init__(s, D, level='base', mult=1.):
        if '_vol' not in D: D['_vol'] = pd.DataFrame(np.log(np.asarray(D['c']) / np.asarray(D['pc']))).rolling(20, min_periods=10).std().values
        s.px, s.adv, s.mc, s.vol, s.b, s.level, s.m = D['raw_c'], D['adv'], D['mc'], D['_vol'], level == 'base', level, mult; s.f = dict(open=2., close=1., stop=3., ah=4., mid=1.5, limit=0.) if s.b else dict(open=1.5, close=.7, stop=1.5, ah=2., mid=1., limit=0.); s.h = {}
        s.floor = D.get('tick_floor')                                   # optional [day] half-spread floor in raw dollars (before decimal prices)
    def __call__(s, t, j, kind, usd):
        q = (t, j)
        if q not in s.h:
            px, adv, mc = float(s.px[t, j]), float(s.adv[t, j]), float(s.mc[t, j]); adv = max(adv if adv == adv else 1e5, 5e4); h = float(K.hs(px, adv, mc, s.level)); h = max(h, .0075 if s.b else .004) if adv < 1e6 else h; v = float(s.vol[t, j]); s.h[q] = px, adv, (max(h, s.floor[t] / px) if s.floor is not None else h), (v if v == v else .03)
        px, adv, h, v = s.h[q]; usd = max(usd, 1.); c = max(.015 * usd / px, 1.89) * 1.15 / usd if s.b else max(.005 * usd / px, 1.) / usd
        if kind == 'limit': r = c
        else: r = h * s.f[kind] + (.5 if s.b else .25) * v * (usd / adv) ** .5 + c
        return s.m * (r if r == r else .01)
def fix(x, sleeve):
    x = x.copy()
    for k, v in dict(s_in=0, s_out=0, k_in='open', k_out='open', score=0., w=1.).items():
        if k not in x: x[k] = v
    assert ((x.t_out > x.t_in) | ((x.t_out == x.t_in) & (x.s_out > x.s_in))).all(), f'{sleeve}: exit before entry'; assert (sleeve in SAME) or (x.t_out > x.t_in).all(), f'{sleeve}: same-day round trip'; assert np.isfinite(x[['px_in', 'px_out', 'w']].values).all() and (x.px_in > 0).all(); return x[COLS]
def run(D, trades, W, start=None, end=None, cash0=5e4, level='base', mult=1., part=.01, cap=1., idle=0., idle_to='night', reserve=1., band=.05, topup=(), overlay=None, drop=None, log=False):
    d = D['dates']; a, b = (d.searchsorted(pd.Timestamp(z), s) for z, s in ((start or X.WIN[D['era']][0], 'left'), (end or X.WIN[D['era']][1], 'right'))); C = Cost(D, level, mult); adv = D['adv']; cl = D['c']; p35 = D['p0935']; op = D['o']; L_ = np.asarray(D['lastidx']); S = list(trades); W = W.reindex(d[a:b])[S].fillna(0.).values; assert (W >= -1e-9).all() and (W.sum(1) <= 1 + 1e-6).all(), 'weights must be >= 0 and sum to at most 1'
    G = {}
    for i, s in enumerate(S):
        x = fix(trades[s], s); x = x[(x.t_in >= a) & (x.t_in < b)]; x = x[~x.j.isin(drop)] if drop is not None else x; x = x.sort_values(['t_in', 's_in', 'score'], ascending=[True, True, False], kind='stable')
        for r in x.itertuples(index=False): G.setdefault((r.t_in, r.s_in), []).append((i, r))
    SM = [s in SAME for s in S]; ni = S.index(idle_to) if idle_to in S else -1; T1 = [s in topup for s in S]; res = reserve * sum(W[:, i] for i in range(len(S)) if SM[i]) if any(SM) else np.zeros(b - a)
    settled = cash0; uns = 0.; pos = []; E = cash0; peak = cash0; eq = np.empty(b - a); ex = np.empty((b - a, len(S))); led = []; last_w = np.zeros(len(S)); turn = 0.; minc = 0.
    def sell(p, t, px, kind, frac=1.):
        nonlocal uns, turn
        sh = p['sh'] * frac; v = sh * px; te = min(t, int(L_[p['j']]), len(d) - 1); g = v * (1 - C(te, p['j'], kind, v)); uns_new.append(g); turn += v; led.append((p['i'], p['j'], p['t'], t, p['px0'], px, p['cost'] * frac, g - p['cost'] * frac)); p['cost'] *= 1 - frac; p['sh'] -= sh
    for t in range(a, b):
        settled += uns; uns = 0.; uns_new = []; g6 = 0.; E0 = E; w = W[t - a]; m = 1. if overlay is None else overlay(t, eq[:t - a], cash0); peak = max(peak, E0)
        for s in range(8):
            pos[:] = [p for p in pos if p['sh'] > 1e-9]; settled_, uns_ = settled, uns - (g6 if s == 7 else 0.)                                                                                       # money that was there before this slot
            for p in [p for p in pos if p['to'] == t and p['so'] == s or p['to'] < t]: sell(p, t, p['xo'], p['ko']); pos.remove(p)
            if s == 1:                                                                                                          # weights moved: trim or top up what is held
                for i in range(len(S)):
                    if SM[i] or abs(w[i] * m - last_w[i]) <= band: continue
                    last_w[i] = w[i] * m; mine = [p for p in pos if p['i'] == i and p['to'] > t]; v = sum(p['sh'] * p['lp'] for p in mine); B = w[i] * m * E0
                    if v > B * 1.02 and v > 0:
                        for p in mine:
                            q = float(p35[t, p['j']]); q = q if q == q else float(op[t, p['j']])
                            if q == q and p['sh'] * q * (1 - B / v) >= 500: sell(p, t, q, 'open', 1 - B / v)
                    elif T1[i] and v > 0 and B > v * 1.1:
                        for p in mine:
                            q = float(p35[t, p['j']]); x = min(p['sh'] * p['lp'] * (B / v - 1), part * float(adv[t - 1, p['j']]), max(0., (settled_ + uns_) / 1.01), cap * E0 - p['sh'] * p['lp'])
                            if q == q and x >= 500:
                                c = x * (1 + C(t, p['j'], 'open', x)); h_ = settled_ + uns_
                                if c > h_: x *= .999 * h_ / c; c = x * (1 + C(t, p['j'], 'open', x))
                                u = min(uns, c); uns -= u; settled -= c - u; uns_ -= u; settled_ -= c - u; p['sh'] += x / q; p['cost'] += c; turn += x
            for i, r in G.get((t, s), ()):
                same = r.t_out == t; have = settled_ if same else settled_ + uns_; bud = w[i] * m * E0
                if i == ni and idle: bud = min(max(bud, bud + idle * max(0., settled_ + uns_ - res[t - a] * m * E0 - bud - (1 - m) * E0)), E0)
                if not same: have -= res[t - a] * m * E0 if i == ni else 0.
                if bud < 500 or any(p['i'] == i and p['j'] == r.j for p in pos): continue
                held = sum(p['sh'] * p['lp'] for p in pos if p['i'] == i); name = sum(p['sh'] * p['lp'] for p in pos if p['j'] == r.j); want = min(r.w * bud, cap * E0, part * float(adv[t - 1, r.j])); usd = min(want, bud * 1.001 - held, have / 1.01, cap * E0 - name)
                if not usd >= max(500., .25 * want): continue
                c = usd * (1 + C(t, r.j, r.k_in, usd))
                if c > have: usd *= .999 * have / c; c = usd * (1 + C(t, r.j, r.k_in, usd))
                if same: settled -= c; settled_ -= c
                else: u = min(uns_, c); uns -= u; uns_ -= u; settled -= c - u; settled_ -= c - u
                turn += usd; pos.append(dict(i=i, j=r.j, sh=usd / r.px_in, lp=r.px_in, t=t, to=r.t_out, so=r.s_out, xo=r.px_out, ko=r.k_out, px0=r.px_in, cost=c)); minc = min(minc, settled)
            g6 = sum(uns_new) if s == 6 else g6; uns += sum(uns_new); uns_new = []                     # what is sold at 15:50 comes too late for an order in the closing auction
        v = np.zeros(len(S))
        for p in pos:
            q = float(cl[t, p['j']])
            if q == q: p['lp'] = q
            v[p['i']] += p['sh'] * p['lp']
        E = settled + uns + v.sum(); eq[t - a] = E; ex[t - a] = v / E; assert settled > -1e-6 and uns > -1e-6, 'negative cash'
    r = pd.Series(eq, d[a:b]); r = r / r.shift().fillna(cash0) - 1; tr = pd.DataFrame(led, columns='sleeve j t_in t_out px_in px_out cost pnl'.split()); tr['sleeve'] = [S[i] for i in tr.sleeve]; tr['net'] = tr.pnl / tr.cost
    return dict(r=r, eq=pd.Series(eq, d[a:b]), tr=tr, ex=pd.DataFrame(ex, d[a:b], S), s=stats(r, cash0, turn))
def stats(r, cash0=5e4, turn=np.nan):
    e = (1 + r).cumprod(); mo = (1 + r).groupby([r.index.year, r.index.month]).prod() - 1; y = {int(k): round(100 * ((1 + q).prod() - 1), 1) for k, q in r.groupby(r.index.year)}
    return dict(day=round(geo(r), 4), month=round(100 * mo.mean(), 2), month_geo=round(100 * np.expm1(np.log1p(r).mean() * 21), 2), med_month=round(100 * mo.median(), 2), m10=round(100 * (mo >= .10).mean(), 1), mneg=round(100 * (mo < 0).mean(), 1), CAGR=round(100 * np.expm1(252 * np.log1p(r).mean()), 1), DD=round(100 * (e / np.maximum(e.cummax(), 1) - 1).min(), 1), sharpe=round(r.mean() / r.std() * 252 ** .5, 2) if r.std() > 0 else 0., vol=round(100 * r.std() * 252 ** .5, 1), end=round(cash0 * e.iloc[-1]), years=y, turn=turn)
def flat(D, names, w): return pd.DataFrame({n: float(x) for n, x in zip(names, np.broadcast_to(w, len(names)))}, index=D['dates'])
def show(tag, q): s = q['s'] if 's' in q else q; print(f"{tag[:44]:44s} day {s['day']:+.3f} | month {s['month']:+6.2f} (geo {s['month_geo']:+.2f}, >=10%: {s['m10']:.0f}% of months) CAGR {s['CAGR']:+.1f} DD {s['DD']:.0f} Sh {s['sharpe']:.2f} end {s['end']:,} {s['years']}", flush=True)
