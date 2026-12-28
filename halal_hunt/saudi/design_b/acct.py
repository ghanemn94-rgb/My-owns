"""Account helpers: parts A (2010-03 to 2016-12) and B (2017 to 2020), summary line."""
from feat import *
def parts(P):
    y = pd.DatetimeIndex(P.dates).year.values; b = int(np.argmax(y >= 2017)); return dict(all=(P.i0, len(y)), A=(P.i0, b), B=(b, len(y)))
def pday(e): return 100 * ((e[-1] / e[0]) ** (1 / (len(e) - 1)) - 1) if e[-1] > 0 else -100.
def gated(P, score, mv): return np.where(universe(P, mv), score, np.nan)
def minval(k): return max(1e6, 187500. / k / .01)                       # a full slot of the starting account can be bought in one session
def slots(P, score, k, hold, cost=.002, part=.01, mv=None, span='all', **kw):
    a, b = parts(P)[span]; return simulate_slots(P, gated(P, score, minval(k) if mv is None else mv), slots=k, hold=hold, cost=cost, part=part, start=a, end=b, **kw)
def summ(R):
    e = R['equity']; r = e[1:] / e[:-1] - 1; d = dict(pday=pday(e), avg=100 * r.mean(), dd=100 * (e / np.maximum.accumulate(e) - 1).min(), end=e[-1] / e[0])
    if 'trades' in R: d.update(n=len(R['trades']), tr=100 * R['trades'].ret.mean(), hit=100 * (R['trades'].ret > 0).mean())
    return d
def line(P, score, k, hold, **kw):
    o = {}
    for s in ('A', 'B'):
        for cst, nm in ((0., '0'), (.002, '')): o[s + nm] = pday(slots(P, score, k, hold, cost=cst, span=s, **kw)['equity'])
    z = summ(slots(P, score, k, hold, **kw)); o.update(all=z['pday'], avg=z['avg'], dd=z['dd'], n=z['n'], tr=z['tr']); o['all0'] = pday(slots(P, score, k, hold, cost=0., **kw)['equity']); return o
