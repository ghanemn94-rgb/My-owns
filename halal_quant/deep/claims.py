"""Family 'claims': published / practitioner long-only rules, coded as written and measured on halal US names 2015-2020 (design years only).
usage: python3 deep/claims.py ev burst4 trend vcp newhigh_vol canslim qbreak htf loser5 loser10 loser20 rsi2     event study (gross bp by horizon, liquidity bucket, year; excess = minus the equal-weight eligible names of the same bucket and clock)
       python3 deep/claims.py best [rule]                     the three final rules: base / opt / 2x cost, years, robustness, largest trades; saves r_<rule>.parquet
every portfolio cell of the search (1,205 unique) is in results/deep/claims.csv; the sweep drivers (ev*.py, pf*.py, rob*.py, orb.py) import this file and sit in the scratch folder work/deep_claims"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, numba as nb, kit as K, lib, warnings; warnings.filterwarnings('ignore')
W = f'{K.S}/work/deep_claims'; OUT = f'{os.path.dirname(K.HERE)}/results/deep/claims.csv'; D = K.load(); d = D['dates']; T, N = D['c'].shape; T0 = d.searchsorted(pd.Timestamp('2015-01-01')); YR = d.year.values; f4 = np.float32
o, h, l, c, v, pc, adv, atr, raw = (D[k] for k in 'o h l c v pc adv atr raw_c'.split()); E = np.asarray(D['elig']); last = D['lastidx'].astype('int64'); HC = D['haircut']
lag = lambda x, n=1: np.vstack([np.full((n, x.shape[1]), np.nan, f4), np.asarray(x[:-n], f4)]) if x.dtype != bool else np.vstack([np.zeros((n, x.shape[1]), bool), x[:-n]])
def roll(x, n, how, mp=None): r = pd.DataFrame(np.asarray(x, f4)).rolling(n, min_periods=mp or int(n * .8)); return getattr(r, how)().values.astype(f4)
_c = {}
def F(name):
    """causal features, value at row t known after the close of day t"""
    if name in _c: return _c[name]
    k = name.split('_')
    if name == 'cf': x = pd.DataFrame(np.asarray(c, f4)).ffill().values
    elif k[0] == 'ret': n = int(k[1]); f = F('cf'); x = np.full((T, N), np.nan, f4); x[n:] = f[n:] / f[:-n] - 1; x[~np.isfinite(c)] = np.nan
    elif k[0] == 'sma': x = roll(c, int(k[1]), 'mean')
    elif k[0] == 'vma': x = roll(v, int(k[1]), 'mean')
    elif k[0] == 'hh': x = roll(h, int(k[1]), 'max')
    elif k[0] == 'll': x = roll(l, int(k[1]), 'min')
    elif k[0] == 'hc': x = roll(c, int(k[1]), 'max')
    elif name == 'adr': x = roll(np.asarray(h, f4) / np.asarray(l, f4) - 1, 20, 'mean')
    elif k[0] == 'rk': x = pd.DataFrame(np.where(E, F(name[3:]), np.nan)).rank(axis=1, pct=True).values.astype(f4)
    elif name == 'clv': x = ((np.asarray(c) - l) / np.maximum(np.asarray(h) - l, 1e-9)).astype(f4)
    _c[name] = x; return x
def fwd():
    """fill-forward prices with delisting haircut for the event study"""
    if 'O' in _c: return _c['O'], _c['C']
    C = pd.DataFrame(np.asarray(c, f4)).ffill().values.copy(); t = np.arange(T)[:, None]; dead = t > last[None]; C[dead] = (C * (1 - HC[None]).astype(f4))[dead]; O = np.where(np.isfinite(o), np.asarray(o, f4), np.vstack([C[:1], C[:-1]])); O[dead] = C[dead]; _c['O'], _c['C'] = O.astype(f4), C; return _c['O'], _c['C']
BK = [(1e6, 5e6), (5e6, 20e6), (20e6, 1e13)]
def study(name, S, px=None, hs=(0, 1, 3, 5, 10, 20, 60), t_shift=1, lo=1, note=''):
    """S[t, j] bool. t_shift=1: buy at the open of t+1; t_shift=0: buy on day t at px[t, j] (an intraday price known then). h=0 -> close of the entry day; h>=1 -> open of entry day + h. Eligibility always from row t-1/t before entry."""
    O, C = fwd(); el = E if t_shift else lag(E); A = np.asarray(adv, f4) if t_shift else lag(adv); S = S & el; t, j = np.where(S); k = (t >= T0 - t_shift) & (t + t_shift < T); t, j = t[k], j[k]; e = t + t_shift; P = O if px is None else px; ok = np.isfinite(P[e, j]) & np.isfinite(c[e, j]) & (P[e, j] > 0); t, j, e = t[ok], j[ok], e[ok]; b = np.digitize(A[t, j], [5e6, 20e6]); rows = []
    for H in hs:
        x = np.minimum(e + H, T - 1); k = e + H < T; X = C if H == 0 else O; r = X[x, j] / P[e, j] - 1
        # matched mean: same day, same bucket, all eligible names
        M = np.full((T, 3), np.nan, f4)
        for q in range(T0 - 1, T - t_shift):
            z = q + t_shift
            if z + H >= T: continue
            g = X[z + H] / P[z] - 1 if px is None else X[z + H] / px[z] - 1
            for i, (a1, a2) in enumerate(BK): w = el[q] & (A[q] >= a1) & (A[q] < a2) & np.isfinite(g) & np.isfinite(c[z]); M[q, i] = g[w].mean() if w.any() else np.nan
        for i in [-1, 0, 1, 2]:
            w = k & np.isfinite(r) & ((b == i) if i >= 0 else True)
            if w.sum() < 20: continue
            g = r[w]; m = M[t[w], b[w]]; day = pd.Series(g - m).groupby(t[w]).mean(); L = max(H, 1); ts = day.mean() / day.std() * np.sqrt(len(day) / L); rows.append(dict(claim=name, H=H, bucket=['all', '1-5M', '5-20M', '>20M'][i + 1], n=int(w.sum()), days=len(day), gross=1e4 * g.mean(), med=1e4 * np.median(g), excess=1e4 * (g - m).mean(), t=ts, win=100 * (g > 0).mean(), **({f'y{y}': round(1e4 * g[YR[e[w]] == y].mean()) for y in range(2015, 2021) if (YR[e[w]] == y).any()} if i == -1 else {})))
    r = pd.DataFrame(rows); print(f'\n== {name} {note}');
    if not len(r): print('fewer than 20 events'); return r
    print(r[r.bucket == 'all'].drop(columns=['claim', 'bucket']).round(1).to_string(index=False)); print(r[(r.bucket != 'all')].pivot_table(index='bucket', columns='H', values=['gross', 'excess', 'n']).round(0).to_string(), flush=True); return r
# ------------------------------------------------ signals (row t known after close t)
def sig(name):
    C = np.asarray(c, f4); r1 = C / np.asarray(pc, f4) - 1; V = np.asarray(v, f4)
    if name == 'burst4':        return (r1 > .04) & (V > lag(v)) & (V > 1e5) & (lag(F('ret_1')) < .02) & (F('clv') > .7)                                    # Stockbee: +4% on higher volume than yesterday, quiet day before, close near the high
    if name == 'trend':         a, b, e_ = F('sma_50'), F('sma_150'), F('sma_200'); return (C > a) & (a > b) & (b > e_) & (e_ > lag(F('sma_200'), 21)) & (C > 1.3 * F('ll_252')) & (C > .75 * F('hh_252')) & (F('rk_ret_126') > .7)       # Minervini trend template
    if name == 'vcp':           return sig('trend') & (F('hh_10') / F('ll_10') < 1 + 1.5 * F('adr')) & (F('vma_5') < .8 * F('vma_50')) & (C > .92 * F('hh_50'))                                    # volatility contraction under a pivot
    if name == 'newhigh_vol':   return (C >= F('hc_252')) & (lag(F('hc_252')) > lag(c)) & (V > 1.5 * lag(F('vma_50'))) & (F('rk_ret_126') > .8)               # O'Neil / Ryan / Zanger: 52-week closing high on 1.5x volume, RS > 80
    if name == 'canslim':       G = lib.growth(D); return sig('newhigh_vol') & (np.nan_to_num(G['g'], nan=-9) > .25) & (np.nan_to_num(G['dm'], nan=-9) > 0)
    if name == 'qbreak':        # Qullamaggie: leader (top 5% on 1, 3 or 6 months), ADR > 4%, 10-40 day base above rising 20-day average, close breaks the 10-day high on volume
        top = (F('rk_ret_21') > .95) | (F('rk_ret_63') > .95) | (F('rk_ret_126') > .95); base = (lag(F('hh_10')) / lag(F('ll_10')) - 1 < 3 * lag(F('adr'))); return lag(top.astype(f4)).astype(bool) & base & (F('adr') > .04) & (C > lag(F('hh_10'))) & (V > 1.5 * lag(F('vma_20'))) & (F('sma_20') > lag(F('sma_20'), 5)) & (F('sma_10') > F('sma_20'))
    if name == 'htf':           # high tight flag: +90% within 42 sessions to a high 3-25 sessions ago, pullback <= 25%, close above the flag high
        run = lag(F('hh_25'), 1) / lag(F('ll_42'), 5); return (run >= 1.9) & (lag(c) > .75 * lag(F('hh_25'))) & (C > lag(F('hh_5'))) & (lag(F('ll_5')) > .75 * lag(F('hh_25'))) & (lag(F('hh_3')) < lag(F('hh_25')) * 1.0001)
    if name == 'loser5':        return r1 < -.05
    if name == 'loser10':       return r1 < -.10
    if name == 'loser20':       return r1 < -.20
    if name == 'rsi2':          return (F('rsi2') < 5) & (C > F('sma_200'))
    raise KeyError(name)
def crsi():
    """ConnorsRSI(3,2,100) = mean of RSI(close,3), RSI(up/down streak,2), percent rank of today's return in the last 100"""
    if 'crsi' in _c: return _c['crsi']
    C = F('cf'); r = F('ret_1'); st = np.zeros((T, N), f4); u = np.nan_to_num(r)
    for t in range(1, T): st[t] = np.where(u[t] > 0, np.maximum(st[t - 1], 0) + 1, np.where(u[t] < 0, np.minimum(st[t - 1], 0) - 1, 0))
    pr = np.zeros((T, N), f4); m = np.zeros((T, N), f4)
    for q in range(1, 101): a = lag(r, q); pr += a < r; m += np.isfinite(a)
    x = (lib.rsi(C, 3) + lib.rsi(st, 2) + 100 * pr / np.maximum(m, 1)) / 3; x[(m < 50) | ~np.isfinite(c)] = np.nan; _c['crsi'] = x.astype(f4); return _c['crsi']
def adx(n=10):
    H, L, P = np.asarray(h, f4), np.asarray(l, f4), np.asarray(pc, f4); up = H - lag(h); dn = lag(l) - L; e = lambda x: pd.DataFrame(np.nan_to_num(x)).ewm(alpha=1 / n, adjust=False).mean().values; tr = e(np.fmax(H, P) - np.fmin(L, P)); p = 100 * e(np.where((up > dn) & (up > 0), up, 0)) / np.maximum(tr, 1e-9); q = 100 * e(np.where((dn > up) & (dn > 0), dn, 0)) / np.maximum(tr, 1e-9); return e(100 * np.abs(p - q) / np.maximum(p + q, 1e-9)).astype(f4)
def crsi_setup(lev=10, drop=.02, adxmin=30, px=5):
    return (np.asarray(raw) > px) & (np.asarray(l, f4) < (1 - drop) * np.asarray(pc, f4)) & (F('clv') < .25) & (crsi() < lev) & ((_c.setdefault('adx10', adx()) > adxmin) if adxmin else True) & E
def _rsi2(): _c['rsi2'] = lib.rsi(np.asarray(c), 2).astype(f4)
# ------------------------------------------------ portfolios
@nb.njit(cache=True)
def _walk(O, H, L, C, X, last, hc, ti, j, px, s0, tg, maxh, sameday, pen):
    """exit path of each trade. Stop s0 (0 = none) works from the entry day (conservatively: any low of the entry day counts when sameday), gaps fill at the open; tg = sell limit from the next session (needs a trade-through of pen);
    X[t, j] True = sell at the open of t+1; maxh sessions after entry = sell at the open. code: 1 stop 2 target 3 signal 4 time 9 delisted / end of data"""
    T = O.shape[0]; n = len(ti); to = np.zeros(n, np.int64); po = np.zeros(n); ph = np.zeros(n, np.int64); w = np.zeros(n, np.int64)
    for i in range(n):
        q = j[i]; t = ti[i]; pend = False; done = False
        while t < T:
            if t > last[q]: break
            if not np.isnan(C[t, q]):
                op = O[t, q]
                if t > ti[i]:
                    if pend: to[i] = t; po[i] = op; w[i] = 3; done = True; break
                    if maxh > 0 and t - ti[i] >= maxh: to[i] = t; po[i] = op; w[i] = 4; done = True; break
                    if s0[i] > 0 and op <= s0[i]: to[i] = t; po[i] = op; w[i] = 1; done = True; break
                    if tg[i] > 0 and op >= tg[i] + pen[t, q]: to[i] = t; po[i] = op; w[i] = 2; done = True; break
                if s0[i] > 0 and L[t, q] <= s0[i] and (t > ti[i] or sameday): to[i] = t; po[i] = s0[i]; w[i] = 1; done = True; break
                if t > ti[i] and tg[i] > 0 and H[t, q] >= tg[i] + pen[t, q]: to[i] = t; po[i] = tg[i]; w[i] = 2; done = True; break
                if X[t, q]: pend = True
            t += 1
        if not done:
            u = min(last[q], T - 1)
            while np.isnan(C[u, q]): u -= 1
            to[i] = T - 1; po[i] = C[u, q] * (1 - hc[q]); ph[i] = 1; w[i] = 9               # K.port itself pays out a delisted name at its last price (with haircut) the day after it disappears
    return to, po, ph, w
def trades(t_in, j, px_in, c_in, score, stop=None, target=None, X=None, hold=0, sameday=True, level='base', notional=1e4):
    m = K.cost_mats(D, level, notional); n = len(t_in); z = np.zeros(n); X = np.zeros((T, N), bool) if X is None else X; to, po, ph, w = _walk(o, h, l, c, X, last, HC, t_in.astype('int64'), j.astype('int64'), px_in.astype('float64'), z if stop is None else np.nan_to_num(np.asarray(stop, 'float64')), z if target is None else np.nan_to_num(np.asarray(target, 'float64')), hold, sameday, m['pen'])
    cx = np.select([w == 1, w == 2, w == 9], [m['stop'][to, j], m['limit'][to, j], m['close'][to, j]], m['open'][to, j]); return pd.DataFrame(dict(t_in=t_in, j=j, px_in=px_in, c_in=c_in, score=np.nan_to_num(score), t_out=to, px_out=po, c_out=cx, ph_out=ph, why=w))
def at_open(S, score, stop_atr=0, stop_pct=0, **k):
    """signal at row t -> buy at the open of t+1"""
    t, j = np.where(S & E); q = (t >= T0 - 1) & (t + 1 < T); t, j = t[q], j[q]; q = np.isfinite(o[t + 1, j]) & np.isfinite(c[t + 1, j]) & (t + 1 <= last[j]); t, j = t[q], j[q]; px = o[t + 1, j]; st = np.zeros(len(t))
    if stop_atr: st = px - stop_atr * atr[t, j]
    if stop_pct: st = px * (1 - stop_pct)
    return trades(t + 1, j, px, K.cost_mats(D, k.get('level', 'base'), k.get('notional', 1e4))['open'][t + 1, j], score[t, j], stop=st if stop_atr or stop_pct else None, **k)
def log(fam, name, r, quiet=False, **k):
    s = r['s']; row = dict(family=fam, rule=name, **k, **{q: (round(float(v_), 4) if not isinstance(v_, dict) else str(v_)) for q, v_ in s.items()}); os.makedirs(os.path.dirname(OUT), exist_ok=True); pd.DataFrame([row]).to_csv(OUT, mode='a', header=not os.path.exists(OUT), index=False)
    if not quiet: print(f"{fam:10s} {name:58s} K={k.get('K')} {k.get('level','base')}x{k.get('mult',1)} net {s['day_net']:+.3f}%/d DD {s['DD']:.0f} n {s['trades']} gross {s['gross_bp']:.0f}bp net {s['net_bp']:.0f}bp win {s['win']:.0f} expo {s['expo']:.2f} {list(s['by_year'].values())}", flush=True)
def grid(fam, name, tr, Ks=(1, 2, 3, 5, 8), **kw):
    """one trade list at several concentrations: every cell goes to the csv, one printed line"""
    rr = [K.port(D, tr, K=k, **kw) for k in Ks]; [log(fam, name, r, quiet=True, K=k, level='base', mult=1) for r, k in zip(rr, Ks)]; f = tr[tr.fill] if 'fill' in tr else tr; g = f.px_out / f.px_in - 1; b = int(np.argmax([r['s']['day_net'] for r in rr])); s = rr[b]['s']
    print(f"{name:66s} n {len(f):6d} {1e4*g.mean():5.0f}bp | " + ' '.join(f"{r['s']['day_net']:+.3f}" for r in rr) + f" | K{Ks[b]} DD {s['DD']:.0f} n {s['trades']} g {s['gross_bp']:.0f} net {s['net_bp']:.0f} ex {s['expo']:.2f} " + ' '.join(f'{v_:+.2f}' for v_ in s['by_year'].values()), flush=True); return rr
# ------------------------------------------------ candidate rules, robustness
def crash_trades(level='base', notional=2.5e4, thr=.30, n=3, exit_crsi=70, maxh=20, entry='1550', adv_min=0., rank='drop'):
    """Capitulation reversal: price at 15:50 is more than thr below the close n sessions ago -> buy at 15:50; sell at the open after the first close with ConnorsRSI > exit_crsi, or at the open maxh sessions later"""
    f = F('cf'); p15 = np.asarray(D['p1550'], f4); x = np.full((T, N), np.nan, f4); x[n:] = f[:-n]; q = p15 / x - 1; m = K.cost_mats(D, level, notional); X = crsi() > exit_crsi; A = lag(adv)
    if entry == '1550': S = (q < -thr) & lag(E) & (A >= adv_min); t, j = np.where(S); w = (t >= T0) & np.isfinite(c[t, j]); t, j = t[w], j[w]; px = p15[t, j].astype(float); ci = m['close'][t, j]; e = t
    else: S = (F(f'ret_{n}') < -thr) & E & (np.asarray(adv) >= adv_min); t, j = np.where(S); w = (t >= T0 - 1) & (t + 1 < T); t, j = t[w], j[w]; e = t + 1; w = np.isfinite(c[e, j]) & np.isfinite(o[e, j]) & (e <= last[j]); t, j, e = t[w], j[w], e[w]; q = F(f'ret_{n}'); px = o[e, j]; ci = m['open'][e, j]
    tr = trades(e, j, px, ci, {'drop': -q, 'adv': A, 'small': -A}[rank][t, j], X=X, hold=maxh, sameday=False, level=level, notional=notional); tr['ph_in'] = int(entry == '1550'); return tr
def crsi_trades(level='base', notional=1.67e4, lev=15, dx=.06, exit_crsi=70, maxh=20, adxmin=0, drop=.02, rank='adr', volmin=0):
    """ConnorsRSI pullback: price > $5, day's low >= 2% under the prior close, close in the bottom quarter of the day's range, ConnorsRSI(3,2,100) < lev -> next day a resting buy limit dx under the close; sell at the open after ConnorsRSI > exit_crsi"""
    m = K.cost_mats(D, level, notional); S = crsi_setup(lev, drop, adxmin) & (F('vma_20') > volmin); sc = {'adr': F('adr'), 'crsi': -crsi(), 'adv': np.asarray(adv, f4)}[rank]; t, j = np.where(S); w = (t >= T0 - 1) & (t + 1 < T); t, j = t[w], j[w]; e = t + 1; w = np.isfinite(o[e, j]) & np.isfinite(c[e, j]) & (e <= last[j]); t, j, e = t[w], j[w], e[w]; lim = np.asarray(c)[t, j] * (1 - dx); f = l[e, j] <= lim - m['pen'][t, j]; px = np.minimum(o[e, j], lim)
    a = trades(e[f], j[f], px[f], np.where(px[f] < lim[f], m['open'][e[f], j[f]], m['limit'][e[f], j[f]]), sc[t[f], j[f]], X=crsi() > exit_crsi, hold=maxh, level=level, notional=notional); a['fill'] = True
    b = pd.DataFrame(dict(t_in=e[~f], j=j[~f], px_in=1., c_in=.001, score=np.nan_to_num(sc[t[~f], j[~f]]), t_out=e[~f], px_out=1., c_out=0., ph_out=1, why=0, fill=False)); return pd.concat([a, b])
def rebound_book(level='base', notional=2.5e4, thr=.30, n=3, lev=20, dx=.05, exit_crsi=70, maxh=20, **k):
    """both rebound rules in one account: mornings rest ConnorsRSI limits (highest ADR first), at 15:50 unfilled orders are cancelled and free settled cash buys 3-day crashes (largest drop first)"""
    a = crash_trades(level, notional, thr, n, exit_crsi, maxh); a['fill'] = True; b = crsi_trades(level, notional, lev, dx, exit_crsi, maxh); b['ph_in'] = 0; u = pd.concat([a, b], ignore_index=True); u['fill'] = u.fill.astype(bool); return u
def ex_best(tr, r, k):
    q = r['tr']; b = r['r'].sort_values(ascending=False).index[:5]; x = r['r'].drop(b); g = q.groupby('ticker').pnl.sum().sort_values(ascending=False).index[:5]; js = [int(i) for i in q[q.ticker.isin(g)].j.unique()]; z = K.port(D, tr[~tr.j.isin(js)], K=k); return 100 * np.expm1(np.log1p(x).sum() / len(r['r'])), z['s']['day_net'], list(g)

if __name__ == '__main__' and sys.argv[1] == 'ev':
    R = []; pick = sys.argv[2:]
    for s in pick: 
        if s == 'rsi2': _rsi2()
        R.append(study(s, sig(s)))
    pd.concat(R).to_csv(f'{W}/ev_{"_".join(pick)[:40]}.csv', index=False)
FINAL = {'rebound_book_K3': (rebound_book, {}, 3), 'crash3d30_K2': (crash_trades, {}, 2), 'connorsrsi15_K5': (crsi_trades, {'notional': 1e4}, 5)}
if __name__ == '__main__' and sys.argv[1] == 'best':
    for nm, (fn, kw, k) in FINAL.items():
        if len(sys.argv) > 2 and sys.argv[2] != nm: continue
        tr = fn(**kw); r = K.port(D, tr, K=k); a = K.port(D, fn('opt', **kw), K=k); b = K.port(D, tr, K=k, mult=2.); x = ex_best(tr, r, k); s = r['s']; y = r['r']; e = 100 * np.expm1(np.log1p(y[y.index.year < 2020]).mean()); r['r'].rename('r').to_frame().to_parquet(f'{W}/r_{nm}.parquet')
        print(f"\n== {nm} K={k}\nbase {s['day_net']:.4f} opt {a['s']['day_net']:.4f} x2 {b['s']['day_net']:.4f} %/day | CAGR {s['CAGR']:.1f}% DD {s['DD']:.1f} Sharpe {s['sharpe']:.2f} trades {s['trades']} gross {s['gross_bp']:.0f}bp net {s['net_bp']:.0f}bp win {s['win']:.0f}% exposure {s['expo']:.2f}\nby year %/day {({q: float(v_) for q, v_ in s['by_year'].items()})} | 2015-2019 only {e:.4f}\nex best 5 days {x[0]:.4f} | ex best 5 stocks {x[1]:.4f} ({', '.join(x[2])})")
        q = r['tr'].sort_values('pnl', ascending=False); q['din'] = d[q.t_in.values.astype(int)].strftime('%Y-%m-%d'); q['name'] = D['meta'].name.values[q.j.astype(int)]; print(q[['ticker', 'name', 'din', 'px_in', 'px_out', 'gross', 'net', 'pnl']].head(8).round(3).to_string(index=False))
