"""Best-variant selection: at the start of each year the setting with the best past (2010-03 to then) is traded for one year with fresh money. usage: nested.py a|b"""
from aud import *
import itertools, pickle, rules_a
D = load(); U = univ(D); w = sys.argv[1]; yrs = range(2012, 2021); st = lambda y: int(np.searchsorted(D.dates, np.datetime64(f'{y}-01-01'))) if y > 2010 else D.i0; V = {}
if w == 'a':
    r = rules_a.daily(D); m = rules_a.market(D, U, r); L = np.log1p(np.nan_to_num(r)); cs = np.cumsum(L, 0); f = lambda n: np.vstack([np.full((n, D.C), np.nan), cs[n:] - cs[:-n]]); sd = pd.DataFrame(L).rolling(60).std().to_numpy()
    SC = {'a1': rules_a.wide(D, U, r), 'a2': rules_a.cheap(D, U, r, m), 'low price': -D.raw, 'volatility high': sd, 'volatility low': -sd, **{f'mom{n}': f(n) for n in (20, 60, 120, 250)}, **{f'rev{n}': -f(n) for n in (5, 20)}}
    for s, look, up, pan, k in itertools.product(SC, (10, 20, 30), (0., .02, .04), (-.05, -9.), (6, 12, 20)):
        on = rules_a.is_on(m, look, up, pan)[:, None] if (look, up, pan) not in V.setdefault('on', {}) else V['on'][look, up, pan]; V['on'][look, up, pan] = on
        q = np.where(U, SC[s], np.nan); tk = V.setdefault('top', {}); 
        if s not in tk: tk[s] = pctrank(q, U) > .6
        V[s, look, up, pan, k] = (np.where(on, q, np.nan), ~on | (U & ~tk[s]), k)
    V.pop('on'); V.pop('top')
else:
    from feats_b import rule_b; G = pickle.load(open(TMP + '/frozen_b.pkl', 'rb'))
    for tm, k, bf, mv in itertools.product((False, True), (1, 2, 3, 5, 8, 12), (.0003, .0005, .00075, .001, .0015), (1e6, 3.75e6, 7.5e6, 20e6)): V[tm, k, bf, mv] = (*rule_b(D, G['score'], k=k, buffer=bf, minval=mv, state=G['state'] if tm else None), k)
E_ = {v: account(D, *V[v]).eq for v in V}; full = {v: rate(e) for v, e in E_.items()}; a = np.array(list(full.values())); print(w, 'settings', len(V), 'whole period: median %.4f best %.4f (%s), share above 0.15: %.3f, above 0.30: %d' % (np.median(a), a.max(), max(full, key=full.get), (a > .15).mean(), (a > .3).sum()))
g = []; past = {v: 0. for v in V}
for y in yrs:
    i, j = st(y), st(y + 1); b = max(V, key=lambda v: E_[v][i - D.i0 - 1] / E_[v][0]); e = account(D, *V[b], start=i - 1, end=j).eq; g.append((np.log(e[-1] / e[0]), len(e) - 1)); med = np.median([rate(E_[v][i - D.i0 - 1:j - D.i0]) for v in V]); print(y, 'chosen', b, 'past %.3f' % rate(E_[b][:i - D.i0]), 'year %.3f' % rate(e), 'median setting in the year %.3f' % med)
print('chosen on the past only, 2012-2020: %.4f%% a session; 2017-2020: %.4f' % tuple(100 * (np.exp(sum(x for x, n in z) / sum(n for x, n in z)) - 1) for z in (g, g[5:])))
i = D.i17; b = max(V, key=lambda v: E_[v][i - D.i0 - 1]); q = account(D, *V[b], start=i - 1); print('one choice on 2010-16', b, 'gives in 2017-20 %.4f' % rate(q.eq))
