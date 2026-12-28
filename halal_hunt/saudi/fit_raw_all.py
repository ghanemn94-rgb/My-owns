"""Run rawfactor.segments for every code; writes data/saudi/rawK.pkl (per day K) and rawbreaks.csv"""
import sys; sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi')
from clean import *
T = pd.read_pickle(ROOT + '/tadawul_official.pkl'); R = ROOT + '/raw_argaam/'
OVER = {(3003, '2020-10-25'): 19.00 / 22.16,       # cut paid in cash at SAR 10: ratio from the exchange reference price
        (1301, '2020-09-13'): .8624}                # the same kind of cut: ratio found on the tick grid
out = []; B = []
for p in sorted(glob.glob(R + '*.csv.gz')):
    c = int(os.path.basename(p)[:4]); a = clean_code(c, T)
    a = a[(a.date >= '2009-11-01') & ~a.synth].reset_index(drop=True)
    if len(a) < 30: print(c, 'rows', len(a)); continue
    m = a.merge(T[T.code == c], on='date'); m = m[m.c > 0].tail(40)
    mk = [e for e in load_marks(R + f'{c}.marks.json') if e[0] >= a.date.iloc[0]]
    mk = [(d, OVER.get((c, str(d.date())), g), h) for d, g, h in mk]
    late = load_marks(ROOT + f'/_sealed/raw_argaam/{c}.marks.json')       # only the ratios, to undo later bonus issues
    ks = float(np.prod([e[1] for e in late if np.isfinite(e[1])])) if late else 1.
    K0 = float((m.c / m.close).median()) if len(m) else np.nan
    after = np.prod([e[1] for e in mk if e[0] > pd.Timestamp('2020-04-23') and np.isfinite(e[1])])
    # several sources for the as-traded level on the last design day; the one that puts the last 40 days on the grid wins
    y = yahoo_raw(c); C = []
    if K0 == K0: C += [('official file', K0 / after), ('official file, no event after April 2020', K0)]
    C += [('event texts', ks)]
    if y is not None:
        q = a.merge(y[y.volume > 0], on='date', suffixes=('', '_y')).tail(5)
        if len(q) and q.date.iloc[-1] > a.date.iloc[-1] - pd.Timedelta(days=30): C.insert(0 if after != 1 else len(C) - 1, ('yahoo', float((q.close_y / q.close).median())))
    L = a.tail(40); xx = L[['open', 'high', 'low']].values.ravel(); nn = np.repeat((L.date >= T1).values, 3); S = []
    for nm, k in C:
        w = max(1e-4, .008 / max(k, .05)); kk = refine(xx, nn, k, w, 1e-3); S.append(np.nan_to_num(score(xx, nn, np.array([kk]), w, 0.)[0], nan=.5))
    b_ = int(np.argmax(np.array(S) - .01 * np.arange(len(S)))); src, Ke = C[b_]
    if S[b_] < .35:                                    # all refuted by the grid: search around the first source
        w = max(1e-4, .008 / max(C[0][1], .05)); g = np.exp(np.arange(np.log(.25), np.log(4.), 1e-4)); s_ = score(xx, nn, C[0][1] * g, w, .1) - .05 * np.abs(np.log(g))
        if np.nanmax(s_) > .8: Ke = float(C[0][1] * g[np.nanargmax(s_)]); src = 'search from ' + C[0][0]
    cand = '; '.join(f'{nm}={k:.4f} ({s1:.2f})' for (nm, k), s1 in zip(C, S))
    K, br, todo = segments(a, Ke, mk, max(1e-4, .008 / max(Ke, .05)))
    out.append(pd.DataFrame(dict(code=c, date=a.date, K=np.abs(K), ver=K > 0)))
    for b in br: B.append(dict(code=c, Kend=Ke, src=src, cand=cand, **b))
pd.concat(out).to_pickle(ROOT + '/rawK.pkl'); pd.DataFrame(B).to_csv(ROOT + '/rawbreaks.csv', index=False); print('done')
