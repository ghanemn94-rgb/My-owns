"""check_2: sceptic's re-code of crypto_spot VBX2 and VBH from the rule TEXT (own loader, own signals, own simulator).
python3 -I deep/check_2.py build            raw Binance zips (<= 2020-12) -> own panels
python3 -I deep/check_2.py qa|main|stress|boot ..."""
import os, sys, io, re, json, zipfile, glob
for k in ('OMP_NUM_THREADS', 'NUMBA_NUM_THREADS'): os.environ.setdefault(k, '1')
import numpy as np, pandas as pd, numba as nb
SC = '/tmp/claude-0/s/634671056335/scratchpad'; RAW = f'{SC}/dl/crypto'; W = f'{SC}/work/deep_check_2'; END = '2020-12-31 23:59:59'
BAN = set('TUSD PAX USDC USDS USDSB BUSD DAI SUSD UST EUR GBP AUD BKRW USDP TRY PAXG LEND AAVE COMP MKR KAVA CRV YFI YFII XVS HARD BZRX JST WING ALPHA SUN SNX FTT INJ RSR BEL MFT UMA AKRO FUN WIN DOGE'.split())
MAJ = set('BTC ETH BNB ADA XRP LTC SOL DOT LINK ATOM XLM TRX EOS NEO ETC XTZ BCH BCHABC BCC ALGO AVAX'.split())
def read(sym, iv):
    out = []
    for f in sorted(glob.glob(f'{RAW}/{iv}/{sym}/*.zip')):
        assert os.path.basename(f)[:7] <= '2020-12', f
        z = zipfile.ZipFile(f); d = np.genfromtxt(io.BytesIO(z.read(z.namelist()[0])), delimiter=',', usecols=(0, 1, 2, 3, 4, 7)); out.append(np.atleast_2d(d))
    x = np.concatenate(out); x = x[np.isfinite(x[:, 0])]; t = np.where(x[:, 0] > 1e14, x[:, 0] / 1e6, x[:, 0] / 1e3).astype('int64'); u, i = np.unique(t, return_index=True); return u, x[i, 1:]
def build():
    for iv, s in (('1h', 3600), ('5m', 300)):
        t0 = int(pd.Timestamp('2017-08-01').timestamp()); T = int((pd.Timestamp('2021-01-01').timestamp() - t0) // s); syms = [x for x in sorted(os.listdir(f'{RAW}/{iv}')) if x[:-4] not in BAN]; A = np.full((5, T, len(syms)), np.nan, 'float32'); off = 0
        for j, y in enumerate(syms):
            t, x = read(y, iv); r = (t - t0) // s; off += int(((t - t0) % s != 0).sum()); ok = (r >= 0) & (r < T); A[:, r[ok], j] = x[ok].T
        np.save(f'{W}/p_{iv}.npy', A); json.dump([y[:-4] for y in syms], open(f'{W}/s_{iv}.json', 'w')); print(iv, A.shape, 'bars off the grid', off, flush=True); del A
if __name__ == '__main__' and sys.argv[1] == 'build': build()
# ------------------------------------------------------------------ signals (per sleeve hour) from own panels
MAIN = ('2018-01-01', '2021-01-01'); BD = 288
def load():
    P = np.load(f'{W}/p_5m.npy', mmap_mode='r'); s5 = json.load(open(f'{W}/s_5m.json')); H = np.load(f'{W}/p_1h.npy', mmap_mode='r'); s1 = json.load(open(f'{W}/s_1h.json')); return P, s5, H, s1
def sig(P, s5, H, s1, hour, k=.7, topn=5, ncore=2, floor=5e6, fixed=None, drop=(), ma=20):
    """row d = decisions taken at the START of sleeve day d, from bars that ended before it (d = 0 is 2017-08-01 + hour)"""
    import warnings; warnings.simplefilter('ignore')
    N1 = H.shape[1]; nd = (N1 - hour) // 24; qv = np.nan_to_num(np.asarray(H[4])).astype('float64'); cs = np.vstack([np.zeros((1, qv.shape[1])), qv.cumsum(0)]); st = hour + 24 * np.arange(nd); day = np.full((nd, qv.shape[1]), np.nan)
    day[1:] = cs[st[1:]] - cs[st[:-1]]; adv = np.full_like(day, np.nan); cd = np.vstack([np.zeros((1, qv.shape[1])), np.nan_to_num(day).cumsum(0)]); adv[30:] = (cd[31:] - cd[1:-30]) / 30                      # average of day rows d-29..d, row d covers [d-1, d)
    first = np.array([np.flatnonzero(np.isfinite(H[3][:, j]))[0] for j in range(qv.shape[1])]); age = (st[:, None] - first[None]) / 24
    last24 = day > 0; m = np.isin(s1, s5); ok = (age >= 30) & (adv >= floor) & last24
    for x in drop: ok[:, s1.index(x)] = False
    A = np.where(ok, adv, -1.); rk = np.argsort(np.argsort(-A, axis=1, kind='stable'), axis=1); top = ok & (rk < topn); core = ok & (rk < ncore); assert not top[:, ~m].any(), [s1[j] for j in np.flatnonzero(top[:, ~m].any(0))]
    ix = [s1.index(x) for x in s5]; adv, top, core, rk = adv[:, ix], top[:, ix], core[:, ix], rk[:, ix]
    if fixed: top = np.zeros_like(top); core = top.copy(); f = [s5.index(x) for x in fixed]; top[:, f] = True; core[:, f] = True
    s = st * 12; n5 = P.shape[1]; hi = np.full((nd, len(s5)), np.nan); lo = hi.copy(); cl = hi.copy(); op = hi.copy(); fb = np.full((nd, len(s5)), -1, 'int64')
    for d in range(nd):
        e = min(s[d] + BD, n5); O = P[0][s[d]:e]; g = np.isfinite(O); a = g.any(0); i0 = g.argmax(0); fb[d, a] = s[d] + i0[a]; op[d, a] = O[i0[a], np.flatnonzero(a)]
        if d: b = P[:, s[d - 1]:s[d]]; hi[d] = np.nanmax(b[1], 0); lo[d] = np.nanmin(b[2], 0); C = pd.DataFrame(b[3]).ffill().values[-1]; cl[d] = C
    clf = pd.DataFrame(cl).ffill(limit=3); sma = clf.rolling(ma, min_periods=ma).mean().values; vol = np.log(clf).diff().rolling(30, min_periods=20).std().values; trig = op + k * (hi - lo)
    big = np.array([x in MAJ for x in s5]) & (rk < 10); hs = np.select([big & (adv >= 50e6), adv >= 20e6, adv >= 5e6], [2e-4, 5e-4, 7e-4], 1e-3)
    return dict(s=s, trig=trig, top=top, keep=core & (clf.values > sma), adv=np.nan_to_num(adv, nan=1.), hs=hs, vol=np.nan_to_num(vol, nan=.06), fb=fb, cl=clf.values, nd=nd, rng=hi - lo, op=op)
# ------------------------------------------------------------------ simulator: walks 5-minute bars
@nb.njit(cache=True)
def _sim(O, HI, LO, C, s, trig, top, keep, adv, hs, vol, d0, d1, K, fee, sp, imp, lag, xlag, mode, xmode, extra, maxbar, cash0, tightcap, once):
    """lag = bars between trigger bar and fill bar (1 = next bar open); xlag = bars after the day start for the exit fill; mode 0 fill at open, 1 at the bar's HIGH, 2 mid of open and high; xmode same with LOW; extra = added slippage per side"""
    n5, J = O.shape; sh = np.zeros(J); lastp = np.full(J, np.nan); cst = np.zeros(J); ein = np.zeros(J, np.int64); cash = cash0; nh = 0; E = np.full(d1 - d0 + 1, np.nan); X = np.zeros(d1 - d0 + 1); tr = []; dead = np.zeros(J, np.int64); MK = np.full((d1 - d0) * 8 + 1, np.nan)
    for d in range(d0, d1):
        a = s[d]; b = min(a + 288, n5); sell = np.zeros(J, np.bool_); pend = np.full(J, -1); done = np.zeros(J, np.bool_)
        eq = cash
        for j in range(J):
            if sh[j] > 0: eq += sh[j] * lastp[j]; sell[j] = not keep[d, j]
        E[d - d0] = eq; X[d - d0] = 1 - cash / eq
        for i in range(a, b):
            if (i - a) % 36 == 0:                                                                    # mark every 3 hours so that all sleeves share one clock
                eq = cash
                for j in range(J):
                    if sh[j] > 0: eq += sh[j] * lastp[j]
                MK[(d - d0) * 8 + (i - a) // 36] = eq
            for j in range(J):                                                                       # exits
                if sell[j] and i >= a + xlag and O[i, j] == O[i, j]:
                    p = O[i, j] if xmode == 0 else .25 * (O[i, j] + HI[i, j] + LO[i, j] + C[i, j]) if xmode == 4 else (LO[i, j] if xmode == 1 else .5 * (O[i, j] + LO[i, j])); c = fee + sp * hs[d, j] + imp * vol[d, j] * np.sqrt(sh[j] * p / adv[d, j]) + extra; g = sh[j] * p * (1 - c); cash += g; tr.append((float(j), float(ein[j]), float(i), cst[j], g, p)); sh[j] = 0; sell[j] = False; nh -= 1; dead[j] = 0
            for q in range(J):                                                                        # fills, larger volume first
                best = -1
                for j in range(J):
                    if pend[j] >= 0 and i >= pend[j] and O[i, j] == O[i, j] and (best < 0 or adv[d, j] > adv[d, best]): best = j
                if best < 0: break
                j = best; pend[j] = -1
                if nh >= K: continue
                eq = cash
                for m in range(J):
                    if sh[m] > 0: eq += sh[m] * lastp[m]
                p = O[i, j] if mode == 0 else .25 * (O[i, j] + HI[i, j] + LO[i, j] + C[i, j]) if mode == 4 else (HI[i, j] if mode == 1 else (.5 * (O[i, j] + HI[i, j]) if mode == 2 else (max(O[i - 1, j], trig[d, j]) if O[i - 1, j] == O[i - 1, j] else O[i, j]))); x = min(eq / K, .01 * adv[d, j]); c = fee + sp * hs[d, j] + imp * vol[d, j] * np.sqrt(x / adv[d, j]) + extra; x = min(x, cash / (1 + c))
                if x < .05 * eq: continue
                sh[j] = x / p; cash -= x * (1 + c); cst[j] = x * (1 + c); ein[j] = i; nh += 1; lastp[j] = p; done[j] = True
            for j in range(J):                                                                       # triggers seen in this bar
                if C[i, j] == C[i, j]: lastp[j] = C[i, j]
                if top[d, j] and not done[j] and pend[j] < 0 and (sh[j] == 0) and HI[i, j] > trig[d, j]:
                    if nh >= K:
                        if once: done[j] = True
                        continue
                    if i + lag < b: pend[j] = i + lag; 
                    done[j] = True
        for j in range(J):                                                                           # coin that stopped trading
            if sh[j] > 0:
                f = False
                for i in range(a, b):
                    if O[i, j] == O[i, j]: f = True; break
                dead[j] = 0 if f else dead[j] + 1
                if dead[j] >= 5: g = sh[j] * lastp[j] * .95; cash += g; tr.append((float(j), float(ein[j]), float(b), cst[j], g, lastp[j])); sh[j] = 0; nh -= 1; dead[j] = 0
    eq = cash
    for j in range(J):
        if sh[j] > 0: eq += sh[j] * lastp[j]
    E[d1 - d0] = eq; X[d1 - d0] = 1 - cash / eq; MK[-1] = eq; return E, X, tr, MK
LEV = {'base': (.001, 1., .5), 'opt': (.00075, .5, .25), 'x2': (.002, 2., 1.)}
BASE = '2017-08-01'
def run(P5, S, level='base', a=MAIN[0], b=MAIN[1], K=2, lag=1, xlag=0, mode=0, xmode=0, extra=0., impx=1., cash0=6250., once=0):
    base = pd.Timestamp(BASE); hour = S['s'][0] // 12; d0 = (pd.Timestamp(a) - base).days; d1 = min((pd.Timestamp(b) - base).days, S['nd']); fee, sp, imp = LEV[level]
    if level == 'opt' and mode == 0: mode = 3                                                        # opt = stop order resting at the trigger (booked one bar later)
    E, X, tr, MK = _sim(P5[0], P5[1], P5[2], P5[3], S['s'], S['trig'], S['top'], S['keep'], S['adv'], S['hs'], S['vol'], d0, d1, K, fee, sp, imp * impx, lag, xlag, mode, xmode, extra, 0, cash0, 0, once)
    t = np.arange(d0 * 8, d1 * 8 + 1) * 3 + hour; return pd.Series(MK, base + pd.to_timedelta(t, unit='h')).ffill(), pd.Series(X, base + pd.to_timedelta(np.arange(d0, d1 + 1) * 24 + hour, unit='h')), tr
def met(e):
    """e = equity series on a common daily clock. %/US day = total log growth over 252 days a year"""
    y = (e.index[-1] - e.index[0]).days / 365.25; g = np.log(e.iloc[-1] / e.iloc[0]); r = np.log(e).diff().dropna(); return dict(us=100 * np.expm1(g / y / 252), cagr=100 * np.expm1(g / y), dd=100 * (e / e.cummax() - 1).min(), sh=r.mean() / r.std() * np.sqrt(365.25))
def merge(es):
    """sum of sleeves on a daily clock at 00:00 UTC (each sleeve marked at its latest day start)"""
    ix = pd.date_range(max(e.index[0] for e in es).normalize(), max(e.index[-1] for e in es).normalize(), freq='D'); return sum(e.reindex(e.index.union(ix)).ffill().bfill().reindex(ix) for e in es)
def yr(e): return {y: round(100 * np.expm1(np.log(g.iloc[-1] / g.iloc[0]) / 252 * (365.25 / max((g.index[-1] - g.index[0]).days, 1))), 3) for y, g in ((y, e[f'{y}-01-01':f'{y + 1}-01-01']) for y in sorted(set(e.index.year))) if len(g) > 30}
OFF = (0, 3, 6, 9, 12, 15, 18, 21)
VARS = {'VBX2': {}, 'VBH': dict(fixed=('BTC', 'ETH'), floor=0.)}
def sleeves(name, **k): P, s5, H, s1 = load(); return P, s5, [sig(P, s5, H, s1, h, **{**VARS[name], **k}) for h in OFF]
def full(P5, SS, **k): R = [run(P5, S, **k) for S in SS]; return merge([r[0] for r in R]), R
def main():
    P5 = None
    for name in VARS:
        P, s5, SS = sleeves(name); P5 = np.asarray(P[:4]) if P5 is None else P5; import pickle; pickle.dump((s5, SS), open(f'{W}/sig_{name}.pkl', 'wb'))
        for lv in ('base', 'opt', 'x2'):
            e, R = full(P5, SS, level=lv); m = met(e); nt = sum(len(r[2]) for r in R); xx = np.mean([r[1].mean() for r in R]); T = np.array([t for r in R for t in r[2]]); print(name, lv, {k: round(v, 3) for k, v in m.items()}, 'x', round(e.iloc[-1] / e.iloc[0], 2), 'trades', nt, 'expo', round(xx, 3), 'net bp', round(1e4 * np.mean(T[:, 4] / T[:, 3] - 1), 1), yr(e), 'sleeves', [round(met(r[0])['us'], 3) for r in R], flush=True)
            if lv == 'base': e.to_frame('e').to_parquet(f'{W}/e_{name}.parquet'); np.save(f'{W}/t_{name}.npy', np.hstack([T, np.concatenate([[h] * len(r[2]) for h, r in zip(OFF, R)])[:, None]]))
        for a, b in (('2017-10-01', '2021-01-01'), ('2018-01-01', '2020-10-01'), ('2018-01-01', '2020-01-01')): print('   ', a, b, {k: round(v, 3) for k, v in met(full(P5, SS, a=a, b=b)[0]).items()}, flush=True)
if __name__ == '__main__' and sys.argv[1] == 'main': main()
def stress():
    P5 = np.asarray(load()[0][:4]); rows = []
    def show(tag, name, SS, **k):
        e, R = full(P5, SS, **k); m = met(e); rows.append(dict(rule=name, test=tag, **m, **{f'y{y}': v for y, v in yr(e).items()}, trades=sum(len(r[2]) for r in R))); print(f"{name:5s} {tag:52s} us {m['us']:.3f} dd {m['dd']:.1f} sh {m['sh']:.2f}", yr(e).values(), flush=True); return e
    for name in VARS:
        _, s5, SS = sleeves(name)
        show('base', name, SS); show('opt', name, SS, level='opt'); show('x2', name, SS, level='x2')
        for t, k in {'entry +1 bar (10 min)': dict(lag=2), 'entry +6 bars': dict(lag=6), 'entry +12 bars': dict(lag=12), 'exit 5 min after day start': dict(xlag=1), 'exit 1h after day start': dict(xlag=12), 'entry at next bar mid(open,high), exit mid(open,low)': dict(mode=2, xmode=2), 'entry at next bar HIGH, exit at LOW, exit +1 bar': dict(mode=1, xmode=1, xlag=1), 'entry mid, exit mid, exit +1 bar, +5bp slip': dict(mode=2, xmode=2, xlag=1, extra=5e-4), 'impact as if one order of 8x': dict(impx=8 ** .5), 'all sleeves 8x cash (400k)': dict(cash0=5e4), 'missed trigger is not retried when slots full': dict(once=1), 'x2 + mid fills + exit +1 bar': dict(level='x2', mode=2, xmode=2, xlag=1)}.items(): show(t, name, SS, **k)
        for kk in (.4, .5, .6, .8, 1., 1.3): show(f'k={kk}', name, sleeves(name, k=kk)[2])
        for ma in (5, 10, 15, 30, 50): show(f'ma={ma}', name, sleeves(name, ma=ma)[2])
        if name == 'VBX2':
            for d in (('BNB',), ('BTC',), ('ETH',), ('BNB', 'XRP', 'TRX')): show('drop ' + ' '.join(d), name, sleeves(name, drop=d)[2])
            for t, k in {'top3': dict(topn=3), 'top8': dict(topn=8), 'top2 only': dict(topn=2), 'core1': dict(ncore=1), 'core3': dict(ncore=3), 'core0 (one-day breakouts only)': dict(ncore=0), 'floor 20M': dict(floor=2e7)}.items(): show(t, name, sleeves(name, **k)[2])
            for K in (1, 3): show(f'slots={K}', name, SS, K=K)
        else:
            for c in ('BTC', 'ETH'): show(f'{c} only, 2 slots (half idle)', name, sleeves(name, fixed=(c,))[2]); show(f'{c} only, 1 slot', name, sleeves(name, fixed=(c,))[2], K=1)
        show('k=0 (enter at once): trend filter alone', name, sleeves(name, k=0.)[2])
    pd.DataFrame(rows).to_csv(f'{W}/stress.csv', index=False)
if __name__ == '__main__' and sys.argv[1] == 'stress': stress()
# ------------------------------------------------------------------ out of period: Bitstamp BTC 2012-2017, Coinbase ETH 2016-2017 (never seen by the author, all before 2018)
DL = f'{SC}/dl/check_2'
def old():
    import urllib.request, time, concurrent.futures as cf
    def get(u):
        for i in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'curl/8'}), timeout=60) as r: return json.loads(r.read())
            except Exception as e: err = e; time.sleep(1.5 * (i + 1))
        raise RuntimeError(f'{u} {err}')
    stop = int(pd.Timestamp('2018-01-01').timestamp())
    def bs(t): return [[int(x['timestamp'])] + [float(x[k]) for k in ('open', 'high', 'low', 'close', 'volume')] for x in get(f'https://www.bitstamp.net/api/v2/ohlc/btcusd/?step=300&limit=1000&start={t}')['data']['ohlc'] if int(x['timestamp']) < stop]
    def cb(t): iso = lambda q: pd.Timestamp(q, unit='s').strftime('%Y-%m-%dT%H:%M:%SZ'); return [[x[0], x[3], x[2], x[1], x[4], x[5]] for x in get(f'https://api.exchange.coinbase.com/products/ETH-USD/candles?granularity=300&start={iso(t)}&end={iso(t + 299 * 300)}') if x[0] < stop]
    for nm, f, a, st, w in (('BTC', bs, '2012-06-01', 300000, 4), ('ETH', cb, '2016-06-01', 90000, 4)):
        ts = list(range(int(pd.Timestamp(a).timestamp()), stop, st))
        with cf.ThreadPoolExecutor(w) as ex: R = list(ex.map(f, ts))
        x = pd.DataFrame([r for q in R for r in q], columns='t o h l c v'.split()).drop_duplicates('t').set_index('t').sort_index(); assert x.index.max() < stop; x.to_parquet(f'{DL}/{nm}.parquet'); print(nm, len(x), pd.Timestamp(x.index[0], unit='s'), pd.Timestamp(x.index[-1], unit='s'), 'zero-volume bars', round((x.v == 0).mean(), 3), flush=True)
if __name__ == '__main__' and sys.argv[1] == 'old': old()
def trend_only(P5, SS, js, a, b, ma=True, K=2):
    """no breakout: at the day start buy (next bar) every coin of js whose last close > 20-day average, sell when it is not (ma=False: always held); same simulator and costs"""
    Q = []
    for S in SS: up = np.zeros_like(S['top']); sm = pd.DataFrame(S['cl']).rolling(20, min_periods=20).mean().values; up[:, js] = (S['cl'][:, js] > sm[:, js]) if ma else np.isfinite(S['cl'][:, js]); Q.append({**S, 'top': up, 'keep': up, 'trig': np.full_like(S['trig'], -1.)})
    return full(P5, Q, a=a, b=b, K=K)[0]
def ols(y, X, L=10):
    X = np.column_stack([np.ones(len(y)), X]); b = np.linalg.lstsq(X, y, rcond=None)[0]; u = (y - X @ b)[:, None] * X; S = u.T @ u
    for l in range(1, L + 1): G = u[l:].T @ u[:-l]; S += (1 - l / (L + 1)) * (G + G.T)
    I_ = np.linalg.inv(X.T @ X); return b, b / np.sqrt(np.diag(I_ @ S @ I_))
def report(tag, e, px, a, b):
    """e = strategy equity, px = DataFrame of 00:00 UTC prices of the coins"""
    r = e.pct_change().dropna(); q = px.reindex(r.index).pct_change().reindex(r.index); ok = q.notna().all(axis=1); r, q = r[ok], q[ok]; B, t = ols(r.values, q.values); f = 100 * 365.25 / 252; m = met(e); print(f"{tag:46s} us {m['us']:.3f} dd {m['dd']:.0f} sh {m['sh']:.2f} | alpha %/US day {f * B[0]:.3f} (t {t[0]:.1f}) beta {np.round(B[1:], 2)} corr {np.corrcoef(r, q.mean(axis=1))[0, 1]:.2f}", {k: float(v) for k, v in yr(e).items()}, flush=True); return B[0], t[0]
def px_of(S, js, names): return pd.DataFrame(S['cl'][:, js], columns=names, index=pd.Timestamp(BASE) + pd.to_timedelta(np.arange(S['nd']), unit='D')).ffill()
def oos():
    global BASE
    print('--- 2018-2020 Binance'); P, s5, H, s1 = load(); P5 = np.asarray(P[:4])
    for nm in VARS:
        SS = [sig(P, s5, H, s1, h, **VARS[nm]) for h in OFF]; js = [s5.index('BTC'), s5.index('ETH')]; px = px_of(SS[0], js, ['BTC', 'ETH']); report(nm, full(P5, SS)[0], px, *MAIN)
    report('trend only BTC+ETH, same 8 sleeves', trend_only(P5, SS, js, *MAIN), px, *MAIN); report('hold BTC+ETH half each', trend_only(P5, SS, js, *MAIN, ma=False), px, *MAIN)
    for j, c in zip(js, ('BTC', 'ETH')): report('hold ' + c, trend_only(P5, SS, [j], *MAIN, ma=False, K=1), px, *MAIN)
    del P5, P, H; BASE = '2012-06-01'; T = int((pd.Timestamp('2018-01-01') - pd.Timestamp(BASE)).days) * 288; t0 = int(pd.Timestamp(BASE).timestamp()); P = np.full((5, T, 2), np.nan)
    for j, c in enumerate(('BTC', 'ETH')): x = pd.read_parquet(f'{DL}/{c}.parquet'); x = x[x.v > 0]; r = (x.index.values - t0) // 300; P[0, r, j], P[1, r, j], P[2, r, j], P[3, r, j] = x.o, x.h, x.l, x.c; P[4, r, j] = x.v * x.c
    H = np.full((5, T // 12, 2), np.nan); q = np.nan_to_num(P[4]).reshape(-1, 12, 2).sum(1); H[4] = q; H[3] = np.where(q > 0, 1., np.nan); s5 = ['BTC', 'ETH']; P5 = P[:4].copy(); print('--- before 2018: BTC Bitstamp, ETH Coinbase')
    for tag, fx, K, a, b in (('BTC only 1 slot 2012-08..2017-12', ('BTC',), 1, '2012-08-01', '2018-01-01'), ('BTC only 1 slot 2014-01..2016-12', ('BTC',), 1, '2014-01-01', '2017-01-01'), ('VBH BTC+ETH 2016-08..2017-12', ('BTC', 'ETH'), 2, '2016-08-01', '2018-01-01'), ('VBH BTC+ETH 2016-08..2017-07', ('BTC', 'ETH'), 2, '2016-08-01', '2017-08-01')):
        js = [s5.index(c) for c in fx]
        for k in (.7, .5, 1.):
            SS = [sig(P, s5, H, s5, h, fixed=fx, floor=0., k=k) for h in OFF]; px = px_of(SS[0], js, list(fx)); 
            for lv in (('base', 'x2') if k == .7 else ('base',)): report(f'{tag} k={k} {lv}', full(P5, SS, a=a, b=b, K=K, level=lv)[0], px, a, b)
        report('   trend only', trend_only(P5, SS, js, a, b, K=K), px, a, b); report('   hold', trend_only(P5, SS, js, a, b, ma=False, K=K), px, a, b)
if __name__ == '__main__' and sys.argv[1] == 'oos': oos()
def deep():
    import itertools; P, s5, H, s1 = load(); P5 = np.asarray(P[:4]); base = pd.Timestamp(BASE); rng = np.random.default_rng(1); T5 = lambda i: base + pd.to_timedelta(i * 5, unit='min')
    for nm in VARS:
        SS = [sig(P, s5, H, s1, h, **VARS[nm]) for h in OFF]; e, R = full(P5, SS); print(f'\n===== {nm}')
        for tag, k in {'TWAP fill of the 5-min bar both sides': dict(mode=4, xmode=4), 'TWAP + 3 bp extra per side + exit 5 min later': dict(mode=4, xmode=4, xlag=1, extra=3e-4), '+5 bp per side': dict(extra=5e-4), '+10 bp per side': dict(extra=1e-3)}.items(): q = full(P5, SS, **k)[0]; print(f'{tag:46s}', round(met(q)['us'], 3), {a: float(b) for a, b in yr(q).items()})
        g = np.log(e).diff().dropna(); n = len(g); cv = lambda x, m=n: 100 * np.expm1(x / m * 365.25 / 252); so = np.sort(g.values)[::-1]; print('days', n, 'worst day %.1f%% best %.1f%%' % (100 * np.expm1(g.min()), 100 * np.expm1(g.max())), 'ex best 5/10/20 days', [round(cv(so[m:].sum()), 3) for m in (5, 10, 20)], 'ex worst 5', round(cv(so[:-5].sum()), 3), 'best days', {str(d)[:10]: round(100 * np.expm1(v), 1) for d, v in g.nlargest(6).items()})
        gm = g.groupby(g.index.to_period('M')).sum(); print('ex best 3 months', round(cv(gm.sort_values().iloc[:-3].sum()), 3), 'best months', {str(k): round(100 * np.expm1(v)) for k, v in gm.nlargest(4).items()}, 'months up', round((gm > 0).mean(), 2)); B = []
        for _ in range(4000): st = rng.integers(0, n, n // 20 + 1); ix = ((st[:, None] + np.arange(20)) % n).ravel()[:n]; B.append(cv(g.values[ix].sum()))
        print('block bootstrap (20 days) 5/25/50/75/95%', np.round(np.percentile(B, [5, 25, 50, 75, 95]), 3), 'P(>=0.30)', round(np.mean(np.array(B) >= .3), 2))
        tr = pd.DataFrame([(OFF[h], s5[int(t[0])], T5(t[1]), T5(t[2]), t[3], t[4], t[4] / t[3] - 1) for h, r in enumerate(R) for t in r[2]], columns='off sym tin tout cost got net'.split()); tr['pnl'] = tr.got - tr.cost; tr['days'] = (tr.tout - tr.tin).dt.total_seconds() / 86400
        print('pnl share by coin', (100 * tr.groupby('sym').pnl.sum() / tr.pnl.sum()).sort_values(ascending=False).round(1).head(8).to_dict(), 'win', round((tr.net > 0).mean(), 2), 'median net %', round(100 * tr.net.median(), 2), 'median days', round(tr.days.median(), 2)); tr = tr.sort_values('tin')
        ep = []                                                                                    # episode = same coin, overlapping holding periods across the 8 sleeves
        for c, x in tr.groupby('sym'):
            end = None
            for r in x.itertuples():
                if end is None or r.tin > end + pd.Timedelta('1D'): ep.append([c, r.tin, r.tout, 0., 0]); end = r.tout
                ep[-1][2] = max(ep[-1][2], r.tout); ep[-1][3] += np.log1p(r.net * min(1, .5)) / 8; ep[-1][4] += 1; end = max(end, r.tout)
        ep = pd.DataFrame(ep, columns='sym a b g n'.split()).sort_values('g', ascending=False); tot = ep.g.sum(); print('episodes', len(ep), 'sum of log contributions', round(tot, 2), 'share of the best 5/10/20', [round(ep.g.head(m).sum() / tot, 2) for m in (5, 10, 20)], 'day_net without best 5/10', [round(cv(np.log(e.iloc[-1] / e.iloc[0]) - ep.g.head(m).sum()), 3) for m in (5, 10)]); print(ep.head(8).assign(g=lambda x: (100 * np.expm1(x.g)).round(1)).to_string(index=False))
        w = tr.nlargest(5, 'net'); print(w[['off', 'sym', 'tin', 'tout', 'net', 'days']].round(3).to_string(index=False)); q = e['2018-10-08':'2018-10-25']; print('USDT de-peg Oct 2018 equity path', (q / q.iloc[0]).round(3).values)
        top = SS[0]['top']; d0 = (pd.Timestamp('2018-01-01') - base).days; print('coins ever in the traded set, days', pd.Series(top[d0:].sum(0), s5).loc[lambda x: x > 0].sort_values(ascending=False).to_dict())
        o = P5[0][:, s5.index('BTC')]; gap = ~np.isfinite(o[d0 * 288:]); print('BTC 5-min bars missing 2018-20: ', int(gap.sum()), f'{gap.mean():.4f}')
    G = []
    for k, ma, tn, nc in itertools.product((.5, .7, 1.), (10, 20, 30), (3, 5, 8), (1, 2, 3)):
        SS = [sig(P, s5, H, s1, h, k=k, ma=ma, topn=tn, ncore=nc) for h in OFF]; e = full(P5, SS, extra=3e-4)[0]; G.append((k, ma, tn, nc, met(e)['us'], *list(yr(e).values())))
    G = pd.DataFrame(G, columns='k ma topn core us y18 y19 y20'.split()); G.to_csv(f'{W}/grid.csv', index=False); print('\nVBX2 joint grid 81 cells, +3 bp slippage: ', G.describe().round(3).to_string()); print('by core', G.groupby('core').us.median().round(3).to_dict(), 'by topn', G.groupby('topn').us.median().round(3).to_dict(), 'by k', G.groupby('k').us.median().round(3).to_dict(), 'by ma', G.groupby('ma').us.median().round(3).to_dict(), 'rank of the chosen cell', int((G.us > G[(G.k == .7) & (G.ma == 20) & (G.topn == 5) & (G.core == 2)].us.iloc[0]).sum()) + 1)
    G = []
    for k, ma in itertools.product((.4, .5, .6, .7, .8, 1., 1.2), (5, 10, 15, 20, 30, 50)): e = full(P5, [sig(P, s5, H, s1, h, k=k, ma=ma, fixed=('BTC', 'ETH'), floor=0.) for h in OFF], extra=3e-4)[0]; G.append((k, ma, met(e)['us'], *list(yr(e).values())))
    G = pd.DataFrame(G, columns='k ma us y18 y19 y20'.split()); print('\nVBH joint grid 42 cells, +3 bp: ', G.describe().round(3).to_string())
    from statistics import NormalDist as ND; c = pd.read_csv(f'{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}/results/deep/crypto_spot.csv', low_memory=False); sh = c.sharpe.dropna(); N = len(c); z = ND().inv_cdf; em = lambda n: sh.std() * ((1 - .5772) * z(1 - 1 / n) + .5772 * z(1 - 1 / (n * np.e))); print('\ncells', N, 'sharpe across cells mean/sd/max', round(sh.mean(), 2), round(sh.std(), 2), round(sh.max(), 2), 'expected best Sharpe by luck around zero for n=20/100/N', [round(em(n), 2) for n in (20, 100, N)], 'us_day across cells', c.us_day.describe().round(3).to_dict())
if __name__ == '__main__' and sys.argv[1] == 'deep': deep()
def rest():
    global BASE
    P, s5, H, s1 = load(); P5 = np.asarray(P[:4]); base = pd.Timestamp(BASE); AW = f'{SC}/work/deep_crypto_spot'
    for nm in VARS:
        SS = [sig(P, s5, H, s1, h, **VARS[nm]) for h in OFF]; e, R = full(P5, SS); r = pd.read_parquet(f'{AW}/cal_{nm}.parquet').r; g = np.log1p(r); m = np.log(e).diff().dropna(); u = pd.read_parquet(f'{AW}/r_{nm}.parquet').r
        print(nm, 'author file: growth', round(float(np.exp(g.sum())), 2), 'sessions', len(u), 'geo %/session', round(100 * np.expm1(np.log1p(u).mean()), 4), 'mine', round(e.iloc[-1] / e.iloc[0], 2), 'monthly corr', round(np.corrcoef(g.groupby(g.index.to_period('M')).sum()[:'2020-12'], m.groupby((m.index - pd.Timedelta('1D')).to_period('M')).sum()[:'2020-12'])[0, 1], 4), 'author ac1', round(g.autocorr(1), 3), 'mine ac1', round(m.autocorr(1), 3))
        n = near = 0; pn = 0.
        for x in R:
            for t in x[2]:
                j = int(t[0]); n += 1
                for i in (int(t[1]), int(t[2])):
                    if i < P5.shape[1] and (~np.isfinite(P5[0][max(i - 12, 0):i, j])).sum() >= 3: near += 1; pn += t[4] - t[3]; break
        print('   trades with an entry or exit within an hour after a >=15 min outage:', near, 'of', n, 'pnl share', round(pn / sum(t[4] - t[3] for x in R for t in x[2]), 3))
        for a, b in (('2018-02-01', '2021-01-01'), ('2018-07-01', '2020-07-01')): print('   window', a, b, round(met(full(P5, SS, a=a, b=b)[0])['us'], 3))
        for S in SS: S['hs'] = np.maximum(S['hs'], 5e-4)
        print('   half-spread at least 5 bp in every coin', round(met(full(P5, SS)[0])['us'], 3))
    SS = [sig(P, s5, H, s1, h, drop=('BNB',)) for h in OFF]; print('VBX2 without BNB, +3 bp slippage', met(full(P5, SS, extra=3e-4)[0])['us'], ' max(topn) 8 no BNB', met(full(P5, [sig(P, s5, H, s1, h, drop=('BNB',), topn=8) for h in OFF], extra=3e-4)[0])['us'])
    f = [sig(P, s5, H, s1, h, fixed=('BTC',), floor=0.) for h in OFF]; a = {**yr(full(P5, f, K=1, extra=3e-4)[0])}; hb = yr(trend_only(P5, f, [s5.index('BTC')], *MAIN, ma=False, K=1))
    f2 = [sig(P, s5, H, s1, h, fixed=('LTC', 'XRP'), floor=0.) for h in OFF]; print('same rule on LTC+XRP (2 slots, from 2018-07)', met(full(P5, f2, a='2018-07-01', extra=3e-4)[0])['us'])
    del P5, P, H; BASE = '2012-06-01'; T = int((pd.Timestamp('2018-01-01') - pd.Timestamp(BASE)).days) * 288; t0 = int(pd.Timestamp(BASE).timestamp()); P = np.full((5, T, 1), np.nan); x = pd.read_parquet(f'{DL}/BTC.parquet'); x = x[x.v > 0]; r = (x.index.values - t0) // 300; P[0, r, 0], P[1, r, 0], P[2, r, 0], P[3, r, 0], P[4, r, 0] = x.o, x.h, x.l, x.c, x.v * x.c
    H = np.full((5, T // 12, 1), np.nan); q = np.nan_to_num(P[4]).reshape(-1, 12, 1).sum(1); H[4] = q; H[3] = np.where(q > 0, 1., np.nan); SS = [sig(P, ['BTC'], H, ['BTC'], h, fixed=('BTC',), floor=0.) for h in OFF]; P5 = P[:4].copy(); px = px_of(SS[0], [0], ['BTC'])
    for tag, a0, b0 in (('2012-08..2017-12', '2012-08-01', '2018-01-01'), ('2014..2016', '2014-01-01', '2017-01-01'), ('2014..2017', '2014-01-01', '2018-01-01')):
        for lab, k in (('small money', dict(cash0=100.)), ('small money +3 bp', dict(cash0=100., extra=3e-4)), ('small money +15 bp (Bitstamp taker fee then 0.25%)', dict(cash0=100., extra=15e-4))): report(f'BTC pre-2018 {tag} {lab}', full(P5, SS, a=a0, b=b0, K=1, **k)[0], px, a0, b0)
    b = yr(full(P5, SS, a='2014-01-01', b='2018-01-01', K=1, cash0=100., extra=3e-4)[0]); al = {**b, **a}; print('BTC-only rule by year, one slot, +3 bp', {k: float(v) for k, v in al.items()}, 'mean 2014-2020', round(float(np.mean(list(al.values()))), 3), '| hold BTC 2018-20', {k: float(v) for k, v in hb.items()}, 'pre', yr((px.BTC / px.BTC['2014-01-01'])['2014-01-01':'2018-01-01']))
if __name__ == '__main__' and sys.argv[1] == 'rest': rest()
