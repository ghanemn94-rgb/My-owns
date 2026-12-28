"""Does the ranking still work in each year? Own figures: rank correlation of the score with the open-to-open return of the next 5 sessions, and what the five best scores gained over the universe mean, before costs. Zero-cost account by year."""
from s2_accounts import *
U = univ(D, 3.75e6); y5 = outcome(D, 5); y1 = outcome(D, 1); yr = D.dates.astype('datetime64[Y]').astype(int) + 1970
for nm, s in (('frozen', G['score']), ('own', own['score'])):
    o = {}; k = {}; k1 = {}
    for t in range(a, b - 8):
        m = univ_all[t] if False else (U[t] & np.isfinite(s[t]) & np.isfinite(y5[t]) & np.isfinite(y1[t]))
        if m.sum() < 20: continue
        r1 = pd.Series(s[t][m]).rank(); r2 = pd.Series(y5[t][m]).rank(); o.setdefault(yr[t], []).append(r1.corr(r2)); top = np.argsort(-s[t][m])[:5]; k.setdefault(yr[t], []).append((y5[t][m][top].mean() - y5[t][m].mean()) / 5); k1.setdefault(yr[t], []).append(y1[t][m][top].mean() - y1[t][m].mean())
    print(nm, 'rank correlation', {int(v): round(float(np.mean(w)), 4) for v, w in o.items()}, '\n   five best against the mean, points a session: next 5 sessions', {int(v): round(100 * float(np.mean(w)), 3) for v, w in k.items()}, 'next session', {int(v): round(100 * float(np.mean(w)), 3) for v, w in k1.items()})
q, x = rule_b(D, G['score'], state=G['state']); R = account(D, q, x, 5, start=a, end=b, cost=0.); print('b2 at zero cost by year', {k: float(v) for k, v in yrs(R.eq).items()})
