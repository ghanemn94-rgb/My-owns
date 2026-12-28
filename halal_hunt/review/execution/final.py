"""Step 4 end and step 5. Realistic fills and costs, and is the fading real. After the result; checks only."""
from sims import *
import tables as TB
E = TB.E; day = P.dates; tnew = np.datetime64('2025-06-29'); tz = np.datetime64('2026-01-01')
if __name__ == '__main__':
    A_ = pd.read_pickle(TMP + '/A.pkl')['1h']; Bx = E.merge(A_[['code', 'row', 'h1']], on=['code', 'row'])
    for s in (1, -1): x = Bx[Bx.side == s]; print('side', s, 'first hour', round(100 * s * (x.h1 - 1).mean(), 3), 'day average same rows', round(100 * s * x.vwap.mean(), 3), 'n', len(x))
    x = Bx[Bx.side == 1]; rng = np.random.default_rng(1); q = []
    for _ in range(4000): i = rng.integers(0, len(x), len(x)); q.append((x.h1.values[i] - 1).mean() / x.vwap.values[i].mean())
    print('buys: first hour / day average move, ratio', round((x.h1 - 1).mean() / x.vwap.mean(), 2), 'range 10-90%', np.quantile(q, [.1, .9]).round(2))
    L = pd.read_csv(H + '/results/sealed_saudi_daily.csv', index_col=0, parse_dates=True); lead = L.iloc[:, 0]; bk = L['equal-weight halal basket']; z = lead[lead.index >= '2024-01-23']; print('lead account 2024-01-23 to end, % a session', round(100 * ((z.iloc[-1] / lead[lead.index < '2024-01-23'].iloc[-1]) ** (1 / len(z)) - 1), 4))
    # start-day noise: same rule started on 20 successive days, open against first-hour fills
    d = []
    for k in range(0, 40, 2): o = perday(sim(a=a24 + k)[0]); d.append((o, perday(sim(H1, H1, a=a24 + k)[0]), perday(sim(H1, O, a=a24 + k)[0]), perday(sim(B2=H1, mode=2, a=a24 + k)[0])))
    d = np.array(d); print('2024-26, 20 start days, mean (sd): open', d[:, 0].mean().round(4), d[:, 0].std().round(4), '| first hour both', d[:, 1].mean().round(4), '| first hour buys', d[:, 2].mean().round(4), '| auction with own cash, rest first hour', d[:, 3].mean().round(4))
    # realistic cost by period: commission + part of the spread + own price effect
    def rows(c1, c2, c3):                                                        # 2021-28 Jun 2025 | to end 2025 | 2026
        return np.where(day < tnew, c1, np.where(day < tz, c2, c3))[:, None]
    F1 = np.where(np.arange(T)[:, None] >= a24, H1, V)                           # late buys: first-hour average where it exists, day average before
    SC_ = {'low    0.22 / 0.21 / 0.09': (.0022, .0021, .0009), 'middle 0.30 / 0.28 / 0.16': (.0030, .0028, .0016), 'high   0.37 / 0.35 / 0.23': (.0037, .0035, .0023), 'middle, full commission in 2026 too': (.0030, .0028, .0028), 'today: 0.16 in every year': (.0016,) * 3, '0.20 in every year (cost of the lead)': (.0020,) * 3}   # commission 0.175 (0.055 in 2026) + half a spread 0.07/0.05/0.05 + own price effect 0.06 (low: none, high: 0.12)
    a23 = int(np.searchsorted(P.dates, np.datetime64('2024-01-01')))
    for n, c in SC_.items():
        x = rows(*c); f = lambda B, Sx, B2, m, **q: sim(B * (1 + x), Sx * (1 - x), cost=0., B2=B2 * (1 + x), mode=m, **q)[0]
        print(n, end=' '); show('official open', f(O, O, O, 0), i0); show('    sales in the auction, buys with cash there in the auction, rest later (first hour / day average)', f(O, O, F1, 2), i0); show('    both sides at the later average', f(F1, F1, F1, 0), i0); show('    fresh account 2024-26, sales in the auction, rest later', f(O, O, F1, 2, a=a24), a24); show('    fresh account 2024-26, both at first-hour average', f(F1, F1, F1, 0, a=a24), a24)
        for k in (.65, 1., 1.6): G1 = O * (1 + k * (V / O - 1)); print(f'    2021-23 only, later price = open + {k} x (day average - open): both sides later', round(perday(f(G1, G1, G1, 0, b=a23)), 3), ' auction with own cash, rest later', round(perday(f(O, O, G1, 2, b=a23)), 3), ' official open', round(perday(f(O, O, O, 0, b=a23)), 3))

    print('\n== 5'); Ld = pd.read_csv(H + '/results/design_saudi_daily.csv', index_col=0, parse_dates=True); kd = [c for c in Ld.columns if 'b2' in c][0]; bkd = [c for c in Ld.columns if 'equal-weight' in c][0]
    lr = lambda s: pd.Series(np.diff(np.log(np.r_[lib.CAPITAL, s.values])), s.index); r = lr(lead); rb = lr(bk); r0 = lr(Ld[kd].dropna()); rb0 = lr(Ld[bkd].dropna())
    def test(x, w1, w2, nm):
        a, b_ = 100 * x[w1].values, 100 * x[w2].values; L_ = 20; boot = lambda v: np.array([np.concatenate([v[i:i + L_] for i in rng.integers(0, len(v) - L_, len(v) // L_ + 1)])[:len(v)].mean() for _ in range(5000)]); A1, B1 = boot(a), boot(b_); dd = b_.mean() - a.mean(); s = np.sqrt(A1.var() + B1.var())
        print(f'{nm:52s} first {a.mean():.3f} +- {A1.std():.3f}  second {b_.mean():.3f} +- {B1.std():.3f}  difference {dd:.3f} +- {s:.3f}, t {dd/s:.2f}, two-sided p {2*(1-__import__("scipy.stats").stats.norm.cdf(abs(dd/s))):.3f}; second above zero p {1-__import__("scipy.stats").stats.norm.cdf(b_.mean()/B1.std()):.3f}')
    e_ = r.index < '2024-01-01'; test(r, e_, ~e_, 'b2 log return, 2021-23 v 2024-26'); test(r - rb, e_, ~e_, 'b2 minus halal basket'); be = np.cov(r, rb)[0, 1] / rb.var(); print('beta to basket', round(be, 2)); test(r - be * rb, e_, ~e_, 'b2 minus beta x basket')
    ex0 = r0 - rb0; print('design b2 minus basket by year', ex0.groupby(ex0.index.year).mean().mul(100).round(3).to_dict()); ex = r - rb; print('sealed b2 minus basket by year', ex.groupby(ex.index.year).mean().mul(100).round(3).to_dict())
    # all 20 ways to split six years 3/3: how often is the gap this large
    from itertools import combinations; yy = np.array([.2350, .1141, .1856, .0235, -.0255, -.0183]); g = [abs(yy[list(c)].mean() - np.delete(yy, c).mean()) for c in combinations(range(6), 3)]; print('six yearly figures, share of the 20 splits with a gap at least as large', np.mean(np.array(g) >= abs(yy[:3].mean() - yy[3:].mean()) - 1e-12))
    # rank correlation per day
    Un = lib.universe(P); ic, dy = [], []; oc = {k: [] for k in ('open->avg', 'avg->close', 'close->+4')}
    for t in range(P.i0, i1 - 7):
        f = np.log(P.close_ff[t + 5] / P.close_ff[t + 1]); m = Un[t] & np.isfinite(G.score[t]) & np.isfinite(f)
        if m.sum() > 20: ic.append(pd.Series(G.score[t][m]).corr(pd.Series(f[m]), method='spearman')); dy.append(day[t])
    ic = pd.Series(ic, pd.DatetimeIndex(dy)); print('rank correlation by year', ic.groupby(ic.index.year).mean().round(4).to_dict()); s1 = ic[(ic.index >= '2021') & (ic.index < '2024')]; s2 = ic[ic.index >= '2024']; s0 = ic[ic.index < '2021']
    def nw(x, l=10): v = x.values - x.mean(); s = (v ** 2).mean() + 2 * sum((1 - k / (l + 1)) * (v[k:] * v[:-k]).mean() for k in range(1, l + 1)); return np.sqrt(s / len(v))
    for a, b_, n in ((s1, s2, '2021-23 v 2024-26'), (s0, ic[ic.index >= '2021'], '2010-20 v 2021-26')): dd = b_.mean() - a.mean(); s = np.hypot(nw(a), nw(b_)); print('rank correlation', n, round(a.mean(), 4), '+-', round(nw(a), 4), '|', round(b_.mean(), 4), '+-', round(nw(b_), 4), 'difference', round(dd, 4), 't', round(dd / s, 2))
    # where the excess of the five best scores is earned
    st = cb.rules(P, G, timing=True)[0]; rec = []
    for t in range(P.i0, i1 - 7):
        s = np.where(np.isfinite(st[t]) & P.tradable[t + 1] & ~P.lu_open[t + 1], st[t], np.nan); k = np.flatnonzero(np.isfinite(s))
        if len(k) < 1: continue
        k = k[np.argsort(-s[k])[:5]]; m = lib.universe(P, 3.75e6)[t] & P.tradable[t + 1] & np.isfinite(P.open[t + 1]) if False else UU[t] & P.tradable[t + 1] & np.isfinite(P.open[t + 1]) if 'UU' in globals() else None
        if m is None: globals()['UU'] = lib.universe(P, 3.75e6); m = UU[t] & P.tradable[t + 1] & np.isfinite(P.open[t + 1])
        ff = [np.log(P.open[t + 1] / P.close_ff[t]), np.log(V[t + 1] / P.open[t + 1]), np.log(P.close_ff[t + 1] / V[t + 1]), np.log(P.close_ff[t + 3] / P.close_ff[t + 1]), np.log(P.close_ff[t + 6] / P.close_ff[t + 3])]; rec.append([day[t].astype(object).year] + [100 * (np.nanmean(np.clip(f[k], -.3, .3)) - np.nanmean(np.clip(f[m], -.3, .3))) for f in ff])
    W = pd.DataFrame(rec, columns=['year', 'last close->open (cannot be had)', 'open->day avg', 'day avg->close', 'next 2 days', 'next 3 days']); g = W.groupby('year').mean(); W['era'] = np.select([W.year < 2017, W.year < 2021, W.year < 2024], ['2010-16', '2017-20', '2021-23'], '2024-26'); print('excess of the five best scores over the shares b2 may buy, %'); print(g.round(3).to_string()); print(W.groupby('era').mean().drop(columns='year').round(3).to_string()); print(W.groupby('era').sem().drop(columns='year').round(3).to_string())
    # yearly drift model: yearly figure = level + noise, level moves as a random walk; next year's level
    from scipy.optimize import minimize
    def kal(yv, sv, tau):
        m, v, ll = yv[0], sv[0] ** 2, 0.
        for a, s in zip(yv[1:], sv[1:]): v += tau ** 2; S_ = v + s ** 2; ll -= .5 * (np.log(S_) + (a - m) ** 2 / S_); k = v / S_; m += k * (a - m); v *= 1 - k
        return m, np.sqrt(v + tau ** 2), ll
    al = pd.concat([r0, r]); yg = 100 * al.groupby(al.index.year).mean(); ys = 100 * al.groupby(al.index.year).std() / np.sqrt(al.groupby(al.index.year).size()); gr = np.linspace(0, .12, 61); lls = [kal(yg.values, ys.values, t_)[2] for t_ in gr]; tau = gr[int(np.argmax(lls))]; print('yearly b2 at 0.20%, open:', yg.round(3).to_dict(), 'se', ys.round(3).values)
    for t_ in (0., .02, tau, .06): m, s, _ = kal(yg.values, ys.values, t_); m6, s6, _ = kal(yg.values[-6:], ys.values[-6:], t_); print(f'level moves {t_:.3f} a year: from 17 years {m:.3f} +- {s:.3f}; from the six sealed years {m6:.3f} +- {s6:.3f}')
