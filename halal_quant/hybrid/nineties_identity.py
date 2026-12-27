"""Company identity for nineties_panel.py: who stood behind each ticker of 1997-2002. Prices are used only to recognise a ticker change (same price, same dollars, next session), never to compute a return of a rule.
HYBRID_BUILD=1 python3 hybrid/nineties_identity.py ticks|reports|votes|yahoo|ident|sic        (in this order; reports, yahoo, sic use the network and continue where they stopped)
ticks    every ticker of ROOT/bars_90s: first and last day, highest 20-day median of dollars
reports  annual reports 1996-2003 (open EDGAR-CORPUS on Hugging Face), only the text around 'symbol' and around 'two-for-one' and the like is kept
votes    (SEC number, year, ticker) from those texts, weight 2 in the stock market section, less elsewhere
yahoo    closes and split events 1996-12..2003-01 for tickers that are listed today
ident    a company = one ticker without a gap of more than 30 sessions, joined over ticker changes: the old ticker's last day t and the new one's first day t+1 with the same SEC number (price within 12%), or the same three first letters (7%), or both > $1M a day and price within 1% (dollars within 65%) or 2% (35%). SEC number: 8-K calendar of 2003+ if the ticker lived on, else the most votes
sic      industry code, name, former names of every SEC number not known yet (data.sec.gov, 7 a second, stops at the first refusal)"""
import os, sys, json, re, glob, time, subprocess, numpy as np, pandas as pd, duckdb; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import nineties_names as NN
S = os.environ.get('HQ_ROOT', '/tmp/claude-0/s/634671056335/scratchpad'); W = os.environ.get('NINE_WORK', f'{S}/work/hyb_90s'); BARS = f'{S}/bars_90s/*.parquet'
if __name__ == '__main__' and not os.environ.get('HYBRID_BUILD'): raise SystemExit('set HYBRID_BUILD=1: this era is locked')
def db(): c = duckdb.connect(); c.execute(f"set threads=1; set memory_limit='1.5GB'; set temp_directory='{W}/spill'"); return c
def ticks(): db().execute(f"copy (select ticker, max(m) m, min(d) a, max(d) b, count(*) n, sum(dv) dv from (select ticker, d, dv, median(dv) over (partition by ticker order by d rows 19 preceding) m from '{BARS}') group by 1 order by 1) to '{W}/tick.parquet' (format parquet)")
FOR = r'(?:two|three|four|five|six|seven|eight|ten|fifteen|twenty|\d{1,3})'; SYM = re.compile('symbol', re.I); EXC = re.compile(r'(?:NYSE|Nasdaq|AMEX|NASDAQ|New York Stock Exchange|American Stock Exchange)\s*[:\-]\s*"?[A-Z]{1,5}\b'); SPL = re.compile(rf'\b{FOR}\s?[- ]\s?for\s?[- ]\s?(?:one|two|three|four|five|\d{{1,3}})\b|\b(?:100|50|25|200|33 ?1/3)\s?(?:%|percent) stock (?:dividend|split)|\b{FOR}[- ]to[- ](?:one|two|three|1|2|3)\b[^.]{{0,20}}split', re.I)
def snip(out):
    """stdin: one annual report a line -> out_sym, out_spl"""
    a, b = open(f'{W}/sym_{out}.tmp', 'w'), open(f'{W}/spl_{out}.tmp', 'w'); sq = lambda x: re.sub(r'\s+', ' ', x)
    for l in sys.stdin:
        try: j = json.loads(l)
        except Exception: continue
        y, z = [], []
        for k, s in j.items():
            if not k.startswith('section_') or not s: continue
            y += [(k[8:], sq(s[max(0, m.start() - 130):m.end() + 110])) for m in list(SYM.finditer(s))[:6]] + [(k[8:] + 'x', sq(s[max(0, m.start() - 60):m.end() + 20])) for m in list(EXC.finditer(s))[:2]]; q = [sq(s[max(0, m.start() - 220):m.end() + 220]) for m in SPL.finditer(s)] if 'for' in s else []; z += [(k[8:], x) for x in q if 'split' in x.lower() or 'stock dividend' in x.lower()][:5]
        a.write(json.dumps(dict(cik=int(j['cik']), year=int(j['year']), name=sq((j.get('section_1') or '')[:500]), sym=y[:14])) + '\n')
        if z: b.write(json.dumps(dict(cik=int(j['cik']), year=int(j['year']), x=z[:12])) + '\n')
    a.close(); b.close(); [os.replace(f'{W}/{k}_{out}.tmp', f'{W}/{k}_{out}.jsonl') for k in ('sym', 'spl')]
def reports():
    for y in range(1996, 2004):
        for p in ('train', 'validate', 'test'):
            if not os.path.exists(f'{W}/spl_{y}_{p}.jsonl'): subprocess.run(f"curl -sfL --retry 3 https://huggingface.co/datasets/eloukas/edgar-corpus/resolve/main/{y}/{p}.jsonl | python3 {os.path.abspath(__file__)} snip {y}_{p}", shell=True, check=True)
def votes():
    TK = set(pd.read_parquet(f'{W}/tick.parquet').ticker); STOP = set('NYSE AMEX NASD OTC NASDAQ BB NMS THE AND ON OF IN A I NM PR CLASS ITEM STOCK COMMON INC CORP NEW YORK TSE US AS IS PART II III IV TO OR FOR SEC BY AN AT NONE NO COMPANY MARKET NAME LTD CO EACH ALL HIGH LOW'.split()); rows = []
    for f in sorted(glob.glob(f'{W}/sym_*.jsonl')):
        for l in open(f):
            j = json.loads(l)
            for s, x in j['sym']:
                x = x.translate({0x201c: '"', 0x201d: '"', 0x2018: "'", 0x2019: "'", 0x60: "'"})
                if s.endswith('x'): q = re.findall(r'[:\-]\s*"?([A-Z]{1,5})$', x[:-20].strip()) or re.findall(r'(?:NYSE|N[Aa][Ss][Dd][Aa][Qq]|AMEX|Exchange)\s*[:\-]\s*"?([A-Z]{1,5})\b', x); w = .5
                else:
                    p = [m.end() for m in SYM.finditer(x)]; p = p[0] if len(p) == 1 else min(p, key=lambda q: abs(q - 136)); a = x[p:]; w = 2. if s == '5' else 1.; q = re.findall(r'["\']{1,2}\s?([A-Z][A-Za-z]{0,3}[A-Z]?(?:[. \-/]?[A-Z]{1,2})?)[.,;]?\s?["\']', a[:70])
                    if not q: q = re.findall(r'^s?(?:\s|:|of|is|was|for|the|on|Nasdaq|common|stock|its|[(,-])*\s*([A-Z]{1,5})\b', a[:45]); w *= .7
                for k, t in enumerate(q[:4]):
                    u = re.sub('[^A-Z]', '', t.upper())
                    if u in TK and (u not in STOP or (u in ('A', 'I', 'US', 'AS', 'IS', 'CO', 'NEW', 'LOW', 'BY', 'AT', 'NM', 'NC') and f'"{u}' in x)): rows.append((j['cik'], j['year'], u, w / (1 + k)))
    pd.DataFrame(rows, columns='cik year ticker w'.split()).groupby(['cik', 'year', 'ticker']).w.sum().reset_index().to_parquet(f'{W}/votes.parquet')
def yahoo():
    import requests; t = pd.read_parquet(f'{W}/tick.parquet'); now = set(pd.read_csv(f'{S}/dl/sym/nt.txt', sep='|').Symbol.astype(str)); o = f'{W}/yh.jsonl'; done = {json.loads(l)['t'] for l in open(o)} if os.path.exists(o) else set(); f = open(o, 'a'); ses = requests.Session(); ses.headers['User-Agent'] = 'Mozilla/5.0'
    for t in t.ticker[(t.m >= 1e6) & t.ticker.isin(now) & ~t.ticker.isin(done)]:
        for k in range(4):
            try: r = ses.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{t}', params=dict(period1=849398400, period2=1043884800, interval='1d', events='split'), timeout=20)
            except Exception: time.sleep(3); continue
            if r.status_code != 429: break
            time.sleep(30 * (k + 1))
        else: continue
        try: j = r.json()['chart']['result'][0]
        except Exception: f.write(json.dumps(dict(t=t, n=0)) + '\n'); continue
        q, m, a = j['indicators']['quote'][0], j['meta'], (j['indicators'].get('adjclose') or [{}])[0].get('adjclose'); f.write(json.dumps(dict(t=t, n=len(j.get('timestamp') or []), name=m.get('longName') or m.get('shortName'), typ=m.get('instrumentType'), first=m.get('firstTradeDate'), ts=j.get('timestamp'), c=q.get('close'), a=a, sp=[(e['date'], e['numerator'], e['denominator']) for e in (j.get('events') or {}).get('splits', {}).values()])) + '\n'); f.flush(); time.sleep(.12)
def lines():
    """[ticker, day] without preferred shares and test tickers; XXXXD / E / Q / C (new certificate, late filer, bankrupt, conditional) mapped to XXXX"""
    T = pd.read_parquet(f'{W}/tick.parquet'); C = T.set_index('ticker').n; pref = lambda t: bool(re.fullmatch(r'[A-Z]{1,4}PR[A-Z]{0,3}', t)) and len(t) >= 5 and not (len(t) == 5 and C.get(t[:4], 0) > C[t]); test = lambda t: bool(re.fullmatch(r'TEST[A-Z]?|[A-Z]TEST|[A-Z]{2}ZZT|ZYS[A-Z]{1,2}|CBO|CBX|NTEST[A-Z]?|MTEST|[a-z].*', t)); K = T[~T.ticker.map(pref) & ~T.ticker.map(test) & ~T.ticker.str.contains('[a-z]')]
    c = db(); c.register('k', K[['ticker']]); L = c.execute(f"select ticker, d, o::float o, c::float c, dv::float dv from '{BARS}' join k using(ticker) order by ticker, d").df(); c.close(); L['d'] = pd.to_datetime(L.d); days = pd.DatetimeIndex(sorted(L.d.unique())); L['t'] = days.get_indexer(L.d).astype('int32'); L = L.drop(columns='d'); has = {t: g.values for t, g in L.groupby('ticker').t}; rm = {}
    for t in K.ticker:
        if len(t) == 5 and t[4] in 'DEQC' and t[:4] in has:
            a, b = has[t], has[t[:4]]
            if np.isin(a, b).mean() <= .1 and min(abs(b - a[0]).min(), abs(b - a[-1]).min()) <= 30: rm[t] = t[:4]
    L['key'] = L.ticker.map(rm).fillna(L.ticker); return L.sort_values(['key', 't', 'dv'], ascending=[True, True, False]).drop_duplicates(['key', 't']).reset_index(drop=True), days
def ident():
    L, days = lines(); T = len(days); Z = L[['ticker', 't', 'c', 'dv']].copy(); L = L[~(L.key.str.fullmatch(r'[A-Z]{2,5}WI') & (L.groupby('key').t.transform('size') < 70))]; L['gap'] = L.t - L.groupby('key').t.shift(); L['m1'] = L.groupby('key').dv.transform(lambda x: x.rolling(10, min_periods=1).median()).astype('float32'); L['m0'] = L.m1.groupby(L.key).shift(-9).fillna(L.m1).astype('float32'); L['seg'] = ((L.gap > 30) | ((L.gap >= 4) & (L.m1.groupby(L.key).shift() > 2e6))).groupby(L.key).cumsum().astype('int32')
    E = L.groupby(['key', 'seg']).agg(a=('t', 'first'), b=('t', 'last'), n=('t', 'size'), o=('o', 'first'), c=('c', 'last'), dv0=('m0', 'first'), dv1=('m1', 'last')).reset_index(); L = L[['key', 'ticker', 't', 'dv', 'seg']]; E['id'] = np.arange(len(E)); v = pd.read_parquet(f'{W}/votes.parquet').groupby(['ticker', 'cik']).w.sum().reset_index().groupby('ticker').cik.agg(set)
    m = E[(E.b < T - 1) & (E.dv1 > 2e5)].assign(j=lambda x: x.b + 1).merge(E[(E.a > 0) & (E.dv0 > 2e5)].assign(j=lambda x: x.a), on='j', suffixes=('', '_n')); m = m[m.key != m.key_n]; m['r'], m['q'] = np.log(m.o_n / m.c), np.log(m.dv0_n / m.dv1); m = m[(m.r.abs() < .12) & (m.q.abs() < 1.6) & (m[['dv1', 'dv0_n']].max(axis=1) > 5e5)]; A, B = m.key.map(v), m.key_n.map(v); kn = (A.notna() & B.notna()).values; same = np.array([bool(a & b) if k else False for a, b, k in zip(A, B, kn)]); root = np.array([a[:3] == b[:3] for a, b in zip(m.key, m.key_n)]); r, q = m.r.abs().values, m.q.abs().values
    pb = E.set_index(['key', 'seg']).b; back = m.a_n.values - np.array([pb.get((k, g - 1), -99) for k, g in zip(m.key_n, m.seg_n)]) <= 30; big = (m.dv1.values >= 1e6) & (m.dv0_n.values >= 1e6) & (m.n.values >= 20) & (m.n_n.values >= 20); ok = (same & (r < .12)) | (root & (r < .07)) | (big & ~kn & (r <= .01) & (q <= .5)) | (big & ~kn & (r <= .02) & (q <= .3)) | (big & back & (r <= .03) & (q <= .7)); m['s'] = r * 10 + q - 2 * same - root; m = m[ok].sort_values('s'); m = m[~m.duplicated('id')]; m = m[~m.duplicated('id_n')]; hl = []
    for a, b in (x.split() for x in NN.LINK.split('|')):
        for i in E[(E.key == a) & (E.n > 20)].itertuples():
            for k in E[(E.key == b) & (E.n > 20)].itertuples():
                if 0 < k.a - i.b <= 3 and i.id not in set(m.id) and k.id not in set(m.id_n): hl.append(dict(id=i.id, id_n=k.id, key=a, key_n=b, j=k.a, r=np.log(k.o / i.c), q=np.log(k.dv0 / i.dv1), dv1=i.dv1, s=9))
    m = pd.concat([m, pd.DataFrame(hl)]); nx, pv, f = dict(zip(m.id, m.id_n)), dict(zip(m.id_n, m.id)), E.sort_values(['key', 'seg'])
    for (k1, i1, b1), (k2, i2, a2) in zip(zip(f.key, f.id, f.b), zip(f.key[1:], f.id[1:], f.a[1:])):                # a gap of 4..30 sessions inside one ticker is the same company unless one side was joined elsewhere (CCI -> C)
        if k1 == k2 and a2 - b1 <= 30 and i1 not in nx and i2 not in pv: nx[i1] = i2; pv[i2] = i1
    co, k = np.full(len(E), -1), 0
    for i in E.id:
        if i in pv: continue
        j = i
        while True:
            co[j] = k
            if j not in nx: break
            j = nx[j]
        k += 1
    E['co'] = co; L = L.merge(E[['key', 'seg', 'co']], on=['key', 'seg']); L['co'] = L.co.astype('int32'); m[['key', 'key_n', 'j', 'r', 'q', 'dv1', 's']].to_csv(f'{W}/links.csv', index=False); L = L.sort_values(['co', 't', 'dv'], ascending=[True, True, False]).drop_duplicates(['co', 't'])[['co', 'key', 'ticker', 't', 'dv']]; print('pieces', len(E), 'joins', len(m), 'companies', k)
    L['adv'] = L.groupby('co').dv.transform(lambda x: x.rolling(20, min_periods=15).median()); mx = L.groupby('co').adv.max(); L = L[L.co.isin(mx.index[mx >= 1e6])]; L[['co', 'key', 'ticker', 't']].to_parquet(f'{W}/L2.parquet', index=False); yr = days.year.values + days.dayofyear.values / 366.; R = L.groupby(['co', 'ticker']).agg(a=('t', 'min'), b=('t', 'max'), n=('t', 'size'), dv=('dv', 'sum')).reset_index(); m = R.merge(pd.read_parquet(f'{W}/votes.parquet'), on='ticker'); dist = np.maximum(np.maximum(yr[m.a] - (m.year + .9), m.year - .2 - yr[m.b]), 0); m['w'] *= np.exp(-2 * dist); m = m[dist <= 1.5]; s = m.groupby(['co', 'cik']).w.sum().reset_index().sort_values(['co', 'w'], ascending=[True, False]); s['sh'] = s.w / s.groupby('co').w.transform('sum'); b1 = s.drop_duplicates('co').set_index('co')
    a = pd.read_parquet(f'{S}/old/ann.parquet', columns=['cik', 'filed_date', 'ticker']).dropna(); a['ticker'] = a.ticker.str.upper().str.replace(r'[.\-/ ]', '', regex=True); a['f'] = pd.to_datetime(a.filed_date); a = a[a.f < '2004-07-01'].sort_values('f').drop_duplicates('ticker'); b2 = R[R.b >= T - 4].merge(a, on='ticker').sort_values('dv').drop_duplicates('co', keep='last').set_index('co').cik.astype('int64'); U = L.groupby('co').agg(dv=('dv', 'sum'), a=('t', 'min'), b=('t', 'max'), ticker=('ticker', 'last'), tk=('ticker', lambda x: ' '.join(pd.unique(x)))); U['c1'], U['w1'], U['sh1'], U['c2'] = b1.cik.reindex(U.index), b1.w.reindex(U.index), b1.sh.reindex(U.index), b2.reindex(U.index); U.to_parquet(f'{W}/U.parquet'); k = U.c1.notna() & U.c2.notna(); print('ever > $1M a day', len(U), 'SEC number', int((U.c1.notna() | U.c2.notna()).sum()), 'reports against the later calendar:', int(k.sum()), 'names, agree', round(float((U.c1 == U.c2)[k].mean()), 4))
    weak = U.c2.isna() & (U.c1.isna() | (U.w1 < 1.5) | (U.sh1 < .5)); n = pd.read_csv(f'{S}/dl/sym/nt.txt', sep='|').drop_duplicates('Symbol').set_index('Symbol'); Y = {r['t']: r for r in map(json.loads, open(f'{W}/yh.jsonl')) if r['n'] > 60}; q = U[weak].copy(); q['nm'] = [(Y[t].get('name') or str(n['Security Name'].get(t, ''))) if t in Y and b >= T - 9 and Y[t]['n'] >= .8 * (b - a) else '' for t, a, b in zip(q.tk.str.split().str[-1], q.a, q.b)]; q['etf'] = [n.ETF.get(t, '') == 'Y' if m else False for t, m in zip(q.tk.str.split().str[-1], q.nm)]; X = L[L.co.isin(q.index)].merge(Z, on=['ticker', 't']).sort_values(['co', 't']); X['r'] = np.log(X.c / X.groupby('co').c.shift()).abs(); q['vol'] = X.groupby('co').r.median() * 100; q.to_parquet(f'{W}/Z.parquet')
    P, sp = [], []                                                                              # Yahoo closes and split events of companies alive at the end of 2002, and whether it is the same company (our closes within 2% on > 90% of days)
    for co, t in L[L.t >= T - 9].groupby('co').ticker.last().items():
        if t in Y: r = Y[t]; d = lambda x: pd.to_datetime(x, unit='s').tz_localize('UTC').tz_convert('America/New_York').tz_localize(None).normalize(); P.append(pd.DataFrame(dict(co=co, t=days.get_indexer(d(r['ts'])), yc=r['c'], ya=r['a']))); sp += [(co, t, int(days.searchsorted(d(a))), n_ / m_) for a, n_, m_ in r['sp']]
    P = pd.concat(P); P = P[P.t >= 0]; P.to_parquet(f'{W}/ypx.parquet'); m = L[['co', 't', 'ticker']].merge(Z, on=['ticker', 't']).merge(P, on=['co', 't']).sort_values(['co', 't']); m['q'] = np.log(m.c / m.yc); g = (m.groupby('co').q.diff().abs() < .02).groupby(m.co).mean(); good = g.index[g > .9]; json.dump([int(x) for x in good], open(f'{W}/ygood.json', 'w')); e = pd.DataFrame(sp, columns='co tk t r'.split()); e = e[e.co.isin(good)]; e[e.t > e.co.map(L.groupby('co').t.min())].to_parquet(f'{W}/ysp.parquet'); print('alive today', P.co.nunique(), 'same company', len(good), 'split events', len(e))
def sic():
    import requests; from concurrent.futures import ThreadPoolExecutor
    U = pd.read_parquet(f'{W}/U.parquet'); o = f'{W}/sic.jsonl'; have = set(pd.read_parquet(f'{S}/old/sic_known.parquet').cik.astype(int)) | {json.loads(l)['cik'] for f in (f'{S}/old/sic.jsonl', o) if os.path.exists(f) for l in open(f)}; need = sorted((set(U.c1.dropna().astype(int)) | set(U.c2.dropna().astype(int))) - have); ses = requests.Session(); f = open(o, 'a')
    def g(c):
        for k in range(3):
            try:
                r = ses.get(f'https://data.sec.gov/submissions/CIK{c:010d}.json', headers={'User-Agent': 'research client', 'Accept-Encoding': 'gzip'}, timeout=30)
                if r.status_code == 200: j = r.json(); return dict(cik=c, sic=j.get('sic'), name=j.get('name'), old=[x['name'] for x in j.get('formerNames') or []])
                if r.status_code == 404: return dict(cik=c, sic=None, name=None)
                if r.status_code in (403, 429): return r.status_code
            except Exception: pass
            time.sleep(3 * (k + 1))
    for i in range(0, len(need), 7):
        t0 = time.time()
        with ThreadPoolExecutor(7) as ex: R = list(ex.map(g, need[i:i + 7]))
        if any(isinstance(r, int) for r in R): raise SystemExit(f'refused after {i}: stop')
        [f.write(json.dumps(r) + '\n') for r in R if r]; f.flush(); time.sleep(max(0, 1.05 - (time.time() - t0)))
if __name__ == '__main__': a = sys.argv[1]; snip(sys.argv[2]) if a == 'snip' else dict(ticks=ticks, reports=reports, votes=votes, yahoo=yahoo, ident=ident, sic=sic)[a]()
