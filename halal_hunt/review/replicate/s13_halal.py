"""Step 5 and part of step 4. b2 and a1 without names whose activity or published screen is doubtful; survivorship of the 2026 universe list. Made after the result was seen; scores unchanged."""
from s2_accounts import *
RR, eb = pickle.load(open(TMP + '/acc.pkl', 'rb')); keep = D.halal.copy(); S26 = {int(k): v for k, v in json.load(open(TMP + '/web/sharia2026.json')).items()}
PUB = {2380: 'Petro Rabigh', 4011: "L'azurde", 4210: 'SRMG'}      # on the non-compliant list of Al Rajhi Capital: 2020 Q2 (all three), 2024 Q1 (2380, 4011), 2026-03-31 no mark (4011)
ACT = {1810, 1820, 4240, 1830, 4290, 2120, 4130, 4070, 4071, 4210, 6015, 6012, 6018, 4170, 4010, 4080, 2380, 4011}   # the lead's 13 noted names, Shams and Dur (hotels, resorts), Sinad (holding), the published ones
MIX = {int(c) for c in D.codes[keep] if int(c) in S26 and not S26[int(c)][1]} | set(PUB)
def res(nm, out):
    D.halal = keep & ~np.isin(D.codes, list(out)); r = [nm, len(out)]
    q, x = rule_b(D, G['score'], state=G['state']); x |= ~D.halal; R = account(D, q, x, 5, start=a, end=b); i = int(np.argmax(D.dates[a:b] >= np.datetime64('2022-01-01'))); r += ['b2 %.4f' % rt(R.eq), 'at 0.40%% %.4f' % rt(account(D, q, x, 5, start=a, end=b, cost=.004).eq), 'dd %.1f' % ddn(R.eq), {k: float(v) for k, v in yrs(R.eq).items()}, 'no best ten %.4f' % nob(R)]
    q, x, on, m = rules_a.signals(D, 'a1'); x |= ~D.halal; r += ['| a1 %.4f' % rt(account(D, q, x, 12, start=a, end=b).eq)]; D.halal = keep; print(*r, flush=True)
R = RR['b2, frozen scores, audit rule and account']; g = R.tr.assign(code=D.codes[R.tr.c]).groupby('code').gain.sum(); n = R.tr.assign(code=D.codes[R.tr.c]).groupby('code').size()
for nm, s in (('published', PUB), ('activity', ACT), ('not on the pure list of Al-Osaimi 2026-10', MIX)): h = [c for c in g.index if c in s]; print(nm, 'names held', len(h), 'trades', int(n[h].sum()), 'of', len(R.tr), 'sum of gains %.3f of %.3f' % (g[h].sum(), g.sum()), h)
res('all', set()); res('without the names on a published non-compliant list', set(PUB)); res('without doubtful activity', ACT); res('without the names outside the pure list', MIX); res('without both', MIX | ACT)
rng = np.random.default_rng(3); al = D.codes[keep]; v = []
for i in range(20): D.halal = keep & ~np.isin(D.codes, rng.choice(al, len(MIX), replace=False)); q, x = rule_b(D, G['score'], state=G['state']); x |= ~D.halal; v.append(rt(account(D, q, x, 5, start=a, end=b).eq)); D.halal = keep
print('20 random sets of', len(MIX), 'names left out: median %.4f, from %.4f to %.4f' % (np.median(v), min(v), max(v)))
v = []
for i in range(20): out = rng.choice(al, 101, replace=False); q, x = rule_b(D, G['score'], state=G['state']); q = np.where(np.isin(D.codes, out)[None], np.nan, q); v.append(rt(account(D, q, x, 5, start=a, end=b).eq))
print('20 random sets of 101 names never bought (beside the 101 names that ever had a blocked day, 0.0187): median %.4f, from %.4f to %.4f' % (np.median(v), min(v), max(v)))
# universe list of 2026
T = pd.read_pickle(ROOT + '/tadawul_official.pkl'); act = set(T[(T.date >= '2020-01-01') & (T.v > 0)].code.astype(int)); print('codes trading in the official file in 2020 and missing from the 2026 universe:', sorted(act - set(D.u.index.astype(int))), 'of', len(act))
f = np.array([np.flatnonzero(D.traded[:, c])[0] for c in range(D.C)]); new = f >= D.i1; print('halal shares listed after 2020:', int((new & keep).sum())); res('without shares listed after 2020', set(D.codes[new]))
last = np.array([D.lastrow[c] for c in range(D.C)]); fail = [int(D.codes[c]) for c in range(D.C) if keep[c] and D.lastrow[c] < D.T - 60 and D.lastrow[c] >= D.i1]; print('halal shares that ended in 2021-2026:', fail)
