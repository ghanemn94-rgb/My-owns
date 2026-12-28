"""Clean adjusted bars per code: Argaam feed, repaired with the official Tadawul file (to 2020-04-23)
and with Yahoo (split list). Every repair is written to a list. Design period only unless HUNT_UNLOCK=1."""
import sys, os, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rawfactor import *

CUT = pd.Timestamp('2021-01-01'); START = pd.Timestamp('2009-01-01')
# days on which the Argaam bar is a snapshot taken before the close, or scrambled between codes
SNAP = pd.to_datetime(['2010-12-20', '2011-09-04', '2015-03-10', '2017-05-01', '2018-02-26', '2018-12-11'])
# first main-market session of companies that came from Nomu (Argaam table, 21 Jan 2026)
NOMU = {3008: '2019-11-03', 4012: '2019-11-10', 4191: '2019-11-11', 6012: '2019-11-21', 4051: '2019-12-04',
        7201: '2020-04-15', 4141: '2020-07-21', 1832: '2020-12-10', 6013: '2021-11-23', 4323: '2023-09-07',
        3092: '2023-12-05', 6016: '2024-11-04', 4324: '2024-12-09', 6017: '2024-12-10', 4144: '2025-01-27',
        7211: '2025-07-11', 4145: '2025-07-11', 4146: '2025-10-09', 4021: '2025-10-22', 4148: '2026-01-21', 2288: '2026-01-21',
        6022: '2026-08-30', 4328: '2026-09-10'}     # 4328: exact day not found, a late date is used
NOMU = {k: pd.Timestamp(v) for k, v in NOMU.items()}
# codes where a persistent change of the ratio official/Argaam shows a missed or wrong adjustment at Argaam
TFIX = {1030: '2015-03-09', 1211: '2014-11-16', 4003: '2018-09-19', 4050: '2015-05-07', 4280: '2010-02-13', 8110: '2017-06-06'}

# capital cut paid out in cash at SAR 10 a share: exchange reference = (19.00 - 0.26*10) / 0.74 = 22.16 (Argaam 1416270)
MANUAL = {3003: [('2020-10-28', 22.16 / 19.00)]}

def unlocked():
    return os.environ.get('HUNT_UNLOCK') == '1'

def read_argaam(c, sealed=False):
    a = pd.read_csv(f'{ROOT}/raw_argaam/{c}.csv.gz', parse_dates=['date'])
    if sealed:
        if not unlocked(): raise PermissionError('sealed period: set HUNT_UNLOCK=1')
        p = f'{ROOT}/_sealed/raw_argaam/{c}.csv.gz'
        if os.path.exists(p): a = pd.concat([a, pd.read_csv(p, parse_dates=['date'])])
    else: a = a[a.date < CUT]
    a = a[(a.date >= START) & (a.volume > 0) & (a.close > 0) & (a.value > 0)]
    a = a.sort_values('date').drop_duplicates('date').reset_index(drop=True)
    a[a.columns[1:]] = a[a.columns[1:]].astype(float)
    return a

def yahoo_raw(c, sealed=False):
    """Yahoo closes of the design period with Yahoo's own split adjustment taken out again (as-traded level).
    Only the ratios of later splits are used, no later price."""
    p = f'{ROOT}/raw_yahoo/{c}.csv.gz'
    if not os.path.exists(p): return None
    y = pd.read_csv(p, parse_dates=['date']); q = f'{ROOT}/_sealed/raw_yahoo/{c}.csv.gz'
    if sealed and not unlocked(): raise PermissionError('sealed period: set HUNT_UNLOCK=1')
    if sealed and os.path.exists(q): y = pd.concat([y, pd.read_csv(q, parse_dates=['date'])])
    y['date'] = pd.to_datetime(y.date); n = [k for k in y.columns if k != 'date']; y[n] = y[n].astype(float); y = y[(y.close > 0)].drop_duplicates('date').sort_values('date').reset_index(drop=True); ev = []
    for q in (f'{ROOT}/raw_yahoo/{c}.ev.json', f'{ROOT}/_sealed/raw_yahoo/{c}.ev.json'):
        if os.path.exists(q): ev += [e for e in json.load(open(q)) if e['kind'] == 'split']
    f = np.ones(len(y))
    for e in ev: f[(y.date < pd.to_datetime(e['t'] + 10800, unit='s').normalize()).values] *= e['num'] / e['den']
    for k in ['open', 'high', 'low', 'close']: y[k] *= f
    y['volume'] /= f; y['f'] = f
    return y

def limits_for(c, dates, n0):
    """allowed daily move for each traded day of a code. n0: traded days before the first row (0 = listing seen)"""
    d = pd.DatetimeIndex(dates); lim = np.full(len(d), .10)
    if n0 == 0:                                    # listing inside the window
        if d[0] < pd.Timestamp('2013-05-01'): lim[:1] = np.inf          # no limit on the first day before May 2013
        elif d[0] >= pd.Timestamp('2020-11-08'): lim[:3] = .30          # three days of 30% from 8 Nov 2020
    if c in NOMU:
        nm = d < NOMU[c]; lim[nm] = np.where(d[nm] >= pd.Timestamp('2020-11-08'), .30, .20)
    return lim

def clean_code(c, T=None, log=None, sealed=False):
    log = log if log is not None else []
    a = read_argaam(c, sealed); P = ['open', 'high', 'low', 'close']
    a['synth'] = False
    if not len(a): return a
    t = T[(T.code == c) & (T.date >= START) & (T.c > 0)] if T is not None else None
    if t is not None and len(t):
        # 0. days with trades that Argaam lacks. Where the official file has no open/high/low (a day locked at the limit,
        #    or odd lots only) the bar is flat at the close and marked synth: no fill is allowed on it.
        x = t[(t.v > 0) & ~t.date.isin(a.date) & (t.date >= a.date.iloc[0] - pd.Timedelta(days=10)) & (t.date < CUT)]
        if len(x):
            j = a.merge(t[['date', 'c']], on='date'); j = j[j.c > 0]
            f = [float(np.median((j.close / j.c).iloc[np.argsort(np.abs((j.date - d).dt.days.values))[:15]])) for d in x.date]
            f = np.array(f); s_ = x.o.isna().values; k = x[['o', 'h', 'l', 'c']].copy()
            for q in 'ohl': k[q] = k[q].where(x.o.notna(), k.c)
            z = pd.DataFrame(dict(date=x.date.values, open=k.o.values * f, high=k.h.values * f, low=k.l.values * f, close=k.c.values * f,
                                  volume=x.v.values / f, value=x.val.values, synth=s_))
            a = pd.concat([a, z]).sort_values('date').reset_index(drop=True); a['synth'] = a.synth.astype(bool)
            for d in x.date: log.append((c, d, 'day added from the official file', np.nan))
        m = a.merge(t, on='date', how='left'); lr = np.log(m.c / m.close)
        med = lr.rolling(31, min_periods=1, center=True).median().ffill().bfill()
        # 1. snapshot days: take the official bar
        sane = (m.c <= m.h * 1.01) & (m.c >= m.l * .99)      # the official file has a few wrong closes itself (8030, 2017-07-26)
        far = ((lr - med).abs() > .015) & sane
        for i in np.where((m.date.isin(SNAP) | far) & (m.o > 0))[0]:
            f = np.exp(-med[i]); new = np.array([m.o[i], m.h[i], m.l[i], m.c[i]]) * f; old = a.loc[i, P].values.astype(float)
            if np.abs(new / old - 1).max() > .0015 or abs(m.val[i] / a.value[i] - 1) > .001:
                a.loc[i, P] = new; a.loc[i, 'value'] = m.val[i]; a.loc[i, 'volume'] = m.val[i] / (m.val[i] / m.v[i] * f)
                if np.abs(new / old - 1).max() > .004: log.append((c, a.date[i], 'official bar used for a snapshot day' if a.date[i] in SNAP else 'official bar used, Argaam bar differs', float(np.abs(new / old - 1).max())))
        # 2. missed or wrong adjustment at Argaam
        if c in TFIX:
            d0 = pd.Timestamp(TFIX[c]); k = int(np.searchsorted(a.date.values, np.datetime64(d0)))
            g = float(np.exp(np.median(lr[max(0, k - 15):k].dropna()) - np.median(lr[k:k + 15].dropna())))
            a.loc[:k - 1, P] *= g; a.loc[:k - 1, 'volume'] /= g; log.append((c, a.date[k], 'adjustment corrected with the official series', g))
    for d0, g in MANUAL.get(c, []):
        k = int(np.searchsorted(a.date.values, np.datetime64(d0))); a.loc[:k - 1, P] *= g; a.loc[:k - 1, 'volume'] /= g
        log.append((c, a.date[k], 'adjustment added by hand, exchange reference price', g))
    a['kfix'] = 1.                                            # raw level of design rows after a repair dated in the sealed years
    # 3. jumps beyond the limit that Yahoo explains with a split / capital cut
    yev = f'{ROOT}/raw_yahoo/{c}.ev.json'; ev = json.load(open(yev)) if os.path.exists(yev) else []
    if sealed and os.path.exists(f'{ROOT}/_sealed/raw_yahoo/{c}.ev.json'): ev += json.load(open(f'{ROOT}/_sealed/raw_yahoo/{c}.ev.json'))
    lim = limits_for(c, a.date, 0 if a.date.iloc[0] > START + pd.Timedelta(days=10) else 99)
    pc = a.close.shift().values.copy(); bad = (a.high.values > pc * (1 + lim) * 1.012) | (a.low.values < pc * (1 - lim) * .988)
    for i in np.where(bad)[0]:
        if c in NOMU and a.date[i] < NOMU[c]: continue
        done = False
        for e in ev:
            if e['kind'] != 'split': continue
            de = pd.to_datetime(e['t'] + 10800, unit='s').normalize()
            if abs((de - a.date[i]).days) <= 6:
                q = e['den'] / e['num']; ref = pc[i] * q
                if a.high[i] <= ref * (1 + lim[i]) * 1.012 and a.low[i] >= ref * (1 - lim[i]) * .988:
                    a.loc[:i - 1, P] *= q; a.loc[:i - 1, 'volume'] /= q; pc[:i + 1] = pc[:i + 1] * q; done = True
                    if a.date[i] >= CUT: a.loc[:i - 1, 'kfix'] /= q
                    log.append((c, a.date[i], 'adjustment added from the Yahoo split list', q)); break
        if not done:
            log.append((c, a.date[i], 'UNRESOLVED move beyond the limit', float(a.close[i] / pc[i] - 1) if a.date[i] < CUT else np.nan))
            if a.date[i] >= CUT: a.loc[i, 'synth'] = True    # sealed years: nobody looked at these days, no fill is allowed on them
    if sealed:                                                # days on which Argaam and Yahoo disagree: no fill
        y = yahoo_raw(c, True)
        if y is not None:
            m = a.merge(y[y.volume > 0][['date'] + P + ['volume']], on='date', how='left', suffixes=('', '_y')); lr = np.log(m.close_y / m.close)
            md = lr.rolling(15, min_periods=1, center=True).median(); dv = (lr - md).abs() > .03; lc = np.log(a.close.values.copy())
            for i in np.where(dv & (a.date >= CUT))[0]:       # the wrong bar is the one that jumps away from both neighbours and back
                a.loc[i, 'synth'] = True; f = float(np.exp(-md[i])); nb = [lc[k] for k in (i - 1, i + 1) if 0 <= k < len(a) and not dv[k]]; yb = float(np.log(m.close_y[i] * f))
                use = len(nb) > 0 and sum(abs(yb - x) for x in nb) < sum(abs(lc[i] - x) for x in nb)
                if use: a.loc[i, P] = [m[k + '_y'][i] * f for k in P]; a.loc[i, 'volume'] = m.volume_y[i] / f; a.loc[i, 'value'] = m.volume_y[i] * m.close_y[i]
                log.append((c, a.date[i], 'sources disagree by more than 3%, no fill allowed, bar of ' + ('Yahoo' if use else 'Argaam') + ' kept', np.nan))
    return a
