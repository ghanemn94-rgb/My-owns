"""The hybrid on the three locked eras, once each, after FROZEN_HYBRID.json was pushed.
python3 lock_hybrid.py nineties | oos | fresh        (old | design = the same table for the two eras the rules were made on;   ninetiesown = second run of the oldest era;   dry | dryfresh | dryninety = the same three code paths on 2019-2020 of the design era: they need no locked data and must reproduce the design numbers of those years)
oos       2021-01..2026-03   walk-forward models: year y is predicted by models of 2003..y-1. Not virgin: earlier searches scored other rules there four times.
fresh     2026-04..2026-12   walk-forward models of 2003-2020 and 2023-2025. No pre-market volume (scalp and burst cannot trade, day = version without volume). No 09:35 print before October: the opening print x (1 + mean move open -> 09:35 of the same sleeve's purchases in the two
          design eras) is used, from October on the true 09:35 price; variant 'one step later' uses the true 10:30 price of every day. Whatever is sold or bought 'at 15:50' gets the closing print.
nineties  1998-01..2002-12   never touched by any search. No results calendar: scalp, swing, burst and part of day cannot trade. Models are those of 2003-2020 (they never saw these years; a test of transfer, not a causal history); ninetiesown: models fitted walk-forward inside the era only (1997-1998 first), scored 1999-2002."""
import os, sys, json, inspect, pickle, time; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'deep')]
import numpy as np, pandas as pd, panel as P, account as A, sleeves as Z, s_day as G, s_alloc as L; M, X = Z.M, P.X; S = X.K.S; RES = os.path.join(os.path.dirname(HERE), 'results', 'hybrid')
KIND = dict(dry='oos', dryfresh='fresh', dryninety='nineties'); MODE = sys.argv[1] if len(sys.argv) > 1 else 'dry'; DRY = MODE in KIND; OWN = MODE == 'ninetiesown'; SEEN = MODE in ('old', 'design'); ROLE = 'nineties' if OWN else 'oos' if SEEN else KIND.get(MODE, MODE)
if DRY: X.WIN[MODE] = ('2019-01-01', '2020-12-31')
if OWN: X.WIN[MODE] = ('1999-01-01', '2002-12-31')
def sub(mod, fn, *pairs):
    """same function with a line replaced"""
    s = inspect.getsource(getattr(mod, fn))
    for a, b in pairs: assert s.count(a) == 1, (fn, a); s = s.replace(a, b)
    exec(compile(s, f'{mod.__name__}.{fn}', 'exec'), mod.__dict__)
def load():
    if not DRY and not OWN: return P.load(MODE)
    if OWN: D = {k: v for k, v in P.load('nineties').items() if isinstance(k, str) and k[0] != '_'}; D['era'] = MODE; P._C[MODE] = X._C[MODE, False] = D; return D
    D = {k: v for k, v in P.load('design').items() if isinstance(k, str) and k[0] != '_'}; D['era'] = MODE
    if ROLE == 'fresh': D['fill1550'] = np.asarray(D['c']); D['pre_v'] = np.full(D['fill1550'].shape, np.nan, 'f4'); D['m5'] = np.asarray(D['p0935']); D['p0935'] = np.array(D['o'], 'f4')
    if ROLE == 'nineties': D['ann'] = None
    P._C[MODE] = X._C[MODE, False] = D; return D
def models(D, own=OWN):
    """which years the prediction models may learn from"""
    if SEEN: return None
    y0 = pd.Timestamp(X.WIN[MODE][0]).year; prior = ['old'] if D['dates'][0].year < 2020 and ROLE != 'nineties' else ['old', 'design']; prior = ['old'] if DRY else prior; M.ERAS = list(prior); G.ERAS = list(prior)
    if ROLE == 'nineties' and not own:                                                   # fixed models of the later eras: fitted once, used for every year
        sub(M, 'predict', ("own = sorted(set(R['yr'].tolist()))", "own = [0]"), ("if q != e and rows(q)['D']['dates'][-1] < R['D']['dates'][0]]", "if q != e]"), ("parts = prior + [(e, [k for k in own if k < y])]; parts = [(a, b) for a, b in parts if b]", "parts = prior; y = sorted(set(R['yr'].tolist()))"), ("if sum(len(b) for _, b in parts) < 2: continue", "assert parts"), ("ridge_pred(e, [y]", "ridge_pred(e, y"), ("relu_pred(e, [y]", "relu_pred(e, y"), ("gb_pred(e, [y]", "gb_pred(e, y")); return prior
    if ROLE == 'nineties': M.ERAS = []; G.ERAS = []; return None                           # walk-forward inside the era: at least two calendar years of history
    sub(M, 'predict', ("if sum(len(b) for _, b in parts) < 2: continue", f"if y < {y0}: continue")); sub(G, 'predict', ("if sum(len(b) for _, b in pt) < 2: continue", f"if y < {y0}: continue")); sub(G, 'predict_relu', ("if len(k) < 2: continue", f"if y < {y0}: continue")); return None
def drift():
    """mean move from the opening print to 09:35 of the purchases every sleeve made at 09:35 in the design eras"""
    f = f'{S}/work/hyb_alloc/drift.json'
    if not os.path.exists(f):
        q = {}
        for e in ('old', 'design'):
            D = P.load(e); o, p = np.asarray(D['o'], float), np.asarray(D['p0935'], float); D2 = dict(D); D2['pre_v'] = np.full(o.shape, np.nan, 'f4')
            for n, x in {**L.sleeves_for(D), 'day': G.day(D, vol=False)}.items():
                x = x[x.s_in == 1]; r = (p / o - 1)[x.t_in.values, x.j.values]; q.setdefault(n, []).append(r[np.isfinite(r)])
        json.dump({n: float(np.clip(np.concatenate(v), -.2, .2).mean()) if sum(map(len, v)) else 0. for n, v in q.items()}, open(f, 'w'))
    return json.load(open(f))
def refill(D, tr, late=False):
    """fresh only: purchases at 09:35 and everything at 15:50 get prices that existed after the decision"""
    if ROLE != 'fresh': return tr
    dr = drift(); m5 = D.get('m5'); m5 = np.asarray(np.load(f'{S}/small_fresh/m5_p0935.npy', mmap_mode='r')) if m5 is None else m5 * np.nan; f = np.asarray(D['fill1550']); p103 = np.asarray(D['p1030']); out = {}
    for n, x in tr.items():
        x = x.copy(); t, j = x.t_in.values, x.j.values
        if len(x):
            q = x.s_in.values == 1; p = p103[t, j].astype(float) if late else np.where(np.isfinite(m5[t, j]), m5[t, j], x.px_in * (1 + dr.get(n, 0.))); x['px_in'] = np.where(q & np.isfinite(p), p, x.px_in); x['s_in'] = np.where(q & np.isfinite(p) & late, 3, x.s_in); x['k_in'] = np.where(q & late, 'mid', x.k_in)
            q = x.s_out.values == 6; p = f[x.t_out.values, j].astype(float); x['px_out'] = np.where(q & np.isfinite(p), p, x.px_out)
            if late: x = x[~((x.t_out == x.t_in) & (x.s_out <= x.s_in))]
        out[n] = x
    return out
NEXT = {0: ('p0935', 1, 'open'), 1: ('p1000', 2, 'open'), 5: ('p1550', 6, 'close')}
def later(D, tr):
    """stress: every purchase one clock step later (open -> 09:35, 09:35 -> 10:00, 15:30 -> 15:50); what is sold in the opening print is sold at 09:35"""
    if ROLE == 'fresh': return refill(D, tr, late=True)                                   # no clock price between the open and 10:30
    out = {}
    for n, x in tr.items():
        x = x.copy(); t, j, s0 = x.t_in.values, x.j.values, x.s_in.values.copy(); ok = np.ones(len(x), bool)
        for a, (k, b, c) in NEXT.items():
            q = s0 == a
            if q.any(): p = np.asarray(D[k])[t, j].astype(float); x.loc[q, 'px_in'] = p[q]; x.loc[q, 's_in'] = b; x.loc[q, 'k_in'] = c; ok &= ~q | np.isfinite(p)
        if len(x):
            T = len(D['dates']); to = np.minimum(x.t_out.values, T - 1); p = np.asarray(D['p0935'])[to, j].astype(float); q = (x.s_out.values == 0) & np.isfinite(p) & (x.t_out.values < T) & (x.t_out.values <= np.asarray(D['lastidx'])[j]); x.loc[q, 'px_out'] = p[q]; x.loc[q, 's_out'] = 1
        out[n] = x[ok & ((x.t_out > x.t_in) | (x.s_out > x.s_in)).values]
    return out
def top5(tr): return tr.groupby('j').pnl.sum().nlargest(5).index
def main():
    t0 = time.time(); D = load(); train = models(D); rows = []; keep = {}; w = X.WIN[MODE]
    def add(rule, var, q):
        s = q['s']; rows.append(dict(era=MODE, rule=rule, variant=var, **{k: v for k, v in s.items() if k != 'years'}, trades=len(q['tr']) if 'tr' in q else 0, **{f'y{y}': round(float(v), 1) for y, v in s['years'].items()})); keep[f'{rule}|{var}'] = q['r']; A.show(f'{rule} | {var}', q) if 'eq' in q else print(rule, var, s, flush=True); pd.DataFrame(rows).to_csv(f'{RES}/lock_{MODE}.csv', index=False)
    def sleeves(level, calm=False): return refill(D, L.sleeves_for(D, level, calm, train))
    RAW = {c: L.sleeves_for(D, 'base', c, train) for c in (False, True)}; TR = {(lv, c): refill(D, RAW[c]) if lv == 'base' else sleeves(lv, c) for lv in ('base', 'opt') for c in (False, True)}; print('sleeves built', round(time.time() - t0), 's', {n: len(x) for n, x in TR['base', False].items()}, flush=True); H = {}
    def hist(lv, mu, c):
        if (lv, mu, c) not in H: H[lv, mu, c] = L.history(D, TR[lv, c], lv, mu, c)
        return H[lv, mu, c]
    for m in L.FINAL + ['equal']:
        c = m in ('calm', 'simple')
        for var, lv, mu in (('base', 'base', 1.), ('costs x 2', 'base', 2.), ('optimistic costs', 'opt', 1.)):
            q = L.hybrid(D, m, lv, mu, trades=TR[lv, c], R=hist(lv, 1., c)); add(m, var, q)                              # weights are always learned at normal costs
            if var == 'base':
                q['tr'].to_parquet(f'{S}/work/hyb_alloc/lock_{MODE}_{m}.parquet'); q['W'].to_parquet(f'{S}/work/hyb_alloc/lock_{MODE}_{m}_W.parquet'); print('   mean weights', q['W'].mean().round(2).to_dict(), 'invested', q['ex'].mean().round(2).to_dict(), flush=True)
                add(m, 'without its best 5 names', L.hybrid(D, m, trades=TR[lv, c], R=hist(lv, 1., c), drop=top5(q['tr']))); add(m, 'one step later', L.hybrid(D, m, trades=later(D, RAW[c]), W=q['W']))                      # same weights, later fills
    for n, x in TR['base', False].items():
        if not len(x) or not ((x.t_in >= D['dates'].searchsorted(pd.Timestamp(w[0]))) & (x.t_in <= D['dates'].searchsorted(pd.Timestamp(w[1])))).any(): print(n, 'no trades in this era'); continue
        for var, mu in (('base', 1.), ('costs x 2', 2.)): add(f'sleeve {n}', var, A.run(D, {n: x}, A.flat(D, [n], 1.), mult=mu))
    if ROLE == 'nineties' and not DRY:
        k = np.asarray(np.load(f'{S}/small_90s/elig_known.npy', mmap_mode='r')).any(0)
        for m in L.FINAL[:1]: add(m, 'known industry only', L.hybrid(D, m, trades=TR['base', False], R=hist('base', 1., False), drop=np.where(~k)[0]))
    d = D['dates']; i = (d >= pd.Timestamp(w[0]) - pd.Timedelta('6D')) & (d <= w[1])
    for n in ('SPUS', 'SPY', 'QQQ'):
        r = pd.Series(np.asarray(D[n], float), d)[i].pct_change()[w[0]:]
        if r.notna().sum() > .9 * len(r): r = r.fillna(0.); add(n, 'held', dict(s=A.stats(r), r=r))
    o = pd.DataFrame(rows); pd.DataFrame(keep).to_parquet(f'{RES}/lock_{MODE}_daily.parquet'); print(o.drop(columns=[c for c in o if c[0] == 'y' and c[1:].isdigit()]).to_string()); print('seconds', round(time.time() - t0))
if __name__ == '__main__': main()
