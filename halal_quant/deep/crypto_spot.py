"""crypto_spot: Binance spot, long only, unlevered. OUTSIDE the owner's stock-only rules, reported separately.
python3 deep/crypto_spot.py list                       symbols + months index (names only, no prices)
python3 deep/crypto_spot.py download 2017-08 2020-12   zips of USDT pairs, 1h + 1d, only months START..END (START/END exist so that locked months can be fetched later with the same code)
python3 deep/crypto_spot.py build 2017-08 2020-12 [1h|1d|5m|1m]   panel [bar, coin] of o h l c (qv = quote volume $), float32
then: bench study study2 study3 misc g_trend g_xs g_dip g_diplim g_vbo g_vbs g_hdon robust final neigh neigh2 placebo last      (5m = coins that ever ranked top 20 by volume, 1m = BTC ETH)
Rules (sleeves of 1/8 of the account per day-start hour 00 03 .. 21 UTC): see rule(): VBX2 VBX VBH TR VBD XSk. Every cell tried is in results/deep/crypto_spot.csv"""
import os, sys, re, json, zipfile, io, time, threading, concurrent.futures as cf, urllib.request, urllib.parse
for k in ('OMP_NUM_THREADS', 'NUMBA_NUM_THREADS'): os.environ.setdefault(k, '1')
import numpy as np, pandas as pd
SC = '/tmp/claude-0/s/634671056335/scratchpad'; DL = f'{SC}/dl/crypto'; WK = f'{SC}/work/deep_crypto_spot'
S3 = 'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision'; WEB = 'https://data.binance.vision'
# ---- screening (by what the token IS, decided before any price was read)
STABLE = 'TUSD PAX USDC USDS USDSB BUSD DAI SUSD UST EUR GBP AUD BKRW FDUSD USDP TRY'.split()          # stablecoins and fiat
GOLD = ['PAXG']                                                                                      # gold: excluded by the project's rule
LEND = 'LEND AAVE COMP MKR KAVA CRV YFI YFII XVS HARD BZRX JST WING ALPHA SUN SNX FTT INJ RSR BEL MFT UMA AKRO'.split()   # interest / lending / yield farming / synthetic-derivative protocols
GAMBLE = 'FUN WIN'.split(); MEME = 'DOGE'.split()
EXCL = set(STABLE + GOLD + LEND + GAMBLE + MEME)
MAJORS = 'BTC ETH BNB ADA XRP LTC SOL DOT LINK ATOM XLM TRX EOS NEO ETC XTZ BCH BCHABC BCC ALGO AVAX'.split()                       # 'majors' for the 2 bp half-spread only when also in the top 10 by volume that day
def lev(b): return b.endswith(('DOWN', 'BULL', 'BEAR')) or (b.endswith('UP') and b not in ('JUP', 'SYRUP', 'UP'))
def halal(sym): b = sym[:-4]; return not (b in EXCL or lev(b))
def get(u, n=5):
    for i in range(n):
        try:
            with urllib.request.urlopen(u, timeout=60) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(1 + 2 * i)
        except Exception: time.sleep(1 + 2 * i)
    raise RuntimeError('failed ' + u)
def ls(prefix, delim='/'):
    out = []; m = ''
    while True:
        x = get(f'{S3}?delimiter={delim}&prefix={urllib.parse.quote(prefix)}&marker={urllib.parse.quote(m)}').decode()
        got = re.findall(r'<Prefix>([^<]+)</Prefix></CommonPrefixes>', x) + re.findall(r'<Key>([^<]+)</Key>', x); out += got
        if '<IsTruncated>true' not in x: return out
        m = (re.findall(r'<NextMarker>([^<]+)<', x) or got[-1:])[0]
def index():
    f = f'{DL}/index.json'
    if os.path.exists(f): return json.load(open(f))
    syms = [p.split('/')[-2] for p in ls('data/spot/monthly/klines/')]; syms = [s for s in syms if s.endswith('USDT') and s != 'USDT']; print(len(syms), 'USDT symbols listed')
    def one(s): return s, sorted(re.findall(r'-1d-(\d{4}-\d\d)\.zip$', k)[0] for k in ls(f'data/spot/monthly/klines/{s}/1d/') if re.search(r'-1d-\d{4}-\d\d\.zip$', k))
    with cf.ThreadPoolExecutor(12) as ex: d = dict(ex.map(one, syms))
    json.dump(d, open(f, 'w')); return d
def download(a, b, ivs=('1d', '1h'), only=None):
    d = index(); jobs = [(s, iv, m) for s, ms in d.items() if halal(s) for m in ms if a <= m <= b for iv in ivs if only is None or s in only]; n = [0, 0]
    def one(j):
        s, iv, m = j; p = f'{DL}/{iv}/{s}'; f = f'{p}/{m}.zip'
        if os.path.exists(f): return
        x = get(f'{WEB}/data/spot/monthly/klines/{s}/{iv}/{s}-{iv}-{m}.zip')
        if x is None: print('missing', j); return
        os.makedirs(p, exist_ok=True); open(f + '.t', 'wb').write(x); os.replace(f + '.t', f); n[0] += 1; n[1] += len(x)
    with cf.ThreadPoolExecutor(16) as ex: list(ex.map(one, jobs))
    print('wanted', len(jobs), 'fetched', n[0], 'MB', n[1] / 1e6)
def read(sym, iv, a, b):
    p = f'{DL}/{iv}/{sym}'; out = []
    if not os.path.isdir(p): return None
    for f in sorted(os.listdir(p)):
        if not (a <= f[:7] <= b and f.endswith('.zip')): continue
        z = zipfile.ZipFile(f'{p}/{f}'); x = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 2, 3, 4, 7, 8, 10], names='t o h l c v ct qv n tb tq x'.split(), dtype=str); x = x[x.t.str.isdigit()].astype(float); out.append(x)
    if not out: return None
    x = pd.concat(out); u = np.where(x.t > 1e14, 1e3, 1.); x['t'] = pd.to_datetime((x.t / u).astype('int64'), unit='ms'); return x.drop_duplicates('t').set_index('t').sort_index().loc[f'{a}-01':pd.Period(b).end_time]
def build(a, b, iv='1h', only=None):
    q = {'1h': '1h', '1d': '1D', '5m': '5min', '1m': '1min'}[iv]; ix = pd.date_range(f'{a}-01', pd.Period(b).end_time.floor(q), freq=q); D = {}; syms = [s for s in sorted(os.listdir(f'{DL}/{iv}')) if halal(s) and (only is None or s in only)]
    A = {k: np.full((len(ix), len(syms)), np.nan, 'float32') for k in ('o h l c qv tq n' if iv in ('1h', '1d') else 'o h l c').split()}
    for j, s in enumerate(syms):
        x = read(s, iv, a, b)
        if x is None: continue
        r = ix.get_indexer(x.index); ok = r >= 0
        for k in A: A[k][r[ok], j] = x[k].values[ok]
    os.makedirs(WK, exist_ok=True); np.savez(f'{WK}/panel_{iv}_{a}_{b}.npz', ix=ix.values.astype('int64'), unit=str(ix.unit), syms=np.array([s[:-4] for s in syms]), **A); print({k: v.shape for k, v in A.items()})
def load(iv='1h', a='2017-08', b='2020-12'):
    z = np.load(f'{WK}/panel_{iv}_{a}_{b}.npz'); D = {k: z[k] for k in z.files if k not in ('ix', 'unit')}; D['ix'] = pd.DatetimeIndex(z['ix'].astype(f'datetime64[{str(z["unit"])}]')); D['syms'] = list(D['syms']); return D
def clean(D):
    """drop junk prints: under $100 traded in the bar and price >20% away from the last good close"""
    c = pd.DataFrame(D['c']); prev = c.ffill().shift().values; bad = (D['qv'] < 100) & (np.abs(np.log(D['c'] / prev)) > .2)
    for k in 'ohlc': D[k][bad] = np.nan
    D['junk'] = int(bad.sum()); return D
def daily(H, off=0, delay=0):
    """24h bars ending at hour `off` UTC. Row d: o h l c qv tq known at the decision time T[d]; px = fill price = first trade of the bar that opens `delay` hours after the decision; px[d] belongs to row d"""
    ix = H['ix']; f = int(np.flatnonzero(ix.hour == off)[0]); n = (len(ix) - f) // 24; e = f + 24 * n; R = lambda a: a[f:e].reshape(n, 24, -1); import warnings; warnings.simplefilter('ignore'); C = pd.DataFrame(H['c']).ffill(limit=72); last = np.array([np.flatnonzero(np.isfinite(H['c'][:, j]))[-1] if np.isfinite(H['c'][:, j]).any() else -1 for j in range(H['c'].shape[1])])
    dead = np.arange(len(ix))[:, None] > last[None]; C = C.where(~dead).values; D = dict(c=R(C)[:, -1], h=np.nanmax(R(H['h']), 1), l=np.nanmin(R(H['l']), 1), o=R(H['o'])[:, 0], qv=np.nansum(R(H['qv']), 1), tq=np.nansum(R(H['tq']), 1), T=ix[f:e:24] + pd.Timedelta(hours=24), syms=H['syms'])
    O = pd.DataFrame(H['o']).bfill(limit=3).where(~dead).values; k = f + 24 * np.arange(1, n + 1) + delay; px = np.full(D['c'].shape, np.nan); ok = k < len(ix); px[ok] = O[k[ok]]; ff = np.isnan(px) & np.isfinite(D['c']); D['nofill'] = ff.copy(); px[ff] = D['c'][ff]; D['px'] = px
    lastp = np.array([H['c'][last[j], j] if last[j] >= 0 else np.nan for j in range(len(last))]); D['last_d'] = (last - f) // 24; D['last_p'] = lastp; D['dead'] = last < len(ix) - 30
    q = pd.DataFrame(np.where(np.isfinite(D['c']), D['qv'], np.nan)); D['adv'] = q.rolling(30, min_periods=20).mean().values; D['age'] = np.cumsum(np.isfinite(D['c']), 0); r = np.log(pd.DataFrame(D['c'])).diff(); D['ret'] = r.values; D['vol'] = r.rolling(30, min_periods=15).std().values; return D
# ------------------------------------------------ event studies (gross, before any portfolio)
def fwd(D, h):
    """gross return from the fill after row d to the fill h days later; dead coins leave at their last real price"""
    p = pd.DataFrame(D['px']); f = p.copy()
    for j in np.flatnonzero(D['dead']): f.iloc[max(D['last_d'][j], 0):, j] = D['last_p'][j]
    return (f.shift(-h) / p - 1).values
def tstat(x):                                                                       # one number per day; Newey-West would shrink overlapping horizons, so callers thin the days first
    x = x[np.isfinite(x)]; return x.mean() / x.std(ddof=1) * len(x) ** .5 if len(x) > 5 else np.nan
def feats(D):
    c = pd.DataFrame(D['c']); lc = np.log(c); r = lc.diff(); F = {f'mom{n}': (lc - lc.shift(n)).values for n in (1, 2, 3, 5, 7, 10, 14, 20, 30, 45, 60, 90)}
    hi = pd.DataFrame(D['h']); lo = pd.DataFrame(D['l'])
    for n in (7, 20, 55): F[f'nearhi{n}'] = (c / hi.rolling(n).max()).values
    q = pd.DataFrame(D['qv']); F['volshock'] = np.log(q / q.shift().rolling(30, min_periods=15).mean()).values; F['lowvol'] = -D['vol']; F['clv'] = ((c - lo) / (hi - lo)).values; F['takerbuy'] = D['tq'] / np.maximum(D['qv'], 1); F['size'] = np.log(D['adv']); F['mom30skip3'] = (lc.shift(3) - lc.shift(30)).values; F['riskadj30'] = F['mom30'] / D['vol']; F['maxret7'] = r.rolling(7).max().values; return F
def study(H, a='2018-01-01', b='2020-12-31'):
    D = daily(H); F = feats(D); T = D['T']; w = (T >= a) & (T <= b); out = []
    for lo, hi, nm in ((1e6, 1e12, '>=1M'), (1e6, 5e6, '1-5M'), (5e6, 2e7, '5-20M'), (2e7, 1e12, '>=20M')):
        U = (D['adv'] >= lo) & (D['adv'] < hi) & (D['age'] >= 30) & ~D['nofill']
        for h in (1, 3, 7, 14, 30):
            R = fwd(D, h); Rm = np.where(U, R, np.nan); mk = np.nanmean(Rm, 1); day = w & (U.sum(1) >= (10 if nm == '>=1M' else 6)) & np.isfinite(mk)
            for f, X in F.items():
                rk = pd.DataFrame(np.where(U, X, np.nan)).rank(axis=1, pct=True).values; top = np.nanmean(np.where(rk > .8, Rm, np.nan), 1); bot = np.nanmean(np.where(rk <= .2, Rm, np.nan), 1); s = np.flatnonzero(day)[::h]; ex = (top - mk)[s]; y = T[s].year
                out.append(dict(bucket=nm, h=h, sig=f, days=len(s), top_bp=1e4 * np.nanmean(top[day]), mkt_bp=1e4 * mk[day].mean(), top_ex=1e4 * np.nanmean((top - mk)[day]), t_ex=tstat(ex), bot_ex=1e4 * np.nanmean((bot - mk)[day]), t_bot=tstat((bot - mk)[s]), **{f'ex{k}': 1e4 * np.nanmean((top - mk)[day & (T.year == k)]) for k in (2018, 2019, 2020)}))
    o = pd.DataFrame(out); o.to_csv(f'{WK}/study_daily.csv', index=False); return o
def ts_study(H, a='2018-01-01', b='2020-12-31'):
    """state filters on BTC, ETH and the equal-weight basket of the day's top 20 by volume: next-day gross return when the filter is on / off"""
    D = daily(H); S = D['syms']; T = D['T']; w = (T >= a) & (T <= b); f1 = fwd(D, 1); c = pd.DataFrame(D['c']); U = (D['adv'] >= 1e6) & (D['age'] >= 30); rk = pd.DataFrame(np.where(U, D['adv'], np.nan)).rank(axis=1, ascending=False).values; top = rk <= 20
    ser = {'BTC': (c[S.index('BTC')], pd.Series(f1[:, S.index('BTC')])), 'ETH': (c[S.index('ETH')], pd.Series(f1[:, S.index('ETH')]))}; ew = pd.Series(np.nanmean(np.where(top, f1, np.nan), 1)); ec = (1 + ew.shift().fillna(0)).cumprod(); ser['EW20'] = (ec, ew); out = []
    for n, (p, f) in ser.items():
        st = {'always': p > 0} | {f'mom{k}': p > p.shift(k) for k in (3, 7, 14, 20, 30, 60, 90)} | {f'ma{k}': p > p.rolling(k).mean() for k in (5, 10, 20, 30, 50, 100)} | {f'don{k}': pd.Series(np.where(p >= p.rolling(k).max(), 1, np.where(p <= p.rolling(max(k // 2, 2)).min(), 0, np.nan))).ffill() > 0 for k in (5, 10, 20, 40, 55)}
        for m, on in st.items():
            v = on.values & w & f.notna().values; o_ = ~on.values & w & f.notna().values; x = f.values; y = T.year; out.append(dict(asset=n, state=m, on=v.sum() / (w & f.notna().values).sum(), on_bp=1e4 * x[v].mean(), off_bp=1e4 * x[o_].mean() if o_.any() else np.nan, t_on=tstat(x[v]), t_diff=(x[v].mean() - x[o_].mean()) / (x[v].var() / v.sum() + x[o_].var() / max(o_.sum(), 1)) ** .5 if o_.any() else np.nan, switches=int((on.values[w][1:] != on.values[w][:-1]).sum()), **{f'on{k}': 1e4 * x[v & (y == k)].mean() for k in (2018, 2019, 2020)}))
    o = pd.DataFrame(out); o.to_csv(f'{WK}/study_ts.csv', index=False); return o
def hourly_study(H, a='2018-01-01', b='2020-12-31'):
    """hourly events. entry = open of the next bar, exits = open h bars later; matched against the average of the day's universe over the same hours"""
    ix = H['ix']; D = daily(H); dd = (np.arange(len(ix)) // 24) - 1; ok = dd >= 0; adv = np.where(ok[:, None], D['adv'][np.maximum(dd, 0)], np.nan); age = D['age'][np.maximum(dd, 0)]; vol = np.where(ok[:, None], D['vol'][np.maximum(dd, 0)], np.nan) / 24 ** .5
    c = pd.DataFrame(H['c']).ffill(limit=6); lc = np.log(c); O = pd.DataFrame(H['o']); e = O.shift(-1); w = np.asarray((ix >= a) & (ix <= b)); U = (adv >= 1e6) & (age >= 30) & w[:, None] & np.isfinite(H['c']); q = pd.DataFrame(H['qv']); qr = (q / (adv / 24)).values; ev = {}
    for k in (1, 4, 24):
        z = ((lc - lc.shift(k)) / k ** .5).values / vol
        for t in (2, 3, 5): ev[f'drop{k}h>{t}s'] = z < -t; ev[f'pop{k}h>{t}s'] = z > t
        if k < 24: ev[f'pop{k}h>3s&vol5x'] = (z > 3) & (qr > 5); ev[f'drop{k}h>3s&vol5x'] = (z < -3) & (qr > 5)
    hh = pd.DataFrame(H['h']); 
    for k in (24, 72, 168, 480): m = hh.shift().rolling(k, min_periods=k // 2).max(); ev[f'break{k}h'] = (c > m).values & (c.shift() <= m.shift()).values
    out = []; day = np.asarray(ix.normalize().astype('int64'))
    for h in (1, 4, 12, 24, 72):
        f = (O.shift(-1 - h) / e - 1).values; mk = np.nanmean(np.where(U, f, np.nan), 1)[:, None]
        for n, E in ev.items():
            for lo, hi, nm in ((1e6, 1e7, '1-10M'), (1e7, 1e12, '>=10M')):
                m = E & U & (adv >= lo) & (adv < hi) & np.isfinite(f); 
                if m.sum() < 30: continue
                i, j = np.nonzero(m); x = f[i, j]; ex = (f - mk)[i, j]; g = pd.Series(x).groupby(day[i]).mean(); gx = pd.Series(ex).groupby(day[i]).mean(); y = ix.year.values[i]; out.append(dict(ev=n, bucket=nm, h=h, n=m.sum(), days=len(g), bp=1e4 * x.mean(), ex_bp=1e4 * ex.mean(), t_day=tstat(g.values), t_ex=tstat(gx.values), med=1e4 * np.median(x), **{f'y{k}': 1e4 * x[y == k].mean() if (y == k).any() else np.nan for k in (2018, 2019, 2020)}))
    o = pd.DataFrame(out); o.to_csv(f'{WK}/study_hourly.csv', index=False); return o
# ------------------------------------------------ costs and portfolio of target weights
import numba as nb
MAIN = ('2018-01-01', '2020-12-31'); FULL = ('2017-10-01', '2020-12-31')                   # judged on MAIN (starts near the 2017 top, three calendar years); FULL adds the last leg of the 2017 bull
def half_spread(adv, syms, level='base'):
    """per side: 2 bp for majors trading >= $50M a day, else 5 bp >= $20M, 7 bp >= $5M, 10 bp below; opt = about half"""
    maj = np.array([x in MAJORS for x in syms])[None]; b = level == 'base'; a = np.nan_to_num(adv); return np.select([maj & (a >= 5e7), a >= 2e7, a >= 5e6], [2., 5., 7.] if b else [1., 3., 4.], 10. if b else 5.) / 1e4
FEE = dict(base=1e-3, opt=7.5e-4); IMP = dict(base=.5, opt=.25)                          # taker 0.10% (0.075% when fees are paid in BNB); impact = IMP * daily vol * sqrt(order / 30-day dollar volume)
@nb.njit(cache=True)
def _simw(px, W, S, hs, vol, adv, reb, last_d, last_p, dead, fee, imp, mult, band, part, settle, t0, t1, cash0):
    n = px.shape[1]; sh = np.zeros(n); lp = np.zeros(n); cb = np.zeros(n); pr = np.zeros(n); td = np.zeros(n, np.int64); ip = np.zeros(n); eq = np.full(t1 - t0, np.nan); ex = np.zeros(t1 - t0); cash = cash0; pend = 0.; out = []; turn = 0.; cst = 0.
    for d in range(t0, t1):
        cash += pend; pend = 0.; v = 0.
        for j in range(n):
            if sh[j] == 0: continue
            if dead[j] and d >= last_d[j]:
                g = sh[j] * last_p[j] * .95; cash += g; out.append((j, td[j], d, pr[j] + g - cb[j], (pr[j] + g) / cb[j] - 1, last_p[j] / ip[j] - 1)); sh[j] = 0; continue
            if not np.isnan(px[d, j]): lp[j] = px[d, j]
            v += sh[j] * lp[j]
        e = cash + v; new = 0.
        if reb[d]:
            for j in range(n):
                if sh[j] == 0 or np.isnan(px[d, j]): continue
                cur = sh[j] * lp[j]; tg = W[d, j] * e
                if tg > 0 and cur <= tg * (1 + band): continue
                x = cur - tg; c = mult * (fee + hs[d, j] + imp * vol[d, j] * np.sqrt(x / adv[d, j])); g = x * (1 - c); new += g; turn += x / e; cst += x * c / e; f = x / cur
                if tg == 0: out.append((j, td[j], d, pr[j] + g - cb[j], (pr[j] + g) / cb[j] - 1, lp[j] / ip[j] - 1)); sh[j] = 0
                else: pr[j] += g; sh[j] *= 1 - f
            if settle == 0: cash += new
            else: pend = new
            for j in np.argsort(-S[d]):
                if not (W[d, j] > 0) or np.isnan(px[d, j]) or (dead[j] and d >= last_d[j]): continue
                cur = sh[j] * px[d, j]; tg = W[d, j] * e
                if cur > 0 and cur >= tg * (1 - band): continue
                x = min(tg - cur, part * adv[d, j]); c = mult * (fee + hs[d, j] + imp * vol[d, j] * np.sqrt(x / adv[d, j])); x = min(x, cash / (1 + c))
                if x < .02 * e: continue
                if cur == 0: td[j] = d; ip[j] = px[d, j]; cb[j] = 0.; pr[j] = 0.
                sh[j] += x / px[d, j]; lp[j] = px[d, j]; cb[j] += x * (1 + c); cash -= x * (1 + c); turn += x / e; cst += x * c / e
        v = 0.
        for j in range(n): v += sh[j] * lp[j]
        eq[d - t0] = cash + pend + v; ex[d - t0] = v / eq[d - t0]
    for j in range(n):
        if sh[j] > 0: g = sh[j] * lp[j]; out.append((j, td[j], -1, pr[j] + g - cb[j], (pr[j] + g) / cb[j] - 1, lp[j] / ip[j] - 1))
    return eq, ex, out, turn, cst
def simw(D, W, score=None, reb=None, level='base', mult=1., band=.25, part=.01, settle=0, win=MAIN, cash0=5e4):
    """W[d, j] = target weight decided after row d and filled at px[d]. r[day] = account growth over that calendar day"""
    T = D['T']; t0 = int(T.searchsorted(pd.Timestamp(win[0]))); t1 = int(T.searchsorted(pd.Timestamp(win[1]) + pd.Timedelta(days=1), side='right')); t1 = min(t1, len(T)); k = 'hs', level
    if k not in D: D[k] = half_spread(D['adv'], D['syms'], level)
    if 'v0' not in D: D['v0'] = np.nan_to_num(D['vol'], nan=.08); D['a0'] = np.maximum(np.nan_to_num(D['adv'], nan=1e4), 1e4)
    eq, ex, out, turn, cst = _simw(D['px'], np.ascontiguousarray(W, 'float64'), np.nan_to_num(np.ascontiguousarray(W if score is None else score, 'float64'), nan=-1e9), D[k], D['v0'], D['a0'], np.ones(len(T), np.bool_) if reb is None else reb, D['last_d'].astype('int64'), D['last_p'].astype('float64'), D['dead'], FEE[level], IMP[level], mult, band, part, settle, t0, t1, cash0)
    r = pd.Series(eq, T[t0:t1] - pd.Timedelta(days=1), name='r').pct_change().iloc[1:]; q = pd.DataFrame(out, columns='j d_in d_out pnl net gross'.split()); q['sym'] = np.array(D['syms'])[q.j.astype(int)] if len(q) else []; return dict(r=r, tr=q, s=summ(r, q, ex[1:].mean(), turn, cst))
def us(g_total, days): return 100 * np.expm1(g_total / days * 365.25 / 252)                                                                      # total log growth -> % per US-trading-day equivalent
def summ(r, q, expo=np.nan, turn=np.nan, cst=np.nan):
    g = np.log1p(r); e = np.exp(g.cumsum()); n = len(r); return dict(us_day=us(g.sum(), n), cal_day=100 * np.expm1(g.mean()), CAGR=100 * np.expm1(365.25 * g.mean()), DD=100 * (e / np.maximum(e.cummax(), 1) - 1).min(), sharpe=r.mean() / r.std() * 365 ** .5 if r.std() > 0 else 0, trades=len(q), win=100 * (q.net > 0).mean() if len(q) else np.nan, gross_bp=1e4 * q.gross.mean() if len(q) else np.nan, net_bp=1e4 * q.net.mean() if len(q) else np.nan, expo=expo, turn=turn / n, cost_yr=100 * cst / n * 365, **{f'y{y}': round(us(k.sum(), len(k)), 3) for y, k in g.groupby(g.index.year)})
def bh(D, w, win=MAIN, **kw):                                                                                                                       # buy and hold of a weight dict, never rebalanced
    W = np.zeros(D['px'].shape)
    for s_, x in w.items(): W[:, D['syms'].index(s_)] = x
    return simw(D, W, band=9e9, win=win, part=1., **kw)
# ------------------------------------------------ grids: every cell is written to results/deep/crypto_spot.csv
RES = '/home/user/My-owns/halal_quant/results/deep/crypto_spot.csv'
def log(rows, fam):
    o = pd.DataFrame(rows); o.insert(0, 'grid', fam); old = pd.read_csv(RES) if os.path.exists(RES) else None
    if old is not None: o = pd.concat([old[old.grid != fam], o])
    os.makedirs(os.path.dirname(RES), exist_ok=True); o.to_csv(RES, index=False, float_format='%.5g')
def state(c, k):
    """1 / 0 trend filter per column, from daily closes up to and including the row"""
    c = pd.DataFrame(c); n = int(re.sub(r'\D', '', k)); m = re.sub(r'\d', '', k)
    if m == 'mom': x = c > c.shift(n)
    elif m == 'ma': x = c > c.rolling(n, min_periods=n).mean()
    elif m == 'don': x = pd.DataFrame(np.where(c >= c.rolling(n, min_periods=n).max(), 1., np.where(c <= c.rolling(max(n // 2, 2)).min(), 0., np.nan))).ffill() > 0        # in at an n-day closing high, out at an n/2-day closing low
    return (x & c.notna()).values
def rank_adv(D, floor=1e6, age=30): U = (D['adv'] >= floor) & (D['age'] >= age) & np.isfinite(D['c']); return pd.DataFrame(np.where(U, D['adv'], np.nan)).rank(axis=1, ascending=False).values
FILT = 'mom7 mom14 mom20 mom30 mom60 ma10 ma20 ma50 ma100 don10 don20 don40 don55'.split()
def trend_w(D, asset, filt):
    st = state(D['c'], filt); S = D['syms']; W = np.zeros(D['px'].shape)
    if asset in ('BTC', 'ETH'): j = S.index(asset); W[:, j] = st[:, j]; return W
    if asset == 'BTC+ETH': j = [S.index('BTC'), S.index('ETH')]; W[:, j] = .5 * st[:, j]; return W
    if asset == 'BTC>ETH': b, e = S.index('BTC'), S.index('ETH'); W[:, b] = np.where(st[:, b] & st[:, e], .5, st[:, b]); W[:, e] = np.where(st[:, b] & st[:, e], .5, st[:, e]); return W    # split when both are on, all in the one that is on
    n = int(asset[3:]); top = rank_adv(D, 5e6) <= n
    if asset[:3] == 'fix': return top * st / n                                                                                                # each of the n most traded coins has a 1/n sleeve, cash when its filter is off
    m = (top * st).sum(1); return top * st / np.maximum(m, 1)[:, None]                                                                         # all: capital shared by the coins that are on
def row(x, **k): return {**k, **x['s']}
def three(D, W, **kw):
    a = simw(D, W, **kw); s = a['s']; s['opt'] = simw(D, W, **{**kw, 'level': 'opt'})['s']['us_day']; s['x2'] = simw(D, W, **{**kw, 'mult': 2.})['s']['us_day']; s['full'] = simw(D, W, **{**kw, 'win': FULL})['s']['us_day']; return a
def grid_trend(D):
    rows = [row(three(D, trend_w(D, a, f)), asset=a, filt=f) for a in ('BTC', 'ETH', 'BTC+ETH', 'BTC>ETH', 'fix5', 'fix10', 'all3', 'all5', 'all10', 'all20') for f in FILT]; log(rows, 'trend'); return pd.DataFrame(rows)
def select(score, elig, K, every=1, buf=2., gate=None, phase=0):
    """top-K by score among elig with hysteresis: a held coin stays while it is eligible and ranked within buf*K. gate[d] False = all cash. returns weights 1/K and rebalance days"""
    n, m = score.shape; W = np.zeros((n, m)); reb = np.zeros(n, bool); held = np.zeros(0, int); x = np.where(elig & np.isfinite(score), score, -np.inf)
    for d in range(n):
        g = gate is None or gate[d]
        if d % every == phase or (not g and len(held)):
            reb[d] = True
            if not g: held = np.zeros(0, int)
            else:
                o = np.argsort(-x[d], kind='stable'); o = o[np.isfinite(x[d][o])]; pos = {j: i for i, j in enumerate(o)}; keep = [j for j in held if pos.get(j, 1 << 30) < buf * K]; add = [j for j in o if j not in keep][:max(K - len(keep), 0)]; held = np.array(sorted(keep, key=pos.get) + add, int)[:K]
        W[d, held] = 1. / K
    return W, reb
def grid_xs(D):
    F = feats(D); rows = []; b = D['syms'].index('BTC'); btc = state(D['c'], 'ma20')[:, b]
    for fl in (5e6, 2e7):
        U = (D['adv'] >= fl) & (D['age'] >= 30) & np.isfinite(D['c']) & ~D['nofill']
        for sg in ('nearhi20', 'nearhi55', 'mom7', 'mom14', 'mom30', 'mom60', 'riskadj30'):
            own = U & (F['mom20'] > 0)
            for K in (1, 2, 3, 5, 8):
                for ev in (1, 3, 7):
                    for gn, (E, G) in dict(none=(U, None), btc=(U, btc), own=(own, None), both=(own, btc)).items():
                        W, rb = select(F[sg], E, K, ev, 2., G); rows.append(row(three(D, W, score=F[sg], reb=rb), floor=fl, sig=sg, K=K, every=ev, gate=gn))
    log(rows, 'xs'); return pd.DataFrame(rows)
# ------------------------------------------------ hourly simulators
@nb.njit(cache=True)
def _simh(o, h, l, c, sig, lim, day, hs, vol, adv, last, fee, imp, mult, K, H, tp, sl, part, t0, t1, cash0):
    """sig[t, j] > 0 (known at the close of bar t): market buy at the open of t+1, deepest first. If lim[t, j] > 0 the order is instead a resting limit for bar t+1 only, filled when the low trades 5 bp through it. Exit: after H bars at the open (market), take-profit tp (limit, needs a high 5 bp above, never in the entry bar), stop sl (market at the worse of stop and open). A resting limit reserves its cash"""
    n = o.shape[1]; P = np.full(K, -1); ti = np.zeros(K, np.int64); sh = np.zeros(K); ep = np.zeros(K); lp = np.zeros(K); cb = np.zeros(K); held = np.zeros(n, np.bool_); eq = np.full(t1 - t0, np.nan); ex = np.zeros(t1 - t0); cash = cash0; out = []; e = cash0; turn = 0.
    for t in range(t0, t1):
        d = day[t]
        for k in range(K):
            j = P[k]
            if j < 0: continue
            x = -1.; tk = True
            if t > last[j]: x = lp[k] * .95
            elif np.isnan(o[t, j]): continue
            elif t - ti[k] >= H: x = o[t, j]
            elif sl > 0 and l[t, j] <= ep[k] * (1 - sl): x = min(o[t, j], ep[k] * (1 - sl))
            elif tp > 0 and h[t, j] >= ep[k] * (1 + tp) * 1.0005: x = max(o[t, j], ep[k] * (1 + tp)); tk = False
            if x > 0:
                v = sh[k] * x; cc = mult * (fee + ((hs[d, j] + imp * vol[d, j] * np.sqrt(v / adv[d, j])) if tk else 0.)); cash += v * (1 - cc); out.append((j, ti[k], t, v * (1 - cc) - cb[k], v * (1 - cc) / cb[k] - 1, x / ep[k] - 1)); P[k] = -1; held[j] = False; turn += v / e
        fr = 0
        for k in range(K): fr += P[k] < 0
        if fr > 0:
            s = sig[t - 1]; cand = np.flatnonzero(s > 0)
            if len(cand) > 0:
                cand = cand[np.argsort(-s[cand])]; resv = 0.
                for j in cand:
                    if fr <= 0: break
                    if held[j] or np.isnan(o[t, j]) or t > last[j]: continue
                    x = min(e / K, part * adv[d, j]); L = lim[t - 1, j]; tk = not (L > 0); cc = mult * (fee + ((hs[d, j] + imp * vol[d, j] * np.sqrt(x / adv[d, j])) if tk else 0.)); x = min(x, (cash - resv) / (1 + cc))
                    if x < .1 * e / K: continue
                    fr -= 1
                    if tk: px = o[t, j]
                    elif l[t, j] < L * .9995: px = min(L, o[t, j])
                    else: resv += x * (1 + cc); continue
                    for k in range(K):
                        if P[k] < 0: break
                    P[k] = j; held[j] = True; ti[k] = t; sh[k] = x / px; ep[k] = px; lp[k] = px; cb[k] = x * (1 + cc); cash -= cb[k]; turn += x / e
        v = 0.
        for k in range(K):
            j = P[k]
            if j < 0: continue
            if not np.isnan(c[t, j]): lp[k] = c[t, j]
            v += sh[k] * lp[k]
        e = cash + v; eq[t - t0] = e; ex[t - t0] = v / e
    return eq, ex, out, turn
def simh(H, D, sig, lim=None, K=3, hold=4, tp=0., sl=0., level='base', mult=1., win=MAIN, cash0=5e4, part=.01):
    ix = H['ix']; t0 = int(ix.searchsorted(pd.Timestamp(win[0]))); t1 = int(ix.searchsorted(pd.Timestamp(win[1]) + pd.Timedelta(days=1))); day = np.maximum(np.arange(len(ix)) // 24 - 1, 0); k = 'hs', level
    if k not in D: D[k] = half_spread(D['adv'], D['syms'], level)
    if 'v0' not in D: D['v0'] = np.nan_to_num(D['vol'], nan=.08); D['a0'] = np.maximum(np.nan_to_num(D['adv'], nan=1e4), 1e4)
    if 'lastb' not in H: H['lastb'] = np.array([np.flatnonzero(np.isfinite(H['c'][:, j]))[-1] for j in range(H['c'].shape[1])]); H['zero'] = np.zeros_like(H['c'])
    eq, ex, out, turn = _simh(H['o'], H['h'], H['l'], H['c'], np.asarray(sig, 'float32'), H['zero'] if lim is None else np.asarray(lim, 'float32'), day, D[k], D['v0'], D['a0'], H['lastb'], FEE[level], IMP[level], mult, K, hold, tp, sl, part, t0, t1, cash0)
    e = pd.Series(eq, ix[t0:t1]); e = e[ix[t0:t1].hour == 23]; e.index = e.index.normalize(); r = e.pct_change().rename('r'); r.iloc[0] = e.iloc[0] / cash0 - 1; q = pd.DataFrame(out, columns='j d_in d_out pnl net gross'.split()); q['sym'] = np.array(D['syms'])[q.j.astype(int)] if len(q) else []; return dict(r=r, tr=q, s=summ(r, q, ex.mean(), turn))
def zmats(H, D):
    n = len(H['ix']); dd = np.maximum(np.arange(n) // 24 - 1, 0); c = pd.DataFrame(H['c']).ffill(limit=6); lc = np.log(c); v = D['vol'][dd] / 24 ** .5; Z = {k: (((lc - lc.shift(k)) / k ** .5).values / v).astype('float32') for k in (1, 4, 24)}; adv = D['adv'][dd]; live = np.isfinite(H['c']) & (D['age'][dd] >= 30); return Z, adv, live, dd
def threeh(H, D, sig, **kw):
    a = simh(H, D, sig, **kw); s = a['s']; s['opt'] = simh(H, D, sig, **{**kw, 'level': 'opt'})['s']['us_day']; s['x2'] = simh(H, D, sig, **{**kw, 'mult': 2.})['s']['us_day']; s['full'] = simh(H, D, sig, **{**kw, 'win': FULL})['s']['us_day']; return a
def grid_dip(H, D):
    Z, adv, live, dd = zmats(H, D); rows = []; btc = state(D['c'], 'ma20')[:, D['syms'].index('BTC')][dd][:, None]
    for fl in (5e6, 2e7):
        for zk in (1, 4, 24):
            for th in (3, 4, 5):
                for gn, g in dict(none=True, btc=btc).items():
                    sig = np.where(live & (adv >= fl) & (Z[zk] < -th) & g, -Z[zk], 0)
                    for hold in (1, 4, 12, 24):
                        for K in (1, 3, 5): rows.append(row(threeh(H, D, sig, K=K, hold=hold), floor=fl, z=zk, th=th, gate=gn, hold=hold, K=K))
    log(rows, 'dip_market'); return pd.DataFrame(rows)
def grid_dip_limit(H, D):
    """resting limit buys each hour, m hourly sigmas under the last close, on the K most traded coins (one order per free slot, cash reserved)"""
    Z, adv, live, dd = zmats(H, D); v = D['vol'][dd] / 24 ** .5; a = np.where(live, adv, 0); rk = pd.DataFrame(-a).rank(axis=1, method='first').values; rows = []; btc = state(D['c'], 'ma20')[:, D['syms'].index('BTC')][dd][:, None]
    for K in (1, 3, 5, 10):
        for m in (2, 3, 4, 6, 8):
            for gn, g in dict(none=True, btc=btc).items():
                on = live & (rk <= K) & (a > 5e6) & g; lim = np.where(on, H['c'] * np.exp(-m * v), 0); sig = np.where(on, a, 0)
                for hold in (1, 4, 24):
                    for tp in (0., 1.): rows.append(row(threeh(H, D, sig, lim=lim, K=K, hold=hold, tp=tp * .01 * m / 2), K=K, m=m, gate=gn, hold=hold, tp=tp * m / 2))
    log(rows, 'dip_limit'); return pd.DataFrame(rows)
def grid_vbo(H, D):
    """daily volatility breakout: stop-buy at today's open + k x yesterday's range, sold at the next 00:00 open; 1/n of the account per coin, n most traded coins or BTC / ETH"""
    n = len(D['T']); R = lambda a: a[:24 * n].reshape(n, 24, -1); o, hi = R(H['o']), R(H['h']); rng = D['h'] - D['l']; rows = []; T = D['T']; a = rank_adv(D, 5e6); hs = {l: half_spread(D['adv'], D['syms'], l) for l in ('base', 'opt')}; S = D['syms']
    for k in (.3, .5, .7, 1.):
        for asset in ('BTC', 'ETH', 'top3', 'top5', 'top10'):
            for filt in ('none', 'ma5', 'ma20'):
                m = np.zeros(D['c'].shape); 
                if asset[:3] == 'top': N = int(asset[3:]); m = (a <= N) / N
                else: m[:, S.index(asset)] = 1.
                if filt != 'none': m = m * state(D['c'], filt)
                lv = o[1:, 0] + k * rng[:-1]; x = hi[1:] > lv[:, None]; hit = x.any(1); f = x.argmax(1); i, j = np.indices(f.shape); fill = np.maximum(lv, o[1:][i, f, j]); out = D['px'][1:]; gr = out / fill - 1; w = np.nan_to_num(m[:-1]) * (hit & np.isfinite(gr)); res = {}
                for nm, (lvl, mu, win) in dict(base=('base', 1, MAIN), opt=('opt', 1, MAIN), x2=('base', 2, MAIN), full=('base', 1, FULL)).items():
                    c = mu * (FEE[lvl] + 1.5 * hs[lvl][:-1]); r = pd.Series((w * np.nan_to_num((1 + gr) * (1 - c) ** 2 - 1)).sum(1), T[1:] - pd.Timedelta(days=1)).loc[win[0]:win[1]]; ii = (T[1:] - pd.Timedelta(days=1) >= win[0]); g = (w > 0) & ii[:, None]; res[nm] = summ(r, pd.DataFrame(dict(gross=gr[g], net=((1 + gr) * (1 - c) ** 2 - 1)[g])), w[ii].sum(1).mean(), 2 * w[ii].sum())
                rows.append({**dict(k=k, asset=asset, filt=filt), **res['base'], **{z: res[z]['us_day'] for z in ('opt', 'x2', 'full')}})
    log(rows, 'vbo'); return pd.DataFrame(rows)
# ------------------------------------------------ volatility breakout with shared slots, on 5-minute bars
@nb.njit(cache=True)
def _vbo(o, h, l, c, b0, nb_, lev, pri, keep, stp, hs, vol, adv, last, fee, imp, mult, K, lag, part, d0, d1, cash0):
    """day d = the 24h after decision row d, bars b0 + d*nb_ .. + nb_. lev[d, j] = buy trigger (nan = not tradable today), pri = priority when several coins trigger in one bar, keep[d, j] = a position held at the end of day d stays (else sold at the first open of the next day), stp[d, j] = stop level (0 = none)
    lag 1: market buy at the OPEN OF THE NEXT bar after the bar that crossed; lag 0: at the level (or the bar's open if it gapped). One entry per coin and day. Stops: sold at the open of the bar after the low crossed (lag 1) or at the stop"""
    n = o.shape[1]; P = np.full(K, -1); ti = np.zeros(K, np.int64); sh = np.zeros(K); ep = np.zeros(K); lp = np.zeros(K); cb = np.zeros(K); held = np.zeros(n, np.bool_); eq = np.full(d1 - d0, np.nan); ex = np.zeros(d1 - d0); cash = cash0; out = []; e = cash0; turn = 0.; Tn = o.shape[0]
    for d in range(d0, d1):
        done = np.zeros(n, np.bool_); cand = np.flatnonzero(lev[d] > 0); cand = cand[np.argsort(-pri[d][cand])]; buy = np.zeros(n, np.bool_); sel = np.zeros(K, np.bool_); xs = 0.; s0 = b0 + d * nb_
        for b in range(nb_):
            t = s0 + b
            if t >= Tn: break
            for k in range(K):                                                  # exits
                j = P[k]
                if j < 0: continue
                x = -1.
                if t > last[j]: x = lp[k] * .95
                elif np.isnan(o[t, j]): continue
                elif sel[k]: x = o[t, j]
                elif b == 0 and not keep[d, j]: x = o[t, j]
                elif stp[d, j] > 0 and l[t, j] <= stp[d, j] and not (ti[k] == t):
                    if lag == 0: x = min(o[t, j], stp[d, j])
                    else: sel[k] = True; continue
                if x > 0:
                    v = sh[k] * x; cc = mult * (fee + hs[d, j] + imp * vol[d, j] * np.sqrt(v / adv[d, j])); cash += v * (1 - cc); out.append((j, ti[k], t, v * (1 - cc) - cb[k], v * (1 - cc) / cb[k] - 1, x / ep[k] - 1)); P[k] = -1; held[j] = False; sel[k] = False; turn += v / e
                elif b == 0 : pass
            fr = 0
            for k in range(K): fr += P[k] < 0
            for j in cand:                                                      # entries
                if done[j] or held[j]: continue
                px = -1.
                if lag == 1:
                    if buy[j]: px = o[t, j]
                    elif h[t, j] > lev[d, j]: buy[j] = True; continue
                elif h[t, j] > lev[d, j]: px = max(o[t, j], lev[d, j])
                if not (px > 0): continue
                done[j] = True
                if fr <= 0 or t > last[j]: continue
                x = min(e / K, part * adv[d, j]); cc = mult * (fee + hs[d, j] + imp * vol[d, j] * np.sqrt(x / adv[d, j])); x = min(x, cash / (1 + cc))
                if x < .1 * e / K: continue
                for k in range(K):
                    if P[k] < 0: break
                P[k] = j; held[j] = True; ti[k] = t; sh[k] = x / px; ep[k] = px; lp[k] = px; cb[k] = x * (1 + cc); cash -= cb[k]; turn += x / e; fr -= 1; sel[k] = False
            v = 0.
            for k in range(K):
                j = P[k]
                if j < 0: continue
                if not np.isnan(c[t, j]): lp[k] = c[t, j]
                v += sh[k] * lp[k]
            e = cash + v; xs += v / e
        eq[d - d0] = e; ex[d - d0] = xs / nb_
    return eq, ex, out, turn
def vbo(M, D, lev, keep=None, stp=None, K=1, lag=1, level='base', mult=1., win=MAIN, part=.01, cash0=5e4, jm=None):
    """M = 5-minute (or 1-minute) panel, D = daily(H, off) with all coins; jm = columns of D for the coins of M"""
    T = D['T']; d0 = int(T.searchsorted(pd.Timestamp(win[0]))); d1 = int(T.searchsorted(pd.Timestamp(win[1]) + pd.Timedelta(days=1))); ix = M['ix']; nb_ = int(pd.Timedelta(days=1) / (ix[1] - ix[0])); b0 = int(ix.searchsorted(T[0]));
    if 'lastb' not in M: M['lastb'] = np.array([np.flatnonzero(np.isfinite(M['c'][:, j]))[-1] for j in range(len(M['syms']))]); M['lastb'][M['lastb'] >= len(ix) - 3000] = len(ix)
    jm = [D['syms'].index(x) for x in M['syms']]; q = lambda a: np.ascontiguousarray(np.asarray(a)[:, jm]); a0 = np.maximum(np.nan_to_num(D['adv'], nan=1e4), 1e4); Z = np.zeros(D['c'].shape)
    eq, ex, out, turn = _vbo(M['o'], M['h'], M['l'], M['c'], b0, nb_, q(np.nan_to_num(lev)), q(a0), q(Z > 1 if keep is None else keep), q(Z if stp is None else np.nan_to_num(stp)), q(half_spread(D['adv'], D['syms'], level)), q(np.nan_to_num(D['vol'], nan=.08)), q(a0), M['lastb'], FEE[level], IMP[level], mult, K, lag, part, d0, d1, cash0)
    e = pd.Series(eq, T[d0:d1].normalize()); r = e.pct_change().rename('r'); r.iloc[0] = e.iloc[0] / cash0 - 1; tr = pd.DataFrame(out, columns='j d_in d_out pnl net gross'.split()); tr['sym'] = np.array(M['syms'])[tr.j.astype(int)] if len(tr) else []; return dict(r=r, tr=tr, s=summ(r, tr, ex.mean(), turn))
def fourv(M, D, lev, **kw):
    a = vbo(M, D, lev, **kw); s = a['s']; f = lambda **z: vbo(M, D, lev, **{**kw, **z})['s']['us_day']; s['opt'] = f(level='opt', lag=0); s['x2'] = f(mult=2.); s['full'] = f(win=FULL); return a
def levels(D, k, uni, rng='day', filt=None):
    """buy trigger for the 24h after row d: px[d] + k x range. rng day = yesterday's high-low, avg5 = mean of 5 days, sig = 1.6 daily sigmas"""
    R = pd.DataFrame(D['h'] - D['l']); R = R if rng == 'day' else R.rolling(5).mean() if rng == 'avg5' else pd.DataFrame(1.6 * D['vol'] * D['c']); S = D['syms']; ok = np.zeros(D['c'].shape, bool)
    if isinstance(uni, int): ok = rank_adv(D, 5e6) <= uni
    else:
        for x in uni.split('+'): ok[:, S.index(x)] = True
    if filt: ok = ok & state(D['c'], filt)
    return np.where(ok & np.isfinite(D['c']) & ~D['nofill'], D['px'] + k * R.values, np.nan)
UK = [('BTC', 1), ('ETH', 1), ('BTC+ETH', 1), ('BTC+ETH', 2), (3, 1), (3, 3), (5, 1), (5, 2), (5, 5), (10, 1), (10, 3), (10, 5), (20, 1), (20, 3), (20, 5)]
def grid_vbs(H, D):
    M = load('5m'); rows = []; up = D['c'] > D['o']                                                   # keep rule 'up': stay while the last 24h closed above their open
    for u, K in UK:
        for k in (.5, .7, 1.):
            lv = levels(D, k, u)
            for en, kp in dict(next=None, up=up, ma5=state(D['c'], 'ma5'), ma20=state(D['c'], 'ma20')).items():
                for sn, sp in dict(none=None, open=D['px']).items(): rows.append(row(fourv(M, D, lv, K=K, keep=kp, stp=sp), uni=u, K=K, k=k, exit=en, stop=sn))
    log(rows, 'vbo_slots'); return pd.DataFrame(rows)
def misc_study(H):
    """event studies: hour of day, day of week, new listings"""
    ix = H['ix']; w = np.asarray(ix >= '2018-01-01'); o = pd.DataFrame(H['o'], ix, H['syms']); r = 1e4 * (o.shift(-1) / o - 1); D = daily(H); rk = rank_adv(D, 5e6); dd = np.maximum(np.arange(len(ix)) // 24 - 1, 0); x = pd.DataFrame(dict(BTC=r.BTC, ETH=r.ETH, EW10=np.nanmean(np.where(rk[dd] <= 10, r.values, np.nan), 1)), ix)[w]
    g = x.groupby(x.index.hour); a = g.mean().round(1); a[['tB', 'tE', 'tW']] = (g.mean() / g.std() * g.count() ** .5).round(1).values; y = x.EW10.groupby([x.index.hour, x.index.year]).mean().unstack().round(1); print(a.join(y).to_string())
    f = pd.DataFrame(1e4 * fwd(D, 1), D['T']); d = pd.DataFrame(dict(BTC=f[D['syms'].index('BTC')], ETH=f[D['syms'].index('ETH')], EW10=np.nanmean(np.where(rk <= 10, f.values, np.nan), 1)))['2018':]; g = d.groupby(d.index.dayofweek); print((g.mean()).round(1).join((g.mean() / g.std() * g.count() ** .5).round(1), rsuffix='_t').to_string())
    age = D['age']; mk = {h: fwd(D, h) for h in (1, 3, 7, 14, 30)}; b = D['syms'].index('BTC')
    for a_ in (1, 2, 3, 7, 14, 30):
        m = (age == a_) & (D['T'] >= '2018-02-01')[:, None] & (D['qv'] >= 1e6); i, j = np.nonzero(m); print('listed', a_, 'days: n', len(i), {h: (round(1e4 * np.nanmean(mk[h][i, j])), 'med', round(1e4 * np.nanmedian(mk[h][i, j])), 'vs BTC', round(1e4 * np.nanmean(mk[h][i, j] - mk[h][i, b])), 't', round(tstat(mk[h][i, j]), 1)) for h in mk})
def grid_hdon(H, D):
    """hourly channel breakout: long while the last n-hour closing high is more recent than the last n/2-hour closing low, traded at the next hourly open"""
    c = pd.DataFrame(H['c']).ffill(limit=72); S = H['syms']; rows = []; n0 = len(H['ix'])
    DH = dict(px=np.where(np.isfinite(pd.DataFrame(H['o']).shift(-1).values), pd.DataFrame(H['o']).shift(-1).values, H['c']), T=H['ix'] + pd.Timedelta(hours=1), syms=S); dd = np.maximum(np.arange(n0) // 24 - 1, 0); last = np.array([np.flatnonzero(np.isfinite(H['c'][:, j]))[-1] for j in range(len(S))]); DH.update(last_d=last, last_p=np.array([H['c'][last[j], j] for j in range(len(S))]), dead=last < n0 - 30, adv=D['adv'][dd], vol=D['vol'][dd]); top = rank_adv(D, 5e6)[dd]
    for n in (24, 48, 96, 168, 336, 720):
        st = np.zeros(c.shape, bool); hi, lo = c.rolling(n, min_periods=n).max(), c.rolling(n // 2).min(); st = (pd.DataFrame(np.where(c >= hi, 1., np.where(c <= lo, 0., np.nan))).ffill() > 0).values & np.isfinite(DH['px'])
        for a in ('BTC', 'ETH', 'BTC+ETH', 'top5'):
            W = np.zeros(c.shape)
            if a == 'top5': W = (top <= 5) * st / 5
            else: j = [S.index(x) for x in a.split('+')]; W[:, j] = st[:, j] / len(j)
            res = {}
            for nm, kw in dict(b=dict(), opt=dict(level='opt'), x2=dict(mult=2.), full=dict(win=FULL)).items():
                z = simw(DH, W, band=.5, **kw); r = np.log1p(z['r']); r = np.expm1(r.groupby((r.index + pd.Timedelta(hours=23)).normalize()).sum()); res[nm] = summ(r.rename('r'), z['tr'], z['s']['expo'], z['s']['turn'])
            rows.append({**dict(asset=a, hours=n), **res['b'], **{q: res[q]['us_day'] for q in ('opt', 'x2', 'full')}})
    log(rows, 'hourly_channel'); return pd.DataFrame(rows)
# ------------------------------------------------ robustness of the leading rules (each line is a cell and is logged)
def robust(H):
    M = load('5m'); rows = []; add = lambda x, **k: rows.append(row(x, **k)); us_ = lambda n: print(pd.DataFrame(rows[n:]).drop(columns=['cal_day', 'CAGR', 'win', 'cost_yr'], errors='ignore').round(3).to_string()); n = 0
    for off in range(0, 24, 3):                                                                              # the hour at which the 'day' starts
        D = daily(H, off)
        for u, K, kp, nm in (('BTC+ETH', 2, 'ma20', 'VBH'), ('BTC', 1, 'ma20', 'VBH'), ('ETH', 1, 'ma20', 'VBH'), (5, 2, 'ma20', 'VBH'), ('BTC+ETH', 2, None, 'VBD'), ('ETH', 1, None, 'VBD'), (3, 3, None, 'VBD'), (5, 1, None, 'VBD')): add(fourv(M, D, levels(D, .7, u), K=K, keep=None if kp is None else state(D['c'], kp)), test='offset', rule=nm, uni=u, K=K, off=off)
        for a, f in (('BTC', 'don40'), ('BTC+ETH', 'don40'), ('BTC+ETH', 'mom20')): add(three(D, trend_w(D, a, f)), test='offset', rule='trend ' + f, uni=a, off=off)
        F = feats(D); U = (D['adv'] >= 5e6) & (D['age'] >= 30) & np.isfinite(D['c']) & ~D['nofill']; b = state(D['c'], 'ma20')[:, D['syms'].index('BTC')]
        for K in (1, 2, 3, 5): W, rb = select(F['nearhi55'], U & (F['mom20'] > 0), K, 1, 2., b); add(three(D, W, score=F['nearhi55'], reb=rb), test='offset', rule='XS nearhi55 both', uni='all', K=K, off=off)
    o = pd.DataFrame(rows); print(o.pivot_table(index=['rule', 'uni', 'K'], columns='off', values='us_day', dropna=False).dropna(how='all').round(3).assign(mean=lambda x: x.mean(axis=1)).to_string()); n = len(rows)
    D = daily(H)
    for kp in 'ma5 ma10 ma15 ma20 ma30 ma40 ma50 mom10 mom20 mom30 don10 don20 don40'.split():
        for k in (.5, .6, .7, .8, 1.): add(fourv(M, D, levels(D, k, 'BTC+ETH'), K=2, keep=state(D['c'], kp)), test='exit', rule='VBH', uni='BTC+ETH', K=2, exit=kp, k=k)
    o = pd.DataFrame(rows[n:]); print(o.pivot(index='exit', columns='k', values='us_day').round(3).to_string()); n = len(rows)
    for rg in ('day', 'avg5', 'sig'):
        for u, K in (('BTC+ETH', 2), (5, 2), ('ETH', 1), ('BTC', 1)): add(fourv(M, D, levels(D, .7, u, rg), K=K, keep=state(D['c'], 'ma20')), test='range', rule='VBH', uni=u, K=K, rng=rg)
    for ft in ('ma20', 'ma50', 'don40'): add(fourv(M, D, levels(D, .7, 'BTC+ETH', 'day', ft), K=2, keep=state(D['c'], 'ma20')), test='entry filter', rule='VBH', uni='BTC+ETH', K=2, exit='ma20', filt=ft)
    for u, K in ((5, 2), (10, 2), (10, 3)):                                                                  # BTC and ETH held on the trend, other coins only until the next open
        kp = np.zeros(D['c'].shape, bool); j = [D['syms'].index(x) for x in ('BTC', 'ETH')]; kp[:, j] = state(D['c'], 'ma20')[:, j]; add(fourv(M, D, levels(D, .7, u), K=K, keep=kp), test='idle cash in day trades', rule='VBH+VBD', uni=u, K=K)
    us_(n); log(rows, 'robust')
# ------------------------------------------------ selection-free ensembles: the account is cut into 8 equal sleeves, one per day-start hour 00 03 .. 21 UTC, each running the same rule with 1/8 of the money
OFFS = tuple(range(0, 24, 3))
def hold_only(D, names, filt): k = np.zeros(D['c'].shape, bool); j = [D['syms'].index(x) for x in names]; k[:, j] = state(D['c'], filt)[:, j]; return k
def xs_w(D, K, sig='nearhi55', floor=5e6, buf=2., drop=(), every=1):
    if 'F' not in D: D['F'] = feats(D)
    F = D['F']; U = (D['adv'] >= floor) & (D['age'] >= 30) & np.isfinite(D['c']) & ~D['nofill'] & (F['mom20'] > 0); U = U & ~np.isin(np.array(D['syms']), list(drop))[None]; return select(F[sig], U, K, every, buf, state(D['c'], 'ma20')[:, D['syms'].index('BTC')])
def rule(name, D, M, drop=(), **kw):
    """one sleeve"""
    q = lambda lv: np.where(np.isin(np.array(D['syms']), list(drop))[None], np.nan, lv); k = kw.pop('k', .7); ex = kw.pop('exit', 'ma20'); cash = 5e4 / 8
    if name == 'VBH': return vbo(M, D, q(levels(D, k, 'BTC+ETH')), K=2, keep=state(D['c'], ex), cash0=cash, **kw)                                 # breakout entry, trend hold, BTC + ETH
    if name == 'VBX': n, K = kw.pop('n', 5), kw.pop('K', 2); return vbo(M, D, q(levels(D, k, n, kw.pop('rng', 'day'))), K=K, keep=hold_only(D, ('BTC', 'ETH'), ex), cash0=cash, **kw)                              # same, and free slots take breakouts of the 5 most traded coins until the next open
    if name in ('VBH2', 'VBX2', 'VBHA'):                                                                                                         # no coin names: hold = the 2 most traded coins of the day (point in time); VBHA = the 5 most traded EXCEPT BTC and ETH, trend hold
        rk = rank_adv(D, 5e6)
        if name == 'VBH2': return vbo(M, D, q(levels(D, k, 2)), K=2, keep=state(D['c'], ex), cash0=cash, **kw)
        if name == 'VBX2': n, K, hk = kw.pop('n', 5), kw.pop('K', 2), kw.pop('hold', 2); return vbo(M, D, q(levels(D, k, n, kw.pop('rng', 'day'))), K=K, keep=state(D['c'], ex) & (rk <= hk), cash0=cash, **kw)
        lv = levels(D, k, 7); lv[:, [D['syms'].index(x) for x in ('BTC', 'ETH')]] = np.nan; return vbo(M, D, lv, K=2, keep=state(D['c'], ex), cash0=cash, **kw)
    if name == 'VBD': return vbo(M, D, q(levels(D, k, 'BTC+ETH')), K=2, cash0=cash, **kw)                                                             # breakout, always out at the next open
    if name == 'TR':                                                                                                                              # mean of three trend filters, BTC + ETH
        W = sum(trend_w(D, 'BTC+ETH', f) for f in ('mom20', 'ma20', 'don40')) / 3; W = np.where(np.isin(np.array(D['syms']), list(drop))[None], 0, W); return simw(D, W, band=.1, cash0=cash, **{a: b for a, b in kw.items() if a != 'lag'})
    if name[:2] == 'XS': W, rb = xs_w(D, int(name[2:]), drop=drop, **{a: kw.pop(a) for a in ('sig', 'floor', 'buf', 'every') if a in kw}); return simw(D, W, score=D['F']['nearhi55'], reb=rb, cash0=cash, **{a: b for a, b in kw.items() if a != 'lag'})
def ens(name, DS, M, offs=OFFS, **kw):
    """equal money in each sleeve at the start, never moved between sleeves: account = sum of the sleeves"""
    R = [rule(name, DS[o], M, **dict(kw)) for o in offs]; E = pd.concat([(1 + x['r'].set_axis(x['r'].index.normalize())).cumprod() for x in R], axis=1).sort_index().ffill().fillna(1.); assert len(E) <= 3000; e = E.mean(axis=1); r = e.pct_change().rename('r'); r.iloc[0] = e.iloc[0] - 1; q = pd.concat([x['tr'].assign(off=o) for x, o in zip(R, offs)]); return dict(r=r, tr=q, s=summ(r, q, np.mean([x['s']['expo'] for x in R]), np.nan), one=[x['s']['us_day'] for x in R])
def report(name, DS, M, **kw):
    a = ens(name, DS, M, **dict(kw)); f = lambda **z: ens(name, DS, M, **{**kw, **z}); s = a['s']; s['opt'] = f(level='opt', lag=0)['s']['us_day']; s['x2'] = f(mult=2.)['s']['us_day']; s['full'] = f(win=FULL)['s']['us_day']; r = a['r']; g = np.log1p(r); s['ex5d'] = us(g.sum() - np.sort(g.values)[-5:].sum(), len(g)); s['sleeve_min'], s['sleeve_mean'], s['sleeve_max'] = min(a['one']), np.mean(a['one']), max(a['one'])
    pn = a['tr'].groupby('sym').pnl.sum().sort_values(ascending=False); best = list(pn.index[:1 if name in ('VBH', 'TR', 'VBD') else 5]); s['exbest'] = f(drop=best)['s']['us_day']; s['dropped'] = '+'.join(best); a['pn'] = pn; return a
def final(H):
    M = load('5m'); DS = {o: daily(H, o) for o in OFFS}; rows = []; keep = {}
    for n in ('VBH', 'VBX', 'VBD', 'TR', 'XS1', 'XS2', 'XS3', 'XS5'): a = report(n, DS, M); keep[n] = a['r']; rows.append(row(a, rule=n)); a['r'].to_frame().to_parquet(f'{WK}/cal_{n}.parquet'); a['tr'].to_pickle(f'{WK}/tr_{n}.pkl')
    o = pd.DataFrame(rows); print(o.drop(columns=['cal_day', 'win', 'turn', 'cost_yr']).round(3).T.to_string()); log(rows, 'ensembles'); R = pd.concat(keep, axis=1); b = bh(DS[0], dict(BTC=1.))['r']; R['BTC'] = b; print(R.corr().round(2).to_string())
    for mix in (('VBH', 'XS1'), ('TR', 'XS1'), ('VBX', 'XS1'), ('VBH', 'TR'), ('VBH', 'XS3'), ('VBX', 'XS3')): r = R[list(mix)].mean(axis=1); z = summ(r, pd.DataFrame(dict(net=[], gross=[]))); print(mix, {k: round(v, 3) for k, v in z.items() if k in ('us_day', 'CAGR', 'DD', 'sharpe', 'y2018', 'y2019', 'y2020')})
def neigh(H):
    M = load('5m'); DS = {o: daily(H, o) for o in OFFS}; rows = []
    def add(nm, **k): rows.append(row(ens(nm, DS, M, **dict(k)), rule=nm, **k))
    for n in (3, 4, 5, 6, 8, 10):
        for K in (1, 2, 3, 4): add('VBX', n=n, K=K)
    for k in (.4, .5, .6, .7, .8, 1.):
        for ex in ('ma10', 'ma20', 'ma30', 'mom20'): add('VBX', k=k, exit=ex)
        add('VBH', k=k); add('VBD', k=k)
    for rg in ('avg5', 'sig'): add('VBX', rng=rg)
    for sg in ('nearhi20', 'nearhi55', 'mom7', 'mom14', 'mom60'):
        for fl in (5e6, 2e7):
            for bf in (1., 2., 4.): add('XS1', sig=sg, floor=fl, buf=bf)
    o = pd.DataFrame(rows); log(rows, 'ensemble_neighbours'); v = o[o.rule == 'VBX']; print(v[v.n.notna()].pivot(index='n', columns='K', values='us_day').round(3).to_string()); print(v[v.n.notna()].pivot(index='n', columns='K', values='DD').round(1).to_string()); print(v[v.k.notna()].pivot(index='k', columns='exit', values='us_day').round(3).to_string()); print(o[o.rule.isin(['VBH', 'VBD'])].pivot(index='k', columns='rule', values='us_day').round(3).to_string()); print(v[v.rng.notna()][['rng', 'us_day', 'DD', 'y2018', 'y2019', 'y2020']].round(3).to_string()); x = o[o.rule == 'XS1']; print(x.pivot(index='sig', columns=['floor', 'buf'], values='us_day').round(3).to_string())
    H1 = dict(H); H1['syms'] = list(H['syms']); H1.pop('lastb', None); st = []                                                              # late fills: hourly bars -> the order goes in at the first trade of the NEXT HOUR after the crossing
    for n in ('VBH', 'VBX', 'VBD'): st.append(row(ens(n, DS, H1), rule=n, test='fill next hour'))
    M1 = load('1m')
    for n in ('VBH', 'VBD'): st.append(row(ens(n, DS, M1), rule=n, test='1-minute bars'))
    for n in ('TR', 'XS1', 'XS3'): st.append(row(ens(n, DS, M, settle=1), rule=n, test='sale money next day'))
    DL_ = {o: daily(H, o, delay=2) for o in OFFS}
    for n in ('TR', 'XS1', 'XS3'): st.append(row(ens(n, DL_, M), rule=n, test='fill 2 hours late'))
    print(pd.DataFrame(st)[['rule', 'test', 'us_day', 'DD', 'sharpe', 'trades', 'gross_bp', 'y2018', 'y2019', 'y2020']].round(3).to_string()); log(st, 'stress')
def placebo(H, reps=100):
    """what the rules earn on BTC + ETH price paths with the SAME total rise and the same bars, but in shuffled order (blocks of 4 h, 1 day, 7 days, both coins together): this is the part that is only the coins' own rise"""
    M = load('5m'); j = [M['syms'].index(x) for x in ('BTC', 'ETH')]; t0 = int(M['ix'].searchsorted(pd.Timestamp('2017-09-01'))); ix = M['ix'][t0:]; c = pd.DataFrame(M['c'][t0:, j]).ffill().values.astype(float); pc = np.r_[c[:1], c[:-1]]; rel = {k: np.where(np.isfinite(M[k][t0:, j]), M[k][t0:, j] / pc, c / pc) for k in 'ohlc'}; n0 = int(ix.searchsorted(pd.Timestamp('2018-01-01'))); N = len(ix); jh = [H['syms'].index(x) for x in ('BTC', 'ETH')]; qv = np.nanmean(H['qv'][:, jh], 0); rng = np.random.default_rng(1); out = []
    def run(P):
        m = {'ix': ix, 'syms': ['BTC', 'ETH'], **P}; g = lambda a: a.reshape(-1, 12, 2); h = dict(o=g(P['o'])[:, 0], h=g(P['h']).max(1), l=g(P['l']).min(1), c=g(P['c'])[:, -1], ix=ix[::12], syms=['BTC', 'ETH']); h['qv'] = np.broadcast_to(qv, h['o'].shape).astype('float32'); h['tq'] = h['qv']; D = {o: daily(h, o) for o in (0, 6, 12, 18)}; return {n: ens(n, D, m, offs=(0, 6, 12, 18))['s']['us_day'] for n in ('VBH', 'VBD', 'TR')}
    def path(perm):
        cr = rel['c'][perm]; C = c[0] * np.cumprod(cr, 0); PC = np.r_[c[:1], C[:-1]]; return {k: (rel[k][perm] * PC).astype('float32') for k in 'ohlc'}
    print('true path', {k: round(v, 3) for k, v in run(path(np.arange(N))).items()})
    for B, nm in ((48, '4 h'), (288, '1 day'), (2016, '7 days')):
        res = []
        for _ in range(reps): nb = (N - n0) // B; b = rng.permutation(nb); perm = np.r_[np.arange(n0), (n0 + b[:, None] * B + np.arange(B)).ravel(), np.arange(n0 + nb * B, N)]; res.append(run(path(perm)))
        r = pd.DataFrame(res); print(nm, 'blocks: mean', r.mean().round(3).to_dict(), 'p95', r.quantile(.95).round(3).to_dict(), 'max', r.max().round(3).to_dict())
def nyse(r):
    """calendar-day returns -> one return per NYSE session (weekend and holiday growth goes to the next session)"""
    import kit as K_; d = pd.DatetimeIndex(K_.load()['dates']); d = d[(d >= '2017-09-01') & (d <= '2020-12-31')]; g = np.log1p(r); k = np.minimum(d.searchsorted(g.index), len(d) - 1); return np.expm1(g.groupby(d[k]).sum()).rename('r')
def last(H):
    M = load('5m'); DS = {o: daily(H, o) for o in OFFS}; rows = []; b = bh(DS[0], dict(BTC=1.))['r']; e2 = bh(DS[0], dict(BTC=.5, ETH=.5))['r']; Q = {'BTC': b, 'BTC+ETH': e2}
    for n in ('VBH2', 'VBX2', 'VBHA'): a = ens(n, DS, M); a['s'].update(opt=ens(n, DS, M, level='opt', lag=0)['s']['us_day'], x2=ens(n, DS, M, mult=2.)['s']['us_day'], full=ens(n, DS, M, win=FULL)['s']['us_day'], smin=min(a['one']), smax=max(a['one'])); rows.append(row(a, rule=n))
    print(pd.DataFrame(rows).drop(columns=['cal_day', 'turn', 'cost_yr']).round(3).to_string()); log(rows, 'point_in_time_hold')
    a = report('VBX2', DS, M); a['r'].to_frame().to_parquet(f'{WK}/cal_VBX2.parquet'); a['tr'].to_pickle(f'{WK}/tr_VBX2.pkl'); print({k: v if isinstance(v, str) else round(float(v), 3) for k, v in a['s'].items()})
    for n in ('VBX2', 'VBX', 'VBH', 'TR', 'VBD'):
        r = pd.read_parquet(f'{WK}/cal_{n}.parquet').r; q = pd.read_pickle(f'{WK}/tr_{n}.pkl'); Q[n] = r; x = pd.concat([r, b], axis=1, keys=['r', 'b']).dropna(); beta = np.cov(x.r, x.b)[0, 1] / x.b.var(); al = x.r.mean() - beta * x.b.mean(); se = (x.r - beta * x.b).std() / len(x) ** .5; u = nyse(r); u.to_frame().to_parquet(f'{WK}/r_{n}.parquet')
        print(f'\n{n}: sessions {len(u)} day_net {100 * np.expm1(np.log1p(u).mean()):.4f} | beta to BTC {beta:.2f}, alpha {1e4 * al:.1f} bp per calendar day, t {al / se:.1f} | worst day {100 * r.min():.1f}%, best {100 * r.max():.1f}% | months up {100 * (np.log1p(r).groupby(r.index.to_period("M")).sum() > 0).mean():.0f}%'); print('pnl share by coin', (100 * q.groupby('sym').pnl.sum() / q.pnl.sum()).sort_values(ascending=False).round(1).head(8).to_dict(), 'trades by coin', q.sym.value_counts().head(8).to_dict())
        ix = M['ix'] if n[:2] == 'VB' else DS[0]['T']; w = q.sort_values('gross', ascending=False).head(6); print(pd.DataFrame(dict(sym=w.sym, off=w.off, buy=ix[w.d_in.values.astype(int)], sell=ix[np.where(w.d_out < 0, len(ix) - 1, w.d_out).astype(int)], gross_pct=100 * w.gross, net_pct=100 * w.net, pnl=w.pnl)).round(1).to_string())
    g = pd.concat(Q, axis=1); print((100 * np.expm1(np.log1p(g).groupby(g.index.to_period('Q')).sum())).round(1).to_string()); print('growth x', np.exp(np.log1p(g).sum()).round(2).to_dict()); print('to 2020-09-30 us_day', {k: round(us(np.log1p(g[k][:'2020-09-30']).sum(), len(g[k][:'2020-09-30'])), 3) for k in g})
    c = pd.read_csv(RES); print(c.groupby('grid').size().to_dict(), 'total cells', len(c))
def neigh2(H):
    M = load('5m'); DS = {o: daily(H, o) for o in OFFS}; rows = []
    def add(t, MM=M, **k): a = ens('VBX2', DS, MM, **dict(k)); rows.append(row(a, test=t, **k)); return a
    for n in (3, 5, 7, 10):
        for K in (1, 2, 3): add('n x K', n=n, K=K)
    for k in (.5, .6, .7, .8, 1.):
        for ex in ('ma10', 'ma20', 'ma30', 'mom20', 'don40'): add('k x exit', k=k, exit=ex)
    for h in (1, 2, 3, 5): add('coins held on trend', hold=h)
    for rg in ('avg5', 'sig'): add('range', rng=rg)
    H1 = dict(H); H1.pop('lastb', None); add('fill next hour', MM=H1); add('fill next hour, 2x cost', MM=H1, mult=2.); IMP['base'] *= 8 ** .5; add('impact as if all 8 sleeves trade together'); IMP['base'] /= 8 ** .5
    o = pd.DataFrame(rows); log(rows, 'vbx2_neighbours'); c = ['us_day', 'DD', 'sharpe', 'gross_bp', 'y2018', 'y2019', 'y2020']; x = o[o.test == 'n x K']; print(x.pivot(index='n', columns='K', values=['us_day', 'DD']).round(3).to_string()); x = o[o.test == 'k x exit']; print(x.pivot(index='k', columns='exit', values='us_day').round(3).to_string()); print(o[~o.test.isin(['n x K', 'k x exit'])][['test', 'hold', 'rng'] + c].round(3).to_string()); print('median of', len(o), round(o.us_day.median(), 3), 'min', round(o.us_day.min(), 3), 'max', round(o.us_day.max(), 3))
if __name__ == '__main__' and sys.argv[1] == 'list':
    d = index(); print(len(d))
    k = sorted((v[0], s, v[-1]) for s, v in d.items() if v and v[0] <= '2020-12'); print(len(k), 'listed by 2020-12:'); print(' '.join(s[:-4] for _, s, _ in k))
if __name__ == '__main__' and sys.argv[1] == 'download': download(sys.argv[2], sys.argv[3], *([sys.argv[4].split(',')] if len(sys.argv) > 4 else []), **(dict(only=set(sys.argv[5].split(','))) if len(sys.argv) > 5 else {}))
if __name__ == '__main__' and sys.argv[1] == 'build': build(sys.argv[2], sys.argv[3], *(sys.argv[4:5]))
if __name__ == '__main__' and sys.argv[1] == 'study': pd.set_option('display.width', 220); o = study(clean(load())); print(o[o.bucket == '>=1M'].round(1).to_string())
if __name__ == '__main__' and sys.argv[1] == 'study2': pd.set_option('display.width', 220); print(ts_study(clean(load())).round(2).to_string())
if __name__ == '__main__' and sys.argv[1] == 'study3': pd.set_option('display.width', 220); print(hourly_study(clean(load())).query('h in (1,4,24,72)').round(1).to_string())
if __name__ == '__main__' and sys.argv[1] == 'bench':
    pd.set_option('display.width', 250); H = clean(load()); print('junk bars', H['junk']); D = daily(H); o = {}
    for wn, win in (('main', MAIN), ('full', FULL)):
        for n, w in (('BTC', dict(BTC=1)), ('ETH', dict(ETH=1)), ('BTC+ETH', dict(BTC=.5, ETH=.5)), ('5 majors', dict(BTC=.2, ETH=.2, BNB=.2, LTC=.2, NEO=.2))): o[wn, n] = bh(D, w, win)['s']
        U = (D['adv'] >= 1e6) & (D['age'] >= 30); rk = pd.DataFrame(np.where(U, D['adv'], np.nan)).rank(axis=1, ascending=False).values; W = (rk <= 20) / np.maximum((rk <= 20).sum(1), 1)[:, None]; o[wn, 'EW20 weekly'] = simw(D, W, reb=np.arange(len(W)) % 7 == 0, win=win)['s']
    print(pd.DataFrame(o).T.round(3).to_string())
if __name__ == '__main__' and sys.argv[1] in ('g_trend', 'g_xs'):
    pd.set_option('display.width', 280); pd.set_option('display.max_columns', 50); D = daily(clean(load())); t = time.time(); o = dict(g_trend=grid_trend, g_xs=grid_xs)[sys.argv[1]](D); print(len(o), 'cells', round(time.time() - t), 's'); c = [k for k in o if k not in ('cal_day', 'CAGR', 'win', 'y2017')]
    if sys.argv[1] == 'g_trend': print(o.pivot(index='asset', columns='filt', values='us_day').round(3)[FILT].to_string())
    else:
        print(o.us_day.describe(percentiles=[.05, .25, .5, .75, .95]).round(3).to_string())
        for k in ('floor', 'sig', 'K', 'every', 'gate'): print(o.groupby(k)[['us_day', 'x2', 'full', 'DD', 'y2018', 'y2019', 'y2020']].median().round(3).to_string())
    print(o.sort_values('us_day', ascending=False)[c].head(30).round(3).to_string())
if __name__ == '__main__' and sys.argv[1] in ('g_dip', 'g_diplim', 'g_vbo'):
    pd.set_option('display.width', 280); pd.set_option('display.max_columns', 50); H = clean(load()); D = daily(H); t = time.time(); o = dict(g_dip=grid_dip, g_diplim=grid_dip_limit, g_vbo=grid_vbo)[sys.argv[1]](H, D); print(len(o), 'cells', round(time.time() - t), 's'); c = [k for k in o if k not in ('cal_day', 'CAGR', 'win', 'y2017', 'cost_yr')]; print(o.us_day.describe(percentiles=[.05, .25, .5, .75, .95]).round(3).to_string())
    for k in dict(g_dip='floor z th gate hold K', g_diplim='K m gate hold tp', g_vbo='k asset filt')[sys.argv[1]].split(): print(o.groupby(k)[['us_day', 'opt', 'x2', 'full', 'DD', 'gross_bp', 'net_bp', 'y2018', 'y2019', 'y2020']].median().round(3).to_string())
    print(o.sort_values('us_day', ascending=False)[c].head(20).round(3).to_string())
if __name__ == '__main__' and sys.argv[1] in ('g_vbs',):
    pd.set_option('display.width', 280); pd.set_option('display.max_columns', 50); H = clean(load()); D = daily(H); t = time.time(); o = grid_vbs(H, D); print(len(o), 'cells', round(time.time() - t), 's'); c = [k for k in o if k not in ('cal_day', 'CAGR', 'win', 'y2017', 'cost_yr')]; print(o.us_day.describe(percentiles=[.05, .25, .5, .75, .95]).round(3).to_string()); o['uK'] = o.uni.astype(str) + '/' + o.K.astype(str)
    for k in ('uK', 'k', 'exit', 'stop'): print(o.groupby(k)[['us_day', 'opt', 'x2', 'full', 'DD', 'sharpe', 'gross_bp', 'net_bp', 'expo', 'y2018', 'y2019', 'y2020']].median().round(3).to_string())
    print(o.sort_values('us_day', ascending=False)[c].head(30).round(3).to_string())
if __name__ == '__main__' and sys.argv[1] == 'misc': misc_study(clean(load()))
if __name__ == '__main__' and sys.argv[1] == 'g_hdon':
    pd.set_option('display.width', 280); H = clean(load()); o = grid_hdon(H, daily(H)); print(o[[k for k in o if k not in ('cal_day', 'CAGR', 'win')]].round(3).to_string())
if __name__ == '__main__' and sys.argv[1] == 'robust': pd.set_option('display.width', 280); pd.set_option('display.max_columns', 60); robust(clean(load()))
if __name__ == '__main__' and sys.argv[1] == 'final': pd.set_option('display.width', 250); pd.set_option('display.max_columns', 60); final(clean(load()))
if __name__ == '__main__' and sys.argv[1] in ('neigh', 'placebo'): pd.set_option('display.width', 250); pd.set_option('display.max_columns', 60); dict(neigh=neigh, placebo=placebo)[sys.argv[1]](clean(load()))
if __name__ == '__main__' and sys.argv[1] == 'last': pd.set_option('display.width', 250); pd.set_option('display.max_columns', 60); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); last(clean(load()))
if __name__ == '__main__' and sys.argv[1] == 'neigh2': pd.set_option('display.width', 250); pd.set_option('display.max_columns', 60); neigh2(clean(load()))
