"""The stress tests on b1 and b2 with the scores of the frozen file; halal doubts; neighbours of all four rules; state bug."""
from feats_b import *
import pickle, stress, rules_a
D = load(); G = pickle.load(open(TMP + '/frozen_b.pkl', 'rb')); own = pickle.load(open(TMP + '/own_b.pkl', 'rb'))
S1 = rule_b(D, G['score']); S2 = rule_b(D, G['score'], state=G['state']); stress.tests(D, S1, 5, 'b1'); stress.tests(D, S2, 5, 'b2')
fl = (np.sign(own['state']) != np.sign(G['state'])).any(1); print('days on which the market state of the file (log taken twice) differs from the text', int(fl[D.i0:].sum())); q, x = rule_b(D, G['score'], state=own['state']); print('b2 with the state as written in the text', np.round(split(D, account(D, q, x, 5)), 4))
w = np.fmax(D.open, D.vwap) / D.open - 1; z = 1 - np.fmin(D.open, D.vwap) / D.open; U = univ(D, 3.75e6); print('what the pessimistic fill costs on top: buyer %.3f%%, seller %.3f%% a side (universe of b1)' % (100 * np.nanmean(w[U]), 100 * np.nanmean(z[U])))
DB = {1810, 1820, 4240, 1830, 4290, 2120, 4130, 4070, 4210, 6012, 4080, 4170}; keep = D.halal.copy(); D.halal = keep & ~np.isin(D.codes, list(DB)); print('--- without the names whose activity is noted as doubtful, and two holdings', sorted(DB))
for r in ('a1', 'a2'): q, x, on, m = rules_a.signals(D, r); print(r, np.round(split(D, account(D, q, x, 12)), 4))
for r, kw in (('b1', {}), ('b2', dict(state=G['state']))): q, x = rule_b(D, G['score'], **kw); x |= ~D.halal; print(r, np.round(split(D, account(D, q, x, 5)), 4))
D.halal = keep; print('--- neighbours'); rng = np.random.default_rng(5)
for r in ('a1', 'a2'):
    v = []
    for i in range(60): q, x, on, m = rules_a.signals(D, r, keep=rng.choice([.5, .6, .7]), minval=rng.choice([1e6, 2e6, 4e6]), look=int(rng.choice([12, 16, 20, 25, 30])), up=rng.choice([.01, .015, .02, .025, .03]), panic=rng.choice([-.04, -.05, -.06]), days=int(rng.choice([40, 50, 60, 80]))); v.append(split(D, account(D, q, x, int(rng.choice([8, 10, 12, 15, 18])))))
    print(r, '60 random neighbours: median', np.median(v, 0).round(4), 'min', np.min(v, 0).round(4), 'max', np.max(v, 0).round(4))
for r, st in (('b1', None), ('b2', G['state'])):
    v = []
    for i in range(60): k = int(rng.choice([3, 4, 5, 6, 8])); q, x = rule_b(D, G['score'], k=k, buffer=rng.choice([.0005, .00075, .001, .0015, .002]), minval=rng.choice([2.5e6, 3.75e6, 5e6]), state=st, mu=rng.choice([.0004, .0008, .0012]), enter=rng.choice([.0005, .001, .0015])); v.append(split(D, account(D, q, x, k)))
    print(r, '60 random neighbours: median', np.median(v, 0).round(4), 'min', np.min(v, 0).round(4), 'max', np.max(v, 0).round(4))
