"""US market playbook by market state, whole halal US list (long only, no leverage, idle money is cash at 0%). Decide at close t, trade at open t+1.
 state (close of t)                                                                                        book for that state (12 equal names unless stated)
 4 rebound  63 sessions from the first close with more than half of the eligible names above their 50-day   growth leaders with high beta: rank of 126-session return + rank of revenue growth + rank of beta
            average after stress (bear state, or fewer than 15% above it) in the last 63 sessions
 3 bear     SPY 10% or more below its 252-day high and below its 200-day average                             the whole halal list, equal weight (no leader, dip, low-risk or cash rule beat it in both sub-periods)
 2 nervous  SPY 5% off its high, or 20-day volatility >= 15%, or fewer than 40% of names above the average   pullback: biggest 3/5/10-session losers with high beta, reviewed daily (pay for providing liquidity)
 1 good     the rest                                                                                         growth leaders: rank of 126-session return + rank of yearly revenue growth
 A quieter state needs 3 closes in a row; bear and rebound start at once. Leader books are reviewed once a week. A name goes when it leaves the top 36 of its ranking, closes 25% below its best close since purchase (leaders only), or loses its
 halal flag; winners are trimmed only on a change of book (a kept name above 1.5 x its target weight goes back to it). The account is run as five equal parts, reviewed on five successive sessions, so no single review day decides the result. Revenue growth uses accounts at least 100 days old (or filed).
 clean() repairs the data file: stray quotes, crashes booked as splits, splits booked as crashes, fund tickers.
build(start, end, fee_mult, delay, draw) -> NAV, 1.0 on the session before `start`. draw >= 1: every number jittered by up to 20%. Optional: last (truncate the file), drop / only (entities), books {state: 0 leaders, 1 pullback, 2 leaders + beta, 3 equal weight}, score (replace all rankings), parts, detail."""
import sys, os, functools, warnings; warnings.filterwarnings("ignore")
G = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [G + "/lib"]
import numpy as np, pandas as pd, numba as nb, broad
P0 = dict(mom=126, w_grow=1., w_beta=1., beta_n=252, qa=3, qb=5, qc=10, w_dip=2., K=12, keep=3., trail=.25, week=5, ew_step=21, hi=252, trend=200, br_n=50, bear=.10, wash=.15, thrust=.50, hold=63, look=63, corr=.05, vol=.15, vol_n=20, weak=.40, conf=3, fee=.0010)
FUNDS = set("SPY IVV VOO VTI QQQ IWM IWB IWV IWF IWD IWR IWO IWN IJH IJR IJS IJT MDY DIA RSP EEM EFA IEMG IEFA VWO VEA VEU VGK VPL ACWI ACWX CWI VXUS EWJ EWZ EWG EWU EWT EWY EWW EWH EWA EWC EWP EWI EWQ EWS EWM EZA EZU EPI INDA FXI MCHI KWEB ASHR RSX ILF AAXJ EDC EDZ YINN YANG TNA TZA TQQQ SQQQ UPRO SPXU SPXL SPXS SSO SDS QLD QID UDOW SDOW DDM FAS FAZ ERX ERY TECL TECS SOXL SOXS LABU LABD NUGT DUST JNUG JDST UVXY TVIX VXX SVXY VIXY GLD IAU SLV GDX GDXJ SIL USO UNG UCO SCO BNO DBC DBA XLK XLF XLE XLV XLI XLY XLP XLB XLU XLRE XLC XBI IBB XOP OIH XME XRT XHB ITB KRE KBE SMH SOXX IGV VGT VHT VNQ IYR ITA IHI HACK CIBR SKYY BOTZ ARKK ARKG ARKW ARKQ ARKF TAN ICLN PBW FAN LIT REMX URA MJ JETS KBA HEDJ DXJ PALL PPLT TLT IEF SHY AGG BND LQD HYG JNK BIL SHV EMB TIP MUB MOO COPX SPLV USMV QUAL MTUM VLUE SCHD SCHB SCHX SCHF SCHE VIG VYM VTV VUG VO VB VBR VBK VV".split())
class _F: pass
prev = lambda X: np.vstack([np.full((1, X.shape[1]), np.nan), X[:-1]])
def roll(X, n, f, mp=None): return getattr(pd.DataFrame(X).rolling(n, min_periods=mp or int(n * .8)), f)().values
def rank(X, E): return pd.DataFrame(np.where(E, X, np.nan)).rank(axis=1, pct=True).values

@functools.lru_cache(maxsize=2)
def data(last=None):
    """names that were ever eligible, with the file's cleaning errors repaired. Every repair looks at that day only and rescales EARLIER prices."""
    D = broad.load(); T = len(D.idx) if last is None else D.idx.searchsorted(pd.Timestamp(last), "right"); k = np.flatnonzero(D.EL[:T].any(0) & np.array([e.split("#")[0] not in FUNDS for e in D.ent])); f = _F(); f.ent = D.ent[k]
    same = lambda C, V: np.vstack([np.zeros((1, C.shape[1]), bool), (C[1:] == C[:-1]) & (V[1:] == V[:-1]) & (V[1:] > 0)]); L = D.LIQ[:T]; day = np.flatnonzero(2 * (same(D.C[:T], D.DV[:T]) & L).sum(1) <= np.maximum(L.sum(1), 1)); T = len(day); f.idx = D.idx[day]   # audit fix: close AND dollar volume equal to the day before = copied bar (holidays, missing days); a session that is mostly copies is dropped
    C, O, P, DV, OK, EL, LIQ, f.GROW = (getattr(D, a)[day][:, k] for a in ("C", "O", "P", "DV", "OK", "EL", "LIQ", "GROW")); f.spy = pd.Series(D.spy[day]).ffill().values; cp = same(C, DV); C[cp] = np.nan; O[cp] = np.nan   # a single copied bar did not trade
    q = DV / prev(roll(DV, 60, "median", 20)); liq = np.nan_to_num(prev(LIQ.astype(float))) > 0; sr = np.r_[0, f.spy[1:] / f.spy[:-1] - 1]; f.log = []
    def note(kind, w): f.log.extend((kind, f.idx[t], f.ent[j]) for t, j in zip(*np.where(w)))
    bad = liq & (q < .02) & (np.abs(C / prev(pd.DataFrame(C).ffill(limit=5).values) - 1) > .15); note("bad print", bad); C[bad] = np.nan; O[bad] = np.nan                                       # a stray quote on almost no volume
    c1 = prev(pd.DataFrame(C).ffill(limit=5).values); r = C / c1; fac = P / prev(pd.DataFrame(np.where(bad, np.nan, P)).ffill(limit=5).values) / r; M = np.ones(C.shape)
    for g in (2 / 3, .5, 1.5, 2.): w = liq & (np.abs(fac / g - 1) < .01) & (q > 4); M[w] = fac[w]; note("false split", w)                                                                        # a 'split' on 4x volume was a crash (or a jump)
    for g in (.5, 1 / 3, 2 / 3): w = liq & (np.abs(fac - 1) < .01) & (np.abs(r / g - 1) < .03) & (np.abs(O / c1 / g - 1) < .03) & (q < 2) & (sr > -.025)[:, None]; M[w] = 1 / r[w]; note("missed split", w)   # a clean 1/2, 1/3, 2/3 gap on normal volume was a split
    s = np.exp(np.vstack([np.cumsum(np.log(np.where(np.isfinite(M) & (M > 0), M, 1.))[::-1], 0)[::-1][1:], np.zeros((1, C.shape[1]))])); C, O = C / s, O / s
    f.C, f.O, f.P, f.OK, f.EL = C, O, P, OK, EL & ~bad; f.CF = pd.DataFrame(C).ffill(limit=5).values; h = np.isfinite(C); f.last = np.where(h.any(0), T - 1 - h[::-1].argmax(0), -1); f.last[f.last >= T - 6] = T + 9
    return f

def states(f, p):
    s = pd.Series(f.spy); dd = (s / s.rolling(p["hi"], min_periods=int(p["hi"] * .8)).max() - 1).values; v = (s.pct_change().rolling(p["vol_n"]).std() * 252 ** .5).values; ma = s.rolling(p["trend"], min_periods=int(p["trend"] * .8)).mean().values
    n = f.EL.sum(1); b = np.where(n > 50, (f.EL & (f.CF > roll(f.CF, p["br_n"], "mean"))).sum(1) / np.maximum(n, 1), np.nan)
    B = (dd <= -p["bear"]) & (f.spy < ma); W = b < p["wash"]; raw = np.where(B, 3, np.where((dd <= -p["corr"]) | (v >= p["vol"]) | (b < p["weak"]), 2, 1)); st = np.zeros(len(raw), int); cur, c, until, ls = 1, 0, -1, -999
    for t in range(len(raw)):
        if W[t]: ls = t; until = -1
        elif b[t] > p["thrust"] and until < t and t - ls <= p["look"]: until = t + p["hold"]; ls = -999
        elif B[t] and until < t: ls = t
        if until >= t: cur, c = 4, 0
        elif raw[t] == 3: cur, c = 3, 0
        elif cur == 4: cur, c = raw[t], 0
        elif raw[t] != cur:
            c += 1
            if c >= p["conf"]: cur, c = raw[t], 0
        else: c = 0
        st[t] = cur
    return st

@nb.njit(cache=True)
def engine(O, C, P, OK, EL, last, S, book, K, keep, trail, step, i0, i1, fee, delay, off):
    """one part of the account. book[t] picks the ranking S[m]; the last book is 'everything eligible, equal weight'. Weight 1/K (set at purchase or when the book changes) or 1/number eligible (reset every step[m] sessions)."""
    T, N = C.shape; n = np.zeros(N); lp = np.zeros(N); pk = np.zeros(N); sell = np.zeros(N); buy = np.zeros(N); nav = np.ones(T); expo = np.zeros(T); pnl = np.zeros(N); cash = 1.; eq = 1.; old = -1; turn = 0.; X = len(S); hit = np.zeros((delay + 1, N), np.bool_)
    for t in range(max(i0 - 6, 0), i0):
        for j in range(N):
            if np.isfinite(C[t, j]): lp[j] = C[t, j]
    for t in range(i0 - 1, i1 + 1):
        if t >= i0:
            need = 0.
            for j in range(N):
                g = np.isfinite(O[t, j]) and O[t, j] > 0
                if sell[j] > 0 and n[j] > 0 and g: v = n[j] * sell[j] * O[t, j]; cash += v * (1 - fee); n[j] = 0. if sell[j] >= 1 else n[j] * (1 - sell[j]); turn += v / eq; pnl[j] += v * (1 - fee) / eq
                if buy[j] > 0 and g: need += buy[j] * (1 + fee)
                elif buy[j] > 0: buy[j] = 0.
            q = min(1., cash / need) if need > 0 else 0.
            for j in range(N):
                if buy[j] > 0:
                    b = buy[j] * q
                    if n[j] == 0: pk[j] = O[t, j]; hit[:, j] = False
                    n[j] += b / O[t, j]; cash -= b * (1 + fee); turn += b / eq; pnl[j] -= b * (1 + fee) / eq
        val = 0.
        for j in range(N):
            if np.isfinite(C[t, j]): lp[j] = C[t, j]
            if n[j] > 0:
                if last[j] <= t:                                                                  # stopped trading: last close, minus 30% if it was in distress
                    p60 = np.nan
                    for u in range(max(t - 60, 0), max(t - 65, -1), -1):
                        if np.isfinite(C[u, j]): p60 = C[u, j]; break
                    x = n[j] * lp[j] * (.7 if P[min(last[j], t), j] < 3 or (np.isfinite(p60) and lp[j] < .5 * p60) else 1.) * (1 - fee); cash += x; pnl[j] += x / eq; n[j] = 0.
                else: val += n[j] * lp[j]; pk[j] = max(pk[j], lp[j])
        eq = cash + val; nav[t] = eq; expo[t] = val / eq
        if t == i1:
            for j in range(N): pnl[j] += n[j] * lp[j] / eq
            break
        d = max(t - delay, 0); m = book[d]; ch = m != old; old = m; all_ = m == X; sell[:] = 0.; buy[:] = 0.; dec = ch or ((t + off) % step[m]) == 0; rk = np.full(N, 10 ** 6); ne = 0; top = 0; o = np.zeros(1, np.int64)
        for j in range(N): ne += EL[d, j]; hit[t % (delay + 1), j] = n[j] > 0 and lp[j] < pk[j] * (1 - trail[book[t]])   # audit fix: the stop waits for `delay` like every other decision
        if dec:
            s = S[0 if all_ else m, d]; z = np.where(EL[d], np.where(np.isfinite(s) | all_, 0. if all_ else 1., np.nan) * np.where(np.isfinite(s), -s, 0.), np.nan); o = np.argsort(np.where(np.isfinite(z), z, 1e9), kind="mergesort")
            for i in range(N):
                j = o[i]
                if not np.isfinite(z[j]): break
                rk[j] = i + 1; top = i + 1
        k = N if all_ else K; lim = N if all_ else (K if ch else keep); g = 1. / max(ne, 1) if all_ else 1. / K; held = 0
        for j in range(N):
            if n[j] > 0:
                w = n[j] * lp[j] / eq
                if (not OK[d, j]) or hit[(t - delay) % (delay + 1), j] or (dec and rk[j] > lim): sell[j] = 1.
                else:
                    held += 1
                    if (ch or (dec and all_)) and abs(w - g) > .5 * g:
                        if w > g: sell[j] = 1 - g / w
                        else: buy[j] = (g - w) * eq
        for i in range(top):
            if held >= k: break
            j = o[i]
            if n[j] > 0 or last[j] <= t or not np.isfinite(C[t, j]): continue
            buy[j] = eq * g; held += 1
    return nav, expo, pnl, turn

def params(draw):
    p = dict(P0)
    if draw:
        r = np.random.default_rng(draw)
        for k, v in P0.items():
            if k != "fee": p[k] = type(v)(round(v * r.uniform(.8, 1.2))) if isinstance(v, int) else v * r.uniform(.8, 1.2)
    p["conf"] = max(p["conf"], 1); return p

@functools.lru_cache(maxsize=4)
def beta(last, w):
    f = data(last); R = np.vstack([np.full((1, f.C.shape[1]), np.nan), f.CF[1:] / f.CF[:-1] - 1]); r = np.r_[np.nan, f.spy[1:] / f.spy[:-1] - 1]; x = np.where(np.isfinite(R), r[:, None], np.nan); m = lambda A: roll(A, w, "mean", min(200, w)); return (m(R * x) - m(R) * m(x)) / (m(x * x) - m(x) ** 2)

@functools.lru_cache(maxsize=24)
def signals(draw, last, only, drop):
    f = data(last); p = params(draw); E = f.EL.copy()
    if only is not None: E &= np.isin(f.ent, only)
    if drop: E &= ~np.isin(f.ent, drop)
    def ret(n): m = np.full(f.C.shape, np.nan); m[n:] = f.CF[n:] / f.CF[:-n] - 1; return rank(m, E)
    lead = ret(p["mom"]) + p["w_grow"] * rank(f.GROW, E); b = rank(beta(last, p["beta_n"]), E); dip = 1 - (ret(p["qa"]) + ret(p["qb"]) + ret(p["qc"])) / 3
    return p, E, np.stack([lead, p["w_dip"] * dip + p["w_beta"] * b, lead + p["w_beta"] * b]), states(f, p)

BOOKS = {1: 0, 2: 1, 3: 3, 4: 2}
def build(start, end, fee_mult=1.0, delay=0, draw=0, last=None, drop=(), only=None, books=None, score=None, parts=(0, 1, 2, 3, 4), detail=False):
    f = data(last); p, E, S, st = signals(draw, last, only, tuple(drop)); i0 = max(f.idx.searchsorted(pd.Timestamp(start)), 1); i1 = f.idx.searchsorted(pd.Timestamp(end), "right") - 1; S = S if score is None else score
    book = np.array([(books or BOOKS)[x] for x in st], dtype=np.int64); step = np.array([p["week"], 1, p["week"], p["ew_step"]], dtype=np.int64); trail = np.array([p["trail"], 9., p["trail"], 9.])
    r = [engine(f.O, f.C, f.P, f.OK, E, f.last, S, book, p["K"], int(round(p["keep"] * p["K"])), trail, step, i0, i1, p["fee"] * fee_mult, delay, o) for o in parts]; nav = pd.Series(np.mean([x[0][i0 - 1:i1 + 1] for x in r], 0), f.idx[i0 - 1:i1 + 1])
    return dict(nav=nav, expo=pd.Series(np.mean([x[1][i0 - 1:i1 + 1] for x in r], 0), nav.index), pnl=pd.Series(np.mean([x[2] for x in r], 0), f.ent), turn=np.mean([x[3] for x in r]) / (len(nav) / 252), state=pd.Series(st[i0 - 1:i1 + 1], nav.index)) if detail else nav
