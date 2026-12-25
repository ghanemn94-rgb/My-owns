"""Fourth search: one account that works twice a day. Night leg = two_ml.overnight (buy 15:50, sell next opening print). Day leg = two_events.sameday (results gap-up: buy the opening print, sell 15:50 of the same day).
sim(D, N, Y, K_, mode, share, level, mult): one equity path, whole-dollar orders priced at their real size (half-spread, impact 0.5 x vol x sqrt(order / dollar volume), commission), at most 1% of 20-day dollar volume per order, idle cash earns 0, never more invested than the equity.
mode 'swing'  sale money may be used at once. Needs an account that lets unsettled money trade (a margin-type account used WITHOUT borrowing: no loan, no interest). NOT possible in a plain cash account
mode 'cash'   plain cash account, T+1: the day leg may only spend money settled before that morning, so `share` of the equity is kept out of the night leg for it; night purchases may use today's sale money because they are sold on the settlement day"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import two as X, numpy as np, pandas as pd
def geo(r): return 100 * np.expm1(np.log1p(r).mean())
def sim(D, N, Y, K_=1, mode='swing', share=0., level='base', mult=1., start=None, end=None, cash0=5e4, part=.01, drop=None):
    d = D['dates']; a, b = (d.searchsorted(pd.Timestamp(z), s) for z, s in ((start or X.WIN[D['era']][0], 'left'), (end or X.WIN[D['era']][1], 'right'))); adv = np.asarray(D['adv']); G = lambda z: {int(k): g for k, g in z.groupby('t_in')}
    if drop is not None: N, Y = N[~N.j.isin(drop)], Y[~Y.j.isin(drop)]
    N, Y = G(N.sort_values(['t_in', 'score'], ascending=[True, False], kind='stable')), G(Y); cost = lambda t, j, k, usd: mult * float(X.costs(D, np.array([t]), np.array([j]), k, max(usd, 500.), level)[0]); E = cash0; held = []; settled = cash0; eq = np.empty(b - a); L = []
    for t in range(a, b):
        E0 = E; fresh = 0.; keep = []
        for (to, j, usd, pi, po, ci) in held:                                                                                     # night positions leave at the first opening print they get
            if to > t: keep.append((to, j, usd, pi, po, ci)); continue
            v = usd * po / pi; co = cost(min(t, int(D['lastidx'][j]), len(d) - 1), j, 'open', v); pnl = v * (1 - co) - usd * (1 + ci); E += pnl; fresh += v * (1 - co); L.append((t, j, 'night', usd, po / pi - 1, pnl))
        held = keep; free = E - sum(h[2] for h in held) if mode == 'swing' else settled; used = 0.; back = 0.
        for r in (Y[t].itertuples() if t in Y else ()):
            usd = min(r.w * (E0 if mode == 'cash' else E), part * adv[t - 1, r.j], (free - used) / 1.01)
            if usd < 500: continue
            ci, co = cost(t, r.j, 'open', usd), cost(t, r.j, 'close', usd); pnl = usd * (r.px_out * (1 - co) / r.px_in - 1 - ci); E += pnl; used += usd * (1 + ci); back += usd * r.px_out / r.px_in * (1 - co); L.append((t, r.j, 'day', usd, r.px_out / r.px_in - 1, pnl))
        cash = E - sum(h[2] * (1 + h[5]) for h in held); room = cash - (share * E if mode == 'cash' else 0.); spent = 0.; n = 0; S0 = settled - used if mode == 'cash' else 0.
        for r in (N[t].itertuples() if t in N else ()):
            if n == K_ or r.j in [h[1] for h in held]: continue
            usd = min(E / K_, part * adv[t - 1, r.j], (room - spent) / 1.01)
            if usd < 500: continue
            ci = cost(t, r.j, 'close', usd); held.append((int(r.t_out), r.j, usd, r.px_in, r.px_out, ci)); spent += usd * (1 + ci); n += 1
        if mode == 'cash': settled = cash - spent                                                                                 # everything sold today settles before tomorrow's open; what was bought tonight is gone
        eq[t - a] = E                                                                                                            # night positions are carried at cost until sold: the result of a night lands on the next day
    r = pd.Series(eq, d[a:b]); r = r / r.shift().fillna(cash0) - 1; e = (1 + r).cumprod(); tr = pd.DataFrame(L, columns='t j leg usd gross pnl'.split()); yr = {int(y): round(geo(q), 3) for y, q in r.groupby(r.index.year)}
    return dict(r=r, tr=tr, s=dict(day_net=round(geo(r), 4), DD=round(100 * (e / e.cummax() - 1).min(), 1), sharpe=round(r.mean() / r.std() * 252 ** .5, 2), end_cash=round(eq[-1]), nights=int((tr.leg == 'night').sum()), days=int((tr.leg == 'day').sum()), years=yr))
def legs(D, K_=1, level='base'):
    import two_ml as M, two_events as V
    return M.overnight(D, K_=K_, level=level), V.sameday(D, level=level, out='p1550')
if __name__ == '__main__':
    out = {}
    for e in ('old', 'design'):
        D = X.load(e)
        for K_ in (1, 2):
            N, Y = legs(D, K_); Z = N.iloc[:0], Y.iloc[:0]
            for nm, n, y, k in (('night+day', N, Y, {}), ('night+day x2', N, Y, dict(mult=2.)), ('night only', N, Z[1], {}), ('day only', Z[0], Y, {}), ('cash account, half kept for the day leg', N, Y, dict(mode='cash', share=.5)), ('cash account, third kept', N, Y, dict(mode='cash', share=1 / 3))): r = sim(D, n, y, K_, **k); print(e, 'K', K_, nm, r['s'], flush=True)
