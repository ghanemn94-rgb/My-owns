"""Fourth search: a rule must work in TWO different eras with one set of parameters.   import two as X
X.load('old')      2003-01..2013-09, scored 2005-01-01..2013-09-30 (business screen only, market value unknown = nan)      X.load('design')   2013-10..2020-12, scored 2015-01-01..2020-12-31 (full halal screen)
X.load(era, wide=True)  adds names from $200k a day (elig = business/halal AND price >= $2 AND dollar volume >= $200k)
D keys and conventions: see kit.py (row t = known after the close of t; elig, adv ... of row t may be used from the open of t+1). Extra keys only in 'old': ah30_c / ah30_v (last trade and shares 16:01-16:30), p1030 p1200 p1530.
X.run(name, rule, K, **k)  rule(D, era) -> trades DataFrame for kit.port (t_in j t_out px_in px_out c_in c_out score [ph_in ph_out fill w]); runs both eras, prints and logs one row to results/deep/two_<family>.csv. k: recycle, mult, level (passed to the rule if it accepts it), log=False
recycle=True: money from a sale can buy again later the SAME day (no borrowing, no interest: allowed in a US cash account when the new purchase is held at least overnight; same-day round trips are refused in this mode)
X.costs(D, t, j, kind, notional, level)  per-side cost fraction, kind = 'open' 'close' 'limit' 'stop' 'ah' (after-hours / pre-market: 4 x the half-spread)
LOCKED: nothing after 2020-12-31 may be read by any code or person in this search (small_oos, panel, panel_test, minute_oos, yahoo rows after 2020, oos_* files)."""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(HERE), HERE]; os.environ['DEEP_MODE'] = 'design'
for k_ in ('OMP_NUM_THREADS', 'NUMBA_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(k_, '1')
import inspect, json, csv, numpy as np, pandas as pd, numba as nb, kit as K, warnings; warnings.filterwarnings('ignore')
WIN = {'old': ('2005-01-01', '2013-09-30'), 'design': ('2015-01-01', '2020-12-31')}; RES = f'{os.path.dirname(HERE)}/results/deep'; FAMILY = 'misc'; _C = {}
KEYS = {'old': K.KEYS + 'ah30_c ah30_v p1030 p1200 p1530'.split(), 'design': K.KEYS}
def load(era, wide=False):
    if (era, wide) in _C: return _C[era, wide]
    import pickle; P = f'{K.S}/small_{era}'; D = {k: np.load(f'{P}/{k}.npy', mmap_mode='r') for k in KEYS[era] + K.BOOL}; D.update(pickle.load(open(f'{P}/small.pkl', 'rb'))); D['era'] = era; assert D['dates'][-1] <= pd.Timestamp('2020-12-31')
    if wide: D['elig'] = np.asarray(D['halal']) & (np.asarray(D['raw_c']) >= 2) & (np.asarray(D['adv']) >= 2e5) & np.isfinite(D['c'])
    _C[era, wide] = D; return D
_src = inspect.getsource(K._port.py_func).replace('@nb.njit(cache=True)', '').replace('def _port(', 'def _portr('); assert _src.count('new += g') == 3; exec(_src.replace('new += g', 'cash += g')); _portr = nb.njit(_portr)
def port(D, tr, K_=5, recycle=False, start=None, end=None, **k):
    a, b = WIN[D['era']]
    if not recycle: return K.port(D, tr, K=K_, start=start or a, end=end or b, **k)
    f = tr.fill if 'fill' in tr else True; assert (tr[f] if 'fill' in tr else tr).eval('t_out > t_in').all(), 'same-day round trip with recycled money'
    o = K._port; K._port = _portr
    try: return K.port(D, tr, K=K_, start=start or a, end=end or b, **k)
    finally: K._port = o
def costs(D, t, j, kind, notional=1e4, level='base'):
    if '_vol' not in D: D['_vol'] = pd.DataFrame(np.log(np.asarray(D['c']) / np.asarray(D['pc']))).rolling(20, min_periods=10).std().values
    b = level == 'base'; px, adv, mc = [np.asarray(D[k])[t, j].astype(float) for k in ('raw_c', 'adv', 'mc')]; adv = np.maximum(np.nan_to_num(adv, nan=1e5), 5e4); h = np.where(adv < 1e6, np.maximum(K.hs(px, adv, mc, level), .0075 if b else .004), K.hs(px, adv, mc, level)); h = np.maximum(h, np.asarray(D['tick_floor'])[t] / px) if 'tick_floor' in D else h; c = K.I.commission(px, notional, level); im = (.5 if b else .25) * np.nan_to_num(D['_vol'][t, j], nan=.03) * np.sqrt(notional / adv)
    return np.nan_to_num({'open': h * (2 if b else 1.5) + im + c, 'close': h * (1. if b else .7) + im + c, 'stop': h * (3 if b else 1.5) + im + c, 'ah': h * (4 if b else 2) + im + c, 'limit': c}[kind], nan=.01)
def geo(r): return 100 * np.expm1(np.log1p(r).mean())
def run(name, rule, K_=5, recycle=False, mult=1., level='base', log=True, wide=False, eras=('old', 'design'), par=None, quiet=False, **k):
    row = dict(name=name, par=json.dumps(par or {}, sort_keys=True), K=K_, recycle=recycle, mult=mult, level=level); R = {}
    for e in eras:
        D = load(e, wide); a = inspect.signature(rule).parameters; tr = rule(D, e, **({'level': level} if 'level' in a else {})); r = port(D, tr, K_, recycle, mult=mult, **k); s = r['s']; R[e] = r; row.update({f'{e}_{q}': round(float(s[q]), 4) for q in ('day_net', 'DD', 'sharpe', 'trades', 'win', 'gross_bp', 'net_bp', 'expo')}); row[f'{e}_years'] = json.dumps({str(y): float(v) for y, v in s['by_year'].items()})
    if len(eras) == 2: row['worst'] = min(row['old_day_net'], row['design_day_net']); x = pd.concat([R[e]['r'] for e in eras]); row['both'] = round(geo(x), 4)
    if log:
        f = f'{RES}/two_{FAMILY}.csv'; new = not os.path.exists(f)
        with open(f, 'a', newline='') as fh: w = csv.DictWriter(fh, list(row)); (w.writeheader() if new else None); w.writerow(row)
    if not quiet: print(f"{name[:46]:46s} " + ' | '.join(f"{e} {row[e + '_day_net']:+.3f} DD {row[e + '_DD']:.0f} Sh {row[e + '_sharpe']:.2f} n {row[e + '_trades']:.0f} gr {row[e + '_gross_bp']:.0f} ex {row[e + '_expo']:.2f}" for e in eras), flush=True)
    R['row'] = row; return R
