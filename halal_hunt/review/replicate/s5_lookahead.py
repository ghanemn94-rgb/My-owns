"""Step 4. The full panel, the index and the outside data are cut at 3 dates of 2021-2026; the lead's files run on the cut files; signals up to the cut must be the same as with all data.
Refits before 2021 are skipped to save time (each refit is independent of the others). The training rows of each refit are listed with the last day their outcomes use."""
import os, sys, shutil, pickle, numpy as np, pandas as pd
os.environ['HUNT_UNLOCK'] = '1'; os.environ.setdefault('OMP_NUM_THREADS', '2')
R0 = '/home/user/My-owns/halal_hunt/data/saudi'; TMP = '/tmp/claude-0/s/746854440310/scratchpad/replicate'; sys.path[:0] = ['/home/user/My-owns/halal_hunt/saudi', '/home/user/My-owns/halal_hunt/saudi/design_b']
import lib, feat, model, candidates_a as ca, candidates_b as cb
old = model.refits
def late(P, i0=None): return [x for x in old(P, i0) if x >= P.i1]
G = pickle.load(open(TMP + '/frozen.pkl', 'rb')); P = lib.load_panel(sealed=True)
class F: pass
F.score, F.state = G['score'], G['state']; full = dict(b2=cb.rules(P, F, timing=True)[:2], b1=cb.rules(P, F)[:2], a1=ca.signals(P, 'a1_wide_range')); full['score'] = (F.score, F.state)
b = old(P)
for s in b[:-1]:
    if P.dates[s] < np.datetime64('2021-01-01'): continue
    for h in (10,): last = s - h - 12; e = last + 1 + h; print('refit', P.dates[s], 'horizon', h, 'last training row', P.dates[last], 'its outcome ends at the open of', P.dates[e], ', latest with a late reopening', P.dates[min(e + 10, len(P.dates) - 1)], '-> before the refit:', bool(P.dates[min(e + 10, len(P.dates) - 1)] < P.dates[s]))
model.refits = late
for day in ('2022-08-15', '2024-03-12', '2026-05-20'):
    p = f'{TMP}/cut_{day}'; os.makedirs(p + '/_sealed', exist_ok=True); z = dict(np.load(R0 + '/_sealed/panel_full.npz')); d = z['dates'].astype('datetime64[D]'); i = int(np.searchsorted(d, np.datetime64(day), side='right')) - 1; t = str(d[i])
    for k in z:
        if k != 'codes': z[k] = z[k][:i + 1]
    np.savez(p + '/_sealed/panel_full.npz', **z)
    for f in ('universe.csv', 'index.csv', 'ext_design.csv', 'panel_design.npz'): shutil.copy(f'{R0}/{f}', p)
    e = pd.read_csv(R0 + '/_sealed/ext.csv'); e[e.date < t].to_csv(p + '/_sealed/ext.csv', index=False); e = pd.read_csv(R0 + '/_sealed/index.csv'); e[e.date <= t].to_csv(p + '/_sealed/index.csv', index=False)
    lib.ROOT = feat.ROOT = p; Q = lib.load_panel(sealed=True); H = cb.forecast(Q); n = i + 1; cut = dict(b2=cb.rules(Q, H, timing=True)[:2], b1=cb.rules(Q, H)[:2], a1=ca.signals(Q, 'a1_wide_range'), score=(H.score, H.state)); lib.ROOT = feat.ROOT = R0
    for k in full:
        for x, y, nm in zip(full[k], cut[k], ('score', 'exit/state')):
            x, y = np.asarray(x)[P.i1:n].astype(float), np.asarray(y)[P.i1:n].astype(float); w = ~np.isclose(x, y, rtol=1e-9, atol=1e-12, equal_nan=True); print('cut', t, k, nm, 'values', x.size, 'changed', int(w.sum()), 'on the last day', int(w[-1].sum()), 'largest', float(np.nanmax(np.abs(np.nan_to_num(x) - np.nan_to_num(y)))), flush=True)
    shutil.rmtree(p)
