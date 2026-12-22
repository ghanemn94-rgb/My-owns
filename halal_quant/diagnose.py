"""Where the frozen engines break out of sample: sleeves, exits, drawdown timing, best design trial, required edge per trade."""
import pandas as pd, numpy as np, lib, frozen
D = lib.load(design=False, **frozen.SPEC['universe']); T = pd.concat([pd.read_csv('results/trials_pass1.csv'), pd.read_csv('results/trials.csv')]); b = T.sort_values('net_day_geo').iloc[-1]; print('design trials', len(T), '| best design trial net/day %.3f%% CAGR %.1f DD %.1f (%s)' % (b.net_day_geo, b.CAGR, b.maxDD, b.tag), '| share of trials >=0.15%%/day: %.3f, >=0.30: %.3f' % ((T.net_day_geo >= .15).mean(), (T.net_day_geo >= .30).mean()))
for n in frozen.SPEC['architectures']:
    g = frozen.build(D, n)
    for w, a, z in (('design', '2015-01-01', '2020-12-31'), ('oos', '2021-01-01', '2026-12-21')):
        r = frozen.run(D, n, a, z, g); t = r.tr.copy(); t['ret'] = t.p_out / t.p_in - 1; e = r.eq; pk = e.cummax(); dd = e / pk - 1; lo = dd.idxmin(); hi = e[:lo].idxmax(); rec = e[lo:][e[lo:] >= pk[lo]]; o = r.stats()
        print(f"{n} {w}: DD {dd.min():.1%} {hi.date()}->{lo.date()} recovered {rec.index[0].date() if len(rec) else 'never'} | avg win {t.ret[t.ret>0].mean():.1%} avg loss {t.ret[t.ret<=0].mean():.1%} win {np.mean(t.ret>0):.1%} mean {t.ret.mean():.2%} hold {o['hold']:.1f} | worst day {r.r.min():.1%} best {r.r.max():.1%} | days>=0.30% {np.mean(r.r>=.003):.1%} | vol {o['vol']:.1f}")
        if n == 'C_ENGINE': print('   sleeves', {('pivot', 'leaders')[int(k)]: (len(q), round(q.ret.mean() * 100, 2), round(q.pnl.sum())) for k, q in t.groupby('type')})
        m = t.assign(hr=t['in'].dt.to_period('Y')).groupby('hr').ret.mean().mul(100).round(1); print('   mean trade % by entry year', {str(k): v for k, v in m.items()})
        s = D['meta'].sic.values[t.j.values.astype(int)]; bio = np.isin(s, [2834, 2835, 2836, 8731]); print('   biotech/pharma share of trades %.0f%% mean %.2f%% | other mean %.2f%%' % (100 * bio.mean(), 100 * t.ret[bio].mean(), 100 * t.ret[~bio].mean()))
rg = pd.Series(lib.regime(D, 'b200'), D['dates']); print('regime on by year', rg.groupby(rg.index.year).mean().round(2).to_dict()); print('regime flips/yr', (rg.diff().abs()).groupby(rg.index.year).sum().to_dict())
