"""Step 3. Where the gain of b2 comes from: by share, month, year; without the best 3 shares, 6 months, the year 2021; fresh accounts from 2022, 2023, 2024, 2025; significance. All computed after the result was seen."""
from s2_accounts import *
RR, eb = pickle.load(open(TMP + '/acc.pkl', 'rb')); U = univ(D); dt = pd.DatetimeIndex(D.dates[a:b])
def study(nm, S, k, R):
    q, x = S; e = R.eq; p = np.r_[CAP, e[:-1]]; r = e / p - 1; lg = np.log1p(r); assert abs((R.pnl.sum(1) / p - r)).max() < 1e-9; C = R.pnl / p[:, None] * np.where(np.abs(r) > 1e-12, lg / np.where(np.abs(r) > 1e-12, r, 1), 1.)[:, None]
    tot = lg.sum(); sh = pd.Series(C.sum(0), D.codes); sh = sh[sh != 0].sort_values(ascending=False); print(f'===== {nm}: total log gain {tot:.4f}, rate {rt(e):.4f}; shares held {len(sh)}')
    nmz = {int(c): D.name[i][:26] for i, c in enumerate(D.codes)}; n = R.tr.groupby(D.codes[R.tr.c]).size()
    print('best shares (part of the log gain):', [(int(c), nmz[int(c)], round(v, 3), int(n[c])) for c, v in sh.head(12).items()]); print('worst:', [(int(c), nmz[int(c)], round(v, 3), int(n[c])) for c, v in sh.tail(8).items()])
    for m in (1, 3, 5, 10): print('  gain taken out of the best %d shares, places left in cash: %.4f' % (m, 100 * np.expm1((tot - sh.head(m).sum()) / len(e))), end='')
    y = x.copy(); s = q.copy()
    for m in (3, 5, 10): j = np.isin(D.codes, sh.head(m).index); s = np.where(j[None], np.nan, q); print('\n  best %d shares never bought, other shares take the place: %.4f' % (m, rt(account(D, s, x, k, start=a, end=b).eq)), end='')
    mo = pd.Series(lg, dt).resample('ME').sum().sort_values(ascending=False); print('\nbest months', {str(k.date())[:7]: round(100 * float(np.expm1(v)), 1) for k, v in mo.head(8).items()}, 'worst', {str(k.date())[:7]: round(100 * float(np.expm1(v)), 1) for k, v in mo.tail(6).items()}, 'months up %.0f%% of %d' % (100 * (mo > 0).mean(), len(mo)))
    for m in (3, 6, 12): bad = pd.Series(dt.to_period('M')).isin(mo.head(m).index.to_period('M')).to_numpy(); print('  without the best %d months: %.4f per remaining session (%.4f over all sessions)' % (m, 100 * np.expm1(lg[~bad].mean()), 100 * np.expm1(lg[~bad].sum() / len(lg))), end='')
    print(); yr = dt.year.to_numpy(); print('year: part of the log gain', {int(v): round(100 * lg[yr == v].sum() / tot, 1) for v in np.unique(yr)}, '%')
    bl = np.log(eb / np.r_[CAP, eb[:-1]])
    for v in (2021, 2022, 2023, 2024, 2025):
        i = int(np.argmax(yr == v)); f = account(D, q, x, k, start=a + i, end=b); f4 = account(D, q, x, k, start=a + i, end=b, cost=.004); f3 = account(D, q, x, k, start=a + i, end=b, cost=.003); z = lg[i:]; w = bl[i:]; beta = np.cov(z, w)[0, 1] / w.var(ddof=1); al = z - beta * w; print('  from %d on: same account %.4f, fresh $50,000 %.4f, at 0.30%% cost %.4f, at 0.40%% %.4f, max fall %.1f | basket %.4f | t of the mean %.2f, beta to basket %.2f, rest %.4f with t %.2f' % (v, 100 * np.expm1(z.mean()), rt(f.eq), rt(f3.eq), rt(f4.eq), ddn(f.eq), 100 * np.expm1(w.mean()), z.mean() / z.std() * np.sqrt(len(z)), beta, 100 * al.mean(), al.mean() / al.std() * np.sqrt(len(al))))
    i = yr == 2021; print('  2021 alone: %.4f a session; without 2021: %.4f' % (100 * np.expm1(lg[i].mean()), 100 * np.expm1(lg[~i].mean())))
    g = np.sort(R.tr.gain.to_numpy())[::-1]; print('  without best 5/10/20/50/100 trades', [round(100 * (np.exp((tot - np.log1p(g[:m]).sum()) / len(e)) - 1), 4) for m in (5, 10, 20, 50, 100)], 'of', len(g), 'trades'); bs = R.tr.sort_values('gain').tail(10); print('  ten best buys never made, account run again: %.4f' % rt(account(D, q, x, k, start=a, end=b, block=set(zip(bs.c, bs.dec))).eq)); return sh, mo
study('b2, frozen scores', rule_b(D, G['score'], state=G['state']), 5, RR['b2, frozen scores, audit rule and account']); q, x, on, m = rules_a.signals(D, 'a1'); study('a1', (q, x), 12, RR['a1'])
