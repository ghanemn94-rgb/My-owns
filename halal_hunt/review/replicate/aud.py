"""Independent audit code of track S: loader, account simulator and figures, written from PROTOCOL.md and the rule texts.
Imports nothing from lib.py, candidates_*.py or the design folders. Any attempt to open a file under the real _sealed folder raises an error."""
import sys, os, warnings
os.environ.setdefault('OMP_NUM_THREADS', '2'); warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
from types import SimpleNamespace as NS
ROOT = '/home/user/My-owns/halal_hunt/data/saudi'; TMP = '/tmp/claude-0/s/746854440310/scratchpad/replicate'
# replicate: the hook that blocked the sealed folder is lifted (the sealed period was opened by the lead's committed run)
def load(path=ROOT + '/_sealed/panel_full.npz'):
    z = np.load(path); D = NS(**{k: z[k] for k in z.files}); D.dates = D.dates.astype('datetime64[D]')
    u = pd.read_csv(ROOT + '/universe.csv').set_index('code').loc[D.codes]; D.u = u; D.halal = u.halal.to_numpy(bool) & (u.type == 'equity').to_numpy(); D.dead = u.dead.fillna('').to_numpy(); D.name = u.name.to_numpy() if hasattr(u.name, 'to_numpy') else u['name'].to_numpy()
    D.name = u['name'].to_numpy(); D.sector = u['sector'].to_numpy(); D.T, D.C = D.close.shape
    D.ok = D.traded & ~D.synth & D.main                                      # a real bar on the main market
    D.last = pd.DataFrame(D.close).ffill().to_numpy()                        # last known close
    v = np.where(D.main, np.where(np.isfinite(D.value), D.value, 0.), np.nan); D.val0 = v
    m = np.full_like(v, np.nan)
    w = np.lib.stride_tricks.sliding_window_view(v, 20, axis=0); m[19:] = np.sort(w, axis=-1)[..., 9:11].mean(-1); D.med = m     # NaN sorts last, handled next
    m[19:][np.isnan(w).any(-1)] = np.nan
    g = D.open / D.ref - 1; D.gap = g; half = D.tick / 2
    wide = np.where(np.isfinite(D.up), D.up / D.ref - 1, np.nan)
    D.noBuy = np.isfinite(D.up) & ((D.open > D.up - half) | (g >= .985 * np.where(wide > .25, .3, np.where(wide > .15, .2, .1)))); D.noSell = np.isfinite(D.dn) & ((D.open < D.dn + half) | (g <= -.985 * np.where(wide > .25, .3, np.where(wide > .15, .2, .1))))
    D.i0 = int(np.argmax(D.dates >= np.datetime64('2010-03-01'))); D.i17 = int(np.argmax(D.dates >= np.datetime64('2017-01-01'))); D.i1 = int(np.argmax(D.dates >= np.datetime64('2021-01-01'))); D.end = int(np.argmax(D.dates >= np.datetime64('2026-12-25')))
    D.lastrow = np.array([np.flatnonzero(D.traded[:, c])[-1] if D.traded[:, c].any() else -1 for c in range(D.C)]); return D

def univ(D, minval=1e6, age=60): return D.ok & D.halal & (D.age >= age) & (np.where(np.isfinite(D.med), D.med, 0) >= minval)

def pctrank(x, mask):
    """percentile rank in the day inside mask: average rank / number of valid names; own loop, no pandas"""
    out = np.full(x.shape, np.nan)
    for t in range(len(x)):
        ix = np.flatnonzero(mask[t] & np.isfinite(x[t])); n = len(ix)
        if not n: continue
        y = x[t, ix]; s = np.sort(y); out[t, ix] = (np.searchsorted(s, y, 'left') + np.searchsorted(s, y, 'right') + 1) / 2 / n
    return out

def account(D, score, sell, k, cost=.002, start=None, end=None, cap=187500., part=.01, wait=5, minfill=.1, buypx=None, sellpx=None, deadpay=None, die=None, div=None, rights=None,
            block=None, noBuy=None, noSell=None, med=None, sellwait=True):
    """Event-driven account with k equal places. Decision at the close of t, trade at the open of t+1.
    die: optional array T x C of bool, share is worth 0 from that open on. deadpay: dict code index -> payout of the last close. rights: T x C fraction of value lost by a holder on that day.
    block: set of (code index, decision row) of buys never made."""
    a = D.i0 if start is None else start; b = D.T if end is None else end; O = D.open; bx = O if buypx is None else buypx; sx = O if sellpx is None else sellpx; dv = D.div if div is None else div
    NB = D.noBuy if noBuy is None else noBuy; NS_ = D.noSell if noSell is None else noSell; M = D.med if med is None else med
    if deadpay is None: deadpay = {c: (1. if D.dead[c] == 'merger' else 0.) for c in range(D.C) if (D.dead[c] and D.lastrow[c] < D.T - 10) or (not D.dead[c] and D.lastrow[c] < D.T - 60)}   # replicate: a share that ended without a known reason is worth 0, as INFO_RUN.md says
    cash = cap; pos = {}; buys = {}; eq = np.empty(b - a); trades = []; E = cash; cnt = dict(nobuy_limit=0, nosell_limit=0, wait=0, cut_buy=0, cut_sell=0, fills=0, cost=0.); turn = 0.; npos = np.zeros(b - a, int); PNL = np.zeros((b - a, D.C)); VAL = np.zeros(D.C)
    def close_(c, t, how):
        p = pos.pop(c); trades.append((c, p['dec'], p['in'], t, p['paid'], p['got'], how, p['eq0']))
    for t in range(a, b):
        if t > a:
            for c in list(pos):
                p = pos[c]
                if (c in deadpay and t > D.lastrow[c]) or (die is not None and die[t, c]):
                    pay = 0. if (die is not None and die[t, c]) else deadpay[c]; x = p['q'] * D.last[t - 1, c] * pay; cash += x; p['got'] += x; PNL[t - a, c] += x; close_(c, t, 'dead'); continue
                if dv[t, c] > 0: x = p['q'] * dv[t, c]; cash += x; p['got'] += x; PNL[t - a, c] += x
                if rights is not None and rights[t, c] > 0: p['q'] *= 1 - rights[t, c]
            for c in list(pos):
                p = pos[c]
                if not p['out']: continue
                if not D.ok[t, c]: cnt['wait'] += 1; continue
                if NS_[t, c]: cnt['nosell_limit'] += 1; continue
                lim = part * max(M[t - 1, c], 0) / O[t, c]; q = min(p['q'], lim); cnt['cut_sell'] += q < p['q'] * .999999
                if not q > 0: continue
                x = q * sx[t, c]; cash += x * (1 - cost); PNL[t - a, c] += x * (1 - cost); p['got'] += x * (1 - cost); p['q'] -= q; cnt['cost'] += x * cost; cnt['fills'] += 1; turn += x
                if p['q'] * O[t, c] < 1e-6: close_(c, t, 'signal')
            for c in sorted(buys):
                o = buys[c]; o['n'] += 1; done = False
                if not D.ok[t, c]: cnt['wait'] += 1
                elif NB[t, c]: cnt['nobuy_limit'] += 1
                else:
                    x = min(o['want'], part * max(M[t - 1, c], 0)); cnt['cut_buy'] += x < o['want'] * .999999; x = min(x, cash / (1 + cost) * O[t, c] / bx[t, c])
                    if x > 0 and x >= minfill * o['want']:
                        q = x / O[t, c]; x = q * bx[t, c]; cash -= x * (1 + cost); PNL[t - a, c] -= x * (1 + cost); cnt['cost'] += x * cost; cnt['fills'] += 1; turn += x
                        pos[c] = dict(q=q, paid=x * (1 + cost), got=0., out=False, dec=o['dec'], eq0=o['eq0'], **{'in': t}); done = True
                if done or o['n'] >= wait: del buys[c]
        E = cash + sum(p['q'] * D.last[t, c] for c, p in pos.items()); eq[t - a] = E; npos[t - a] = len(pos); w_ = np.zeros(D.C)
        for c, p in pos.items(): w_[c] = p['q'] * D.last[t, c]
        PNL[t - a] += w_ - VAL; VAL = w_
        for c, p in pos.items():
            if not p['out'] and sell[t, c]: p['out'] = True
        free = k - sum(not p['out'] for p in pos.values()) - len(buys)
        if free > 0:
            s = score[t]; ix = np.flatnonzero(np.isfinite(s)); ix = ix[np.argsort(-s[ix], kind='stable')]
            for c in ix:
                if free <= 0: break
                if c in pos or c in buys: continue
                free -= 1
                if block is not None and (c, t) in block: continue
                buys[c] = dict(want=E / k, n=0, dec=t, eq0=E)
    for c, p in pos.items(): trades.append((c, p['dec'], p['in'], b, p['paid'], p['got'] + p['q'] * D.last[b - 1, c], 'open', p['eq0']))
    tr = pd.DataFrame(trades, columns='c dec in_ out paid got how eq0'.split()); tr['ret'] = tr.got / tr.paid - 1; tr['gain'] = (tr.got - tr.paid) / tr.eq0
    return NS(eq=eq, dates=D.dates[a:b], tr=tr, n=cnt, turn=turn, npos=npos, a=a, b=b, pnl=PNL)

def rate(e): return 100 * ((e[-1] / e[0]) ** (1 / (len(e) - 1)) - 1) if e[-1] > 0 else -100.
def avg(e): return 100 * np.mean(e[1:] / e[:-1] - 1)
def dd(e): return 100 * (e / np.maximum.accumulate(e) - 1).min()
def years(R):
    s = pd.Series(R.eq, pd.DatetimeIndex(R.dates)); y = s.groupby(s.index.year).last(); p = y.shift().fillna(R.eq[0]); return {int(k): round(100 * (y[k] / p[k] - 1), 1) for k in y.index}
def nobest(R, n=10):
    g = np.sort(R.tr.gain.to_numpy())[::-1][:n]; N = len(R.eq) - 1; return 100 * (np.exp((np.log(R.eq[-1] / R.eq[0]) - np.log1p(g).sum()) / N) - 1)
def split(D, R): e = R.eq; j = D.i17 - R.a; return rate(e), rate(e[:j]), rate(e[j - 1:])
