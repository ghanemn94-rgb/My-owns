"""a1_wide_range and a2_cheap_beta written again from the rule texts."""
from aud import *
def daily(D):
    r = np.full_like(D.last, np.nan); r[1:] = (D.last[1:] + D.div[1:]) / D.last[:-1] - 1; return r
def market(D, U, r): return np.array([np.mean(r[t][U[t] & np.isfinite(r[t])]) if (U[t] & np.isfinite(r[t])).any() else 0. for t in range(D.T)])
def is_on(m, look=20, up=.02, panic=-.05, days=60):
    on = np.zeros(len(m), bool)
    for t in range(len(m)):
        if t >= look - 1 and m[t - look + 1:t + 1].sum() > up: on[t] = True
        if (m[max(0, t - days + 1):t + 1] < panic).any(): on[t] = True
    return on
def wide(D, U, r):
    G = np.cumprod(1 + np.where(np.isfinite(r), r, 0.), 0) / D.last                  # turns a price of day t into the total-return unit
    h = np.where(np.isfinite(D.high), D.high, D.last) * G; l = np.where(np.isfinite(D.low), D.low, D.last) * G; x = np.full_like(h, np.nan); s = np.zeros_like(h)
    for t in range(59, D.T): x[t] = h[t - 59:t + 1].max(0) / l[t - 59:t + 1].min(0)
    x[D.age < 60] = np.nan; big = np.zeros(h.shape, bool); big[1:] = D.val0[1:] / D.med[:-1] > 5
    for t in range(D.T): s[t] = big[max(0, t - 4):t + 1].any(0)
    p = pctrank(x, U); return np.where(np.isfinite(p), p, .5) - s
def cheap(D, U, r, m):
    R = np.where(np.isfinite(r), r, 0.); b = np.full_like(R, np.nan)
    for t in range(59, D.T): M = m[t - 59:t + 1]; X = R[t - 59:t + 1]; dm = M - M.mean(); b[t] = dm @ (X - X.mean(0)) / (dm @ dm)
    b[D.age < 60] = np.nan; p1 = pctrank(D.raw, U); p2 = pctrank(b, U); return 1 - np.where(np.isfinite(p1), p1, .5) + np.where(np.isfinite(p2), p2, .5)
def signals(D, which, keep=.6, minval=1e6, **ph):
    U = univ(D, minval); r = daily(D); m = market(D, univ(D), r); on = is_on(m, **ph); s = wide(D, U, r) if which == 'a1' else cheap(D, U, r, m)
    top = pctrank(s, U) > keep; q = np.where(U & on[:, None], s, np.nan); return q, ~on[:, None] | (U & ~top), on, m
if __name__ == '__main__':
    D = load(); print('sessions', D.T, 'first scored', D.dates[D.i0], 'universe median size', int(np.median(univ(D)[D.i0:].sum(1))))
    for w in ('a1', 'a2'):
        q, x, on, m = signals(D, w); print('=====', w, 'share of days on %.3f' % on[D.i0:].mean())
        for nm, kw in (('base', {}), ('double cost', dict(cost=.004)), ('zero cost', dict(cost=0.)), ('worst fill', dict(buypx=np.fmax(D.open, D.vwap), sellpx=np.fmin(D.open, D.vwap))), ('vwap fill', dict(buypx=D.vwap, sellpx=D.vwap)), ('no size limit', dict(part=1e9))):
            R = account(D, q, x, 12, **kw); print(f'{nm:14s} all/2010-16/2017-20', np.round(split(D, R), 4), 'avg %.4f dd %.1f trades %d no best 10 %.4f' % (avg(R.eq), dd(R.eq), len(R.tr), nobest(R)))
            if nm == 'base': print(years(R), {a: round(float(b)) for a, b in R.n.items()}); R0 = R
        best = R0.tr.sort_values('gain').tail(10); bl = set(zip(best.c, best.dec)); print('ten best buys never made, account run again: %.4f' % rate(account(D, q, x, 12, block=bl).eq))
        best['code'] = D.codes[best.c]; best['i'] = D.dates[best.in_]; best['o'] = D.dates[np.minimum(best.out, D.T - 1)]; print(best[['code', 'i', 'o', 'ret', 'gain']].round(3).to_string())
