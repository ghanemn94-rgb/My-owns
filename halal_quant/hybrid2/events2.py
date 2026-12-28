"""Company events of the second hybrid: results releases bought in the OPENING AUCTION.   import events2 as E; D = screen.apply(lab.load(era)); E.swing2(D), E.burst2(D) -> trades in account.COLS (one row per trade; w = share of the sleeve's budget)
Signal (known at 09:28)    results release (8-K item 2.02) since the last close, eligible name, 20-day dollar volume >= $10M, last pre-market price >= 5% above the close. Score = percentile, among the releases of the 504 sessions before, of rank(reaction) + rank(price after the reaction / highest close of 252 days). Bought when the score is in the top 30%.
swing2                     4 slots of 25%, 40 sessions, out in the closing print of the day whose 15:50 price is 8 daily volatilities under the highest close; when full the position with the smallest remaining expectation is sold in the opening print and the new one bought at 09:35; no purchase while SPY is more than 10% under its 200-day mean
burst2                     the best two of the morning (one: all the budget, two: half each), out in the closing auction of the next session
Order                      limit order for the opening auction 3% above the 09:28 price (cost kind 'moo' from $100M a day, otherwise two half-spreads as in v1). entry='p0935' / 'p1000' = later purchase
Seen and dropped           walk-forward models (ridge, trees), pre-market volume as third part of the score (only complete at 09:30), company memory, industry reaction, small reactions under 5%, other 8-K items / 13D / gaps without results, days 2-10 after the release: results/hybrid2/events2_<era>.csv has every account run
python3 events2.py final old|design   (table against v1)      trunc old|design   (no-look-ahead test, about 5 GB)      prior old|design   (writes the reference events the next era starts with)"""
import os, sys, glob, pickle; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import numpy as np, pandas as pd, lab as B, two_events as V, s_swing as W_, execution as X2; A, P, X = B.A, B.P, B.X; S = A.SLOT; W = f'{B.OUT}/events2'; os.makedirs(W, exist_ok=True); f4 = 'float32'
NONE = pd.DataFrame(columns=A.COLS); lag, roll = V.lag, V.roll
def sic2(D): return pd.to_numeric(D['meta'].sic, errors='coerce').fillna(0).values.astype(int) // 100
def base(D):
    """daily causal matrices (row t = after the close of t) used by every event table"""
    if '_e2' in D: return D['_e2']
    Q = V.prep(D); ff = Q['ff']; pc = np.asarray(D['pc'], f4); o, c = Q['o'], Q['c']; F = {}; on = np.clip(o / pc - 1, -.3, .3); iday = np.clip(c / o - 1, -.3, .3); F['on63'] = roll(on, 63, 'mean', 30); F['id63'] = roll(iday, 63, 'mean', 30); F['on10'] = roll(on, 10, 'mean', 6); F['id10'] = roll(iday, 10, 'mean', 6)
    r = np.log(ff / lag(ff)); F['up63'] = roll((r > 0).astype(f4), 63, 'mean', 30); F['vol20'] = roll(r, 20, 'std', 10); F['max21'] = roll(np.exp(r) - 1, 21, 'max', 10); F['lo252'] = ff / roll(ff, 252, 'min', 120); F['s50'] = ff / roll(ff, 50, 'mean', 30); F['m10'] = ff / lag(ff, 10) - 1; F['ladvg'] = np.log(np.maximum(np.asarray(D['adv'], f4), 1e5)) - np.log(np.maximum(lag(np.asarray(D['adv'], f4), 60), 1e5))
    spy = pd.Series(np.asarray(D['SPY'], float)); F['spy200'] = (spy / spy.rolling(200, min_periods=100).mean() - 1).values; F['spy5'] = (spy / spy.shift(5) - 1).values; F['spy21'] = (spy / spy.shift(21) - 1).values; F['spyv'] = np.log(spy).diff().rolling(21, min_periods=10).std().values
    E = Q['E']; F['E'] = E; el = lag(E.astype(f4)) > 0; F['el'] = el; m = lambda M: np.array([np.nanmean(np.clip(M[t][el[t]], -.3, .3)) if el[t].any() else np.nan for t in range(len(M))]); F['mgap'] = m(o / pc - 1); F['br50'] = np.array([np.nanmean((F['s50'][t] > 1)[E[t]]) if E[t].any() else np.nan for t in range(len(E))]); F['m35'] = m(np.asarray(D['p0935'], f4) / pc - 1); D['_e2'] = F; return F
def pre28(D):
    """[day, stock] last trade of 04:00-09:27 (split-adjusted); an era without the minute matrices of minutes2.py falls back to the last trade before 09:30"""
    if '_p28' not in D: f = f"{X2.CL}{D['era'].replace('mirror_', '')}/pre28.npy"; ok = os.path.exists(f); D['_p28'] = np.load(f, mmap_mode='r') if ok else D['pre_c']; ok or print('events2: no pre28 matrix for', D['era'], '- the last trade before 09:30 is used')
    return D['_p28']
def attach(D, a):
    """a: DataFrame R j ...; adds what is known at 09:35 of R (row R-1, pre-market, opening print, 09:35). r28 = last trade before 09:28 over the previous close (needs the minute matrices of execution.py; without them the last trade before 09:30)"""
    a = a.copy(); Q = V.prep(D); F = base(D); R, j = a.R.values, a.j.values; p = R - 1; at = lambda M, r: np.asarray(M)[r, j].astype(float); pc = Q['ff'][p, j].astype(float); a['el'] = Q['E'][p, j]; a['px'] = at(D['raw_c'], p); a['adv'] = at(D['adv'], p)
    for k in ('vol', 'm5', 'm21', 'm63', 'm126', 'm252', 'hi252', 's200'): a[k] = at(Q[k], p)
    for k in ('on63', 'id63', 'on10', 'id10', 'up63', 'vol20', 'max21', 'lo252', 's50', 'm10', 'ladvg'): a[k] = at(F[k], p)
    for k in ('spy200', 'spy5', 'spy21', 'spyv', 'br50'): a[k] = F[k][p]
    for k in ('mgap', 'm35'): a[k] = F[k][R]
    a['r1'] = pc / Q['ff'][R - 2, j] - 1; a['rv1'] = at(D['v'], p) / at(Q['v50'], R - 2); a['ah'] = at(D['post_c'], p) / at(D['c'], p) - 1; a['pre'] = at(D['pre_c'], R) / pc - 1; a['r28'] = at(pre28(D), R) / pc - 1; a['hi28'] = a.hi252 * (1 + a.r28); a['prv'] = np.nan_to_num(at(D['pre_v'], R)) / at(Q['v50'], p); a['gap'] = at(D['o'], R) / pc - 1; a['r35'] = at(D['p0935'], R) / pc - 1; a['f5'] = (1 + a.r35) / (1 + a.gap) - 1; a['sic'] = sic2(D)[j]
    v = np.clip(np.nan_to_num(a.vol.values, nan=.03), .008, .1); a['z35'] = (a.r35 - a.m35) / v; a['fz'] = a.f5 / v; a['hi35'] = a.hi252 * (1 + a.r35); a['ladv'] = np.log(np.maximum(a.adv, 1e5)); a['lpx'] = np.log(np.maximum(a.px, .5)); a['year'] = D['dates'].year.values[R]; return a
HZ = [0, 1, 2, 3, 5, 10, 20, 40, 60]
def forward(D, a, entry='p0935'):
    """study only: gross returns from the entry clock of R: d0 = 15:50, n1 = next open, b1 = 15:30 of R+1, c<h> = close of R+h; x_ = minus the average eligible stock at the same clock"""
    Q = V.prep(D); T = len(Q['c']); R, j = a.R.values, a.j.values; E0 = np.asarray(D[entry], f4); pe = E0[R, j].astype(float); el = base(D)['el']; out = {}
    def add(n, M, h):
        i = np.minimum(R + h, T - 1); px = np.asarray(M)[i, j].astype(float); q, to = V.exitpx(D, R + h, j, 'c'); px = np.where(np.isfinite(px) & (to == i), px, q); y = px / pe - 1; y[(R + h) >= T] = np.nan; m = np.full(T, np.nan)
        for t in np.unique(R):
            if t + h < T: w = el[t]; z = np.asarray(M[t + h])[w] / E0[t][w] - 1; m[t] = np.nanmean(np.clip(z, -.6, .8))
        out['g_' + n] = y; out['x_' + n] = np.clip(y, -1, 2) - m[R]
    add('d0', np.asarray(D['p1550'], f4), 0); add('n1', Q['o'], 1); add('b1', np.asarray(D['p1530'], f4), 1)
    for h in HZ: add(f'c{h}', Q['ff'], h)
    return pd.concat([a, pd.DataFrame(out, index=a.index)], axis=1)
def releases(D):
    """results releases public before 09:28 of R (ses pm / am), with memory of the company's earlier releases"""
    if '_rel2' in D: return D['_rel2']
    v = V.table(D)[['cik', 'R', 'j', 'ses', 'tmin', 'age', 'late']]; v = v[v.R > 1].sort_values(['cik', 'R']).reset_index(drop=True); Q = V.prep(D); F = base(D); ff = Q['ff']; T = len(ff); R, j = v.R.values, v.j.values; pc = ff[R - 1, j].astype(float); day = ff[R, j] / pc - 1; el = F['el']
    M = np.vstack([np.full((1, ff.shape[1]), np.nan, f4), ff[1:] / ff[:-1] - 1]); mk = np.array([np.nanmean(np.clip(M[t][el[t]], -.5, .5)) if el[t].any() else 0. for t in range(T)]); cm = np.cumsum(np.nan_to_num(mk)); v['day'] = day - mk[R]; G = v.groupby('cik')
    for k in (1, 2, 3, 4): v[f'pd{k}'] = G.day.shift(k)
    v['pavg'] = v[['pd1', 'pd2', 'pd3', 'pd4']].mean(axis=1).values; v = v[(v.ses != 'in') & ~((v.ses == 'am') & (v.tmin >= 568))].drop(columns='day'); a = attach(D, v); a = a[~(a.r28.abs() >= 1.)].sort_values(['R', 'j']).reset_index(drop=True); D['_rel2'] = a; return a
def rank(v, R, w=504, least=60):
    """percentile of each event's value among the events of the w sessions before its own"""
    R = np.asarray(R); v = np.asarray(v, float); o = np.argsort(R, kind='stable'); r, x = R[o], v[o]; out = np.full(len(v), np.nan)
    for t in np.unique(r):
        a, b, c = np.searchsorted(r, [t - w, t, t + 1]); p = x[a:b]; p = np.sort(p[np.isfinite(p)])
        if len(p) >= least: z = x[b:c]; out[b:c] = np.where(np.isfinite(z), (np.searchsorted(p, z, 'left') + np.searchsorted(p, z, 'right')) / 2 / len(p), np.nan)
    q = np.full(len(v), np.nan); q[o] = out; return q
def comp(a, fs, w=504):
    """percentile of the sum of percentiles; '-x' = low is good, unknown = middle; nan while the history is too short"""
    c = sum((np.nan_to_num(rank(a[f.strip('-')], a.R, w), nan=.5) - .5) * (-1 if f[0] == '-' else 1) for f in fs); return np.nan_to_num(rank(c, a.R, w), nan=0.)
GH, GHP = ('r28', 'hi28'), ('r28', 'hi28', 'prv')
def prior(D):
    """events of the last 504 sessions of the era before this one (R < 0): the percentiles then work from the first morning"""
    e = D['era'].replace('mirror_', ''); c = ['old', 'design', 'oos', 'fresh']; c = c[:c.index(e)][::-1] if e in c else []
    for q in c:
        if os.path.exists(f := f'{B.RES}/events2_prior_{q}.csv'): return pd.read_csv(f)
    return None
def save_prior(D): a = releases(D); n = D['dates'].searchsorted(pd.Timestamp(X.WIN[D['era']][1]), 'right'); a = a[a.el & (a.adv >= 5e6) & (a.r28 >= .02) & (a.R >= n - 504) & (a.R < n)]; a = a[['R', 'adv', *GHP]].round(6).assign(R=a.R - n); a.to_csv(f"{B.RES}/events2_prior_{D['era']}.csv", index=False); return a
def signals(D, fs=GH, lo=.05, adv=1e7, pr=True):
    """releases with a pre-market reaction of lo or more in eligible names above adv dollars a day; u = percentile of the score among the events of the 504 sessions before. GH is known at 09:28; prv (pre-market volume to 09:30) only at 09:30, so GHP is for purchases from 09:35 on"""
    k = f'_sig_{fs}_{lo}_{adv}_{pr}'
    if k not in D: a = releases(D); f = lambda a: a[(a.adv >= adv) & (a.r28 >= lo)]; a = f(a[a.el]); z = prior(D) if pr else None; n = 0 if z is None else len(z := f(z)); a = pd.concat([z, a], ignore_index=True) if n else a.reset_index(drop=True); a['u'] = comp(a, fs); a = a.iloc[n:].reset_index(drop=True); a[['R', 'j', 'year']] = a[['R', 'j', 'year']].astype(int); D[k] = a
    return D[k].copy()
def buy(D, R, j, entry, lim=.03, ref=None):
    """fill, clock slot and cost kind of a purchase. 'o' = limit order for the opening auction, lim above the 09:28 price (names under $100M a day: two half-spreads as in v1); not filled = nan"""
    if entry != 'o': return np.asarray(D[entry])[R, j].astype(float), np.full(len(R), S[entry]), np.full(len(R), 'mid' if entry in ('p1030', 'p1200') else 'open', object)
    p = np.asarray(D['o'])[R, j].astype(float); p = np.where(p <= ref * (1 + lim), p, np.nan) if ref is not None else p; return p, np.zeros(len(R), int), np.where(np.nan_to_num(np.asarray(D['adv'])[R - 1, j]) >= X2.ADV_OPEN, 'moo', 'open').astype(object)
def ref28(D, s): return np.asarray(D['pc'])[s.R.values, s.j.values].astype(float) * (1 + s.r28.values)
def fast(D, s, out='n1530', nmax=2, wmax=1., entry='o', lim=.03):
    """the best nmax events of each morning (s: R j score), equal parts, at most wmax each. out: 'c' = closing auction of the same day, 'p1550' = same day 15:50, 'n1530' = 15:30 of the next session, 'n0' = next opening print, 'n7' = next closing auction"""
    T = len(D['dates']); L = V.last(D); s = s[s.R + 2 < T].sort_values(['R', 'score'], ascending=[True, False], kind='stable'); s = s[s.groupby('R').cumcount() < nmax]; w = np.minimum(1. / s.groupby('R').j.transform('size').values, wmax); R, j = s.R.values, s.j.values; pi, si, ki = buy(D, R, j, entry, lim, ref28(D, s) if entry == 'o' else None); c = np.asarray(D['c'])[R, j].astype(float)
    if out in ('c', 'p1550'): q = c if out == 'c' else np.asarray(D['p1550'])[R, j].astype(float); g = np.isfinite(q); po, to, so, ko = np.where(g, q, c), R, np.where(g & (out != 'c'), 6, 7), 'moc' if out == 'c' else 'close'
    else:
        po, to = V.exitpx(D, R + 1, j, 'c'); dead = to > L[j]; q = np.asarray(D[{'n1530': 'p1530', 'n0': 'o', 'n7': 'c'}[out]])[np.minimum(to, T - 1), j].astype(float); g = np.isfinite(q) & ~dead; po = np.where(g, q, po); so = np.where(dead, 0, np.where(g, {'n1530': 5, 'n0': 0, 'n7': 7}[out], 7)); ko = np.where(g, {'n1530': 'mid', 'n0': 'open', 'n7': 'moc'}[out], 'close')
    x = pd.DataFrame(dict(t_in=R, s_in=si, j=j, t_out=to, s_out=so, px_in=pi, px_out=po, k_in=ki, k_out=ko, score=s.score.values, w=w)); return x[np.isfinite(x.px_in) & np.isfinite(x.px_out)][A.COLS].reset_index(drop=True)
def book(D, s, K=4, hold=40, trail=8., entry='o', swap='p0935', tilt=0., wmax=None, margin=0., lim=.03):
    """K slots. s: R j score (expected value of the whole holding time). Bought at `entry` of R, sold in the closing auction after `hold` sessions or in the closing print of the first day whose 15:50 price is `trail` daily volatilities under the highest close since the purchase.
    When all slots are taken, the position with the smallest remaining expectation (score x share of the holding time left) is sold in the opening print if the new score beats it by `margin`; its money buys the new name at `swap` (money of an opening sale cannot pay for a purchase in the same auction). weight = 1/K x (score / median score so far)^tilt, at most wmax"""
    Q = V.prep(D); T = len(Q['c']); L = V.last(D); s = s.sort_values(['R', 'score'], ascending=[True, False], kind='stable'); R_, J_ = s.R.values, s.j.values; px, to = W_.stops(D, R_, J_, hold, trail); PI = [buy(D, R_, J_, k, lim, ref28(D, s) if k == 'o' else None) for k in (entry, swap)]; live = []; out = []; wmax = wmax or 2. / K; seen = []; O = np.asarray(D['o'])
    for i, (r, q, sc, x, t) in enumerate(zip(R_, J_, s.score.values, px, to)):
        live = [z for z in live if z['t_out'] > r or (z['t_out'] == r and not z['dead'])]; seen.append(sc); k = 0
        if r >= T - 1 or t <= r or any(z['j'] == q for z in live): continue
        if len(live) >= K:
            old = [z for z in live if z['t_in'] < r and np.isfinite(O[r, z['j']])]; k = 1; left = lambda z: z['score'] * (1 - (r - z['t_in']) / (hold + 1))
            if not old: continue
            z = min(old, key=left)
            if sc < left(z) + margin or not np.isfinite(PI[1][0][i]): continue
            live.remove(z); z.update(t_out=r, s_out=0, px_out=float(O[r, z['j']]), k_out='open')
        if not np.isfinite(PI[k][0][i]): continue
        dead = t > L[q]; w = min(wmax, (max(sc, 1e-9) / max(np.median(seen[-250:]), 1e-9)) ** tilt / K); z = dict(t_in=r, s_in=int(PI[k][1][i]), j=q, t_out=t, s_out=0 if dead else 7, px_in=float(PI[k][0][i]), px_out=x, k_in=PI[k][2][i], k_out='moc' if t == r + hold else 'close', score=sc, w=w, dead=dead); live.append(z); out.append(z)
    y = pd.DataFrame(out)[A.COLS] if out else NONE.copy(); return y[np.isfinite(y.px_out.astype(float))].reset_index(drop=True)
def other(D, lo=.05, adv=1e7, kinds=None):
    """study only: mornings with a pre-market move of lo or more and NO results since the last close; kinds = only with one of these filings of data.sec.gov since the last close (needs W/sec_*.parquet), None = all"""
    F = base(D); Q = V.prep(D); v = V.table(D); T, N = Q['ff'].shape; r = np.asarray(pre28(D), f4) / np.asarray(D['pc'], f4) - 1; rs = np.zeros((T, N), bool); rs[v.R.values, v.j.values] = True; m = F['el'] & (lag(np.asarray(D['adv'], f4)) >= adv) & (r >= lo) & (r < 1) & ~rs; m[:3] = False; m[1:] &= ~rs[:-1]; R, j = np.where(m); a = pd.DataFrame(dict(R=R, j=j, ses='am', tmin=0.))
    if kinds is not None: x = filings(D); x = x[x.kind.isin(kinds) & (x.ses != 'in') & ~((x.ses == 'am') & (x.tmin >= 568))]; a = a[np.isin(a.R * 10**5 + a.j, x.R * 10**5 + x.j)].reset_index(drop=True)
    a = attach(D, a); a['u'] = comp(a, GHP); return a
def filings(D, out='sec'):
    """filings of data.sec.gov/submissions (acceptance time in New York time) mapped to the panel: R = first session that can act on it, ses = pm / am / in; one row per company, session and kind (8-K item, or form)"""
    f = sorted(glob.glob(f'{W}/{out}_[ab]_[0-9][0-9].parquet')); ck = pd.Series(np.arange(len(D['meta'])), D['meta'].cik.values.astype('int64')); d = D['dates']; o = []
    for p in f:
        x = pd.read_parquet(p, columns=['cik', 'acceptanceDateTime', 'form', 'items']); x = x[x.cik.isin(ck.index)]; x['form'] = x.form.astype(str); x = x[x.form.isin(['8-K', 'SC 13D', 'SC 13D/A', 'SC 13G', '424B5', '424B2', '424B3', '425', 'S-3', 'S-3ASR', 'SC TO-T', 'SC 14D9', 'DEFM14A', 'NT 10-Q', 'NT 10-K', '10-Q', '10-K', '10-K405'])]; x['items'] = x['items'].astype(str); o.append(x)
    x = pd.concat(o, ignore_index=True); t = pd.to_datetime(x.acceptanceDateTime.str[:19]).dt.tz_localize('UTC').dt.tz_convert('America/New_York').dt.tz_localize(None); x['t'] = t; x = x[(t >= d[0]) & (t < d[-1] + pd.Timedelta('1D'))]; day = x.t.dt.normalize(); m = (x.t - day).dt.total_seconds().values / 60; r = d.searchsorted(day); same = (r < len(d)) & (d[np.minimum(r, len(d) - 1)] == day.values); late = same & (m >= 960); x['R'] = r + late; x['ses'] = np.where(same & ~late, np.where(m < 570, 'am', 'in'), 'pm'); x['tmin'] = m; x = x[(x.R > 2) & (x.R < len(d))]
    q = x[x.form == '8-K'].copy(); q['kind'] = q['items'].str.split(','); q = q.explode('kind'); q['kind'] = q.kind.str.strip(); x = pd.concat([q[q.kind != '9.01'], x[x.form != '8-K'].assign(kind=lambda z: z.form)], ignore_index=True).drop(columns=['acceptanceDateTime', 'form', 'items', 't']); g = pd.DataFrame(dict(cik=ck.index, j=ck.values)); x = x.merge(g, on='cik'); c = np.asarray(D['c']); x = x[np.isfinite(c[x.R.values, x.j.values])]; x['adv'] = np.nan_to_num(np.asarray(D['adv'])[x.R.values - 1, x.j.values]); return x.sort_values(['cik', 'R', 'kind', 'tmin', 'adv'], ascending=[True, True, True, True, False], kind='stable').drop_duplicates(['cik', 'R', 'kind']).reset_index(drop=True)
def after(D, s, k=2, hold=0, entry='o', nmax=2):
    """study only: signals of R bought k sessions later in the opening auction ('o', no limit) or in the closing auction of R+k-1 ('c'), sold in the closing auction of R+k+hold"""
    T = len(D['dates']); L = V.last(D); s = s[(s.R + k + hold + 2 < T) & (s.R + k + hold <= L[s.j.values])].sort_values(['R', 'score'], ascending=[True, False], kind='stable'); s = s[s.groupby('R').cumcount() < nmax]; w = (1. / s.groupby('R').j.transform('size')).values; R, j = s.R.values + k, s.j.values; big = np.nan_to_num(np.asarray(D['adv'])[R - 2, j]) >= X2.ADV_OPEN; C = np.asarray(D['c']); pi = np.asarray(D['o'])[R, j] if entry == 'o' else C[R - 1, j]
    x = pd.DataFrame(dict(t_in=R - (entry == 'c'), s_in=0 if entry == 'o' else 7, j=j, t_out=R + hold, s_out=7, px_in=pi.astype(float), px_out=C[R + hold, j].astype(float), k_in=np.where(big, 'moo', 'open') if entry == 'o' else 'moc', k_out='moc', score=s.score.values, w=w)); return x[np.isfinite(x.px_in) & np.isfinite(x.px_out)][A.COLS].reset_index(drop=True)
# ------------------------------------------------ the two styles to use
def calendar(D): return bool(D.get('ann')) or D['era'] in V.ANN                                                        # no results calendar (nineties) = no trades
def swing2(D, q=.7, K=4, hold=40, trail=8., mk=-.10, entry='o', fs=GH, **k):
    if not calendar(D): return NONE.copy()
    a = signals(D, fs); return book(D, a[(a.u >= q) & ~(a.spy200 <= mk)].assign(score=lambda x: x.u - .4), K=K, hold=hold, trail=trail, entry=entry, swap='p0935' if entry == 'o' else entry, **k)
def burst2(D, q=.7, nmax=2, out='n7', entry='o', fs=GH, **k):
    if not calendar(D): return NONE.copy()
    a = signals(D, fs); return fast(D, a[a.u >= q].assign(score=lambda x: x.u), out=out, nmax=nmax, entry=entry, **k)
STYLES = dict(swing2=swing2, burst2=burst2)
def trunc(e, days=6, seed=3):
    """no-look-ahead test: at 09:28 of a signal day R everything later is scrambled: all rows after R; of row R the 09:35 .. 15:50 prices, high, low, close, volume, pre-market volume and last pre-market price, screen, market cap, dollar volume, SPY; releases published later are taken out and the later ones moved to other companies. Orders up to R (name, weight, score, clock slot, order kind, price of the opening print) and all sales before R must stay"""
    import screen as Q; D = Q.apply(B.load(e)); g = np.random.default_rng(seed); real = {n: f(D) for n, f in STYLES.items()}; n = 0; p28 = pre28(D); sg = signals(D); R_ = np.unique(sg.R[sg.u >= .7]); ann = pd.read_parquet(D['ann']); fts = pd.to_datetime(ann.fts); h = ann.tm.astype(str).str.split(':', expand=True); tm = h[0].astype(float) * 60 + h[1].astype(float); [D.pop(k) for k in list(D) if isinstance(k, str) and k[0] == '_' and k != '_p28']
    for R in R_[np.linspace(20, len(R_) - 5, days).astype(int)]:
        R = int(R); C = {}; day = D['dates'][R]
        for k, v in D.items():
            if not isinstance(k, str) or k[0] == '_': continue
            if k in ('halal', 'liq', 'dv', 'atr', 'cost', 'mc'): continue
            if getattr(v, 'ndim', 0) == 2 and k != 'meta':
                b = np.array(v)
                for t in range(R + 1 if k in ('o', 'pc') else R, len(b)): b[t] = g.permutation(b[t]) if b.dtype == bool else b[t] * np.exp(.3 * g.standard_normal(b.shape[1], f4))
                v = b
            elif k in ('SPY', 'QQQ', 'SPUS') and v is not None: v = v.copy(); v.iloc[R:] = v.iloc[R:] * np.exp(g.normal(0, .3, len(v) - R))
            C[k] = v
        b = np.array(p28); b[R + 1:] *= np.exp(.3 * g.standard_normal(b[R + 1:].shape, f4)); C['_p28'] = b; late = (fts > day) | ((fts == day) & ((ann.session == 'market_hours') | ((ann.session == 'pre_market') & (tm >= 568)))); a2 = ann[~late | (g.random(len(ann)) < .7)].copy(); m = late.reindex(a2.index).values & (pd.to_datetime(a2.fts) > day).values; a2.loc[m, 'cik'] = g.permutation(a2.cik.values[m]); a2 = a2[~(late.reindex(a2.index).values & ~m)]; f = f'{W}/trunc_{e}.parquet'; a2.to_parquet(f); C['ann'] = f
        for s, fn in STYLES.items():
            x, y = real[s], fn(C); x, y = x[x.t_in <= R].reset_index(drop=True), y[y.t_in <= R].reset_index(drop=True); c = ['t_in', 's_in', 'j', 'k_in', 'score', 'w']; assert x[c].equals(y[c]), (e, s, R, len(x), len(y)); o = x.s_in.values == 0; o |= x.t_in.values < R; assert np.array_equal(x.px_in[o], y.px_in[o]), (e, s, R, 'fill'); d = x.t_out.values < R; assert x[d].equals(y[d]), (e, s, R, 'sale'); d = (x.t_out.values == R) & (x.s_out.values == 0); assert x[d].equals(y[d]), (e, s, R, 'sale in the opening print'); n += int((x.t_in == R).sum())
        os.remove(f); C.clear()
    print(e, 'truncation test passed:', days, 'days,', n, 'orders on those days,', {s: len(x) for s, x in real.items()}, flush=True)
def final(e):
    """v2 against v1 on the same footing (new screen, sleeve alone in one cash account): month, x2, one step later, without the best five names, years"""
    import screen as Q, lock_hybrid as LK; D = Q.apply(B.load(e)); P._C[e] = D; v = Q.v1(e); T = {'v1 swing': X2.auction(D, v['swing'], 'swing'), 'swing2': swing2(D), 'v1 burst': X2.auction(D, v['burst'], 'burst'), 'burst2': burst2(D)}; L = {'v1 swing': LK.later(D, {'x': T['v1 swing']})['x'], 'v1 burst': LK.later(D, {'x': T['v1 burst']})['x'], 'swing2': swing2(D, entry='p0935'), 'burst2': burst2(D, entry='p0935')}; L2 = {'swing2': swing2(D, entry='p1000'), 'burst2': burst2(D, entry='p1000')}; Y = {}
    for n, t in T.items():
        q = B.alone(D, t); s = q['s']; x2 = B.alone(D, t, mult=2.)['s']['month']; b = q['tr'].groupby('j').pnl.sum().nlargest(5); w5 = B.alone(D, t, drop=b.index)['s']['month']; l1 = B.alone(D, L[n])['s']['month']; l2 = B.alone(D, L2[n])['s']['month'] if n in L2 else np.nan; ny = len(q['r']) / 252; row = dict(name=n, era=e, month=s['month'], x2=x2, geo=s['month_geo'], DD=s['DD'], sharpe=s['sharpe'], trades=len(q['tr']), a_year=len(q['tr']) / ny, names=q['tr'].j.nunique(), invested=float(np.asarray(q['ex']).sum(1).mean()), top5=b.sum() / max(q['tr'].pnl.sum(), 1e-9), wo5=w5, later=l1, later10=l2, win=float((q['tr'].pnl > 0).mean())); row = {k: round(float(z), 2) if isinstance(z, (float, np.floating)) else z for k, z in row.items()}; print(row, flush=True); m = B.months(q['r']); Y[n] = (100 * m.groupby(level=0).mean()).round(1); pd.DataFrame([row]).to_csv(f'{B.RES}/events2_final.csv', mode='a', header=not os.path.exists(f'{B.RES}/events2_final.csv'), index=False)
    Y = pd.DataFrame(Y).T; print(Y.to_string()); Y.to_csv(f'{B.RES}/events2_years_{e}.csv')
if __name__ == '__main__': dict(final=final, trunc=trunc, prior=lambda e: print(len(save_prior((__import__('screen')).apply(B.load(e))))))[sys.argv[1]](sys.argv[2])
