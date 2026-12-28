"""Look-ahead: the design FILES are cut at a date (panel, index, outside data), the candidates files run on the cut files, every signal up to the cut must be the same.
Then the price unit of each share is changed at random (later bonus issues change the unit): no signal may move. usage: lookahead.py a|b"""
from aud import *
import json, shutil, subprocess, pickle
OUT = TMP + '/cut'
def make(i, tag, scale=None):
    p = f'{OUT}/{tag}'; os.makedirs(p, exist_ok=True); z = dict(np.load(ROOT + '/panel_design.npz')); d = z['dates']; T = len(d)
    for k in z:
        if k != 'codes': z[k] = z[k][:i + 1]
    if scale is not None:
        for k in ('open', 'high', 'low', 'close', 'vwap', 'ref', 'up', 'dn', 'tick', 'div'): z[k] = z[k] * scale[None, :]
    np.savez(p + '/panel_design.npz', **z); shutil.copy(ROOT + '/universe.csv', p); t = str(d[i])
    e = pd.read_csv(ROOT + '/ext_design.csv'); e[e.date < t].to_csv(p + '/ext_design.csv', index=False); e = pd.read_csv(ROOT + '/index.csv'); e[e.date <= t].to_csv(p + '/index.csv', index=False); return p
RUN = r'''
import sys, pickle, numpy as np; sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi/audit'); import aud
sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi'); import lib; lib.ROOT = sys.argv[1]; which = sys.argv[2]; P = lib.load_panel()
if which == 'a': import candidates_a as K; R = {n: K.signals(P, n) for n in K.CANDIDATES}
else:
    import candidates_b as K, feat; assert feat.ROOT == sys.argv[1]; F = K.forecast(P); R = {n: K.CANDIDATES[n].signal(P, F)[:2] for n in K.CANDIDATES}; R['score'] = (F.score, F.state)
pickle.dump((P.dates, R), open(sys.argv[1] + '/out_' + which + '.pkl', 'wb'))
'''
def go(p, w): subprocess.run([sys.executable, '-c', RUN, p, w], check=True); return pickle.load(open(f'{p}/out_{w}.pkl', 'rb'))
if __name__ == '__main__':
    w = sys.argv[1]; D = load(); d0, A = go(make(D.T - 1, 'full'), w); cuts = [np.searchsorted(D.dates, np.datetime64(x)) for x in (('2010-05-26', '2011-08-07', '2012-06-14', '2014-12-01', '2016-10-19', '2018-06-10', '2020-03-09', '2020-08-20') if w == 'a' else ('2012-06-14', '2016-10-19', '2020-03-15'))]
    for i in cuts:
        d, B = go(make(int(i), f'c{i}'), w); n = i + 1
        for k in A:
            for a, b, nm in zip(A[k], B[k], ('score', 'exit/state')): a, b = a[D.i0:n].astype(float), b[D.i0:n].astype(float); e = ~np.isclose(a, b, rtol=1e-9, atol=1e-12, equal_nan=True); print('cut', str(D.dates[i]), k, nm, 'values compared', a.size, 'changed', int(e.sum()), 'on the last day', int(e[-1].sum()), flush=True)
    sc = np.exp(np.random.default_rng(1).normal(0, 1, D.C)); d, B = go(make(D.T - 1, 'unit', sc), w)
    for k in A:
        for a, b, nm in zip(A[k], B[k], ('score', 'exit/state')): a, b = a[D.i0:].astype(float), b[D.i0:].astype(float); e = ~np.isclose(a, b, rtol=1e-6, atol=1e-9, equal_nan=True); print('other price unit', k, nm, 'changed', int(e.sum()), 'of', a.size, 'largest', np.nanmax(np.abs(a - b)))
