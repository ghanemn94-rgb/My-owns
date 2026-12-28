"""Own placebo for b2: every share gets the score of another share, own random draw, 100 runs with the audit account; also held only against shares the rule could really buy."""
from s2_accounts import *
U = univ(D); rng = np.random.default_rng(777); hal = np.flatnonzero(D.halal); v = []; v4 = []
for z in range(100):
    m = np.arange(D.C); m[hal] = rng.permutation(hal); s = G['score'][:, m]; s = np.where(U & ~np.isfinite(s), 0., np.where(U, s, np.nan)); q, x = rule_b(D, s, state=G['state']); v.append(rt(account(D, q, x, 5, start=a, end=b).eq))
v = np.array(v); print('placebo b2, 100 runs: median %.4f, 95%% point %.4f, best %.4f; the rule 0.0859 beats %.0f%%' % (np.median(v), np.quantile(v, .95), v.max(), 100 * (v < .0859).mean()))
