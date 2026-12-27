"""Panel small_fresh: small_oos from 2023-01-03 on (rows before 2026-04-01 = minute archive, untouched) + 2026-04-01..2026-12-24 with clock prices from Yahoo HOURLY bars. No rule is evaluated here.
steps:  python3 hybrid/fresh_panel.py names | fetch h | fetch d | fetch m5 | dead | sec | build | check          (names..sec need the network; sec = 8-K calendar and delisting forms from data.sec.gov)
Format = small_oos (kit.KEYS float64, elig halal liq bool, p1030 p1200 p1530 float32, small.pkl, insider.parquet) plus
  fill1550.npy   price at which a purchase or sale 'at 15:50' is filled: before 2026-04 = p1550; from 2026-04-01 on = the official closing print c (a market-on-close order decided at 15:30)
  src.npy        int8 per stock-day: 0 minute archive, 1 hourly bars, 2 five-minute bars for the afternoon of a half day, 3 half day without five-minute bars (11:30 price), 9 no intraday source (clock keys are nan, only o h l c v exist)
  m5_*.npy       true 09:35 10:00 10:30 12:00 15:30 15:50 prices from 5-minute bars, 2026-10-01.. only (Yahoo keeps 60 sessions), nan elsewhere: to measure the proxies, not loaded by panel.load
  ann.parquet    8-K item 2.02 calendar (work/deep_filings_earnings_new) + the releases of 2026-12-19..24;   vanished.csv = every name that left the market after 2026-02 and why
Clock keys from 2026-04-01 on. True = observed at that time, PROXY = something else, never use it as a fill unless noted
  pre_c true (last bar before 09:30)    pre_v nan (Yahoo reports no volume outside regular hours)      o true (official opening print)      p1030 p1530 true      post_c true
  p0935 PROXY = the opening print o     p1000 PROXY = mean of o and p1030: contains the 10:30 price, feature only, a trade that uses it may fill at p1030 at the earliest
  p1200 PROXY = the 12:30 price         p1550 PROXY = the 15:30 price: a decision at '15:50' knows nothing after 15:30; fill it at fill1550
Half days (2026-11-27, 2026-12-24, close 13:00): p1530 = p1550 = the 12:30 price, p1200 = 12:00.
Vanished names: small_oos lost every name that Yahoo had delisted by December (last price 2026-03-31). Their real daily bars up to the last trading day come from the public data set defeatbeta/yahoo-finance-data, the halal flag from the same screen as 05_screen.py, the reason from SEC forms 25-NSE / 8-K items 2.01 3.01 1.03."""
import os, sys, json, time, glob, pickle, threading, numpy as np, pandas as pd
S = os.environ.get('HQ_ROOT', '/tmp/claude-0/s/634671056335/scratchpad'); O, P, W = f'{S}/small_oos', f'{S}/small_fresh', f'{S}/work/hyb_fresh'; TS = pd.Timestamp; START, CUT, END = TS('2023-01-03'), TS('2026-04-01'), TS('2026-12-24'); NEW = [TS('2026-12-22'), TS('2026-12-23'), TS('2026-12-24')]; HALF = [TS('2026-11-27'), TS('2026-12-24')]
KEYS = 'o h l c v dv raw_c pc pre_c pre_v post_c p0935 p1000 p1550 atr adv mc cost'.split(); EXTRA = ['p1030', 'p1200', 'p1530']; BOOL = 'elig halal liq'.split(); CLK = ['pre_c', 'post_c', 'p0935', 'p1000', 'p1550'] + EXTRA; M5 = dict(p0935=575, p1000=600, p1030=630, p1200=720, p1530=930, p1550=950)
WRONG = {'E', 'ECO', 'BILI', 'BTX'}                                                      # price columns of Eni, Okeanis Eco Tankers, Bilibili and a BlackRock fund that small_oos files under the SEC id of an unrelated US company: never eligible in this panel (E and ECO are in small_oos)
DB = 'https://huggingface.co/datasets/defeatbeta/yahoo-finance-data/resolve/main/data/US/stock_prices.parquet'
norm = lambda t: str(t).lower().replace('.', '').replace('-', '').replace('/', '')
def oos(): s = pickle.load(open(f'{O}/small.pkl', 'rb')); return s, s['dates'], lambda k: np.load(f'{O}/{k}.npy', mmap_mode='r')
# ------------------------------------------------ download
def names():
    """column j of small_oos -> Yahoo ticker whose daily closes ARE the column's rows after 2026-03-31 (yt), None = the column ended on 2026-03-31"""
    s, d, A = oos(); m = s['meta']; a, b = d.searchsorted(TS('2026-03-01')), d.searchsorted(CUT); c = np.asarray(A('c')[a:]); el = np.asarray(A('elig')[a:]); adv = np.asarray(A('adv')[a:]); y = pd.read_parquet(f'{S}/yh/yahoo_px.parquet', columns=['ticker', 'd', 'c'], filters=[('d', '>=', CUT)]).drop_duplicates(['ticker', 'd']); w = y.pivot(index='d', columns='ticker', values='c').reindex(d[b:]); X = w.values; ix = {t: i for i, t in enumerate(w.columns)}; byn = {}; out = []
    ct = pd.DataFrame(json.load(open(f'{S}/work/ct.json')).values()).groupby('cik_str').ticker.agg(list).to_dict(); [byn.setdefault(norm(t), []).append(t) for t in ix]
    for j in np.where(np.isfinite(c).any(0))[0]:
        x = c[b - a:, j]; best = (None, 0)
        for t in dict.fromkeys([t for t in ct.get(int(m.cik[j]), []) if t in ix] + byn.get(norm(m.ticker[j]), [])):
            e = np.abs(X[:, ix[t]] / x - 1); n = np.isfinite(e).sum(); best = (t, n) if n > best[1] and np.nanmedian(e) < 1e-4 else best
        out.append((j, m.cik[j], m.ticker[j], best[0], int(np.isfinite(x).sum()), bool((el[:, j] & (adv[:, j] >= 5e6)).any()), bool(el[:, j].any()), m.name[j]))
    q = pd.DataFrame(out, columns='j cik ticker yt ntail e5 e1 name'.split()); q.to_parquet(f'{W}/map.parquet'); print(len(q), 'columns with a price since 2026-03-01;', q.e1.sum(), 'eligible at some time,', q.e5.sum(), 'with $5M a day; ended 2026-03-31 or earlier:', (q.ntail == 0).sum())
def fetch(kind, T=None, out=None):
    """h = 60-minute bars with pre- and post-market, d = daily bars + dividends + splits, m5 = 5-minute bars of the last 60 days; at most 4.6 requests a second, 429 -> wait"""
    import requests; from concurrent.futures import ThreadPoolExecutor
    q = pd.read_parquet(f'{W}/map.parquet').sort_values(['e5', 'e1'], ascending=False); q = q[q.e5 & q.yt.notna()] if kind == 'm5' else q; T = T or list(dict.fromkeys([x if isinstance(x, str) else str(y).replace('.', '-') for x, y in zip(q.yt, q.ticker)] + ['SPY', 'QQQ', 'SPUS'])); out = out or f'{W}/raw/{kind}'; os.makedirs(out, exist_ok=True); L = threading.Lock(); nxt = [0., 0.]; loc = threading.local()
    p = dict(h=dict(period1=1767330000, period2=1798261200, interval='60m', includePrePost='true', events='div,split'), d=dict(period1=1769922000, period2=1798261200, interval='1d', includePrePost='false', events='div,split'), m5=dict(range='60d', interval='5m', includePrePost='true'))[kind]
    def one(t):
        if not hasattr(loc, 's'): loc.s = requests.Session()
        for k in range(6):
            with L: w = max(time.time(), *nxt); nxt[0] = w + 1 / 4.6
            time.sleep(max(0, w - time.time()))
            try:
                r = loc.s.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{t}', params=p, headers={'User-Agent': 'Mozilla/5.0'}, timeout=40)
                if r.status_code == 429: nxt[1] = time.time() + 30 * (k + 1); continue
                if r.status_code == 404: return t, '404', None
                j = r.json()['chart']['result'][0]
                if not j.get('timestamp'): return t, 'empty', None
                x = pd.DataFrame(dict(ts=j['timestamp'], **{z[0]: np.array(j['indicators']['quote'][0][z], 'f8') for z in ('open', 'high', 'low', 'close', 'volume')})); x['ticker'] = t
                if kind == 'd': x['adj'] = np.array(j['indicators']['adjclose'][0]['adjclose'], 'f8')
                return t, x, j.get('events', {})
            except Exception: time.sleep(2 + k)
        return t, 'fail', None
    bad, ev, buf, part = {}, {}, [], 0
    with ThreadPoolExecutor(5) as ex:
        for i, (t, x, e) in enumerate(ex.map(one, T)):
            if isinstance(x, str): bad[t] = x
            else: buf.append(x); ev[t] = e
            if len(buf) >= 150 or i == len(T) - 1:
                if buf: pd.concat(buf, ignore_index=True).astype({z: 'f8' if kind == 'd' else 'f4' for z in 'ohlc'}).to_parquet(f'{out}/{kind}_{part:03d}.parquet', compression='zstd'); part += 1; buf = []
                print(kind, i + 1, 'bad', len(bad), flush=True)
    json.dump(dict(bad=bad, ev=ev), open(f'{out}/{kind}_info.json', 'w')); print('done', len(T), 'no data:', bad)
def dead():
    """daily bars of the columns that ended on 2026-03-31, from a public archive that keeps delisted tickers"""
    import duckdb; con = duckdb.connect(); con.execute("install httpfs; load httpfs; set threads=1; set memory_limit='1200MB'; set http_retries=6"); q = pd.read_parquet(f'{W}/map.parquet'); out = []
    for t in q.ticker[q.ntail == 0]: out.append(con.execute(f"select symbol, report_date d, open::double o, high::double h, low::double l, close::double c, volume::double v from read_parquet('{DB}') where symbol='{t}' and report_date>='2026-01-02'").df())
    pd.concat(out).to_parquet(f'{W}/db_dead.parquet')
def sec():
    """EDGAR submissions of every eligible or vanished company since 2026-01: form, items, acceptance time"""
    import requests; from concurrent.futures import ThreadPoolExecutor
    q = pd.read_parquet(f'{W}/map.parquet'); C = sorted(set(int(x) for x in q.cik[q.e1 | (q.ntail == 0)])); L = threading.Lock(); nxt = [0.]; o = []; os.makedirs(f'{W}/sec', exist_ok=True)
    def one(c):
        for k in range(5):
            with L: w = max(time.time(), nxt[0]); nxt[0] = w + .22
            time.sleep(max(0, w - time.time())); r = requests.get(f'https://data.sec.gov/submissions/CIK{c:010d}.json', headers={'User-Agent': 'research client', 'Accept-Encoding': 'gzip, deflate'}, timeout=40)
            if r.status_code == 200: x = pd.DataFrame({z: r.json()['filings']['recent'][z] for z in ('accessionNumber', 'form', 'items', 'filingDate', 'reportDate', 'acceptanceDateTime')}); return x[x.filingDate >= '2026-01-01'].assign(cik=c)
            time.sleep(15 * (k + 1))
        raise SystemExit(f'EDGAR refused {c}')
    with ThreadPoolExecutor(4) as ex: o = list(ex.map(one, C))
    pd.concat(o).to_parquet(f'{W}/sec/subs.parquet'); print('companies', len(o))
# ------------------------------------------------ bars -> clock prices
def bars(f, tick=None):
    x = pd.read_parquet(f) if tick is None else pd.read_parquet(f, filters=[('ticker', 'in', tick)]); t = pd.to_datetime(x.ts, unit='s', utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None); x['d'] = t.dt.normalize(); x['m'] = (t.dt.hour * 60 + t.dt.minute).astype('i2'); return x[x.c > 0].sort_values(['ticker', 'ts']).drop_duplicates(['ticker', 'd', 'm'], keep='last')
def hourly(files):
    """one row per ticker and day. o1030 = open of the 10:30 bar (first trade from 10:30 on), c1030 = close of the bar before it, and so on"""
    out = []; g = ['ticker', 'd']
    for f in files:
        x = bars(f); end = np.where(x.d.isin(HALF), 780, 960); R = x[(x.m >= 570) & (x.m < end)]; at = lambda m, k: R[R.m == m].set_index(g)[k]; last = lambda y: y.groupby(g).c.last()
        out.append(pd.DataFrame(dict(pre_c=last(x[x.m < 570]), ho=at(570, 'o'), o1030=at(630, 'o'), c1030=at(570, 'c'), o1130=at(690, 'o'), c1230=at(690, 'c'), o1230=at(750, 'o'), o1530=at(930, 'o'), c1530=last(R[R.m < 930]), hc=last(R), post_c=last(x[x.m >= end]))))
    return pd.concat(out)
def five(files):
    """true clock prices = open of the first 5-minute bar from that time on (regular hours); w1230 = the 12:30 price of a half day"""
    out = []; g = ['ticker', 'd']
    for f in files:
        x = bars(f); x = x[(x.m >= 570) & (x.m < np.where(x.d.isin(HALF), 780, 960))]; out.append(pd.DataFrame({**{f'm5_{k}': x[x.m >= m].groupby(g).o.first() for k, m in M5.items()}, 'w1230': x[(x.m >= 750) & x.d.isin(HALF)].groupby(g).o.first(), 'w1200': x[(x.m >= 720) & x.d.isin(HALF)].groupby(g).o.first()}))
    return pd.concat(out)
# ------------------------------------------------ panel
def screen(C, DV, adv, meta, jj, dates, a0):
    """05_screen.py for the columns jj (price basis of today, no split after 2026-03): halal flag and market value per day"""
    f = pd.read_parquet(f'{S}/panel/fund.parquet').sort_values('accepted'); f = f[f.cik.isin(set(meta.cik.values[jj]))]; f['shm'] = f.groupby('cik').sh.ffill(); eff = f.accepted.where(f.accepted.dt.hour < 16, f.accepted + pd.Timedelta('1D')).dt.normalize(); f['t'] = dates.searchsorted(eff); biz = pd.Series(np.load(f'{S}/panel/screen.npz')['biz'], pd.read_parquet(f'{S}/panel/meta.parquet', columns=['sid']).sid.values); H, MC = {}, {}
    for j in jj:
        g = f[(f.cik == meta.cik[j]) & (f.t < len(dates))]; m = {k: np.full(len(dates), np.nan) for k in ('debt', 'cash', 'ii_ratio', 'shm')}
        for k in m: m[k][g.t.values] = g[k].values; m[k] = pd.Series(m[k]).ffill(limit=140).values
        mc = m['shm'] * pd.Series(C[:, j]).ffill(limit=5).rolling(20, min_periods=5).mean().values; r = adv[:, j] / mc; MC[j] = mc; H[j] = (m['debt'] / mc <= .3) & (m['cash'] / mc <= .3) & (m['ii_ratio'] <= .05) & (mc > 5e7) & (r < .5) & (r > 1e-5) & bool(biz.get(meta.sid[j], False))
    return H, MC
def build():
    s, d0, A = oos(); a0 = int(d0.searchsorted(START)); use = np.where(np.isfinite(np.asarray(A('c')[a0:], 'f4')).any(0))[0]; dates = d0[a0:].append(pd.DatetimeIndex(NEW)); T, n, T0 = len(dates), len(use), len(d0) - a0; b = int(dates.searchsorted(CUT)); di = pd.Series(np.arange(T), dates); pos = pd.Series(np.arange(n), use); meta = s['meta'].iloc[use].reset_index(drop=True); log = {}
    M = {k: np.vstack([np.asarray(A(k)[a0:][:, use], 'f8'), np.full((3, n), np.nan)]) for k in KEYS + EXTRA}; B = {k: np.vstack([np.asarray(A(k)[a0:][:, use]), np.zeros((3, n), bool)]) for k in BOOL}; q = pd.read_parquet(f'{W}/map.parquet'); q['i'] = q.j.map(pos)
    Y = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f'{W}/raw/d/d_*.parquet'))]); Y['d'] = pd.to_datetime(Y.ts, unit='s', utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize(); Y = Y[Y.c > 0].drop_duplicates(['ticker', 'd'], keep='first'); ev = json.load(open(f'{W}/raw/d/d_info.json'))['ev']; Yg = {t: g.set_index('d') for t, g in Y.groupby('ticker')}
    db = pd.read_parquet(f'{W}/db_dead.parquet'); db['d'] = pd.to_datetime(db.d); db = {t: g.drop_duplicates('d').set_index('d') for t, g in db.groupby('symbol')}; F = pd.read_parquet(f'{W}/sec/subs.parquet'); F['fd'] = pd.to_datetime(F.filingDate); alive = np.zeros(n, bool); touched = []; van = []; basis = []; dist = []
    def hist(i, f, r):                                                                                       # rows before r: prices x f, shares / f (raw_c and dollars stay)
        for k in ('o', 'h', 'l', 'c', 'pc', 'atr', 'pre_c', 'post_c', 'p0935', 'p1000', 'p1550', *EXTRA): M[k][:r, i] *= f
        for k in ('v', 'pre_v'): M[k][:r, i] /= f
    def put(i, y, ra):
        """daily rows y (index = date, prices in today's shares) into column i; ra = raw price / adjusted price per row"""
        t = di.reindex(y.index).values; ok = np.isfinite(t); y, t, ra = y[ok], t[ok].astype(int), np.asarray(ra)[ok]; [M[k].__setitem__((t, i), y[k].values) for k in 'ohlcv']; M['raw_c'][t, i] = y.c.values * ra; M['dv'][t, i] = y.v.values * (y.h + y.l + y.c).values / 3; touched.append(i)
    def raws(t, idx):
        x = [(TS(z['date'], unit='s').normalize(), z['numerator'] / z['denominator']) for z in (ev.get(t) or {}).get('splits', {}).values()]; return np.array([np.prod([r for e, r in x if e > k]) for k in idx])
    for r in q.itertuples():
        i = int(r.i); live = isinstance(r.yt, str); y = Yg.get(r.yt if live else str(r.ticker).replace('.', '-')); bk = str(r.name)
        if live:
            y = y[~y.index.duplicated()]; old = y.index[(y.index >= CUT) & (y.index <= d0[-1])]; e = (y.c[old] / M['c'][di[old].values, i]); basis.append((r.ticker, 'tail', e.median(), (e - 1).abs().max())); k = y.index[y.index < CUT]; e = (y.c[k] / M['c'][di[k].values, i]).dropna()
            if len(e) > 5 and abs(e.median() - 1) > .004 and e.std() / e.median() < .01:
                g = float(e.median()); sp = [di[TS(x['date'], unit='s').normalize()] for x in (ev.get(r.yt) or {}).get('splits', {}).values() if TS(x['date'], unit='s') >= CUT and abs(x['numerator'] / x['denominator'] / g - 1) < .01]; basis.append((r.ticker, 'spin-off: rows before it' if sp else 'history', g, e.std())); touched.append(i)
                if sp:                                                                                       # Yahoo's daily bars are not adjusted for this spin-off, the archive rows of small_oos are: adjust April .. ex-date
                    for k in 'ohlc': M[k][b:sp[0], i] /= g
                    M['raw_c'][b:sp[0], i] /= g; M['v'][b:sp[0], i] *= g
                else: hist(i, g, b)
            z = y[y.index.isin(NEW)]; put(i, z, raws(r.yt, z.index)); alive[i] = True; continue
        x = db.get(r.ticker); own = y is not None and (y.index >= NEW[0]).any() and x is not None and (x.index >= NEW[0]).any()       # still listed, but small_oos had rejected the splice
        x = y if own else x
        if x is None or not (x.index >= CUT).any(): van.append(dict(ticker=r.ticker, name=bk, i=i, last=None)); continue
        f25 = F[(F.cik == r.cik) & (F.fd >= TS('2026-03-01'))]; f25 = f25[f25.form.str.startswith('25-NSE') | (f25.form.eq('8-K') & f25['items'].str.contains('2.01', regex=False) & f25['items'].str.contains('3.01', regex=False))].fd
        if not own:
            x = x[(x.v > 0) | (x.h > x.l)]; x = x[x.index <= f25.max()] if len(f25) and not (F[F.cik == r.cik]['items'].str.contains('1.03', regex=False)).any() else x                      # flat rows without volume after the last trading day are not prices
            x = x.assign(o=x.o.where(x.o > 0))
        k = x.index[(x.index < CUT) & (x.index >= TS('2026-01-02'))]; f = (x.c[k] / M['c'][di[k].values, i]).dropna().median()
        if abs(f - 1) > .004: hist(i, f, b); basis.append((r.ticker, 'history', f, 0.)); touched.append(i)
        z = x[x.index >= CUT]; put(i, z, raws(str(r.ticker).replace('.', '-'), z.index) if own else np.ones(len(z))); alive[i] = own
        if own: B['halal'][b:, i] = False
        van.append(dict(ticker=r.ticker, name=bk, i=i, last=None if own else x.index[-1]))
    for i, t in zip(q.i.astype(int), [x if isinstance(x, str) else str(y).replace('.', '-') for x, y in zip(q.yt, q.ticker)]):                 # cash or spin-off distributions above 8% of the price: value received = neutral (as in 04_build_panel.py)
        for z in (ev.get(t) or {}).get('dividends', {}).values():
            e = TS(z['date'], unit='s').normalize(); r = di.get(e)
            if e < CUT or r is None or t in ('SPY', 'QQQ', 'SPUS'): continue
            p = M['c'][r - 1, i]
            if z['amount'] / p > .08: g = M['o'][r, i] / p; f = 1 - z['amount'] / p; ok = f > .1 and abs(np.log(g / f)) < min(.25, abs(np.log(g))); dist.append((t, str(e.date()), round(z['amount'], 3), round(p, 2), round(g, 3), ok)); (hist(i, f, r), touched.append(i)) if ok else None
    # ---- clock prices from 2026-04-01 on
    H = hourly(sorted(glob.glob(f'{W}/raw/h/h_*.parquet'))); I = hourly(sorted(glob.glob(f'{W}/raw/h_indv/h_*.parquet'))) if os.path.isdir(f'{W}/raw/h_indv') else None; V = five(sorted(glob.glob(f'{W}/raw/m5/m5_*.parquet'))); src = np.zeros((T, n), 'i1'); src[b:] = 9; m5 = {k: np.full((T, n), np.nan, 'f4') for k in M5}
    for k in CLK + ['pre_v']: M[k][b:] = np.nan
    tk = pd.Series(q.i.values.astype(int), [x if isinstance(x, str) else str(y).replace('.', '-') for x, y in zip(q.yt, q.ticker)]); H = H.join(V, how='left').reset_index(); H = pd.concat([H[~((H.ticker == 'SUPN') & (H.d <= TS('2026-11-02')))], I.reset_index().assign(ticker='SUPN').query('d <= "2026-11-02"')]) if I is not None else H                       # SUPN was another company before it took over Indivior (INDV) on 2026-11-02
    H['i'] = H.ticker.map(tk); H['t'] = H.d.map(di); H = H[H.i.notna() & (H.t >= b)]; t, i = H.t.values.astype(int), H.i.values.astype(int); ro, rc = M['o'][t, i] / H.ho.values, M['c'][t, i] / H.hc.values; f = np.where((np.abs(ro - 1) > .02) & (np.abs(rc - 1) > .02) & (np.abs(ro / rc - 1) < .02), ro, 1.); off = (np.abs(ro / f - 1) > .05) & (np.abs(rc / f - 1) > .05); has = np.isfinite(M['c'][t, i]); log['hourly rows'] = len(H); log['rescaled for a spin-off'] = pd.Series(H.ticker.values[f != 1]).value_counts().to_dict(); log['other price basis, clocks set to nan'] = pd.Series(H.ticker.values[off & has]).value_counts().to_dict(); ok = has & ~off; H, t, i, f = H[ok], t[ok], i[ok], f[ok]
    G = lambda k: H[k].values.astype(float) * f; nn = lambda *a: next_(a); half = H.d.isin(HALF).values; o = M['o'][t, i]; o = np.where(np.isfinite(o), o, G('ho')); M['o'][t, i] = o; p1030 = nn(G('o1030'), G('c1030'), o); w12 = nn(G('w1230'), G('o1130'), p1030)
    for k, x in dict(pre_c=G('pre_c'), post_c=G('post_c'), p0935=o, p1030=p1030, p1000=(o + p1030) / 2, p1200=np.where(half, nn(G('w1200'), G('o1130'), p1030), nn(G('c1230'), G('o1230'), p1030)), p1530=np.where(half, w12, nn(G('o1530'), G('c1530')))).items(): M[k][t, i] = x
    M['p1550'][b:] = M['p1530'][b:]; src[t, i] = np.where(half, np.where(np.isfinite(H.w1230.values.astype(float)), 2, 3), 1)
    for k in M5: m5[k][t, i] = G(f'm5_{k}')
    z = np.isfinite(M['c'][b:]) & ~np.isfinite(M['p0935'][b:]); M['p0935'][b:][z] = M['o'][b:][z]                      # the opening print is known even without intraday bars
    # ---- derived keys (same formulas as lib.py / 05_screen.py): changed columns, and the three new days of all
    C = M['c']; ff = pd.DataFrame(C).ffill().values; pc = np.vstack([np.full(n, np.nan), ff[:-1]]); pc[0] = M['pc'][0]; tr = np.fmax(M['h'], pc) - np.fmin(M['l'], pc); atr = pd.DataFrame(tr).rolling(20, min_periods=10).mean().values; adv = np.nan_to_num(pd.DataFrame(M['dv']).rolling(20, min_periods=15).median().values); c20 = pd.DataFrame(C).ffill(limit=5).rolling(20, min_periods=5).mean().values
    ch = np.zeros(n, bool); ch[touched] = True; nt = q.i[q.yt.isna()].astype(int).values; w = np.zeros((T, n), bool); w[T0:] = True; w[b:, nt] = True; w[25:, [int(k) for k in basis_cols(basis, dist, q)]] = True
    v = (~w) & (np.arange(T)[:, None] > 45); log['recomputed = stored (max relative difference on untouched rows)'] = {k: float(np.nanmax(np.abs(x[v] / np.where(M[k][v] == 0, np.nan, M[k][v]) - 1))) for k, x in dict(pc=pc, atr=atr, adv=adv).items()}
    sh = M['mc'][T0 - 1] / c20[T0 - 1]; mc = np.where(np.arange(T)[:, None] >= T0, sh * c20, M['mc'])
    for k, x in dict(pc=pc, atr=atr, adv=adv, mc=mc).items(): M[k] = np.where(w if k != 'mc' else np.arange(T)[:, None] >= T0, x, M[k])
    HA, MC = screen(C, M['dv'], M['adv'], meta, nt, dates, a0); chk = [(B['halal'][b - 60:b, i] == HA[i][b - 60:b]).mean() for i in nt if B['halal'][b - 60:b, i].any()]; log['own screen = stored halal flag, last 60 archive days of the vanished names'] = round(float(np.mean(chk)), 4)
    for i in nt: B['halal'][b:, i] = HA[i][b:] & np.isfinite(C[b:, i]); M['mc'][b:, i] = MC[i][b:]
    B['halal'][T0:] |= B['halal'][T0 - 1] & np.isfinite(C[T0:]); wr = [i for i, t_ in enumerate(meta.ticker) if t_ in WRONG]; B['halal'][:, wr] = False; bizc = (B['liq'] | B['halal']).any(0) | np.array([bool(HA[i].any()) if i in HA else False for i in range(n)])
    liq = (M['adv'] >= 1e6) & (M['raw_c'] >= 2) & np.isfinite(C); W_ = np.zeros((T, n), bool); W_[T0:] = True; W_[b:, nt] = True; B['liq'] = np.where(W_, liq & bizc, B['liq']); B['elig'] = np.where(W_, liq & B['halal'], B['elig']); B['elig'][:, wr] = B['liq'][:, wr] = False; M['cost'] = np.where((M['mc'] >= 10e9) & (M['adv'] >= 100e6), .0005, np.where(M['adv'] >= 20e6, .0010, .0020))
    # ---- vanished names, index series, files
    L = np.asarray(s['lastidx'])[use]; hc = np.array(s['haircut'])[use]; has = np.isfinite(C); last = T - 1 - np.argmax(has[::-1], 0); L = np.where(L >= len(d0), T + 1, L - a0); L = np.where(alive | (last >= T - 2), T + 1, np.where(last >= b - 25, last, L)); lc = ff[-1]; p60 = ff[np.maximum(last - 60, 0), np.arange(n)]; hc = np.where(L <= T, np.where(last >= b - 25, np.where(lc / p60 < .6, .3, 0.), hc), 0.); meta['last'] = dates[last]; meta['yahoo'] = pd.Series(q.yt.values, q.i.values.astype(int)).reindex(range(n)).values
    D = dict(dates=dates, meta=meta, lastidx=L, haircut=hc)
    for k in ('SPY', 'QQQ', 'SPUS'): x = s[k].iloc[a0:]; y = Yg[k].adj; e = y.reindex(NEW) / y[d0[-1]] * x.iloc[-1]; D[k] = pd.concat([x, e]).rename_axis('d').rename('adj')
    os.makedirs(P, exist_ok=True)
    for k in KEYS: np.save(f'{P}/{k}.npy', M[k])
    for k in EXTRA: np.save(f'{P}/{k}.npy', M[k].astype('f4'))
    for k in BOOL: np.save(f'{P}/{k}.npy', B[k])
    fl = M['p1550'].copy(); fl[b:] = C[b:]; np.save(f'{P}/fill1550.npy', fl); np.save(f'{P}/src.npy', np.where(np.isfinite(C), src, 9).astype('i1')); [np.save(f'{P}/m5_{k}.npy', x) for k, x in m5.items()]; pickle.dump(D, open(f'{P}/small.pkl', 'wb'))
    x = pd.read_parquet(f'{O}/insider.parquet'); x['j'] = x.j.map(pos); x = x[x.j.notna() & (x.t_known >= a0)]; x['j'] = x.j.astype('int64'); x['t_known'] -= a0; x.reset_index(drop=True).to_parquet(f'{P}/insider.parquet')
    a = pd.read_parquet(f'{S}/work/deep_filings_earnings_new/ann.parquet'); e = F[F.form.isin(['8-K', '8-K/A']) & F['items'].str.contains('2.02', regex=False) & ~F.accessionNumber.isin(set(a.accession_number))].copy(); et = pd.to_datetime(e.acceptanceDateTime, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None); mi = et.dt.hour * 60 + et.dt.minute; cl = np.where(et.dt.normalize().isin(HALF), 780, 960); day = et.dt.normalize(); trd = day.isin(dates); nxt = lambda z: dates[min(dates.searchsorted(z, 'right'), T - 1)]
    e = pd.DataFrame(dict(cik=e.cik.values, accession_number=e.accessionNumber.values, form=e.form.values, items=e['items'].values, filed_date=e.fd.dt.date.values, period_of_report=pd.to_datetime(e.reportDate).dt.date.values, announced_date_et=day.dt.date.values, tm=et.dt.strftime('%H:%M:%S').values, session=np.where(~trd, 'non_session', np.where(mi < 570, 'pre_market', np.where(mi < cl, 'market_hours', 'after_close'))), fts=[(z if k and m < c else nxt(z)).date() for z, k, m, c in zip(day, trd, mi, cl)], ticker=e.cik.map(dict(zip(meta.cik, meta.ticker))).values)); pd.concat([a, e], ignore_index=True).to_parquet(f'{P}/ann.parquet'); log['releases added to the calendar'] = e[['ticker', 'tm', 'announced_date_et', 'session', 'fts']].astype(str).values.tolist()
    van = pd.DataFrame(van); FF = F[F.fd >= TS('2026-03-01')]; g = FF[FF.form.str.startswith(('25-NSE', 'DEFM', 'SC 14D9', '15-12')) | (FF.form.eq('8-K') & FF['items'].str.contains('2.01|1.03|3.01', regex=True))]; ck = meta.cik.values; van['forms'] = [' '.join(f"{z.filingDate[5:]}:{z.form}{'[' + z['items'] + ']' if z.form == '8-K' else ''}" for _, z in g[g.cik == ck[i]].sort_values('fd').iterrows())[-300:] for i in van.i]; van['first_proxy_or_tender'] = [min([z.filingDate for _, z in FF[(FF.cik == ck[i]) & FF.form.str.startswith(('PREM', 'DEFM', 'SC 14D9'))].iterrows()], default='') for i in van.i]
    van['mar31'] = [ff[b - 1, i] for i in van.i]; van['last_px'] = [ff[-1, i] for i in van.i]; van['haircut'] = hc[van.i]; van['lastidx'] = L[van.i]; van['elig_days_after_mar'] = B['elig'][b:, van.i.values].sum(0); van['e5'] = van.i.map(dict(zip(q.i.astype(int), q.e5))); bk = [bool(F[(F.cik == ck[i])]['items'].str.contains('1.03', regex=False).any()) for i in van.i]; van['why'] = np.where(van.lastidx > T, 'still listed (splice repaired)', np.where(bk, 'bankruptcy (8-K item 1.03)', np.where(van.forms.str.contains('2.01', regex=False), 'acquired (8-K item 2.01 + form 25)', 'other'))); van.sort_values(['e5', 'elig_days_after_mar'], ascending=False).to_csv(f'{P}/vanished.csv', index=False)
    log['distributions above 8% (ticker, ex-date, amount, close before, open/close before, neutralised)'] = dist; log['price basis repaired or odd'] = [(a, w_, round(float(x), 4), round(float(y), 4)) for a, w_, x, y in basis if w_ != 'tail' or y > .02]; log['shape'] = (T, n, b); json.dump(log, open(f'{W}/build_log.json', 'w'), indent=1, default=str); print(json.dumps(log, indent=1, default=str)); print(van.groupby('why').agg(n=('i', 'size'), e5=('e5', 'sum'), elig_days=('elig_days_after_mar', 'sum')))
def next_(a):
    """first finite value per element"""
    o = np.array(a[0], float)
    for x in a[1:]: o = np.where(np.isfinite(o), o, x)
    return o
def basis_cols(basis, dist, q): t = {a for a, k, x, y in basis if k != 'tail'}; u = {a for a, *_, ok in dist if ok}; return q.i[q.ticker.isin(t) | q.yt.isin(u) | (q.yt.isna() & q.ticker.isin(u))].values
def check():
    """quality report: hourly prices against the minute archive (300 names, 2026-01..03), daily closes against small_oos, holes, jumps, proxies against true 5-minute prices"""
    D = {k: np.load(f'{P}/{k}.npy', mmap_mode='r') for k in KEYS + EXTRA + BOOL + ['fill1550', 'src'] + [f'm5_{k}' for k in M5]}; D.update(pickle.load(open(f'{P}/small.pkl', 'rb'))); d = D['dates']; b = d.searchsorted(CUT); T, n = D['c'].shape; q = pd.read_parquet(f'{W}/map.parquet'); m = D['meta']; s, d0, A = oos(); a0 = d0.searchsorted(START); use = np.where(np.isfinite(np.asarray(A('c')[a0:], 'f4')).any(0))[0]; bp = lambda e: f"n {len(e):6d}  median|e| {1e4 * np.median(np.abs(e)):6.1f} bp  p99 {1e4 * np.quantile(np.abs(e), .99):5.0f}  mean {1e4 * np.mean(e):+6.2f}  >1% {100 * np.mean(np.abs(e) > .01):5.2f}%"; ok = lambda x: x[np.isfinite(x)]
    print('== 1. hourly bars against the minute archive, 300 names, 2026-01-02..2026-03-31'); tk = q[q.yt.notna() & q.e5].sample(300, random_state=1); f = sorted(glob.glob(f'{W}/raw/h/h_*.parquet')); H = pd.concat([hourly([x]).reset_index() for x in f]); H = H[H.ticker.isin(tk.yt) & (H.d < CUT)]
    a = pd.concat([pd.read_parquet(f'{S}/bars/2026-{k:02d}.parquet', columns='ticker d o c pre_c pre_v v post_c p0935 p1000 p1030 p1200 p1530 p1550'.split(), filters=[('ticker', 'in', tk.ticker.tolist())]) for k in (1, 2, 3)]); a['yt'] = a.ticker.map(dict(zip(tk.ticker, tk.yt))); a['d'] = pd.to_datetime(a.d); x = a.merge(H, left_on=['yt', 'd'], right_on=['ticker', 'd'], how='left', suffixes=('', '_h')); print('   stock-days', len(x), ' no hourly bars', int(x.hc.isna().sum()), ' of them on', x.d[x.hc.isna()].dt.date.astype(str).value_counts().head(3).to_dict()); r = (x.c / x.hc).groupby(x.yt).transform('median')
    for t, u, v in (('o', x.o, x.ho), ('15:30', x.p1530, x.o1530), ('10:30', x.p1030, x.o1030), ('c (last trade, not the auction)', x.c, x.hc), ('pre_c', x.pre_c, x.pre_c_h), ('post_c', x.post_c, x.post_c_h), ('12:00 vs 12:30 (proxy)', x.p1200, x.c1230), ('10:00 vs mean(o, 10:30) (proxy)', x.p1000, (x.ho + x.o1030) / 2), ('09:35 vs o (proxy)', x.p0935, x.o * 1), ('15:50 vs 15:30 (proxy)', x.p1550, x.p1530 * 1)): e = ok((u / (v if t.split()[0] in ('09:35', '15:50') else v * r) - 1).values); print(f'   {t:34s}', bp(e))
    pc = x.sort_values(['yt', 'd']).groupby('yt').c.shift(); g = (x.pre_c / pc - 1).abs() > .05; e = ok((x.pre_c / r / x.pre_c_h - 1)[g].values); print('   pre_c on days with a pre-market move above 5%', bp(e), ' archive pre_c missing in hourly', round(float(x.pre_c_h[x.pre_c.notna()].isna().mean()), 4), ' hourly pre_c where the archive has none', round(float(x.pre_c_h[x.pre_c.isna()].notna().mean()), 4))
    print('== 2. small_fresh against small_oos'); fi = np.isfinite
    for k in ('c', 'o', 'raw_c', 'adv', 'mc', 'pre_c', 'p1550', 'elig'):
        u, v = np.asarray(D[k][:len(d0) - a0], float), np.asarray(A(k)[a0:][:, use], float); z = fi(u) & fi(v) & (v != 0) if k != 'elig' else np.ones(u.shape, bool); e = np.abs(u / np.where(v == 0, np.nan, v) - 1) if k != 'elig' else np.abs(u - v); ba = np.where(z, e > 1e-6, False); print(f'   {k:6s} rows < 2026-04: changed {int(ba[:b].sum())} in {int(ba[:b].any(0).sum())} columns {m.ticker[ba[:b].any(0)].tolist()[:14]} | rows >= 2026-04 with a value in both: changed {int(ba[b:].sum())} in {int(ba[b:].any(0).sum())} columns; new values {int((fi(u) & ~fi(v))[b:].sum())}')
    print('== 3. holes from 2026-04-01 on'); C, E = np.asarray(D['c']), np.asarray(D['elig']); al = np.arange(T)[:, None] <= np.minimum(D['lastidx'], T - 1)[None]; st = np.maximum.accumulate(fi(C), 0); h = (~fi(C) & al & st)[b:]; act = fi(C[b - 25:b]).any(0); print('   listed names without a daily price', int(h[:, act].sum()), 'stock-days of', int((al & st)[b:][:, act].sum()), ' names', m.ticker[(h & act).any(0)].tolist()[:20]); Ep = np.vstack([np.zeros((1, n), bool), E[:-1]])[b:]; big = np.vstack([np.zeros((1, n)), D['adv'][:-1]])[b:] >= 5e6
    for nm, w in (('eligible the day before', Ep), ('... and $5M a day', Ep & big)): print(f'   {nm}: {int(w.sum())} stock-days ({w.sum(1).mean():.0f} a day, {w.any(0).sum()} names); missing: ' + ' '.join(f'{k} {100 * (~fi(D[k][b:]))[w].mean():.2f}%' for k in ('c', 'o', 'p0935', 'p1000', 'p1030', 'p1200', 'p1530', 'p1550', 'post_c', 'pre_c')) + '  src ' + str(pd.Series(D['src'][b:][w]).value_counts().sort_index().to_dict()))
    mo = pd.Series(d[b:]).dt.strftime('%Y-%m').values; w = Ep & big; print('   share of these stock-days with a pre-market price per month', {k: round(float(fi(D['pre_c'][b:][mo == k])[w[mo == k]].mean()), 2) for k in np.unique(mo)}, ' archive 2026-01..03', round(float(fi(D['pre_c'][b - 60:b])[E[b - 61:b - 1] & (D['adv'][b - 61:b - 1] >= 5e6)].mean()), 2)); print('   eligible names per day', pd.Series(E[b:].sum(1), mo).groupby(level=0).mean().round().astype(int).to_dict())
    o, hi, lo = (np.asarray(D[k][b:]) for k in 'ohl'); x = C[b:]; z = Ep & fi(x); print('   order l <= o,c <= h broken', int(((lo > np.fmin(o, x) * 1.0005) | (hi < np.fmax(o, x) * .9995))[z].sum()), ' clock price outside [l, h] by more than 1%:', {k: int(((D[k][b:] > hi * 1.01) | (D[k][b:] < lo * .99))[z].sum()) for k in ('p1030', 'p1200', 'p1530')})
    print('== 4. proxies against the true 5-minute prices, eligible names of $5M a day, 2026-10-01..2026-12-24')
    for k, v in (('p1030', 'p1030'), ('p1530', 'p1530'), ('p0935', 'p0935'), ('p1000', 'p1000'), ('p1200', 'p1200'), ('p1550', 'p1550'), ('fill1550', 'p1550')): e = D[k][b:] / D[f'm5_{v}'][b:] - 1; print(f'   panel {k:8s} / true {v} - 1', bp(e[w & fi(e)]))
    print('== 5. largest overnight jumps (open / previous close), eligible the day before, from 2026-04-01'); g = np.log(D['o'][b:] / D['pc'][b:]); g = np.where(Ep & fi(g), np.abs(g), 0); F = pd.read_parquet(f'{W}/sec/subs.parquet'); F['et'] = pd.to_datetime(F.acceptanceDateTime, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
    for z in np.argsort(-g, None)[:45]:
        t, i = np.unravel_index(z, g.shape); t += b; k = F[(F.cik == m.cik[i]) & F.et.between(d[t - 1] + pd.Timedelta('9h'), d[t] + pd.Timedelta('10h')) & F.form.str.startswith(('8-K', '10-', '6-K', 'SC', '425', 'DEF'))]; print(f"   {m.ticker[i]:6s} {d[t].date()} pc {D['pc'][t, i]:9.3f} o {D['o'][t, i]:9.3f} ({100 * (D['o'][t, i] / D['pc'][t, i] - 1):+.0f}%) c {C[t, i]:9.3f} next c {C[min(t + 1, T - 1), i]:9.3f} pre_c {D['pre_c'][t, i]:9.3f} 10:30 {D['p1030'][t, i]:9.3f} v/20d {D['v'][t, i] / np.nanmean(D['v'][t - 20:t, i]):6.1f} raw {D['raw_c'][t - 1, i]:.2f}->{D['raw_c'][t, i]:.2f} | " + '; '.join(f"{r.et:%m-%d %H:%M} {r.form} {r['items']}" for _, r in k.iterrows())[:150])
if __name__ == '__main__': {'names': names, 'dead': dead, 'sec': sec, 'build': build, 'check': check, 'fetch': lambda: fetch(sys.argv[2])}[sys.argv[1]]()
