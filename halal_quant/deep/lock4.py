"""Fourth search, the single locked run: 2021-01-01..2026-03-31 (years no agent of this search could read).   python3 deep/lock4.py run        (python3 deep/lock4.py dry = same code on 2019-2020 only, to prove the code path)
Rules and numbers: FROZEN_FOURTH.json. The walk-forward model of year y is trained on 2003..y-1 only."""
import os, sys, json; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import two as X, numpy as np, pandas as pd, pickle, kit as K; K_ = K; MODE = sys.argv[1] if len(sys.argv) > 1 else 'dry'
A, Z = ('2021-01-01', '2026-03-31') if MODE == 'run' else ('2019-01-01', '2020-12-31'); ERA = 'lock4' if MODE == 'run' else 'dry4'; X.WIN[ERA] = (A, Z)
def load():
    P = f'{K.S}/small_oos'; s = pickle.load(open(f'{P}/small.pkl', 'rb')); n = int(s['dates'].searchsorted(pd.Timestamp(Z), 'right')); D = {k: np.load(f'{P}/{k}.npy', mmap_mode='r')[:n] for k in K.KEYS + K.BOOL}; D.update(s)
    for k in ('SPY', 'SPUS', 'QQQ'): D[k] = s[k].iloc[:n]
    D['dates'] = s['dates'][:n]; D['lastidx'] = np.where(np.asarray(s['lastidx']) >= n, n + 1, s['lastidx']); D['era'] = ERA; D['ann'] = f'{K.S}/work/deep_filings_earnings_oos/ann.parquet'; return D
def mix(a, b): y = a.index.year; m = ((1 + a).groupby(y).cumprod() + (1 + b.reindex(a.index).fillna(0)).groupby(y).cumprod()) / 2; return m / m.groupby(y).shift().fillna(1.) - 1
def main():
    import two_ml as M, two_events as V, two_winners as G, stack as S
    src = __import__('inspect').getsource(M.predict); a = "if sum(len(b) for _, b in parts) < 2: continue"; assert src.count(a) == 1; exec(compile(src.replace(a, f"if y < {A[:4]}: continue"), 'predict', 'exec'), M.__dict__)        # years before the window are not predicted: they are not needed
    M.ERAS = ['old']; D = load(); X._C[ERA, False] = D; rows = []; keep = {}
    def add(nm, var, s, r, tr=None): rows.append(dict(rule=nm, variant=var, **{k: v for k, v in s.items() if k != 'years'}, **{f'y{y}': v for y, v in s['years'].items()})); keep[f'{nm}|{var}'] = r; print(rows[-1], flush=True)
    def ser(r, nm, var): e = (1 + r).cumprod(); add(nm, var, dict(day_net=round(S.geo(r), 4), DD=round(100 * (e / e.cummax() - 1).min(), 1), sharpe=round(r.mean() / r.std() * 252 ** .5, 2), end_cash=round(5e4 * e.iloc[-1]), years={int(y): round(S.geo(q), 3) for y, q in r.groupby(r.index.year)}), r)
    VAR = (('base', {}), ('costs x 2', dict(mult=2.)), ('optimistic costs', dict(level='opt')))
    def top5(t): return t.groupby('j').pnl.sum().nlargest(5).index
    # C: half beat, half night leg; two sub-accounts of one cash account made equal once a year. group_trend is only reported alone
    for var, k in VAR:
        lv = k.get('level', 'base'); mu = k.get('mult', 1.); rb = X.port(D, V.beat(D, None, lv, entry='p0935'), 2, True, mult=mu)['r']; rg = X.port(D, G.group_trend(D, None, lv), 5, True, mult=mu)['r']; ser(rb, 'beat', var); ser(rg, 'group_trend', var); n1 = S.legs(D, 1, lv); rn = S.sim(D, n1[0], n1[1].iloc[:0], 1, **k)['r']; ser(mix(rb, rn), 'C beat + night', var)
    # night leg and day leg
    for nk, nm, kw in ((1, 'A night+day, no-borrow account', {}), (2, 'B night+day, cash account', dict(mode='cash', share=.5))):
        N, Y = S.legs(D, nk); No, Yo = S.legs(D, nk, 'opt'); N.to_parquet(f'{K.S}/work/{ERA}_night{nk}.parquet'); Y.to_parquet(f'{K.S}/work/{ERA}_day.parquet')
        for var, k in VAR:
            n, y = (No, Yo) if 'level' in k else (N, Y); q = S.sim(D, n, y, nk, **kw, **k); add(nm, var, q['s'], q['r'])
            if var == 'base': q['tr'].to_parquet(f'{K.S}/work/{ERA}_tr{nk}.parquet'); w = S.sim(D, n, y, nk, **kw, drop=top5(q['tr'])); add(nm, 'without its best 5 names', w['s'], w['r'])
            for leg, u, v in ((f'night leg K{nk}', n, y.iloc[:0]), ('day leg', n.iloc[:0], y)): q = S.sim(D, u, v, nk, **k); add(leg, var, q['s'], q['r'])
    d = D['dates']; w = (d >= pd.Timestamp(A) - pd.Timedelta('5D')) & (d <= Z)
    for n in ('SPUS', 'SPY', 'QQQ'): p = pd.Series(np.asarray(D[n], float), d)[w]; r = p.pct_change()[A:]; ser(r.fillna(0), n, 'held')
    o = pd.DataFrame(rows).drop_duplicates(['rule', 'variant']); pd.DataFrame(keep).to_parquet(f'{K.S}/work/{ERA}_r.parquet')
    if MODE == 'run': o.to_csv(f'{X.RES}/oos_fourth.csv', index=False)
    print(o.to_string())
if __name__ == '__main__': main()
