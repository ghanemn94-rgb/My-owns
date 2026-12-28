"""Step 1b. Accounts on 2021-01-03 to 2026-12-24 with the audit engine (aud.account). Lead against own, day by day."""
from feats_b import *
import pickle, json, rules_a
D = load(); own = pickle.load(open(TMP + '/own.pkl', 'rb')); G = pickle.load(open(TMP + '/frozen.pkl', 'rb')); a, b = D.i1, D.end; L = json.load(open(ROOT + '/../../results/sealed.json'))['saudi']; Q = pd.read_csv(ROOT + '/../../results/sealed_saudi_daily.csv', index_col=0, parse_dates=True)
CAP = 187500.; N = b - a
def rt(e, cap=CAP): return 100 * ((max(e[-1], 1e-9) / cap) ** (1 / len(e)) - 1)
def simple(e, cap=CAP): return 100 * np.mean(e / np.r_[cap, e[:-1]] - 1)
def ddn(e, cap=CAP): z = np.r_[cap, e]; return 100 * (z / np.maximum.accumulate(z) - 1).min()
def yrs(e, cap=CAP): s = pd.Series(e, pd.DatetimeIndex(D.dates[a:b])); y = s.groupby(s.index.year).last(); p = y.shift().fillna(cap); return {int(k): round(100 * (y[k] / p[k] - 1), 1) for k in y.index}
def nob(R, n=10): g = np.sort(R.tr.gain.to_numpy())[::-1][:n]; return 100 * (np.exp((np.log(R.eq[-1] / CAP) - np.log1p(g).sum()) / len(R.eq)) - 1)
def basket(D, U, cost=.002, on=None):
    """equal weight of all halal universe shares, target set at the last close of each month and at the first close, traded at the next open, 1% rule, orders wait; sales first, buys scaled to the cash"""
    q = np.zeros(D.C); od = np.zeros(D.C); cash = CAP; eq = np.empty(N); mon = D.dates.astype('datetime64[M]'); dp = {c: (1. if D.dead[c] == 'merger' else 0.) for c in range(D.C) if (D.dead[c] and D.lastrow[c] < D.T - 10) or (not D.dead[c] and D.lastrow[c] < D.T - 60)}
    for t in range(a, b):
        if t > a:
            for c in np.flatnonzero(q > 0):
                if c in dp and t > D.lastrow[c]: cash += q[c] * D.last[t - 1, c] * dp[c]; q[c] = od[c] = 0; continue
                cash += q[c] * D.div[t, c]
            lim = .01 * np.nan_to_num(D.med[t - 1]) / np.where(D.open[t] > 0, D.open[t], np.nan); lim = np.nan_to_num(lim)
            s = np.where(D.ok[t] & ~D.noSell[t] & (od < 0), np.minimum(np.minimum(-od, q), lim), 0.); cash += np.nansum(s * np.nan_to_num(D.open[t])) * (1 - cost); q -= s; od += s; od[(od < 0) & (q * np.nan_to_num(D.open[t]) < 1e-6)] = 0
            w = np.where(D.ok[t] & ~D.noBuy[t] & (od > 0), np.minimum(od, lim), 0.); need = np.nansum(w * np.nan_to_num(D.open[t])) * (1 + cost); k = min(1., cash / need) if need > 0 else 1.; cash -= need * k; q += w * k; od -= w; od[(od > 0) & (od * np.nan_to_num(D.open[t]) < 1)] = 0
        eq[t - a] = cash + np.nansum(q * np.nan_to_num(D.last[t]))
        if t == a or (t + 1 < D.T and mon[t + 1] != mon[t]): m = U[t]; od = np.where(D.last[t] > 0, m / m.sum() * eq[t - a] / D.last[t] - q, 0.); od = np.where(m, od, -q)
    return eq
if __name__ == '__main__':
    U = univ(D); print('sessions', N, D.dates[a], D.dates[b - 1]); RR = {}
    def line(nm, R, e0, l):
        e = R.eq if hasattr(R, 'eq') else R; g = e / e0 - 1; r = np.diff(np.log(e)); r0 = np.diff(np.log(e0))
        print(f'\n{nm}\n   compound {rt(e):.5f} (lead {l["per_day"]:.5f}) simple {simple(e):.5f} ({l["simple"]:.5f}) dd {ddn(e):.2f} ({l["dd"]:.2f}) multiple {e[-1]/CAP:.3f} ({l["multiple"]:.3f})\n   years {yrs(e)}\n   lead  {l["by_year"]}\n   day by day: largest gap of the account {100*np.abs(g).max():.4f}%, days with a return differing by more than 0.01 points {int((np.abs(r-r0)>1e-4).sum())} of {len(r)}, correlation of daily returns {np.corrcoef(r,r0)[0,1]:.5f}', flush=True)
    for nm, sc, st in (('b2, frozen scores, audit rule and account', G['score'], G['state']), ('b2, own facts + own training + own account', own['score'], own['state'])):
        q, x = rule_b(D, sc, state=st); R = account(D, q, x, 5, start=a, end=b); RR[nm] = R; l = L['b2_ml_buffer_market']; line(nm, R, Q['b2_ml_buffer_market'].to_numpy(), l)
        print('   trades', len(R.tr), 'lead', l['trades'], '| mean trade %.3f median %.3f win %.1f (lead %.3f %.3f %.1f)' % (100 * R.tr.ret.mean(), 100 * R.tr.ret.median(), 100 * (R.tr.ret > 0).mean(), l['mean_trade'], l['median_trade'], l['win']), '| without best ten %.4f (lead %.4f)' % (nob(R), l['without_best_10']), {k: round(float(v)) for k, v in R.n.items()})
        for k, kw in (('zero_cost', dict(cost=0.)), ('cost_030', dict(cost=.003)), ('double_cost', dict(cost=.004)), ('worst_fill', dict(buypx=np.fmax(D.open, D.vwap), sellpx=np.fmin(D.open, D.vwap)))): print('   %s %.4f (lead %.4f)' % (k, rt(account(D, q, x, 5, start=a, end=b, **kw).eq), l[k]), end='')
        print()
    for nm in ('b1',):
        q, x = rule_b(D, G['score']); R = account(D, q, x, 5, start=a, end=b); RR[nm] = R; line('b1 frozen scores', R, Q.iloc[:, 2].to_numpy(), L['b1_ml_buffer (same model, no market state)']); print('   without best ten %.4f' % nob(R)); q, x = rule_b(D, own['score']); R = account(D, q, x, 5, start=a, end=b); line('b1 own scores', R, Q.iloc[:, 2].to_numpy(), L['b1_ml_buffer (same model, no market state)'])
    q, x, on, m = rules_a.signals(D, 'a1'); R = account(D, q, x, 12, start=a, end=b); RR['a1'] = R; l = L['a1_wide_range']; line('a1 own rules, own account', R, Q['a1_wide_range'].to_numpy(), l); print('   trades', len(R.tr), l['trades'], 'without best ten %.4f (lead %.4f)' % (nob(R), l['without_best_10']))
    for k, kw in (('zero_cost', dict(cost=0.)), ('cost_030', dict(cost=.003)), ('double_cost', dict(cost=.004)), ('worst_fill', dict(buypx=np.fmax(D.open, D.vwap), sellpx=np.fmin(D.open, D.vwap)))): print('   %s %.4f (lead %.4f)' % (k, rt(account(D, q, x, 12, start=a, end=b, **kw).eq), l[k]), end='')
    print(); e = basket(D, U); line('equal-weight halal basket, monthly, own code', e, Q['equal-weight halal basket'].to_numpy(), L['equal-weight halal basket, monthly']); pickle.dump((RR, e), open(TMP + '/acc.pkl', 'wb'))
    print('own basket at zero cost %.4f, with double cost %.4f' % (rt(basket(D, U, 0.)), rt(basket(D, U, .004))))
