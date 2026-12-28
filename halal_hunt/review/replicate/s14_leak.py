"""Step 4b. The as-traded price level (facts 'price', 'tick', and the limit prices) is taken after 2020 from Yahoo's split list. Where a later capital cut, rights issue or bonus is missing there, the level already contains it.
Counts, and b2 without the shares concerned (scores unchanged; made after the result was seen)."""
from s2_accounts import *
RR, eb = pickle.load(open(TMP + '/acc.pkl', 'rb')); keep = D.halal.copy(); q = pd.read_csv(TMP + '/rawlevel.csv'); bad = set(q[(q.off_pct > 3) & np.isin(q.code, D.codes[keep])].code); R = RR['b2, frozen scores, audit rule and account']; g = R.tr.assign(code=D.codes[R.tr.c]); k = g.code.isin(bad)
print('halal shares with more than 3% of days off the tick grid:', len(bad), '; trades of b2 in them', int(k.sum()), 'gain %.3f of %.3f' % (g.gain[k].sum(), g.gain.sum()))
D.halal = keep & ~np.isin(D.codes, list(bad)); s, x = rule_b(D, G['score'], state=G['state']); x |= ~D.halal; r = account(D, s, x, 5, start=a, end=b); print('b2 without them %.4f, at 0.40%% %.4f' % (rt(r.eq), rt(account(D, s, x, 5, start=a, end=b, cost=.004).eq)), yrs(r.eq)); D.halal = keep
rng = np.random.default_rng(4); v = []
for i in range(20): D.halal = keep & ~np.isin(D.codes, rng.choice(D.codes[keep], len(bad), replace=False)); s, x = rule_b(D, G['score'], state=G['state']); x |= ~D.halal; v.append(rt(account(D, s, x, 5, start=a, end=b).eq)); D.halal = keep
print('20 random sets of the same size left out: median %.4f, %.4f to %.4f' % (np.median(v), min(v), max(v)))
# exposure check: fills, share of the day's trading; significance against the basket is in s7
t = g[g.in_ < D.T]; v = t.paid / D.value[t.in_, t.c]; print('buys above 5%% of the value traded that day: %d, above 10%%: %d of %d; median order %.0f SAR' % ((v > .05).sum(), (v > .1).sum(), len(v), t.paid.median())); print('invested share of days %.2f, mean holding %.1f sessions, turnover a year %.0f times the account' % (R.npos.mean() / 5, (R.tr.out - R.tr.in_).mean(), R.turn / R.eq.mean() / (len(R.eq) / 250)))
