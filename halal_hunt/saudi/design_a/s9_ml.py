"""All features together: gradient boosting, trained each year only on the past (labels end before the year starts), traded as an account in 2012-2020."""
from feats import *
import lightgbm as lgb, warnings, time; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); S = Study(P, U); X, m = features(P, U); T, C = U.shape; m = np.nan_to_num(m); I = load_index(dates=P.dates).close.values
s = lambda x, n: roll(x[:, None], n, 'sum')[:, 0]; av = lambda x, n: roll(x[:, None], n)[:, 0]
G = {f'm{n}': s(m, n) for n in (1, 3, 5, 10, 20, 60)}; G['dd60'] = np.cumsum(m) - roll(np.cumsum(m)[:, None], 60, 'max')[:, 0]; G['mvol'] = roll(m[:, None], 20, 'std')[:, 0]; G['breadth'] = np.nanmean(np.where(U, P.close_ff > roll(P.close_ff, 50), np.nan), 1)
for k in ('eem', 'brent', 'spx', 'vix'): x = ext(k, P.dates); G[k + '1'] = np.r_[np.nan, x[1:] / x[:-1] - 1]; G[k + '20'] = x / av(x, 20) - 1; G[k + '60'] = x / av(x, 60) - 1
F = [rk(X[k], U) for k in X] + [X[k] for k in ('mom1', 'mom5', 'mom20', 'value1_20', 'vol20', 'near_high250', 'clv', 'range20', 'sector5', 'sector20')] + [np.repeat(g[:, None], C, 1) for g in G.values()]
F = np.stack(F, -1).astype(np.float32); print(F.shape); yr = pd.DatetimeIndex(P.dates).year.values; pd.set_option('display.width', 200)
seg = lambda R: [round(100 * (np.exp(np.log(R['equity'][j] / R['equity'][i]) / (j - i)) - 1), 3) for i, j in ((0, iB), (iB, len(R['equity']) - 1), (0, len(R['equity']) - 1))]
st = int(np.searchsorted(P.dates, np.datetime64('2012-01-01'))); iB = int(np.searchsorted(P.dates[st:], SPLIT)) - 1; rows = []
for h in (3, 10, 20):
    for lab in ('raw', 'excess'):
        Y = np.clip(S.F[h] if lab == 'raw' else S.A[h], -.3, .3); pr = np.full((T, C), np.nan); t0 = time.time()
        for y in range(2012, 2021):
            a, b = np.searchsorted(yr, y), np.searchsorted(yr, y, 'right'); tr = np.zeros((T, C), bool); tr[60:a - h - 1] = True; tr &= U & np.isfinite(Y); te = np.zeros((T, C), bool); te[a - 1:b] = True; te &= U
            M = [lgb.train(dict(objective='regression', learning_rate=.03, num_leaves=15, min_data_in_leaf=1500, feature_fraction=.4, bagging_fraction=.6, bagging_freq=1, lambda_l2=50, num_threads=2, verbosity=-1, seed=sd), lgb.Dataset(F[tr], Y[tr]), 200) for sd in (1, 2)]
            pr[te] = np.mean([k.predict(F[te], num_threads=2) for k in M], 0)
        mu = np.nanmean(np.where(U, pr, np.nan), 1); m20 = s(m, 20)
        ic = [np.nanmean([pd.Series(pr[t]).corr(pd.Series(S.F[h][t]), method='spearman') for t in range(a, b, 5)]) for a, b in ((st, st + iB), (st + iB, T - h - 2))]
        k = np.isfinite(mu) & np.isfinite(np.nanmean(np.where(U, S.F[h], np.nan), 1)); k[:st] = 0; mk = np.nanmean(np.where(U, S.F[h], np.nan), 1)
        print(f'h={h} {lab}: rank IC inside days {ic[0]:.3f} / {ic[1]:.3f}; corr of mean forecast with the market return {np.corrcoef(mu[k], mk[k])[0, 1]:.3f}  ({time.time() - t0:.0f}s)', flush=True)
        for th in ((-9, .004, .01, .02) if lab == 'raw' else (-9, 0.)):
            for n in (3, 6, 12):
                for pn, D in (('any', np.ones(T, bool)), ('up|panic', (m20 > .02) | (roll((m < -.05)[:, None].astype(float), 60, 'max', 1)[:, 0] > 0))):
                    sc = np.where(U & (pr > th) & D[:, None], pr, np.nan); ex = (~D)[:, None] | ((pr < (0 if lab == 'raw' else -.0)) & U) if pn != 'any' or th > -9 else np.zeros((T, C), bool)
                    for cost in (.002, 0.): R = simulate_slots(P, sc, ex, slots=n, hold=h, cost=cost, start=st); rows.append((h, lab, th, n, pn, cost) + tuple(seg(R)) + (round(metrics(R)['max_dd_pct'], 1), len(R['trades'])))
D = pd.DataFrame(rows, columns=['h', 'label', 'min forecast', 'slots', 'phase', 'cost', '2012-16', '2017-20', 'all', 'dd', 'trades']); D.to_csv('/tmp/claude-0/s/746854440310/scratchpad/design_a/s9.csv', index=False)
print(D[D.cost > 0].sort_values('all').tail(12).to_string()); print(D[D.cost == 0].sort_values('all').tail(6).to_string()); print(D.groupby(['h', 'label', 'phase', 'cost'])[['2012-16', '2017-20', 'all']].median().round(3))
