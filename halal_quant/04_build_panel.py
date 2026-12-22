"""Join raw daily bars + SEC filings into point-in-time matrices (dates x companies), split-adjusted, keyed by SEC CIK (survives renames; keeps delisted).
usage: 04_build_panel.py ROOT CT_JSON OUTDIR [END yyyy-mm-dd]   (END truncates bars, filings and splits: used to build the design-only panel)
"""
import os, sys, glob, json, re, duckdb, numpy as np, pandas as pd
ROOT, CT, OUT = sys.argv[1:4]; END = pd.Timestamp(sys.argv[4] if len(sys.argv) > 4 else '2026-12-21')
os.makedirs(OUT, exist_ok=True)
norm = lambda s: s.str.lower().str.replace(r'[.\-/]', '', regex=True)
LAST_ARCHIVE = pd.Timestamp('2026-03-31')

# ---------- filings ----------
sub = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f'{ROOT}/sec/sub_*.parquet'))], ignore_index=True)
sub['filed'] = pd.to_datetime(sub.filed); sub['accepted'] = pd.to_datetime(sub.accepted); sub['cik'] = sub.cik.astype(int)
sub['key'] = norm(sub.instance.str.extract(r'^([A-Za-z]+[A-Za-z0-9.]*?)[-_]')[0].fillna(''))
sub = sub[sub.accepted <= END + pd.Timedelta('1D')].sort_values('accepted').drop_duplicates('adsh')
dom = sub[sub.form.isin(['10-K', '10-Q', '10-K/A', '10-Q/A', '10-KT', '10-QT'])]           # US domestic filers only (excludes 20-F/40-F foreign issuers)
print('filings', len(sub), 'domestic companies', dom.cik.nunique())

# ---------- ticker(date) -> cik ----------
con = duckdb.connect(); con.execute("set threads=3; set memory_limit='5GB'; set preserve_insertion_order=false")
files = [f for f in sorted(glob.glob(f'{ROOT}/bars/*.parquet')) if os.path.basename(f)[:7] <= str(END)[:7]]
tk = con.execute(f"select ticker, min(d) d0, max(d) d1, sum(dv) dv from read_parquet({files}) where ticker not like '%.WI' and ticker not like '%.T' group by 1").df()
tk['key'] = norm(tk.ticker)
cur = pd.DataFrame(json.load(open(CT)).values()); cur['key'] = norm(cur.ticker)
fil = dom[['key', 'cik', 'filed']].sort_values('filed').copy(); traded = set(tk.key)
fil['key'] = fil.key.where(fil.key.isin(traded))                                                       # iXBRL-era file names often drop the ticker prefix ...
gk = fil.groupby('cik').key; fil['key'] = gk.ffill(); fil['key'] = fil.groupby('cik').key.bfill()         # ... so carry the company's last known ticker (then its next, then the SEC's current map)
fil['key'] = fil.key.fillna(fil.cik.map(cur.drop_duplicates('cik_str').set_index('cik_str').key)); fil = fil.dropna(subset=['key'])
curp = set(zip(cur.key, cur.cik_str)); ext = fil[['cik', 'filed']].merge(cur[['cik_str', 'key']], left_on='cik', right_on='cik_str')                    # current ticker is also a claim from the first filing after the company's last prefix-ticker claim
lastk = fil.sort_values('filed').groupby('cik').key.last(); ext = ext[(ext.key != ext.cik.map(lastk)) & (ext.filed >= END - pd.Timedelta('400D'))]; fil = pd.concat([fil, ext[['key', 'cik', 'filed']]])
cl = fil.groupby(['key', 'cik']).filed.agg(['min', 'max', 'size']).reset_index(); cl['cur'] = [(k, c) in curp for k, c in zip(cl.key, cl.cik)]; drop = []
# shared prefix -> owner = company the SEC lists under that ticker today; else a company that did not itself trade under another ticker at the time; else the larger balance sheet (a shell once using the prefix must not own a listed company's prices)
con.register('ad', dom[['adsh', 'cik']]); ast = con.execute(f"select cik, median(value) a from read_parquet({sorted(glob.glob(f'{ROOT}/sec/num_*.parquet'))}) join ad using(adsh) where tag='Assets' and qtrs=0 group by 1").df().set_index('cik').a; cl['assets'] = cl.cik.map(ast).fillna(0)
ct1 = cur.drop_duplicates('cik_str').set_index('cik_str').key; tk0 = tk.groupby('key').agg(d0=('d0', 'min'), d1=('d1', 'max')); tk0 = tk0.apply(pd.to_datetime); own2 = cl.cik.map(ct1); cl['own'] = ~((own2 != cl.key) & own2.isin(tk0.index) & (own2.map(tk0.d0) <= cl['min'] + pd.Timedelta('90D')) & (own2.map(tk0.d1) >= cl['max'] - pd.Timedelta('90D')))
for k, g in cl[cl.key.duplicated(keep=False)].groupby('key'):                                            # several filers share a prefix (e.g. a subsidiary): one owner at a time
    g = g.sort_values(['cur', 'own', 'assets'], ascending=False).reset_index(drop=True)
    for i in range(1, len(g)):
        for q in range(i): drop.append((k, g.cik[i], g['min'][q] - pd.Timedelta('60D'), g['max'][q] + pd.Timedelta('60D')))
dr = pd.DataFrame(drop, columns=['key', 'cik', 'lo', 'hi']); mm = fil.reset_index(drop=True).reset_index().merge(dr, on=['key', 'cik']); fil = fil.reset_index(drop=True).drop(mm['index'][(mm.filed >= mm.lo) & (mm.filed <= mm.hi)].unique())
fil = fil[fil.key.isin(set(tk.key))].sort_values('filed')
days = pd.DataFrame({'d': pd.to_datetime(con.execute(f"select distinct d from read_parquet({files}) where ticker in ('SPY','AAPL','MSFT') order by 1").df().d)})
rows = []
for key, g in fil.groupby('key', sort=False):
    g = g.drop_duplicates('filed'); f = pd.merge_asof(days, g[['filed', 'cik']], left_on='d', right_on='filed', direction='forward', tolerance=pd.Timedelta('130D'))
    b = pd.merge_asof(days, g[['filed', 'cik']], left_on='d', right_on='filed', direction='backward', tolerance=pd.Timedelta('200D'))
    c = f.cik.fillna(b.cik); ok = c.notna()
    if ok.any(): rows.append(pd.DataFrame({'key': key, 'd': days.d[ok], 'cik': c[ok].astype(int)}))
kmap = pd.concat(rows, ignore_index=True); rows = None; print('key-days', len(kmap), 'ciks', kmap.cik.nunique())

FC = ['o','h','l','c','v','dv','pre_c','pre_v','post_c','p0935','p1000','p1030','p1550','orh5','orl5','orv5','orh30','orl30','orv30','orb5_e','orb5_x','orb30_e','orb30_x']
FCOL = ', '.join(f'x.{c}::float {c}' for c in FC)
# ---------- bars -> long, one primary line per company/day ----------
con.register('kmap', kmap); con.register('tk', tk[['ticker', 'key']])
con.execute(f"""create table x as select m.cik, k.key, b.ticker, b.d, {', '.join('b.'+c for c in FC)} from read_parquet({files}) b join tk k using(ticker) join kmap m on m.key=k.key and m.d=b.d""")
con.execute("""create table liq as select cik from (select cik, key, d, median(dv) over (partition by cik,key order by d rows 19 preceding) m from x) group by 1 having max(m)>=5e6""")
con.execute("create table pr as select cik,key,row_number() over(partition by cik order by sum(dv) desc) rk from x group by 1,2")
L = con.execute(f"select x.cik, x.key, x.ticker, x.d, {FCOL}, pr.rk from x join liq using(cik) join pr using(cik,key) qualify row_number() over(partition by x.cik,x.key,x.d order by x.dv desc)=1 order by cik,d,rk").df(); L['d'] = pd.to_datetime(L.d); con.close(); del kmap
# stick to one listing per company while it trades (switch only after it has been silent for >5 sessions); prevents flipping between share lines
dup = L.duplicated(['cik', 'd'], keep=False) | L.cik.isin(L.groupby('cik').rk.nunique()[lambda q: q > 1].index); keep = np.ones(len(L), bool); dpos = {d: i for i, d in enumerate(days.d)}
for cik, g in L[dup][['cik', 'd', 'rk']].groupby('cik'):
    ix, t, rk = g.index.values, g.d.map(dpos).values, g.rk.values; cur_, lastt, i = None, -99, 0
    lastseen = {}; 
    while i < len(ix):
        e = i
        while e < len(ix) and t[e] == t[i]: e += 1
        r = list(rk[i:e]); pick = None
        if cur_ in r: pick = cur_
        elif cur_ is None or t[i] - lastt > 5 or not (rk[e:] == cur_).any(): pick = min(r)
        for q in range(i, e): keep[ix[q]] = rk[q] == pick
        if pick is not None: cur_, lastt = pick, t[i]
        i = e
L = L[keep].drop(columns='rk').reset_index(drop=True); assert not L.duplicated(['cik', 'd']).any()
fl = [c for c in L.columns if L[c].dtype.kind == 'f']; L[fl] = L[fl].astype('float32'); L['key'] = L.key.astype('category'); L['ticker'] = L.ticker.astype('category')
print('long rows', len(L), 'companies', L.cik.nunique(), L.d.min(), L.d.max())

# ---------- facts ----------
con = duckdb.connect(); con.execute("set threads=2; set memory_limit='3GB'; set preserve_insertion_order=false")
con.register('dm', dom[dom.cik.isin(set(L.cik))][['adsh', 'cik', 'accepted', 'form', 'period']])
con.execute(f"""copy (select n.adsh, n.tag, n.qtrs, n.uom, n.value, m.cik, m.accepted, m.form, strptime(n.ddate,'%Y%m%d') ddate, strptime(m.period,'%Y%m%d') period
  from read_parquet({sorted(glob.glob(f'{ROOT}/sec/num_*.parquet'))}) n join dm m using(adsh) where n.ddate=m.period) to '{OUT}/facts.parquet' (format parquet)""")
num = con.execute(f"select * from '{OUT}/facts.parquet' where uom='shares' and value>0 and tag like 'WeightedAverage%'").df(); con.close()
sh = num[num.tag.isin(['WeightedAverageNumberOfDilutedSharesOutstanding', 'WeightedAverageNumberOfSharesOutstandingBasic', 'WeightedAverageNumberOfShareOutstandingBasicAndDiluted']) & (num.ddate == num.period) & (num.uom == 'shares') & (num.value > 0)]
sh = sh.assign(pri=sh.tag.map({'WeightedAverageNumberOfDilutedSharesOutstanding': 0}).fillna(1)).sort_values(['cik', 'accepted', 'pri', 'qtrs']).drop_duplicates(['cik', 'adsh'])[['cik', 'accepted', 'period', 'value']]

# ---------- splits ----------
ys = pd.read_parquet(f'{ROOT}/yh/yahoo_splits.parquet'); ys = ys[ys.d <= END]; ys['key'] = norm(ys.ticker); ys = ys.merge(cur[['key', 'cik_str']].drop_duplicates('key'), on='key').rename(columns={'cik_str': 'cik'})
yk = pd.read_parquet(f'{ROOT}/yh/yahoo_px.parquet'); yk['key'] = norm(yk.ticker); yk = yk.merge(cur[['key', 'cik_str']].drop_duplicates('key'), on='key').rename(columns={'cik_str': 'cik'})
in_yahoo = set(yk.cik)
L['pc'] = L.groupby('cik').c.shift(); L['kc'] = L.key.cat.codes; L['pkey'] = L.groupby('cik').kc.shift(); L['gap'] = L.o / L.pc
applied, nv = [], []; G = {k: v for k, v in L[['cik', 'd', 'gap']].groupby('cik')}
for cik, g in ys[ys.cik.isin(set(L.cik))].drop_duplicates(['cik', 'd']).groupby('cik'):
    p = G[cik]
    for d, r in zip(g.d, g.ratio):
        w = p[(p.d >= d - pd.Timedelta('5D')) & (p.d <= d + pd.Timedelta('5D'))].dropna()
        if not len(w): continue
        e = np.abs(np.log(w.gap * r)); j = e.idxmin()
        if abs(np.log(r)) > 0.35:
            if e[j] < max(0.30, 0.25 * abs(np.log(r))): applied.append((cik, w.d[j], r, 'yahoo'))
            else: nv.append((cik, d, r))
        else:
            k = w[w.d >= d]; applied.append((cik, k.d.iloc[0] if len(k) else w.d.iloc[-1], r, 'yahoo'))
# special distributions / spin-offs worth >8% of price on names Yahoo covers: treat the value received as neutral instead of booking a fake loss
# (primary share line only, because preferred-stock dividends must not count; and the price must really have dropped by about that much)
lk = L.groupby('cik').key.last().astype(str)
q = yk[(yk.d <= min(END, LAST_ARCHIVE)) & (yk.c > 0) & yk.cik.isin(set(L.cik))]; q = q[q.key == q.cik.map(lk)].sort_values(['ticker', 'd']).copy()
q['f'] = q.adj / q.c; q['s'] = q.f / q.groupby('ticker').f.shift(); q = q[(q.s > 1.08) & (q.s < 20)]; have = {(a[0], a[1]) for a in applied}
for cik, d, r in q.drop_duplicates(['cik', 'd'])[['cik', 'd', 's']].itertuples(index=False):
    w = G[cik].gap[G[cik].d == d].dropna()
    if (cik, d) not in have and len(w) and abs(np.log(w.iloc[0] * r)) < 0.25: applied.append((cik, d, float(r), 'distribution'))
RAT = [1.5, 2, 3, 4, 5, 6, 7, 8, 10, 15, 20, 25, 30] + [1 / x for x in (2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50)]
cand = L[(~L.cik.isin(in_yahoo)) & ((L.gap < 0.70) | (L.gap > 1.8))][['cik', 'd', 'gap']]; shg = {k: v for k, v in sh.groupby('cik')}
for cik, d, gap in cand.itertuples(index=False):
    r = min(RAT, key=lambda x: abs(np.log(gap * x)))
    if abs(np.log(gap * r)) > 0.12 or cik not in shg: continue
    s = shg[cik]; a = s[s.accepted <= d]; b = s[s.accepted > d]       # filings made before the split still show old share counts
    if len(a) and len(b):
        q = b.value.iloc[min(1, len(b) - 1)] / a.value.iloc[-1]
        if abs(np.log(q / r)) < 0.25: applied.append((cik, d, r, 'inferred'))
# corporate actions that cannot be confirmed from share counts (reverse split + merger, spin-offs, special dividends): overnight return set to zero (value received elsewhere = neutral)
NEUTRAL = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'corporate_actions.json')))
for t, ds in NEUTRAL:
    q = L[(L.ticker == t) & (L.d == pd.Timestamp(ds))]
    for cik, d, gap in q[['cik', 'd', 'gap']].dropna().itertuples(index=False): applied = [a for a in applied if not (a[0] == cik and abs((a[1] - d).days) <= 5)] + [(cik, d, 1 / gap, 'neutral')]
sp = pd.DataFrame(applied, columns=['cik', 'd', 'ratio', 'src']).drop_duplicates(['cik', 'd']); print('splits', sp.src.value_counts().to_dict(), 'yahoo splits not visible in raw (thin/untraded then, not applied):', len(nv))
L = L.merge(sp[['cik', 'd', 'ratio']], on=['cik', 'd'], how='left'); L['ratio'] = L.ratio.fillna(1.0)
L['cum'] = L.groupby('cik').ratio.cumprod(); L['F'] = L.groupby('cik').cum.transform('last') / L.cum       # raw price / F = split-adjusted price
late = ys[(ys.d > LAST_ARCHIVE) & ys.cik.isin(set(L.cik))].drop_duplicates(['cik', 'd']); lp = late.groupby('cik').ratio.prod(); L['F'] *= L.cik.map(lp).fillna(1.0); print('companies with splits after the archive end', len(lp))      # Yahoo tail is quoted in today's shares
sp.to_parquet(f'{OUT}/splits.parquet')
PX = ['o','h','l','c','pre_c','post_c','p0935','p1000','p1030','p1550','orh5','orl5','orh30','orl30','orb5_e','orb5_x','orb30_e','orb30_x']
L['raw_c'] = L.c
yb = yk[yk.d <= min(END, LAST_ARCHIVE)][['cik', 'key', 'd', 'o', 'h', 'l', 'c']]; own = L.groupby('cik').key.last().astype(str); yb = yb[yb.key == yb.cik.map(own)].drop_duplicates(['cik', 'd']).drop(columns='key').rename(columns={k: k + '_y' for k in 'ohlc'})
yb = L[['cik', 'd', 'c', 'F']].merge(yb, on=['cik', 'd'], how='left'); assert len(yb) == len(L); rr = (yb.c / yb.F / yb.c_y); md = rr.groupby(yb.cik).transform(lambda x: x.rolling(21, center=True, min_periods=5).median()); bad_p = ((rr / md - 1).abs() > .04).values & (yb.c_y > 0).values
for k in 'ohlc': L.loc[bad_p, k] = (yb[k + '_y'] * md * yb.F).values[bad_p].astype('float32')
print('bad prints repaired from Yahoo', int(bad_p.sum()), 'of', len(L)); del yb, rr, md
for c in PX: L[c] = (L[c] / L.F).astype('float32')
for c in ['v', 'pre_v', 'orv5', 'orv30']: L[c] = (L[c] * L.F).astype('float32')
# residual suspicious jumps
z = L.assign(g2=L.o / L.groupby('cik').c.shift()); z = z[((z.g2 > 1.9) | (z.g2 < 0.45)) & (z.dv > 5e6)]
z[['cik', 'ticker', 'd', 'g2']].to_csv(f'{OUT}/residual_jumps.csv', index=False); print('residual overnight jumps', len(z))
kc = L[(L.kc != L.pkey) & L.pkey.notna()]; kc = kc.assign(g=kc.o * 1.0 / L.groupby('cik').c.shift().loc[kc.index]); bad = kc[(kc.g < .7) | (kc.g > 1.4)]
print('ticker changes', len(kc), 'discontinuous', len(bad)); bad[['cik', 'key', 'd', 'g']].to_csv(f'{OUT}/key_breaks.csv', index=False)

# ---------- new security id at any discontinuous listing change or >30-day silence: no phantom returns ----------
br = pd.Series(False, L.index); br.loc[bad.index] = True; br |= (L.d - L.groupby('cik').d.shift()) > pd.Timedelta('30D'); L['sid'] = L.cik.astype('int64') * 1000 + br.groupby(L.cik).cumsum().astype('int64'); del G, shg, num, cand
m20 = L.groupby('sid').dv.transform(lambda x: x.rolling(20, min_periods=15).median()); okS = set(L.sid[m20 >= 5e6]); L = L[L.sid.isin(okS)].drop(columns=['kc', 'pkey', 'cum', 'ratio', 'pc', 'gap']).copy(); del m20
print('securities', L.sid.nunique(), 'from companies', L.cik.nunique())

# ---------- extend past archive end with Yahoo (split-adjusted to today, same basis) ----------
pk = L.sort_values('d').groupby('cik').key.last().astype(str); live = L[L.d >= L.d.max() - pd.Timedelta('7D')].groupby('cik').key.last().astype(str); after = set(yk.cik[yk.d > LAST_ARCHIVE].unique()); inL = set(L.cik.unique()); alt = {k: c for c, k in live.items() if c not in after}
yk = yk[yk.d > LAST_ARCHIVE].copy(); mv = yk.key.isin(alt) & ~yk.cik.isin(inL); yk.loc[mv, 'cik'] = yk.key[mv].map(alt).astype('int64'); print('tail re-linked by ticker after a change of SEC id:', yk.key[mv].nunique())
Y = yk[(yk.d <= END) & (yk.d > LAST_ARCHIVE) & yk.cik.isin(set(L.cik))].copy()
Y['pri'] = (Y.key == Y.cik.map(pk)).astype(int); Y = Y.sort_values(['cik', 'd', 'pri']).drop_duplicates(['cik', 'd'], keep='last')
chk = None
tailL = L[L.d >= L.d.max() - pd.Timedelta('7D')].sort_values('d'); lastc = tailL.groupby('cik').c.last(); lastsid = tailL.groupby('cik').sid.last(); y0 = Y.sort_values('d').groupby('cik').o.first()
chk = np.log(y0 / lastc).dropna(); badk = set(chk[chk.abs() > .35].index); print('yahoo splice rows', len(Y), 'ok', (chk.abs() <= .35).sum(), 'rejected', len(badk))
Y = Y[~Y.cik.isin(badk) & Y.cik.isin(set(lastc.index))]; Y['dv'] = Y.v * (Y.h + Y.l + Y.c) / 3; Y['raw_c'] = Y.c; Y['F'] = 1.0
late = late[late.cik.isin(set(Y.cik))]
for cik, d, r in late[['cik', 'd', 'ratio']].itertuples(index=False): k = (Y.cik == cik) & (Y.d < d); Y.loc[k, 'F'] *= r
Y['raw_c'] = Y.c * Y.F; Y['sid'] = Y.cik.map(lastsid)

# ---------- matrices ----------
dates = pd.DatetimeIndex(sorted(set(L.d) | set(Y[Y.d.isin(Y.d.value_counts()[lambda s: s > 500].index)].d))); ciks = np.array(sorted(L.sid.unique()))
di, ci = pd.Series(range(len(dates)), dates), pd.Series(range(len(ciks)), ciks)
L = L.reset_index(drop=True); A = L; ai, aj = A.d.map(di).values, A.sid.map(ci).values; Y = Y[Y.d.isin(dates)]; yi, yj = Y.d.map(di).values, Y.sid.map(ci).values
Y['F'] = Y.F.astype('float32')
for c in PX + ['v', 'dv', 'raw_c', 'pre_v', 'orv5', 'orv30', 'F']:
    m = np.full((len(dates), len(ciks)), np.nan, 'float32'); m[ai, aj] = A[c].values
    if c in Y: m[yi, yj] = Y[c].values
    np.save(f'{OUT}/px_{c}.npy', m); shape = m.shape
nm = sub.sort_values('accepted').drop_duplicates('cik', keep='last').set_index('cik').name; L['ticker'] = L.ticker.astype(str); tl = L.sort_values('d').groupby('sid').ticker.last()
cc = ciks // 1000; meta = pd.DataFrame({'sid': ciks, 'cik': cc, 'name': nm.reindex(cc).values, 'ticker': tl.reindex(ciks).values, 'first': L.groupby('sid').d.min().reindex(ciks).values, 'last': pd.concat([L[['sid','d']], Y[['sid','d']]]).groupby('sid').d.max().reindex(ciks).values, 'in_yahoo': [c in in_yahoo for c in cc]})
meta.to_parquet(f'{OUT}/meta.parquet'); pd.Series(dates).to_frame('d').to_parquet(f'{OUT}/dates.parquet')
L[['cik','ticker']].drop_duplicates().to_parquet(f'{OUT}/ticker_hist.parquet')
dom[dom.cik.isin(set(cc))][['adsh','cik','name','sic','countryba','form','period','accepted']].to_parquet(f'{OUT}/filings.parquet')
print('panel', shape, dates[0], dates[-1], 'delisted/vanished before last date:', int((meta['last'] < dates[-1] - pd.Timedelta('10D')).sum()))
