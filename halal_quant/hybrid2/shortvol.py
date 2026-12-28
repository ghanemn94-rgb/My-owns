"""FINRA short-sale volume and short interest as information for a long-only holder (we never sell short).   import shortvol as V; F = V.features(D); q = V.pct(D, 'rsr5')
Source   https://cdn.finra.org/equity/regsho/daily (FNSQ + FNYX + FNRA from 2009-08-03, consolidated CNMS from 2018-08-01): shares sold short and all shares reported off the exchanges in regular hours; published about 18:00 of the day.
         https://cdn.finra.org/equity/otcmarket/biweekly (all listed names, settlement dates from 2017-12-29): published about 7 sessions after settlement, used here from the evening of session LAG = 9 on. The site shows the last revised figure (R flag: 0.9% of the rows).
Panels   W/<era>_short|total|si|siadv|sit.npy for old (from 2009-08), design, oos, fresh, aligned with lab.load(era)['dates'] and its columns. The ticker of the day comes from the company's own ticker list and the continuity of the files, never from a price: 99.9% of 76,000 sampled open-era stock-days carry the right one. nineties and other eras: everything nan.
features(D)   dict of float32 [day, stock]; row t is known at the EVENING of t, so it may be used from the pre-market of t+1 on: for a trade of day x read row x-1. NEVER for a purchase at 15:50 or at the close of t itself.
    sr1 sr5 sr20   short share of the off-exchange volume of 1 / 5 / 20 sessions         zsr1  sr1 minus its 20-session mean, in its own deviations       dsr5   5-session mean minus 60-session mean
    rsr1 rsr5      surprise of the short share given the day's own price move (60-session regression with the coefficients of t-1), 1 session / mean of 5
    off1 off20     off-exchange share of all volume (attention of private investors)     lnv   off-exchange shares NOT sold short / normal volume          cor20  correlation of short share and return      sdsr  deviation of the short share, 20 sessions
    sis dtc dsi    short interest / shares outstanding, days to cover, change of short interest over 12 sessions / shares (from 2018-01-12)
pct(D, k)     percentile 0..1 of feature k among that evening's eligible names above $10M a day (nan elsewhere): use this, the raw levels drift over the years
veto(D, p)    the one rule that survived: night-model edges p (one per row of two_ml.rows) with nan where rsr5 of the evening before stands in the top 40% of the market. night(D, **k) = s_swing.night with it
Found (results/hybrid2/short_*.csv)   everywhere: a LOW short share precedes the better next session and the better 5-20 sessions (10-25 bp in 20 sessions, strongest among six-month losers); a HIGH off-exchange share earns overnight and loses in the session. Too small to trade alone.
    night: retrained or second-stage models gain only 0-5 bp a trade on the best names, not proven; the veto above keeps the average month and lifts the double-cost month in both eras. results gap-ups: a high short share before the release goes with a better day (clear 2015-20, weak 2009-13); as a filter it only cuts trades, no gain in the average month. short interest: 2018-20 only, cannot be confirmed in a second era.
python3 shortvol.py ident | get 2009 2026 | si | build <era> | trunc <era>"""
import os, sys, io, glob, pickle, subprocess, shutil, warnings
S = '/tmp/claude-0/s/634671056335/scratchpad'; W = f'{S}/work/hyb2/short'; URL = 'https://cdn.finra.org/equity'; HERE = os.path.dirname(os.path.abspath(__file__)); LAG = 9
def calendar():
    import pandas as pd
    q = pickle.load(open(f'{W}/ident.pkl', 'rb')); d = sorted(set().union(*[set(v[0]) for v in q.values()])); return pd.DatetimeIndex([x for x in d if x >= pd.Timestamp('2009-08-03')])
def get(y0, y1):
    """raw files of a year -> raw/<year>/ (6 connections), then parse() in an isolated interpreter -> vol_<year>.parquet (d, sym, s, x, n = short, short exempt, total shares over all reporting facilities), raw files deleted"""
    for y in range(int(y0), int(y1) + 1):
        if os.path.exists(f'{W}/vol_{y}.parquet'): continue
        r = f'{W}/raw/{y}'; os.makedirs(r, exist_ok=True); L = []
        for d in calendar():
            if d.year != y: continue
            s = d.strftime('%Y%m%d'); L += [(p, s) for p in (('CNMS',) if s >= '20180801' else ('FNSQ', 'FNYX', 'FNRA', 'FNQC'))]
        for k in range(3):                                                                       # up to three rounds for what failed
            M = [(p, s) for p, s in L if not os.path.exists(f'{r}/{p}{s}.txt')]
            if k and p_missing(M, r): break
            open(f'{r}.cfg', 'w').write(''.join(f'url = "{URL}/regsho/daily/{p}shvol{s}.txt"\noutput = "{r}/{p}{s}.txt"\n' for p, s in M))
            if M: subprocess.run(['curl', '-s', '-f', '-A', 'research client', '--parallel', '--parallel-max', '6', '--retry', '3', '-K', f'{r}.cfg'], check=False)
        subprocess.run([sys.executable, '-I', os.path.abspath(__file__), 'parse', str(y)], cwd=HERE, check=True); shutil.rmtree(r); os.remove(f'{r}.cfg')
def p_missing(M, r): return not [1 for p, s in M if p in ('FNSQ', 'CNMS', 'FNYX')]
def parse(y):
    import pandas as pd, numpy as np
    r = f'{W}/raw/{y}'; out = []; bad = 0; cnt = {}
    for f in sorted(glob.glob(f'{r}/*.txt')):
        b = os.path.basename(f); p, s = b[:4], b[4:12]; txt = open(f, encoding='latin-1').read().splitlines()
        if not txt or not txt[0].startswith('Date|'): bad += 1; continue
        h = txt[0].split('|'); i = [h.index(k) if k in h else -1 for k in ('Symbol', 'ShortVolume', 'ShortExemptVolume', 'TotalVolume')]; rows = []
        for z in txt[1:]:
            q = z.split('|')
            if len(q) != len(h) or q[0] != s: continue
            try: rows.append((q[i[0]], float(q[i[1]]), float(q[i[2]]) if i[2] >= 0 else 0., float(q[i[3]])))
            except ValueError: bad += 1
        cnt[p] = cnt.get(p, 0) + bool(rows)
        if rows: x = pd.DataFrame(rows, columns=['sym', 's', 'x', 'n']); x['d'] = pd.Timestamp(s); out.append(x)
    x = pd.concat(out).groupby(['d', 'sym'], as_index=False)[['s', 'x', 'n']].sum(); x['sym'] = x.sym.astype('category'); x[['s', 'x', 'n']] = x[['s', 'x', 'n']].astype('float64'); x.to_parquet(f'{W}/vol_{y}.parquet'); print(y, 'files', cnt, 'days', x.d.nunique(), 'rows', len(x), 'bad', bad, flush=True)
def si():
    """bi-monthly short interest (all listed names from 2017-12-29 on) -> si.parquet (d = settlement date, sym, si, adv, rev)"""
    import pandas as pd
    c = calendar(); c = c[c >= '2017-12-01']; g = pd.Series(c, c).groupby([c.year, c.month]); D = sorted({x for _, q in g for x in (q[q.index.day <= 15].max(), q.max()) if x == x}); r = f'{W}/raw/si'; os.makedirs(r, exist_ok=True)
    open(f'{r}.cfg', 'w').write(''.join(f'url = "{URL}/otcmarket/biweekly/shrt{x:%Y%m%d}.csv"\noutput = "{r}/{x:%Y%m%d}.csv"\n' for x in D)); subprocess.run(['curl', '-s', '-f', '-A', 'research client', '--parallel', '--parallel-max', '4', '--retry', '3', '-K', f'{r}.cfg'], check=False)
    print('missing', [f'{x:%Y%m%d}' for x in D if not os.path.exists(f'{r}/{x:%Y%m%d}.csv')]); subprocess.run([sys.executable, '-I', os.path.abspath(__file__), 'parse_si'], cwd=HERE, check=True); shutil.rmtree(r); os.remove(f'{r}.cfg')
def parse_si():
    import pandas as pd
    out = []
    for f in sorted(glob.glob(f'{W}/raw/si/*.csv')):
        z = [l.replace('"', '').split('|') for l in open(f, encoding='latin-1').read().splitlines()]; h = z[0]; i = [h.index(k) for k in ('symbolCode', 'issueName', 'marketClassCode', 'currentShortPositionQuantity', 'averageDailyVolumeQuantity', 'revisionFlag')]; q = pd.DataFrame([[l[k] for k in i] for l in z[1:] if len(l) == len(h)], columns=['sym', 'name', 'mkt', 'si', 'adv', 'rev']); q['d'] = pd.Timestamp(os.path.basename(f)[:8]); q['si'] = pd.to_numeric(q.si, errors='coerce'); q['adv'] = pd.to_numeric(q.adv, errors='coerce'); out.append(q[q.mkt.fillna('').str.strip().ne('OTC')])
    x = pd.concat(out, ignore_index=True); x.to_parquet(f'{W}/si.parquet'); print(x.groupby('d').size().describe().to_dict(), x.mkt.value_counts().head(12).to_dict(), 'settlement dates', x.d.nunique(), 'rows', len(x), 'revised', (x.rev == 'R').sum())
def norm(s): return s.astype(str).str.lower().str.replace(r'[.\-/ ]', '', regex=True)
def claims(era, m):
    """company (cik) -> every ticker it ever had: panel/ticker_hist.parquet (2013+), tickers printed on its 8-K filings (old), the panel's own last ticker and its Yahoo ticker (fresh)"""
    import pandas as pd
    L = [m[['cik', 'ticker']]]
    if era == 'old': L.append(pd.read_parquet(f'{S}/old/ann.parquet', columns=['cik', 'ticker']).dropna().drop_duplicates())
    else: L.append(pd.read_parquet(f'{S}/panel/ticker_hist.parquet'))
    if 'yahoo' in m: L.append(m[['cik', 'yahoo']].dropna().rename(columns={'yahoo': 'ticker'}))
    x = pd.concat(L); x['cik'] = x.cik.astype('int64'); x['key'] = norm(x.ticker); return x[x.key != ''].drop_duplicates(['cik', 'key'])[['cik', 'key']]
def link(P, last, end):
    """P [day, candidate] = the candidate's symbol is in the file of the day; last = the column's last ticker, end = its last day. Walk back from `end`: stay with one symbol while it is there; when it has been absent for more than 5 sessions go to the symbol whose own history begins / ends where this one ends / begins (a change of ticker). Identity only: no price, no volume"""
    import numpy as np
    T, n = P.shape; ch = np.full(T, -1); st, en = np.zeros((T, n), 'i4'), np.zeros((T, n), 'i4')
    for k in range(n):                                                           # first and last day of the unbroken run (holes up to 5 sessions) around every day
        r = np.where(P[:, k])[0]
        if len(r): g = np.r_[True, np.diff(r) > 6]; i = np.cumsum(g) - 1; a = r[g]; b = np.r_[r[np.where(g)[0][1:] - 1], r[-1]]; st[r, k], en[r, k] = a[i], b[i]
    cur, seen, t = last, None, min(end, T - 1); miss = 0; edge = None
    while t >= 0:
        if cur >= 0 and P[t, cur]: ch[t] = cur; miss = 0; seen = t; t -= 1; continue
        miss += 1
        if miss > 5 or cur < 0 or seen is None:
            K_ = np.where(P[t])[0]
            if len(K_):
                if seen is not None: dist = np.abs(en[t, K_] - seen)
                else: x = np.where(P[:t, cur])[0] if cur >= 0 else []; dist = np.abs(st[t, K_] - x[-1]) if len(x) else st[t, K_] - 0
                cur = int(K_[np.argmin(dist)]); q = t
                while q <= end and q < T and ch[q] < 0 and P[q, cur]: ch[q] = cur; q += 1       # days already passed while waiting
                miss = 0; seen = t
        t -= 1
    return ch
def build(era):
    """panels [day, column] aligned with lab.load(era): <era>_short / _total (raw shares), _si / _siadv / _sit (last short interest known at the evening of the row, FINRA's average daily volume, settlement row)"""
    import numpy as np, pandas as pd
    d, m = pickle.load(open(f'{W}/ident.pkl', 'rb'))[era]; T, N = len(d), len(m); end = d.searchsorted(pd.to_datetime(m['last']), 'right') - 1 if 'last' in m else np.full(N, T - 1); cl = claims(era, m); g = cl.groupby('cik').key.apply(list).to_dict(); mk = norm(m.ticker).values; need = set(cl.key); Q = []
    for y in range(max(2009, d[0].year), d[-1].year + 1):
        x = pd.read_parquet(f'{W}/vol_{y}.parquet'); sy = x.sym.cat.categories.to_series(); sy = sy[~sy.str.contains('[a-z]')]; k = norm(sy); k = k[k.isin(need)]; k = k[~k.duplicated()]; x['key'] = x.sym.map(k.to_dict()); Q.append(x[x.key.notna()][['d', 'key', 's', 'n']])
    x = pd.concat(Q, ignore_index=True); Q = None; keys = sorted(set(x.key.astype(str))); ki = {k: i for i, k in enumerate(keys)}; ti = d.get_indexer(x.d); kj = x.key.astype(str).map(ki).values; ok = ti >= 0; A = {}
    for c in ('s', 'n'): A[c] = np.full((T, len(keys)), np.nan, 'f4'); A[c][ti[ok], kj[ok]] = x[c].values[ok]
    x = None; P = np.isfinite(A['n']); sh, to = (np.full((T, N), np.nan, 'f4') for _ in range(2)); CH = np.full((T, N), -1, 'i4'); amb = 0
    for j, (c, k0) in enumerate(zip(m.cik.astype('int64'), mk)):
        C = [ki[k] for k in dict.fromkeys([k0] + g.get(c, [])) if k in ki]
        if not C: continue
        p = P[:, C]; ch = np.where(p[:, 0], 0, -1) if len(C) == 1 else link(p, 0 if k0 in ki else -1, int(end[j])); amb += int((p.sum(1) > 1).sum()); r = np.where(ch >= 0)[0]; q = np.array(C)[ch[r]]; sh[r, j] = A['s'][r, q]; to[r, j] = A['n'][r, q]; CH[r, j] = q
    np.save(f'{W}/{era}_short.npy', sh); np.save(f'{W}/{era}_total.npy', to); pickle.dump((keys, CH), open(f'{W}/{era}_link.pkl', 'wb')); has = np.isfinite(to); a = max(0, d.searchsorted(pd.Timestamp('2009-08-03'))); print(era, 'days with data', int(has.any(1).sum()), 'of', T - a, 'columns ever linked', round(has.any(0).mean(), 3), 'column-days with two candidates', amb, 'median names a day by year', {int(y): int(np.median(has[a:].sum(1)[d[a:].year == y])) for y in sorted(set(d[a:].year))}, flush=True)
    if era == 'old': return
    z = pd.read_parquet(f'{W}/si.parquet'); z = z[~z.sym.str.contains('[a-z]', na=True)]; z['key'] = norm(z.sym); z = z[z.key.isin(set(keys))].drop_duplicates(['d', 'key']); si, sa = (np.full((T, N), np.nan, 'f4') for _ in range(2)); st = np.full((T, N), -1, 'i4')
    for x_, q in z.groupby('d'):
        r = d.searchsorted(x_, 'right') - 1
        if x_ < d[0] or r + LAG >= T: continue
        V = np.full((2, len(keys)), np.nan); kk = q.key.map(ki).values; V[0, kk], V[1, kk] = q.si.values, q.adv.values; j = np.where(CH[r] >= 0)[0]; e = min(T, r + LAG + 16); si[r + LAG:e, j] = V[0, CH[r, j]]; sa[r + LAG:e, j] = V[1, CH[r, j]]; st[r + LAG:e, j] = r
    for n, a in (('si', si), ('siadv', sa), ('sit', st)): np.save(f'{W}/{era}_{n}.npy', a)
    h = np.isfinite(si); print(era, 'short interest: rows', int(h.any(1).sum()), 'median names', int(np.median(h.sum(1)[h.any(1)])) if h.any() else 0, 'share of the linked names', round(float(h.sum() / has[h.any(1)].sum()), 3), flush=True)
def ident():
    """dates and tickers of every panel (HYBRID_BUILD=1 only for this step: no price or return of a locked era is read)"""
    c = f"import sys; sys.path[:0] = ['{HERE}']; import lab as B, pickle; o = {{}}\nfor e in ('old', 'design', 'oos', 'fresh'): D = B.load(e); o[e] = (D['dates'], D['meta'])\npickle.dump(o, open('{W}/ident.pkl', 'wb'))"; os.makedirs(W, exist_ok=True); subprocess.run([sys.executable, '-W', 'ignore', '-c', c], env={**os.environ, 'HYBRID_BUILD': '1'}, check=True)
# ------------------------------------------------ features
FEAT = 'sr1 sr5 sr20 zsr1 dsr5 rsr1 rsr5 off1 off20 lnv cor20 sdsr sis dtc dsi'.split(); NIGHT = 'rsr5 sr5 sr1 off1 off20 cor20'.split(); GAP = 'sr20 sr5'.split(); SHORTINT = 'sis dtc dsi'.split()
def panels(D):
    import numpy as np
    if '_sv' in D: return D['_sv']
    T, N = D['c'].shape; e = D['era'].replace('mirror_', ''); r = {}
    for k in ('short', 'total', 'si', 'siadv', 'sit'): f = f'{W}/{e}_{k}.npy'; r[k] = np.asarray(np.load(f, mmap_mode='r')[:T]) if os.path.exists(f) else None; assert r[k] is None or r[k].shape == (T, N), (e, k, r[k].shape, (T, N))
    return r
def features(D):
    import numpy as np, pandas as pd, warnings
    if '_svf' in D: return D['_svf']
    f4 = 'f4'; T, N = D['c'].shape; P = panels(D); nan = np.full((T, N), np.nan, f4); F = {k: nan for k in FEAT}
    if P['total'] is None: D['_svf'] = F; return F
    lag = lambda x, n=1: np.vstack([np.full((n, N), np.nan, f4), x[:-n]])
    def roll(x, n, how='mean', mp=None): return getattr(pd.DataFrame(x).rolling(n, min_periods=mp or max(2, int(n * .6))), how)().values.astype(f4)
    with warnings.catch_warnings(), np.errstate(all='ignore'):
        warnings.simplefilter('ignore'); A = lambda k: np.asarray(D[k], f4); c, rc, pc = A('c'), A('raw_c'), A('pc'); rv = A('v') * c / rc; s, n = P['short'], P['total']; q = n / rv; ok = (q > .01) & (q < 1.2) & (n >= 1000)                          # an impossible share of the day's volume = wrong ticker
        s, n, q = (np.where(ok, x, np.nan).astype(f4) for x in (s, n, q)); sr = s / n; r1 = c / pc - 1; rz = np.clip(r1 / roll(np.log1p(np.clip(r1, -.6, 1.5)), 20, 'std', 10), -4, 4); m20, sd, m60 = roll(sr, 20), roll(sr, 20, 'std'), roll(sr, 60, 'mean', 30)
        F.update(sr1=sr, sr5=roll(s, 5, 'sum') / roll(n, 5, 'sum'), sr20=roll(s, 20, 'sum') / roll(n, 20, 'sum'), zsr1=(sr - lag(m20)) / lag(sd), dsr5=roll(sr, 5) - m60, off1=q, off20=roll(q, 20), lnv=(n - s) / roll(rv, 60, 'mean', 30), sdsr=sd, cor20=(roll(sr * rz, 20) - m20 * roll(rz, 20)) / (sd * roll(rz, 20, 'std')))
        mx = roll(rz, 60, 'mean', 30); b = (roll(sr * rz, 60, 'mean', 30) - mx * m60) / roll(rz, 60, 'var', 30); F['rsr1'] = (sr - lag(m60) - lag(b) * (rz - lag(mx))) / lag(roll(sr, 60, 'std', 30)); F['rsr5'] = roll(F['rsr1'], 5)
        if P['si'] is not None: si, st = P['si'], P['sit']; so = A('mc') / rc; sh = np.where(st >= 0, so[np.maximum(st, 0), np.arange(N)[None]], np.nan); F['sis'] = (si / sh).astype(f4); F['dtc'] = si / P['siadv']; F['dsi'] = ((si - lag(si, 12)) / sh).astype(f4)
        for k in F: F[k] = np.where(np.isfinite(F[k]), F[k], np.nan).astype(f4)
    D['_svf'] = F; return F
def pct(D, k, lo=1e7):
    import numpy as np
    key = f'_svp_{k}_{lo:.0f}'
    if key not in D:
        x = features(D)[k]; E = np.asarray(D['elig']) & (np.asarray(D['adv']) >= lo) & np.isfinite(x); o = np.full(x.shape, np.nan, 'f4')
        for t in np.where(E.sum(1) >= 50)[0]: j = np.where(E[t])[0]; o[t, j] = (np.argsort(np.argsort(x[t, j], kind='stable'), kind='stable') + .5) / len(j)
        D[key] = o
    return D[key]
def veto(D, p, hi=.6, k='rsr5'):
    """row (s, j) of the night model = decision at 15:50 of s+1: the percentile of the evening of s is public since 18:00 of s. Unknown = allowed"""
    import numpy as np, sleeves as Z
    R = Z.M.rows(D['era'], D); x = pct(D, k)[R['t'], R['j']]; return np.where(np.isfinite(x) & (x >= hi), np.nan, p)
def night(D, hi=.6, feat='rsr5', **kw):
    """s_swing.night with the veto; same options (K=1, breadth=None is the version of the primary hybrid, the default is the careful one)"""
    import sleeves as Z, s_swing as Q; o = Z.M.edge; q = veto(D, o(D), hi, feat); Z.M.edge = lambda D_, *a, **b: q
    try: return Q.night(D, **kw)
    finally: Z.M.edge = o
def trunc(era='design'):
    """everything after a day (prices, volumes, FINRA files, screens) is scrambled: features, percentiles and trades up to the next day's purchase must not move"""
    import numpy as np, pandas as pd; sys.path[:0] = [HERE]; import lab as B, sleeves as Z; D = B.load(era); g = np.random.default_rng(1); F = features(D); n0 = {c: night(D, K=c, breadth=None if c == 1 else .5) for c in (1, 2)}; p = Z.M.edge(D)
    for day in dict(old=('2010-06-15', '2012-03-06'), design=('2016-06-15', '2018-10-10', '2020-03-20'))[era]:
        t0 = int(D['dates'].searchsorted(pd.Timestamp(day))); C = {k: v for k, v in D.items() if k[0] != '_'}; h = lambda z: z[t0 + 1:].shape
        for k in 'c v raw_c pc adv mc o p1550'.split(): z = np.array(D[k], 'f8'); z[t0 + 1:] *= np.exp(g.normal(0, .2, h(z))); C[k] = z
        for k in ('elig',): z = np.array(D[k]); z[t0 + 1:] = g.random(h(z)) < .4; C[k] = z
        P = {k: None if v is None else np.array(v) for k, v in panels(D).items()}
        for k in ('short', 'total', 'si', 'siadv'):
            if P[k] is not None: P[k][t0 + 1:] *= np.exp(g.normal(0, .3, h(P[k]))).astype('f4')
        C['_sv'] = P; G_ = features(C); assert all(np.array_equal(F[k][:t0 + 1], G_[k][:t0 + 1], equal_nan=True) for k in F), day; assert not np.array_equal(F['sr1'][t0 + 1:], G_['sr1'][t0 + 1:], equal_nan=True); assert np.array_equal(pct(D, 'rsr5')[:t0 + 1], pct(C, 'rsr5')[:t0 + 1], equal_nan=True)
        R = Z.M.rows(era, D); a, b = veto(D, p), veto(C, p); m = R['t'] <= t0; assert np.array_equal(a[m], b[m], equal_nan=True) and (np.isfinite(a) != np.isfinite(b))[~m].any(); print(era, day, 'features', len(F), 'percentiles and veto of', int(m.sum()), 'rows up to the decision unchanged; decisions of', D['dates'][t0 + 1].date(), 'use row', day, flush=True)
        for c in (1, 2):                                                                    # trades bought at 15:50 / the close of t0+1 use row t0 of these data and the clock prices of t0+1
            K_ = {**C, **{k: D[k] for k in 'o c p1550 adv'.split()}, 'elig': D['elig']}; y = night(K_, K=c, breadth=None if c == 1 else .5); u, w = [x[x.t_in <= t0 + 1][['t_in', 'j', 'w', 'px_in']].astype(float).values for x in (n0[c], y)]; assert u.shape == w.shape and np.allclose(u, w), (day, c); print('   K', c, len(u), 'purchases unchanged')
if __name__ == '__main__' and sys.argv[1:]: globals()[sys.argv[1]](*sys.argv[2:])
