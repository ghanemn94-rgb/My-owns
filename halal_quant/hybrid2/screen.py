"""Stricter halal screen (v2), a subset of the old one.   import screen as Q; E = Q.apply(D)   -> copy of the panel dict whose 'elig' and 'halal' also pass this screen (era name kept, caches '_*' dropped)
Why: of 100 random names that 05_screen.py passes in Dec 2026 the broker (Abyan) rates 28 not halal or doubtful. Causes: old cap = today's price x DILUTED shares while the broker divides by the 36-month average cap; debt and securities under tags we did not read; business lines (captive finance, defence, advertising, bank software) that a SIC code does not show.
Rule from 2013: debt / cap36 <= .25, cash + securities / cap36 <= .25, interest income / income <= .04, no known forbidden or doubtful business line above 5% of revenue in the filings of the last 280 sessions, share count known; cap36 = 756-session mean (what exists, at least 40) of price x BASIC shares; plus wider SIC ranges, name words and a hand list.
Rule before 2013 (nineties, old): business part only (SIC, name words, hand list by company number).
Limits were set by agreement with the broker on 100 random + 56 chosen names, never by returns. Point in time: a filing counts from the day it was accepted (after 16:00: next day). The hand list is today's knowledge and is used for all years.
Measured on a second random sample of 60 names not used for the design: broker rejects 12 of 60 (20%) of the old passes and 5 of 45 (11%) of the new ones (7 of 47 without the hand list); all 4 ratio failures are caught, what is left is defence and similar business that no filing names. The 5 were then added to the hand list. LIVE: ask the broker's rating of every name before each order.

Files: masks S/work/hyb2/screen/<era>.npy  bool [day, stock] = columns and days of lab.load(era).   Build: screen_build.py (statements), then python3 screen.py build <era>;  python3 screen.py test <era>"""
import os, sys, json, pickle, re; HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path[:0] = [HERE, f'{ROOT}/hybrid', f'{ROOT}/deep']
import numpy as np, pandas as pd, glob
S = '/tmp/claude-0/s/634671056335/scratchpad'; W = f'{S}/work/hyb2/screen'; DIR = dict(nineties='small_90s', old='small_old2', design='small_design', oos='small_oos', fresh='small_fresh'); LIM = dict(debt=.25, cash=.25, interest=.04, line=.05); KIND = ('fin', 'vice', 'media', 'defn')
SIC2 = [(2711, 2711), (2721, 2721), (2741, 2741), (3578, 3578), (5921, 5921), (5932, 5932), (5990, 5993), (7819, 7819), (8744, 8744)]; SIC_OLD = [(7310, 7319), (7374, 7374)]       # SIC_OLD: only where no revenue by line exists
HAND = dict(bank_and_insurance_software='JKHY GWRE ACIW ALKT CCC CCCS VRSK FDS QTWO MITK EBIX SSNC ENV ADVS BKI BKFS CLGX ELLI LPS EPAY DFIN BR DST OSPN CASS ONLN DGIN APPF PAYS EVTC CPSS LPRO ENFN CWAN INTU'.split(),
    payroll_float='ADP PAYX PAYC PCTY CDAY DAY PYCR TNET NSP ASUR WDAY'.split(), services_to_finance='ACN CTSH G EXLS WNS GDYN VRTU SYNT IGTE CNDT CSC DXC TASK FIS'.split(), captive_finance='CAT PCAR SNA DE CNH CNHI HOG IBM XRX PBI NAV HPE DELL GM F FCAU CONN AAN RCII UPBD PRG EZPW FCFS CSH DFC MELI SE SHOP KAR OPLN HTZ CAR UHAL TGT DDS M KSS JWN'.split(),
    defence='HWM HWMN WWD KOPN TTMI ESE CRS ATI ARNC TGI DCO MOG.A MOG.B LASR OSIS VVX VEC PKE ATRO AIR SIF TATT CVU KAMN AIRI FLIR CUB VSAT MAXR DGI SPIR BKSY PL RDW LUNR ASTS NPK CMTL GHM OII API ISSC IEC RADA'.split(), media_and_adverts='YELP PUBM QNST MAX LIF ZD MSFT GHC SSP MDP GCI NXST TGNA SBGI GTN'.split(), food_drink_other='JJSF BRID GTBIF CURLF TCNNF CRLBF BNC MRAM COO ROP REAL CEG VST TLN HAIN ABBV LSCC MTSI AIN FEIM'.split())
WORD = re.compile(r'\bPAWN|CASH AMERICA|\bCREDIT|INSUR|ASSURANCE|SAVINGS|\bLOANS?\b|PAYROLL|PAYCHEX|AUTOMATIC DATA|DEFEN[CS]E|ARMAMENT|FIREARM|ORDNANCE|MUNITION|ADVERTIS|OUTDOOR MEDIA|BROADCAST|\bRADIO\b|TELEVISION|THEATRE|THEATER|CINEMA|MOVIE|\bFILMS?\b|\bRECORDS\b|\bMUSIC|ENTERTAIN|CIGAR|VINEYARD|\bWINES?\b|\bBEER|SPIRITS|\bGAMING|CASINO|RACEWAY|RACETRACK|\bHOTEL|\bPORK|NEWSPAPER|PLAYBOY|CANNAB|MARIJUANA|GREEN THUMB|CURALEAF|TRULIEVE|BITCOIN|CRYPTO|BISYS|SUNGARD|FISERV|CHECKFREE|S1 CORP|DIGITAL INSIGHT|ONLINE RESOURCES|CORILLIAN|JACK HENRY|FIRST DATA|NOVA CORP|NATIONAL DATA|CONCORD EFS|TOTAL SYSTEM|EQUIFAX|CERIDIAN|ADMINISTAFF|DOUBLECLICK|24.7 MEDIA|ENGAGE INC|AMERICA ONLINE|\bYAHOO')
inr = lambda s, R: np.array([any(a <= x <= b for a, b in R) for x in pd.to_numeric(s, errors='coerce').fillna(-1)])
def hand_ciks():
    t = {x for v in HAND.values() for x in v}; c = set()
    for e in ('design', 'oos', 'fresh'): m = pickle.load(open(f'{S}/{DIR[e]}/small.pkl', 'rb'))['meta']; c |= set(m.cik[m.ticker.isin(t)].astype('int64'))
    return c, t
def business(m, era):
    """static part: True = allowed"""
    c, t = hand_ciks(); k = m.cik_sec if 'cik_sec' in m else m.cik; bad = k.isin(c).values | inr(m.sic, SIC2 + (SIC_OLD if era in ('nineties', 'old') else [])) | m.name.fillna('').str.upper().str.contains(WORD, regex=True).values; return ~bad
def lines(f, s, T, N, hold=280):
    """[T, N] True = a filing of the last `hold` sessions shows a forbidden or doubtful line above the limit"""
    z = s.melt(['adsh', 'ax', 'p'], list(KIND), 'k', 'hit'); z = z[z.hit].groupby(['adsh', 'ax', 'k']).p.sum().groupby('adsh').max(); g = f[f.adsh.map(z).fillna(0).values > LIM['line']]; m = np.zeros((T + 1, N), 'i4'); np.add.at(m, (g.t.values, g.j.values), 1); np.add.at(m, (np.minimum(g.t.values + hold, T), g.j.values), -1); return m[:T].cumsum(0) > 0
def daily(f, v, T, N, tol=140): m = np.full((T, N), np.nan, 'f4'); m[f.t.values, f.j.values] = v; return pd.DataFrame(m).ffill(limit=tol).values
def ratios(f, mc, cik, col, T, C):
    """debt, cash, interest ratios and 'share count known'; f = filings (t, j, debt2, cash2, ii2, rb, stale), mc = old daily cap [T, stock]"""
    q = lambda k, tol=140: daily(f, f[k].values.astype('f4'), T, C, tol)[:, col]; mb = np.asarray(mc, 'f8') * pd.DataFrame(q('rb', 200)).fillna(1.).values; g = pd.DataFrame(mb.T).groupby(cik).transform('max').values.T; cap = pd.DataFrame(g).rolling(756, min_periods=40).mean().values; return q('debt2') / cap, q('cash2') / cap, q('ii2'), q('stale') < .5
def make(m, d, mc, x, s, era, parts=False):
    T, NS = len(d), len(m); biz = business(m, era)
    if era in ('nineties', 'old'): return np.broadcast_to(biz, (T, NS)).copy()
    u = np.array(sorted(m.cik.unique())); ci = pd.Series(range(len(u)), u); col = ci.reindex(m.cik).values; f = x[x.cik.isin(set(u))].copy(); eff = f.accepted.where(f.accepted.dt.hour < 16, f.accepted + pd.Timedelta('1D')).dt.normalize(); f['t'] = d.searchsorted(eff); f['j'] = f.cik.map(ci); f = f[f.t < T].sort_values('accepted'); dr, cr, ir, ok = ratios(f, mc, m.cik.values, col, T, len(u)); ln = lines(f, s, T, len(u))[:, col]
    with np.errstate(invalid='ignore'): h = (dr <= LIM['debt']) & (cr <= LIM['cash']) & (ir <= LIM['interest']) & ok & ~ln & biz[None]
    return (h, dict(dr=dr, cr=cr, ir=ir, ok=ok, ln=ln, biz=biz)) if parts else h
def inputs(era):
    p = f'{S}/{DIR[era]}'; s = pickle.load(open(f'{p}/small.pkl', 'rb')); y = era in ('nineties', 'old'); x = None if y else pd.read_parquet(f'{W}/filings.parquet'); q = None if y else pd.read_parquet(f'{W}/seg_all.parquet', columns=['adsh', 'ax', 'p', *KIND])
    if era == 'design': x = x[x.accepted < '2021-01-01']; q = q[q.adsh.isin(x.adsh)]
    return s['meta'], s['dates'], None if y else np.load(f'{p}/mc.npy', mmap_mode='r'), x, q
def build(era): h = make(*inputs(era), era); np.save(f'{W}/{era}.npy', h); print(era, h.shape, 'share of cells', round(float(h.mean()), 3))
def mask(era): return np.load(f'{W}/{era}.npy', mmap_mode='r')
def apply(D):
    h = np.asarray(mask(D['era'])[:len(D['dates'])]); assert h.shape == np.asarray(D['elig']).shape; E = {k: v for k, v in D.items() if not (isinstance(k, str) and k[:1] == '_') and isinstance(k, str)}; E['elig'] = np.asarray(D['elig']) & h; E['halal'] = np.asarray(D['halal']) & h; return E
def use(D):
    """makes E = apply(D) THE panel of its era in this process (P.load, X.load, caches) and lets v1's fitted models choose only among names of the new screen: predictions stay the frozen ones (features and percentiles of the old eligible set), rows outside the screen become nan. Call it before any style is built; one era per process"""
    import panel as P, sleeves as Z, s_day as G; X, M = P.X, Z.M; e = D['era']; E = apply(D); h = np.asarray(mask(e)[:len(D['dates'])]); P._C[e] = X._C[e, False] = E; M._R.pop(e, None); G._R.pop(e, None); fm, fg = M.edge, G.edge
    def em(Q, *a, **k): p = fm(Q, *a, **k); R = M.rows(Q['era'], Q); return np.where(h[R['t'], R['j']], p, np.nan) if Q['era'] == e else p                       # row t = after the close of t
    def eg(Q, *a, **k): p = fg(Q, *a, **k); R = G.rows(Q); return np.where(h[R['t'] - 1, R['j']], p, np.nan) if Q['era'] == e else p                                # row t = morning of t, screen of the close before
    M.edge, G.edge = em, eg; return E
def v1(era):
    """trades of the first version's styles on the new screen, same keys as lab.v1(era), cached in S/work/hyb2/screen/v1s_<era>.pkl; built in a process of its own"""
    f = f'{W}/v1s_{era}.pkl'
    if not os.path.exists(f):
        import subprocess; c = f"import sys; sys.argv = ['x', '{era}']; sys.path[:0] = ['{HERE}']; import lab as B, lock_hybrid as K, screen as Q, pickle; D = Q.use(K.load()); t = K.models(D); q = K.refill(D, K.L.sleeves_for(D, 'base', False, t)); q['calm'] = K.refill(D, K.L.sleeves_for(D, 'base', True, t, only=['night']))['night']; pickle.dump(q, open('{f}', 'wb'))"; subprocess.run([sys.executable, '-W', 'ignore', '-c', c], check=True)
    return pickle.load(open(f, 'rb'))
def test(era, cuts=4):
    """scrambles every filing accepted after the open of day k, every cap after day k: the mask up to and including day k must stay"""
    m, d, mc, x, s = inputs(era); a = make(m, d, mc, x, s, era); r = np.random.default_rng(0)
    if x is None: print(era, 'static business part, nothing dated'); return
    for k in np.linspace(len(d) * .3, len(d) * .95, cuts).astype(int):
        y = x.copy(); z = np.array(mc, 'f8'); late = (y.accepted >= d[k] + pd.Timedelta('16h')).values
        for c in ('debt2', 'cash2', 'ii2', 'rb'): y.loc[late, c] = r.permutation(np.array(y.loc[late, c])) * r.uniform(0, 5)
        z[k + 1:] *= r.uniform(.1, 10, z[k + 1:].shape); q = s.copy(); w = q.adsh.isin(set(y.adsh[late])).values
        for c in KIND: q.loc[w, c] = r.random(w.sum()) < .5
        b = make(m, d, z, y, q, era); assert (a[:k + 1] == b[:k + 1]).all(); print(era, d[k].date(), 'mask unchanged up to the cut; changed cells after it', int((a[k + 1:] != b[k + 1:]).sum()))
if __name__ == '__main__': globals()[sys.argv[1]](sys.argv[2])
