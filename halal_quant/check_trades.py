"""Symmetric audit of every out-of-sample fill against Yahoo's independent open/high/low, and a list of the most extreme trades in both directions."""
import pandas as pd, numpy as np, lib
T = pd.concat([pd.read_csv(f'results/trades_{n}.csv', parse_dates=['in', 'out']).assign(arch=n) for n in ('A_LEADERS', 'B_PIVOT', 'C_ENGINE')]); T['ret'] = T.p_out / T.p_in - 1
y = pd.read_parquet(f'{lib.ROOT}/yh/yahoo_px.parquet', filters=[('ticker', 'in', sorted(T.ticker.unique()))]).drop_duplicates(['ticker', 'd']).set_index(['ticker', 'd'])
a = y.reindex(list(zip(T.ticker, T['in']))); b = y.reindex(list(zip(T.ticker, T.out))); ok = a.o.notna().values & b.o.notna().values; print('trades', len(T), 'checkable on Yahoo', ok.sum(), '| not on Yahoo (delisted/renamed)', (~ok).sum())
rin = T.p_in.values / a.o.values; yr = np.where(T.why.isin([1]), np.clip(T.p_out.values / rin, b.l.values, b.h.values), np.where(T.why == 8, b.c.values, b.o.values)) / a.o.values - 1; d = T.ret.values - yr; print('|entry/Yahoo open -1| >1%:', int((np.abs(rin[ok] - 1) > .01).sum()), ' trade-return gap: median %.4f, >2%%: %d, mean signed %.4f' % (np.median(np.abs(d[ok])), (np.abs(d[ok]) > .02).sum(), d[ok].mean()))
q = T[ok & (np.abs(d) > .02)].assign(yahoo=yr[ok & (np.abs(d) > .02)].round(3)); print(q[['arch', 'ticker', 'in', 'out', 'ret', 'yahoo', 'why', 'pnl']].round(3).head(30).to_string())
u = T.drop_duplicates(['ticker', 'in', 'out']).sort_values('ret'); print(pd.concat([u.head(14), u.tail(14)])[['ticker', 'in', 'out', 'p_in', 'p_out', 'ret', 'why']].round(3).to_string()); print('exit reasons', T.groupby(['arch', 'why']).ret.agg(['size', 'mean']).round(3).to_string())
print('delisted exits', T[T.why == 9][['arch', 'ticker', 'in', 'out', 'ret']].round(3).to_string())
