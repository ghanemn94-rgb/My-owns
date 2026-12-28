"""Stress tests that apply to any rule given as (score, sell, places)."""
from aud import *
def rights_loss(D):
    """fraction of a holding lost on the ex-day when the rights of a rights issue are worth nothing to the holder (events found on the tick grid, not bonus issues)"""
    B = pd.read_csv(ROOT + '/rawbreaks.csv'); B['date'] = pd.to_datetime(B.date); B = B[B.kind.str.startswith('search') & (B.g > 1.02) & B.code.isin(D.codes)]; X = np.zeros((D.T, D.C)); L = []; d = pd.DatetimeIndex(D.dates); pos = {int(c): j for j, c in enumerate(D.codes)}
    for b in B.itertuples():
        t = int(d.searchsorted(b.date)); X[min(t, D.T - 1), pos[b.code]] = 1 - 1 / b.g; L.append((b.code, str(b.date.date()), round(b.g, 3)))
    return X, L
def tests(D, S, k, name, seeds=20, start=None):
    q, x = S; run = lambda **kw: account(D, q, x, k, **kw); f = lambda R: np.round(split(D, R), 4); R0 = run(); print('=====', name, 'base', f(R0), 'avg %.4f dd %.1f trades %d' % (avg(R0.eq), dd(R0.eq), len(R0.tr)), 'without best 10 %.4f, without best 30 %.4f' % (nobest(R0), nobest(R0, 30)))
    X, L = rights_loss(D); H = [(int(D.codes[r.c]), str(D.dates[t]), round(float(X[t, r.c]), 2)) for r in R0.tr.itertuples() for t in np.flatnonzero(X[:, r.c]) if r.in_ < t < r.out]; print('rights issues met while holding', H); print('  rights worth nothing to the holder', f(run(rights=X)))
    susp = [c for c in range(D.C) if D.halal[c] and D.lastrow[c] < D.T - 60]; print('  every halal share that stopped trading is worth 0 (mergers and long suspensions too)', [int(D.codes[c]) for c in susp], f(run(deadpay={c: 0. for c in susp})))
    held = [(int(D.codes[r.c]), str(D.dates[r.in_]), str(D.dates[min(r.out, D.T - 1)]), round(r.ret, 2), r.how) for r in R0.tr.itertuples() if r.c in susp and r.in_ <= D.lastrow[r.c] and r.out >= D.lastrow[r.c]]; print('  held when trading stopped', held)
    for hz in (.004, .01, .02):
        z = []; n = []
        for s in range(seeds): die = np.random.default_rng(100 + s).random((D.T, D.C)) < hz / 250; R = run(die=die); z.append(rate(R.eq)); n.append((R.tr.how == 'dead').sum())
        print('  random deaths, %.1f%% of shares a year worth 0: deaths met %.1f, mean %.4f median %.4f worst %.4f' % (100 * hz, np.mean(n), np.mean(z), np.median(z), min(z)))
    print('  signal one session late', np.round(split(D, account(D, np.vstack([np.full((1, D.C), np.nan), q[:-1]]), np.vstack([np.zeros((1, D.C), bool), x[:-1]]), k)), 4))
    oneprice = D.high == D.low; NB = D.noBuy | (D.gap > .05) | oneprice; NSl = D.noSell | (D.gap < -.05) | oneprice; print('  no buy when the open is 5% or more up, no sale when 5% or more down, none on a one-price day', f(run(noBuy=NB, noSell=NSl)))
    print('  buy at worse of open and vwap, sell at open', f(run(buypx=np.fmax(D.open, D.vwap))), ' buy at open, sell at worse', f(run(sellpx=np.fmin(D.open, D.vwap)))); half = D.tick / 2
    print('  open plus/minus half a tick', f(run(buypx=D.open + half, sellpx=np.maximum(D.open - half, half))), ' one full tick', f(run(buypx=D.open + 2 * half, sellpx=np.maximum(D.open - 2 * half, half))))
    print('  order at most 0.5% of median', f(run(part=.005)), ' dividends after 5% tax', f(run(div=D.div * .95)), ' no dividends', f(run(div=D.div * 0)))
    tr = R0.tr; tr = tr[tr.in_ < D.T]; v = tr.paid / D.value[tr.in_, tr.c]; gp = D.gap[tr.in_, tr.c]; print('  bought value as part of the value really traded that day: median %.4f p95 %.4f max %.4f' % tuple(np.quantile(v, [.5, .95, 1]))); print('  gap at the buying open: mean %.4f p95 %.4f max %.4f; buys at an open 9%% or more up: %d; buys on a one-price day: %d' % (gp.mean(), np.quantile(gp, .95), gp.max(), (gp > .09).sum(), oneprice[tr.in_, tr.c].sum()))
    y = [account(D, q, x, k, start=int(np.searchsorted(D.dates, np.datetime64(f'{a}-01-01')) if a > 2010 else D.i0), end=int(np.searchsorted(D.dates, np.datetime64(f'{a + 1}-01-01')))).eq for a in range(2010, 2021)]; print('  account reset each year, % a session by year', {2010 + i: round(rate(e), 3) for i, e in enumerate(y)}, 'joined %.4f' % (100 * (np.exp(sum(np.log(e[-1] / e[0]) for e in y) / sum(len(e) - 1 for e in y)) - 1)))
    return R0
if __name__ == '__main__':
    import rules_a; D = load()
    for w in ('a1', 'a2'): q, x, on, m = rules_a.signals(D, w); R = tests(D, (q, x), 12, w)
    U = univ(D); on = on[:, None]; z = []
    for s in range(30): z.append(split(D, account(D, np.where(U & on, np.random.default_rng(s).random(U.shape), np.nan), np.repeat(~on, D.C, 1) | (np.random.default_rng(900 + s).random(U.shape) < 1 / 20), 12)))
    print('random halal shares, same phase, 12 places, about 20 sessions: median', np.median(z, 0).round(4), 'best', np.max(z, 0).round(4)); z = []
    for s in range(30): z.append(split(D, account(D, np.where(U, np.random.default_rng(s).random(U.shape), np.nan), np.random.default_rng(900 + s).random(U.shape) < 1 / 20, 12)))
    print('random halal shares, no phase: median', np.median(z, 0).round(4))
