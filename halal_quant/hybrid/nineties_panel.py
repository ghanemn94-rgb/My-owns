"""1997-01..2002-12 panel (LOCKED until FROZEN_HYBRID.json exists) in the format of small_old2: minute archives incl. vanished names.   HYBRID_BUILD=1 python3 hybrid/nineties_panel.py build|check      (after all steps of nineties_identity.py)
Same steps as deep/old_panel.py; what the 1990s force to be different:
identity    no 8-K calendar with tickers before 2003. A company = one ticker without a gap of more than 30 sessions, plus ticker changes (old ticker ends, new one starts the next session at the same price and the same dollars, or the same SEC company number, or the same root such as XXXXD / XXXXE / XXXXF). cik = negative running number, meta.cik_sec = SEC number when known.
industry    ticker -> SEC number from (a) 'under the symbol ...' in the annual reports 1996-2003 (EDGAR-CORPUS), (b) the 8-K calendar when the ticker traded on into 2003, (c) nineties_names.py by hand; SEC number -> industry code from data.sec.gov. known.npy = industry known. Unknown names stay eligible, elig_known.npy leaves them out.
securities  test tickers, preferred shares, warrants, rights, units, when-issued lines are not in the panel. Index funds, closed-end funds, foreign issuers without US annual reports (ADR; the old and design panels do not hold them either), second share classes are in it but never eligible (meta.kind).
splits      see splits(): price ratio + share count + calm day; names alive today are confirmed by Yahoo's split list.
quotes      tick_floor [day] = minimum half-spread in raw dollars: 1/16 until 1997-06-23, 1/32 until 2001-04-06, then 0.005."""
import os, sys, json, re, pickle, time, numpy as np, pandas as pd, duckdb; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import nineties_names as NN
S = os.environ.get('HQ_ROOT', '/tmp/claude-0/s/634671056335/scratchpad'); W = f'{S}/work/hyb_90s'; O = os.environ.get('NINE_OUT', f'{S}/small_90s'); BARS = f'{S}/bars_90s/*.parquet'; lg = lambda x: np.abs(np.log(x))
if __name__ == '__main__' and not os.environ.get('HYBRID_BUILD'): raise SystemExit('set HYBRID_BUILD=1: this era is locked')
def db(mem='1500MB'): c = duckdb.connect(); c.execute(f"set threads=1; set memory_limit='{mem}'; set preserve_insertion_order=false; set temp_directory='{W}/spill'"); return c
def calendar(): return pd.DatetimeIndex(pd.to_datetime(db().execute(f"select d from '{BARS}' where ticker in ('SPY','AAPL','MSFT','IBM') group by 1 having count(*)>=3 order by 1").df().d)).astype('datetime64[ns]')
FC = 'o h l c v dv pre_c pre_v post_c ah30_c ah30_v p0935 p1000 p1030 p1200 p1530 p1550'.split(); CLK = 'p0935 p1000 p1030 p1200 p1530 p1550'.split()
def base(lo=0, hi=1 << 30):
    """long table [company, day] of everything that ever traded $1M a day (20-day median), bad prints repaired; returns L and the counts of repairs"""
    con = db(); con.register('m', pd.read_parquet(f'{W}/L2.parquet')); L = con.execute(f"select m.co, m.t, b.ticker, {', '.join('b.' + c + '::float ' + c for c in FC)} from '{BARS}' b join dd using(d) join m on m.ticker=b.ticker and m.t=dd.t where m.co between {lo} and {hi - 1} order by m.co, m.t".replace('join dd', "join (select unnest($1::date[]) d, unnest(range($2::bigint)) t) dd"), [list(calendar().date), len(calendar())]).df(); con.close(); L['ticker'] = L.ticker.astype('category'); n = {}
    new = np.r_[True, np.diff(L.co.values) != 0]; sh = lambda x: np.where(new, np.nan, np.r_[np.nan, x[:-1]]).astype('f4'); nx = lambda x: np.where(np.r_[new[1:], True], np.nan, np.r_[x[1:], np.nan]).astype('f4')
    def first(*k): r = L[k[0]].values.copy(); [np.copyto(r, L[q].values, where=~np.isfinite(r)) for q in k[1:]]; return r
    pc = sh(L.c.values); n['clock'] = 0                                                    # one wrong clock price: far from the previous close and from the next clock price
    for k, q in (('p0935', ('p1000', 'p1030', 'p1200', 'c')), ('p1000', ('p1030', 'p1200', 'c')), ('p1030', ('p1200', 'p1530', 'c')), ('p1200', ('p1530', 'p1550', 'c')), ('p1530', ('p1550', 'c')), ('p1550', ('c',)), ('pre_c', ('p0935', 'p1000', 'c')), ('post_c', ('c',)), ('ah30_c', ('c',))):
        v = L[k].values; b = (lg(v / first(*q)) > .35) & ((lg(v / pc) > .35) | (k in ('post_c', 'ah30_c'))); n['clock'] += int(b.sum()); v = v.copy(); v[b] = np.nan; L[k] = v
    n['spike'] = 0; c = L.c.values; f = ['o'] + CLK + ['c']; M = np.log(L[f].values); calm = (lg(c / pc) < .1) & (L.dv.values < 3 * sh(L.dv.values))       # a spike no neighbour supports; early prints at twice the price on a calm day (2002-09-11)
    same = lg(c / pc) < .25                                                                                          # both closes agree and the print is more than 2.2 x off both (VTX 1999-04-20 opens at 144 instead of 15)
    for i in range(1, len(CLK) + 1):
        a, b = M[:, i - 1].copy(), M[:, i + 1].copy(); [np.copyto(a, M[:, q], where=~np.isfinite(a)) for q in range(i - 2, -1, -1)]; [np.copyto(b, M[:, q], where=~np.isfinite(b)) for q in range(i + 2, len(f))]; x = M[:, i]; da, dn = x - a, x - b; bad = (np.minimum(np.abs(da), np.abs(dn)) > .18) & (da * dn > 0) & (np.abs(a - b) < .5 * np.minimum(np.abs(da), np.abs(dn))); bad |= (calm & (np.abs(x - np.log(c)) > .6) & (np.abs(x - np.log(pc)) > .6)) | (same & (np.abs(x - np.log(c)) > .8) & (np.abs(x - np.log(pc)) > .8)); M[bad, i] = np.nan; v = L[f[i]].values.copy(); v[bad] = np.nan; L[f[i]] = v; n['spike'] += int(bad.sum())
    del M; ck = L[['c'] + CLK].values; mn, mx = np.nanmin(ck, 1), np.nanmax(ck, 1); o = L.o.values.copy(); p9 = first('p0935', 'p1000', 'p1030', 'c')
    b = (lg(o / p9) > .35) & ((lg(o / pc) > .35) | ~np.isfinite(pc)) | (lg(o / p9) > 1); b |= calm & (lg(o / c) > .6) & (lg(o / pc) > .6) | same & (lg(o / c) > .8) & (lg(o / pc) > .8); o[b] = p9[b]; n['open'] = int(b.sum()); b = (lg(o / p9) > .12) & (lg(o / pc) > .12) & (lg(p9 / pc) < .05); o[b] = p9[b]; n['open'] += int(b.sum()); L['o'] = o
    c = L.c.values.copy(); p5 = first('p1550', 'p1530', 'p1200'); no = nx(L.p0935.values); bc = (lg(c / p5) > .15) & ((lg(no / p5) < .5 * lg(no / c)) | (~np.isfinite(no) & (lg(c / p5) > .7))); c[bc] = p5[bc]; L['c'] = c; n['close'] = int(bc.sum()); del ck
    ck = L[['o', 'c'] + CLK].values; mn, mx = np.nanmin(ck, 1), np.nanmax(ck, 1); l, h = L.l.values.copy(), L.h.values.copy(); bl = (l < .85 * mn) | (bc & (l < .97 * mn)); bh = (h > 1.2 * mx) | (bc & (h > 1.03 * mx)); l[bl] = mn[bl]; h[bh] = mx[bh]; L['l'], L['h'] = np.minimum(l, mn), np.maximum(h, mx); n['low'], n['high'] = int(bl.sum()), int(bh.sum()); return L, n
FWD = np.array([1.2, 1.25, 4 / 3, 1.5, 5 / 3]); BIG = np.array([2, 2.5, 3, 4, 5, 6, 8, 10]); RARE = np.array([0, .07, 0, 0, 0, .04, .04, .04]); REV = 1 / np.array([1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50, 100.])
FIX = {('CMGI', '1999-01-12'): 2., ('CYMI', '1997-09-12'): 2., ('FDRY', '2000-12-20'): 1., ('CMTN', '2000-10-18'): 1., ('RTNA', '1999-10-12'): 1., ('RTNB', '1999-10-12'): 1.}             # by hand: splits on days of panic (Cymer's annual report restates its $9.50 IPO as $4.75); profit warnings that look like splits
def splits(L, mk):
    """factor of every overnight step (1 = none), from prices, share counts and the market only. L: co t o c v dv h l p0935, sorted; mk [day] = SPY open / previous close.
    A crash trades many times its usual dollars, swings all day and is only so many ordinary days wide; a split is none of that.   s = dollars / usual, e = log error against the ratio, w = log(high / low) of the day, z = step / usual daily move
    kind 1  2:1 and more    previous close >= $15; e < 10% and s < 3.5 (4.2 if w < 17%, 6.5 if w < 10%), or e < 16%, s < 2.6 and not a quiet day (w >= 8% or s > 1.5: a quiet day with a step off the ratio is a spin-off)
            3:2             previous close >= $15, 09:35 agrees, the close is nearer to the split than to the old price, z > 6, market gap < 2.5%; e < 3.5% and s < 3 and w < 17%, or e < 1.5% and s < 5 and w < 10%, or e < 5% and s < 1.4, or e < 0.8% and (s < 2.5, w < 25% or s < 4, w < 15%)
            5:4 4:3 6:5 5:3 previous close >= $15, 09:35 agrees, z > 7, market gap < 2%; e < 1.5%, s < 2, w < 12%
            reverse split   up 40% or more on FEWER than 2 x the usual shares (news jumps trade many times the usual shares), and the close is nearer to the split than to the old price
    kind 2  (spin-off, special dividend, odd ratio; the step itself is the factor)  down 12% or more, s < 1.3, z > 8, w < 15% (or s < 2.2, z > 20, w < 7%), calm market, still there at the close; or down 42% or more with s < 2 and w < 15%, or s < 7, w < 10%, z > 25; or below $15 with s < 1"""
    g = L.groupby('co', sort=False); pc = g.c.shift().values; dt = L.t.values - g.t.shift().values; gap = L.o.values / pc; med = lambda x: x.shift().rolling(20, min_periods=5).median(); m20 = g.dv.transform(med).values; v20 = g.v.transform(med).values; wd = np.log(L.h.values / L.l.values); sur = L.dv.values / m20; sv = L.v.values / v20; g9 = L.p0935.values / pc; g9 = np.where(np.isfinite(g9), g9, gap); gc = L.c.values / pc; calm = np.abs(mk[L.t.values] - 1)
    sg = pd.Series(np.abs(np.log(gc))).groupby(L.co.values, sort=False).transform(lambda x: x.shift().rolling(60, min_periods=15).median()).values * 1.4826; x = np.log(gap); z = np.abs(x) / np.maximum(np.where(np.isfinite(sg), sg, .03), .005); D = np.where((x < -.12) | (x > .3))[0]; f = np.ones(len(L)); kind = np.zeros(len(L), 'i1')
    for i in D:
        a, s, q, w = x[i], sur[i], sv[i], wd[i]; ok = 0; stay = abs(np.log(gc[i]) - a); at9 = abs(np.log(g9[i]) - a) < .06; s = s if s == s else 1.5
        if a < -.545:
            e = np.abs(a + np.log(BIG)); k = np.argmin(e + RARE); r, e = BIG[k], e[k]
            if pc[i] >= 15 and dt[i] <= 7 and stay < .3: ok = int((e < .10 and (s < 3.5 or (s < 4.2 and w < .17) or (s < 6.5 and w < .10))) or (e < .16 and s < 2.6 and (w >= .08 or s > 1.5)))
            if not ok and dt[i] <= 7 and stay < .3 and ((pc[i] >= 15 and ((s < 2 and w < .15) or (s < 7 and w < .10 and z[i] > 25))) or (s < 1 and w < .3 and m20[i] >= 2e6)): ok = 2; r = np.exp(-a)
        elif a < 0:
            e = np.abs(a + np.log(FWD)); k = np.argmin(e); r, e = FWD[k], e[k]; base_ = pc[i] >= 15 and dt[i] <= 3 and at9 and stay < -.5 * a
            if r == 1.5: ok = int(base_ and calm[i] < .025 and z[i] > (6 if s > 1.4 else 5) and ((e < .035 and s < 3 and w < .17) or (e < .015 and s < 5 and w < .10) or (e < .05 and s < 1.4) or (e < .008 and s < 2.5 and w < .25) or (e < .008 and s < 4 and w < .15)))
            else: ok = int(base_ and calm[i] < .02 and z[i] > 7 and e < .015 and s < 2 and w < .12 and m20[i] >= 3e5)
            if not ok and pc[i] >= 5 and ((s < 1.3 and z[i] > 8 and w < .15) or (s < 2.2 and z[i] > 20 and w < .07)) and calm[i] < .015 and dt[i] <= 3 and abs(np.log(g9[i]) - a) < .05 and stay < .1 and m20[i] >= 3e5: ok = 2; r = np.exp(-a)
        else:
            e = np.abs(a + np.log(REV)); k = np.argmin(e); r, e = REV[k], e[k]
            if a > .6: ok = int((.05 < s and q < 2) or (q != q and a > 1.1 and pc[i] < 5)); r = r if e < .2 else np.exp(-a)
            else: ok = int(q < .8 and e < .03 and m20[i] >= 5e5 and s > .05)
            ok *= stay < .5 * a
        if ok: f[i] = r; kind[i] = ok
    days = calendar(); tk = L.ticker.astype(str).values
    for (t, d), r in FIX.items(): j = (tk == t) & (L.t.values == days.get_loc(pd.Timestamp(d))); f[j], kind[j] = r, int(r != 1)
    return f, kind, dict(pc=pc, gap=gap, sur=sur, sv=sv, m20=m20, z=z)
def match(t, names):
    """ticker letters in order inside a company name that starts with the same letter"""
    for n in names:
        w = re.sub('[^A-Z ]', '', str(n).upper()).split()
        for k in range(min(2, len(w))):
            z = ''.join(w[k:]); i = 0
            for ch in z: i += i < len(t) and ch == t[i]
            if i == len(t) and z[0] == t[0]: return True
    return False
def who():
    """company table [co]: SEC number, industry, name, kind (stock, class2, foreign, etf, fund, debt, warrant), business screen, known industry"""
    U = pd.read_parquet(f'{W}/U.parquet'); d = calendar(); ym = (d.year.values - 1900) * 100 + d.month.values; Y = lambda q: int(q) + (10000 if int(q) < 5000 else 0); SC = {int(r.cik): (r.sic, r.name, []) for r in pd.read_parquet(f'{S}/old/sic_known.parquet').itertuples(index=False)}; tks = U.tk.str.split()
    for f in (f'{S}/old/sic.jsonl', f'{W}/sic.jsonl'):
        for l in open(f):
            r = json.loads(l)
            if r['cik'] not in SC or not SC[r['cik']][0]: SC[r['cik']] = (r.get('sic'), r.get('name'), r.get('old') or [])
    n0 = (None, None, []); rt = lambda t: t[:4] if len(t) == 5 else t; rows = []
    for t, c1, w1, s1, c2 in zip(tks, U.c1, U.w1, U.sh1, U.c2):
        c, src = (c2, '8-K calendar') if c2 == c2 else (np.nan, '')
        if c != c and c1 == c1: sic, nm, old = SC.get(int(c1), n0); fit = any(match(rt(k), [nm] + old) for k in t); st = w1 >= 1.5 and s1 >= .5; c, src = (c1, 'annual report') if st else (c1, 'annual report + name') if fit and w1 >= .7 else (np.nan, '')      # a weak vote counts only when the name fits the ticker (89% right against the later calendar; 19% without)
        sic, nm, old = SC.get(int(c), n0) if c == c else n0; rows.append((c, src, pd.to_numeric(sic, errors='coerce'), nm))
    H = U[['ticker', 'tk', 'a', 'b', 'dv']].join(pd.DataFrame(rows, U.index, 'cik_sec src sic name'.split())); H['name'] = H.name.where(H.name.notna(), None); hand = pd.Series(np.nan, H.index); kind = pd.Series('', H.index)
    def pick(w):
        t = re.split('[<>]', w)[0]; q = H[[t in k for k in tks]]; q = q[ym[q.b] < Y(w.split('<')[1])] if '<' in w else q[ym[q.a] >= Y(w.split('>')[1])] if '>' in w else q; return q.index if len(q) < 2 or '<' in w or '>' in w else q.index[[q.dv.argmax()]]
    for sic, v in NN.STOCK.items():
        for w in v.split(): hand[pick(w)] = sic
    for k, v in NN.OTHER.items():
        for w in v.split(): kind[pick(w)] = dict(E='etf', F='fund', A='foreign', D='debt')[k]
    cal = H.src == '8-K calendar'; kind[cal & (kind == 'foreign')] = ''; h = hand.notna() & ~(cal & H.sic.notna()); H.loc[h, 'sic'] = hand[h]; wrong = h & (H.src != '') & (hand // 100 != pd.DataFrame(rows, U.index)[2] // 100); H.loc[wrong, ['cik_sec', 'name']] = np.nan, None; H.loc[h, 'src'] = 'hand'
    Z = pd.read_parquet(f'{W}/Z.parquet').reindex(H.index); nm = Z.nm.fillna('').str.upper(); un = H.sic.isna() & (kind == ''); kind[un & (Z.etf == True)] = 'etf'; kind[un & nm.str.contains(r'\bFUND|INCOME|MUNI|ISHARES|SPDR')] = 'fund'; kind[un & (kind == '') & (Z.vol <= .65)] = 'quiet'
    t = H.ticker; live = {}; [live.setdefault(x, []).append((a, b)) for k, a, b in zip(tks, H.a, H.b) for x in k]; over = lambda x, a, b: any(min(b, q) - max(a, p) > 5 for p, q in live.get(x, [])); five = t.str.len() == 5
    for i, x, a, b in zip(H.index, t, H.a, H.b):
        if kind[i] == '' and len(x) == 5 and x[4] in 'WRUPOMNLZV' and over(x[:4], a, b): kind[i] = {'W': 'warrant', 'R': 'warrant', 'U': 'debt'}.get(x[4], 'debt')
        elif kind[i] == '' and len(x) >= 4 and x.endswith('WS') and over(x[:-2], a, b): kind[i] = 'warrant'
    no = H.cik_sec.isna() & (kind == ''); kind[no & five & t.str.endswith(('Y', 'F'))] = 'foreign'
    q = H[H.cik_sec.notna() & (kind == '')].sort_values('dv', ascending=False)
    for c, g in q.groupby('cik_sec', sort=False):
        if len(g) > 1:
            kept = []
            for i, a, b in zip(g.index, g.a, g.b):
                if any(min(b, q2) - max(a, p2) > .3 * (b - a) for p2, q2 in kept): kind[i] = 'class2'
                else: kept.append((a, b))
    kind[kind == ''] = 'stock'; H['kind'] = kind; src = open(f'{os.path.dirname(HERE)}/05_screen.py').read(); BAD = eval(re.search(r'^BAD = (\[.*?\])$', src, re.M).group(1)); NAMED = set(re.search(r'NAMED = set\("""(.*?)""".split', src, re.S).group(1).split()); NAMEX = re.search(r"str\.contains\(r'(.*?)', regex=True\)", src).group(1)
    ok = set(); [ok.update(m[m.ticker.isin(NAMED)].cik.astype('int64')) for m in (pickle.load(open(f'{S}/{q}/small.pkl', 'rb'))['meta'] for q in ('small_old2', 'small_design'))]; same = set('AOL VIAB NWS NWSA FOX RCL NYT TWX PYPL DEO'.split())          # the named tickers of 05_screen.py only when it is the same company as later
    nmd = np.array([bool(set(k) & NAMED) and (c in ok or bool(set(k) & same)) for k, c in zip(tks, H.cik_sec)]); bad = np.array([any(p <= s <= q for p, q in BAD) for s in H.sic.fillna(0)]) | H.name.fillna('').str.upper().str.contains(NAMEX, regex=True).values | nmd
    H.loc[H.ticker == 'BRKA', 'kind'] = 'broken'; H['known'] = H.sic.notna() | nmd;                                  # prices of $30,000 and more do not fit the tape's field
    H['biz'] = ~bad & (H.kind == 'stock').values; H['biz_known'] = H.biz & H.sic.notna(); return H
KEEP = ('stock', 'class2', 'foreign'); CUT = (0, 16000, 31000, 1 << 30)
def yahoo():
    """names alive today: Yahoo's split events and the adjusted closes (confirm compares the returns between the same two rows of the archive, which has no row on days below $200k) for companies whose closes agree on > 90% of days"""
    good = set(json.load(open(f'{W}/ygood.json'))); y = pd.read_parquet(f'{W}/ypx.parquet'); y = y[y.co.isin(good)].sort_values(['co', 't']); e = pd.read_parquet(f'{W}/ysp.parquet'); return good, y[['co', 't', 'ya']].drop_duplicates(['co', 't']), e[e.co.isin(good)].drop_duplicates(['co', 't'])[['co', 't', 'r']]
def confirm(L, f, kind, info, Y):
    """replace the rule's answer by Yahoo's where Yahoo knows the company: src 0 rule only, 1 Yahoo split, 2 Yahoo price correction, 3 rule rejected (4 see confirm_told)"""
    good, y, e = Y; q = L[['co', 't']].merge(y, on=['co', 't'], how='left'); q['yr'] = np.log(q.ya / q.groupby('co').ya.shift()); k = L.co.values.astype('int64') * 10000 + L.t.values; j = np.minimum(np.searchsorted(k, e.co.values * 10000 + e.t.values), len(k) - 1); e = e.assign(t=np.where((L.co.values[j] == e.co.values) & (L.t.values[j] - e.t.values <= 30), L.t.values[j], e.t)).groupby(['co', 't']).r.prod().reset_index(); q = q.merge(e, on=['co', 't'], how='left'); g = L.co.isin(good).values; a = np.log(info['gap']); raw = np.log(L.c.values / info['pc']); K = q.yr.values - raw; r = q.r.values; f, kind, src = f.copy(), kind.copy(), np.zeros(len(L), 'i1'); s3 = pd.Series(np.where(np.isfinite(K), K, 0)).groupby(L.co.values, sort=False).transform(lambda x: x.rolling(5, center=True, min_periods=1).sum()).values
    ev = np.isfinite(r) & (np.abs(a + np.log(np.where(np.isfinite(r), r, 1))) < .25); hit = g & (kind > 0) & ~ev & np.isfinite(K); st = np.abs(K - s3) < .06; no = hit & (np.abs(K) < .06); use = (hit & ~no & (np.abs(a + K) < .3)) | (g & (kind == 0) & ~ev & (K > .12) & st & (a < -.1) & (np.abs(a + K) < .15)); no |= hit & ~no & ~use & (np.abs(np.log(f) - K) > .1)
    f[ev], kind[ev], src[ev] = r[ev], 1, 1; f[use], kind[use], src[use] = np.exp(K[use]), 2, 2; f[no], kind[no], src[no] = 1., 0, 3; return f, kind, src
def confirm_told(L, f, kind, src, info, days, B):
    """src 4: a split the rule was too careful to take, told in the company's annual report: same ratio, a date of that sentence at most 7 days after or 60 days before, the step fits the ratio (8% for 2:1 and more, 5% for 3:2, 3.5% below) until the close; with dollars above 2.6 x usual the date must be the day of the step or at most 5 days before (this keeps real crashes out: Legato, InterVoice)"""
    f, kind, src = f.copy(), kind.copy(), src.copy(); D = days.values[L.t.values]; a = np.log(info['gap']); gc = np.log(L.c.values / info['pc']); st = np.searchsorted(L.co.values, B.co.values, 'left'); en = np.searchsorted(L.co.values, B.co.values, 'right'); day = np.timedelta64(1, 'D')
    for i, j, r, d in zip(st, en, B.r.values, B.d.values):
        if i == j: continue
        w = (D[i:j] >= d - 7 * day) & (D[i:j] <= d + 60 * day); lr = np.log(r); tol = .08 if r >= 1.9 or r < 1 else .05 if r > 1.4 else .035; fit = np.abs(a[i:j] + lr)
        if (w & (kind[i:j] == 1) & (np.abs(np.log(f[i:j]) - lr) < .06)).any(): continue
        w &= ~(info['sur'][i:j] > 2.6) | ((D[i:j] >= d) & (D[i:j] <= d + 5 * day)); ok = np.where(w & (kind[i:j] != 1) & (src[i:j] != 3) & (fit < tol) & (np.abs(gc[i:j] + lr) < .15))[0]
        if len(ok): k = i + ok[np.argmin(fit[ok])]; f[k], kind[k], src[k] = r, 1, 4
    return f, kind, src
def market():
    b = db().execute(f"select d, ticker, o, c from '{BARS}' where ticker in ('SPY','QQQ') order by d").df(); b['d'] = pd.to_datetime(b.d).astype('datetime64[ns]'); days = calendar(); g = lambda t, k: b[b.ticker == t].set_index('d')[k].reindex(days).astype('f8'); spy, qqq = g('SPY', 'c').ffill(), g('QQQ', 'c').ffill(); qqq[days < '2000-03-20'] /= 2; return days, spy, qqq, (g('SPY', 'o') / spy.shift()).fillna(1.).values
def build():
    """the panel: matrices [day, name] like small_old2 (all 4-byte), small.pkl, known.npy, elig_known.npy, tick_floor.npy, splits.csv, steps.csv, residual_jumps.csv, companies.csv, build.json"""
    os.makedirs(O, exist_ok=True); H = who(); H.to_parquet(f'{W}/who.parquet'); days, spy, qqq, mk = market(); T = len(days); Y = yahoo(); B = told()[0]; B = B[B.d.notna() & ((B.r >= 1.2) & (B.r <= 10) | (B.r <= .67))]; q = H[(H.kind == 'stock') & H.cik_sec.notna() & (H.src != 'hand')]; B = q.reset_index()[['co', 'cik_sec']].astype('int64').merge(B, left_on='cik_sec', right_on='cik').drop_duplicates(['co', 'r', 'd']).sort_values(['co', 'd']); PX = 'o h l c pre_c post_c ah30_c p0935 p1000 p1030 p1200 p1530 p1550'.split(); parts = []; rep, ev, res, before = {}, [], [], []
    for i in range(3):
        L, n = base(CUT[i], CUT[i + 1]); rep = {k: rep.get(k, 0) + v for k, v in n.items()}; L = L[L.co.isin(H.index[H.kind.isin(KEEP)])].reset_index(drop=True); f0, k0, I = splits(L, mk); f, kd, src = confirm(L, f0, k0, I, Y); f, kd, src = confirm_told(L, f, kd, src, I, days, B[~B.co.isin(Y[0])]); g = L.groupby('co', sort=False); new = np.r_[True, np.diff(L.co.values) != 0]; dt = np.where(new, 1, np.r_[0, np.diff(L.t.values)]); tk = L.ticker.astype(str).values; chg = ~new & (tk != np.r_[tk[:1], tk[:-1]]); g2 = I['gap'] * f
        br = ~new & ((dt > 30) | (g2 > 3) | (g2 < .12) | (chg & ((g2 < .7) | (g2 > 1.4))) | ((dt > 5) & (np.abs(np.log(g2)) > .7))); f = np.where(br | new, 1., f); seg = pd.Series(br.astype('i4')).groupby(L.co.values, sort=False).cumsum().values; sid = -(L.co.values.astype('i8') + 1) * 1000 + seg; cum = pd.Series(np.log(f)).groupby(sid, sort=False).cumsum(); F = np.exp((cum.groupby(sid, sort=False).transform('last') - cum).values)
        m = (kd > 0) | (k0 > 0) | (src > 0); z = pd.DataFrame(dict(co=L.co, ticker=tk, d=days[L.t.values], gap=I['gap'], ratio=f, kind=kd, rule_ratio=f0, rule_kind=k0, src=src, dollars=L.dv, usual=I['m20'], cut=br))[m]; ev.append(z); j = ~br & ~new & ((g2 > 1.9) | (g2 < .5)) & (L.dv.values > 2e6); res.append(pd.DataFrame(dict(co=L.co, ticker=tk, d=days[L.t.values], gap=I['gap'], ratio=f, dollars=L.dv, usual=I['m20'], close=L.c, news_volume=I['sur'] > 3))[j])
        L['raw_c'] = L.c; L['sid'] = sid; L['jump'] = br
        for c in PX: L[c] = (L[c].values / F).astype('f4')
        for c in ('v', 'pre_v', 'ah30_v'): L[c] = (L[c].values * F).astype('f4')
        L.drop(columns=['jump']).to_parquet(f'{W}/adj{i}.parquet', index=False); parts.append(L.groupby('sid').agg(co=('co', 'first'), ticker=('ticker', 'last'))); parts[-1]['ticker'] = parts[-1].ticker.astype(str); print('part', i, len(L), n, flush=True); del L, F, f, g2, I, g
    M = pd.concat(parts).sort_index(); ids = M.index.values; N0 = len(ids); DV = np.zeros((T, N0), 'f4'); has = np.zeros((T, N0), bool); rd = lambda c: ((q.t.values, pd.Index(ids).get_indexer(q.sid.values), q[c].values) for q in (pd.read_parquet(f'{W}/adj{i}.parquet', columns=['sid', 't', c]) for i in range(3)))
    for t, j, v in rd('dv'): DV[t, j] = np.nan_to_num(v)
    for t, j, v in rd('c'): has[t, j] = np.isfinite(v)
    adv = np.nan_to_num(np.hstack([pd.DataFrame(np.where(has[:, a:a + 1500], DV[:, a:a + 1500], np.nan)).rolling(20, min_periods=15).median().values.astype('f4') for a in range(0, N0, 1500)])); keep = (adv >= 1e6).any(0); ids, M = ids[keep], M[keep]; N = len(ids); adv, DV, has = adv[:, keep], DV[:, keep], has[:, keep]; h = H.reindex(M.co)
    meta = pd.DataFrame({'sid': ids, 'cik': ids // 1000, 'name': h.name.values, 'sic': h.sic.values, 'ticker': M.ticker.values, 'cik_sec': h.cik_sec.values, 'kind': h.kind.values, 'src': h.src.values}); biz, bk, kn = h.biz.values, h.biz_known.values, h.known.values; ix = pd.Index(ids); sv = lambda k, a: np.save(f'{O}/{k}.npy', a)
    def mat(c):
        m = np.full((T, N), np.nan, 'f4')
        for i in range(3): q = pd.read_parquet(f'{W}/adj{i}.parquet', columns=['sid', 't', c]); j = ix.get_indexer(q.sid.values); m[q.t.values[j >= 0], j[j >= 0]] = q[c].values[j >= 0]
        return m
    for k in 'o v pre_c pre_v post_c ah30_c ah30_v p0935 p1000 p1030 p1200 p1530 p1550'.split(): sv(k, mat(k))
    C, Hi, Lo, R = mat('c'), mat('h'), mat('l'), mat('raw_c'); sv('c', C); sv('h', Hi); sv('l', Lo); sv('raw_c', R); sv('dv', DV); last = T - 1 - np.argmax(has[::-1], axis=0); lastidx = np.where(last >= T - 8, T + 1, last); ff = pd.DataFrame(C).ffill().values; hair = np.where((lastidx <= T) & (ff[-1] / ff[np.maximum(last - 60, 0), np.arange(N)] < .6), .30, 0.); pc = np.vstack([np.full((1, N), np.nan, 'f4'), ff[:-1]]); sv('pc', pc)
    tr = np.fmax(Hi, pc) - np.fmin(Lo, pc); del Hi, Lo, C, ff, pc; sv('atr', np.hstack([pd.DataFrame(tr[:, a:a + 1500]).rolling(20, min_periods=10).mean().values.astype('f4') for a in range(0, N, 1500)])); del tr; sv('adv', adv); sv('mc', np.full((T, N), np.nan, 'f4')); sv('cost', np.where(adv >= 20e6, .001, .002).astype('f4')); liq = (adv >= 1e6) & (R >= 2) & has; sv('liq', liq & biz[None]); sv('halal', np.broadcast_to(biz, (T, N)).copy()); sv('elig', liq & biz[None]); sv('elig_known', liq & bk[None]); sv('known', kn)
    tf = np.where(days < '1997-06-24', 1 / 16, np.where(days < '2001-04-09', 1 / 32, .005)); sv('tick_floor', tf); pickle.dump(dict(dates=pd.DatetimeIndex(days), meta=meta, lastidx=lastidx, haircut=hair, SPY=spy, QQQ=qqq, SPUS=pd.Series(np.nan, days), tick_floor=tf), open(f'{O}/small.pkl', 'wb'))
    ev = pd.concat(ev); ev[ev.kind == 1].to_csv(f'{O}/splits.csv', index=False); ev[ev.kind == 2].to_csv(f'{O}/steps.csv', index=False); ev.to_parquet(f'{W}/events.parquet', index=False); z = pd.concat(res); z.to_csv(f'{O}/residual_jumps.csv', index=False); h.assign(sid=ids).to_csv(f'{O}/companies.csv'); json.dump(dict(repairs=rep, rows=int(has.sum()), names=N, vanished=int((lastidx <= T).sum()), haircut=int((hair > 0).sum())), open(f'{O}/build.json', 'w')); [os.remove(f'{W}/adj{i}.parquet') for i in range(3)]; import resource; print('peak GB', round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2)); print('names', N, 'eligible business', int(biz.sum()), 'known', int(bk.sum()), 'vanished', int((lastidx <= T).sum()), 'splits', int((ev.kind == 1).sum()), 'steps', int((ev.kind == 2).sum()), 'residual', len(z), rep)
KNOWN = """MSFT 980223x2 990329x2|CSCO 971217x1.5 980916x1.5 990622x2 000323x2|INTC 970714x2 990412x2 000731x2|DELL 970728x2 980309x2 980908x2 990308x2|AOL 980317x2 981118x2 990223x2 991123x2|YHOO 970903x1.5 980803x2 990208x2 000214x2|QCOM 990511x2 991231x4|EMC 971119x2 990601x2 000605x2|SUNW 990409x2 991208x2 001206x2|ORCL 970818x1.5 990226x1.5 000119x2 001013x2|AMZN 980602x2 990105x3 990902x2|NTAP 971219x2 981222x2 991221x2 000323x2|JDSU 990723x2 991230x2 000313x2|IBM 970528x2 990527x2|WMT 990420x2|HD 970707x1.5 980706x2 991231x1.5|GE 970512x2 000508x3|PFE 970701x2 990701x3|NOKA 980416x2|NOK 990412x2 000411x4|TXN 971124x2 990817x2 000523x2|AMGN 990301x2 991122x2|SBUX 990322x2 010430x2|LU 980402x2 990405x2|WCOM 991231x1.5|CPQ 980121x2|MOT 000602x3|AMAT 971014x2 000316x2|HWP 001030x2|JNJ 010613x2|MRK 990217x2|LLY 971016x2|BMY 970303x2 990301x2|BRCM 990218x2 000214x2|JNPR 000118x3 000616x2|CIEN 000919x2|VRSN 990601x2 991207x2|EBAY 990302x3 000525x2|CMGI 980512x2 990112x2 990528x2 000112x2|GLW 001004x3|SEBL 991115x2 000911x2|XLNX 990312x2 991228x2|ALTR 990520x2 000811x2|MXIM 971224x2 991223x2|LLTC 990222x2 000328x2|KLAC 000119x2|PMCS 990517x2 000214x2|BRCD 991203x2 000315x2 001222x2|NVDA 000627x2 010917x2|NXTL 000607x2|INKT 990127x2 991230x2|RNWK 990511x2 000214x2|XOM 010719x2|XON 970414x2|C 990601x1.5 000828x1.333"""       # from general knowledge, ex-dates; written before looking at the result
def check():
    """everything the coordinator asked to see; no return of any rule or factor"""
    s = pickle.load(open(f'{O}/small.pkl', 'rb')); A = lambda k: np.load(f'{O}/{k}.npy', mmap_mode='r'); m, days = s['meta'], s['dates']; y = np.asarray(days.year); T, N = A('c').shape; Y = sorted(set(y)); e, ek, adv, dv = np.asarray(A('elig')), np.asarray(A('elig_known')), np.asarray(A('adv')), np.asarray(A('dv')); has = np.isfinite(A('c')); kn = np.asarray(A('known')); st = (m.kind == 'stock').values; p = lambda *a: print(*a, flush=True)
    p('days', T, days[0].date(), days[-1].date(), 'names', N, m.kind.value_counts().to_dict()); p('eligible a day        ', {k: int(e[y == k].sum(1).mean()) for k in Y}); p('  industry known       ', {k: int(ek[y == k].sum(1).mean()) for k in Y}); p('eligible, adv >= $5M  ', {k: int((e & (adv >= 5e6))[y == k].sum(1).mean()) for k in Y}); p('  industry known       ', {k: int((ek & (adv >= 5e6))[y == k].sum(1).mean()) for k in Y}); p('trading names a day   ', {k: int(has[y == k].sum(1).mean()) for k in Y}); biz = e.any(0); p('names ever eligible', int(biz.sum()), 'of them unknown industry', int((biz & ~kn).sum()))
    d_ = np.where(has, dv, 0); p('dollars with known industry, all stock lines', {k: round(float(d_[y == k][:, st & kn].sum() / d_[y == k][:, st].sum()), 4) for k in Y}); p('  among eligible names', {k: round(float((d_ * ek)[y == k].sum() / (d_ * e)[y == k].sum()), 4) for k in Y})
    v = s['SPY'].groupby(y).last(); q = s['QQQ'].groupby(y).last(); p('SPY price move', {k: round(float(v[k] / (v[k - 1] if k > Y[0] else s['SPY'].iloc[0]) - 1), 4) for k in Y}, 'S&P 500 index 1998-2002: +26.7 +19.5 -10.1 -13.0 -23.4 %'); p('QQQ', {k: round(float(q[k] / q[k - 1] - 1), 4) for k in Y[3:]}, 'first', s['QQQ'].first_valid_index())
    ev = pd.read_parquet(f'{W}/events.parquet'); good, yy, ye = yahoo(); ye = ye.assign(d=days[ye.t.clip(upper=T - 1)]); z = ye.merge(ev, on=['co', 'd'], how='left'); z = z[(z.r >= 1.2) | (z.r < .8)]; g = ev[ev.co.isin(good)]
    for nm, a, b in (('2:1 and more', 1.9, 99), ('3:2', 1.45, 1.9), ('5:4 4:3', 1.2, 1.45), ('reverse', 0, .8)): u = z[(z.r >= a) & (z.r < b)]; w = g[(g.rule_kind == 1) & (g.rule_ratio >= (a if a else 0)) & (g.rule_ratio < b)]; tr = w[w.src == 1]; ok2 = w[(w.src == 2)]; p(f'splits {nm:13s} Yahoo events {len(u):4d}  found by the rule {int((u.rule_kind == 1).sum()):4d} recall {(u.rule_kind == 1).mean():.3f} | rule fired {len(w):4d}  confirmed split {len(tr)}  real spin-off or dividend {len(ok2)}  rejected {int((w.src == 3).sum())} no Yahoo price {int((w.src == 0).sum())}  precision {1 - (w.src == 3).mean():.3f}')
    p('sources of all factors', ev[ev.kind > 0].groupby(['kind', 'src']).size().to_dict()); H = pd.read_csv(f'{O}/companies.csv', index_col=0); hit = tot = 0; miss = []
    x = ev[ev.kind > 0]
    for l in KNOWN.split('|'):
        t, *k = l.split(); cs = set(H.index[[t in str(a).split() for a in H.tk]])
        for a in k: d, r = a.split('x'); d = pd.Timestamp(('19' if d[0] == '9' else '20') + d); u = x[x.co.isin(cs) & (np.abs((x.d - d).dt.days) <= 4) & (np.abs(np.log(x.ratio / float(r))) < .04)]; tot += 1; hit += len(u) > 0; miss += [] if len(u) else [f'{t} {d.date()} x{r}']
    p('told in annual reports'); reports_check(ev, H.reset_index().drop_duplicates('co').set_index('co'), days)
    p('known splits of the 1990s leaders found', hit, 'of', tot, 'missing', miss); r = pd.read_csv(f'{O}/residual_jumps.csv'); p('unexplained jumps (> +90% or < -50% overnight, > $2M)', len(r), 'on > 3 x usual dollars', int(r.news_volume.sum())); p(json.load(open(f'{O}/build.json')))
    c = A('c'); ix = pd.Series(range(N), H.index); al = [g for g in sorted(good) if g in ix.index and np.isscalar(ix[g]) and np.isfinite(c[:, ix[g]]).sum() > 1000]; R = np.random.default_rng(7).choice(al, 30, replace=False); allb = alln = 0; rows = []
    for co in al:
        u = np.log(yy[yy.co == co].set_index('t').ya); a = np.log(pd.Series(np.asarray(c[:, ix[co]], float))).dropna(); u = u.reindex(a.index).dropna(); a = a[u.index]; u, mine = u.diff(), a.diff(); er = (mine - u).dropna(); allb += int((er.abs() > .1).sum()); alln += len(er)
        if co in set(R): rows.append(dict(ticker=H.ticker[co], days=len(er), same_1pct=round(float((er.abs() < .01).mean()), 3), median_err=round(float(er.abs().median()), 5), off_10pct=int((er.abs() > .1).sum()), total_ours=round(float(np.exp(mine[er.index].sum())), 3), total_yahoo_with_dividends=round(float(np.exp(u[er.index].sum())), 3)))
    p(pd.DataFrame(rows).to_string()); p('all', len(al), 'names alive today: days', alln, 'off by more than 10%', allb, f'= {allb / alln:.5f}'); p('tick_floor', dict(zip(*np.unique(A('tick_floor'), return_counts=True))), 'changes', [str(days[i].date()) for i in np.where(np.diff(A('tick_floor')))[0] + 1])
    for k in ('pre_c', 'p0935', 'p1000', 'p1550', 'post_c', 'ah30_c'): p(k, 'known on eligible days', {q: round(float(np.isfinite(A(k))[y == q][e[y == q]].mean()), 3) for q in Y})
def told():
    """splits told in annual reports: [cik, r, date] for every full date within the sentence around '2-for-1' and the like"""
    import glob; n = dict(zip('one two three four five six seven eight ten fifteen twenty'.split(), (1, 2, 3, 4, 5, 6, 7, 8, 10, 15, 20))); num = lambda x: n.get(x.lower(), 0) or (int(x) if x.isdigit() else 0); pc = {'100': 2., '50': 1.5, '25': 1.25, '200': 3., '33': 4 / 3}; mo = {m: i + 1 for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}; w = '(' + '|'.join(n) + r'|\d{1,3})'; rows, has = [], set()
    for f in glob.glob(f'{W}/sym_*.jsonl'):
        for l in open(f): j = json.loads(l); has.add((j['cik'], j['year']))
    for f in glob.glob(f'{W}/spl_*.jsonl'):
        for l in open(f):
            j = json.loads(l)
            for _, x in j['x']:
                mid = x[150:-150] if len(x) > 400 else x; m = re.search(rf'\b{w}\s?[- ]\s?for\s?[- ]\s?{w}\b|\b{w}[- ]to[- ]{w}\b', mid, re.I); p = re.search(r'\b(100|50|25|200|33)(?: ?1/3)?\s?(?:%|percent) stock', mid, re.I)
                if m: a, b = [num(q) for q in m.groups() if q]; r = a / b if a and b else 0
                else: r = pc[p.group(1)] if p else 0
                if r and r != 1 and .01 <= r <= 20: ds = [pd.Timestamp(int(c), mo[a[:3]], min(int(b), 28)) for a, b, c in re.findall(r'\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*)\.? (\d{1,2}), ?((?:19|20)\d\d)', x) if int(b)]; rows += [(j['cik'], j['year'], r, d) for d in ds] or [(j['cik'], j['year'], r, pd.NaT)]
    return pd.DataFrame(rows, columns='cik year r d'.split()), has
def reports_check(ev, H, days):
    """precision and recall of the inferred splits against annual reports; the only check that covers names that vanished"""
    R, has = told(); H = H[(H.kind == 'stock') & H.cik_sec.notna() & (H.src != 'hand')]; cs = H.cik_sec.astype('int64'); good = yahoo()[0]; e = ev[(ev.rule_kind == 1) & (ev.src != 3) & ev.co.isin(H.index)].copy(); e['ratio'] = e.rule_ratio; e['cik'] = e.co.map(cs); by = {c: g for c, g in R.groupby('cik')}; e['yr'] = e.d.dt.year; e['rep'] = [any((c, y + k) in has for k in (0, 1)) for c, y in zip(e.cik, e.yr)]; near = lambda g, r: g[np.abs(np.log(g.r / r)) < .06]; e['ok'] = [c in by and len(near(by[c], r)) > 0 for c, r in zip(e.cik, e.ratio)]; e['dated'] = [c in by and bool(((near(by[c], r).d - d).dt.days.between(-120, 30)).any()) for c, r, d in zip(e.cik, e.ratio, e.d)]; e['set'] = np.where(e.co.isin(good), 'known to Yahoo', 'not known to Yahoo'); e['class'] = np.where(e.ratio >= 1.9, '2:1+', np.where(e.ratio >= 1.45, '3:2', np.where(e.ratio > 1, '5:4', 'reverse'))); print(e[e.rep].groupby(['set', 'class']).agg(splits=('ok', 'size'), told_in_a_report=('ok', 'mean'), with_a_date_near=('dated', 'mean')).round(3).to_string())
    q = R[R.d.notna() & R.cik.isin(set(cs)) & ((R.r >= 1.2) | (R.r <= .67)) & (R.d >= days[25]) & (R.d <= days[-30])]; rows = []; ec = {c: g for c, g in e.groupby('cik')}; inv = {c: i for i, c in cs.items()}
    for (c, r), g in q.groupby(['cik', q.r.round(3)]):
        a, b = days[H.a[inv[c]]], days[H.b[inv[c]]]; ds = sorted(d for d in g.d if a + pd.Timedelta('35D') < d < b - pd.Timedelta('60D')); k = 0
        while k < len(ds):                                                                    # dates within 100 days of each other tell one split (declared, record day, paid)
            z = [d for d in ds[k:] if (d - ds[k]).days <= 100]; k += len(z); u = ec.get(c); hit = u is not None and bool((((u.d - z[0]).dt.days >= -15) & ((u.d - z[-1]).dt.days <= 75) & (np.abs(np.log(u.ratio / r)) < .06)).any()); rows.append((inv[c], H.ticker[inv[c]], r, z[0], z[-1], len(z), hit))
    m = pd.DataFrame(rows, columns='co ticker r first last n hit'.split()); m['set'] = np.where(m.co.isin(good), 'known to Yahoo', 'not known to Yahoo'); m['class'] = np.where(m.r >= 1.9, '2:1+', np.where(m.r >= 1.45, '3:2', np.where(m.r > 1, '5:4', 'reverse'))); m['twice'] = m.n >= 3; print(m.groupby(['set', 'class', 'twice']).agg(told=('hit', 'size'), found=('hit', 'mean')).round(3).to_string()); return e, m
if __name__ == '__main__': dict(build=build, check=check)[sys.argv[1]]()
