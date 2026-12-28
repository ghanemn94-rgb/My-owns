"""Features and targets of the learning model. Everything in row t is known at the close of session t; outside series (S&P 500, Brent, VIX) use only
bars dated before the session. Prices enter as ratios only (the panel's unit is the last day), the traded price level comes from raw_close."""
import os, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); os.environ.setdefault('NUMBA_NUM_THREADS', '2')
sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi')
import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
from lib import *
import lib
from numba import njit
ROOT = lib.ROOT

def load_ext(sealed=False):
    d = pd.read_csv(ROOT + '/ext_design.csv', parse_dates=['date'])
    if sealed: lib._guard(); d = pd.concat([d, pd.read_csv(ROOT + '/_sealed/ext.csv', parse_dates=['date'])])
    return d.set_index('date').sort_index()

def align_ext(P, E):
    """last outside bar dated strictly before each session"""
    d = pd.DatetimeIndex(P.dates); E = E.ffill(); ix = E.index.searchsorted(d, side='left') - 1; return E.iloc[ix].set_index(d)

def hijri(dates):
    """tabular Islamic calendar: year, month, day (may be one day off the announced date)"""
    jd = (dates.astype('datetime64[D]').astype(int) + 2440588); l = jd - 1948440 + 10632; n = (l - 1) // 10631; l = l - 10631 * n + 354
    j = ((10985 - l) // 5316) * ((50 * l) // 17719) + (l // 5670) * ((43 * l) // 15238); l = l - ((30 - j) // 15) * ((17719 * j) // 50) - (j // 16) * ((15238 * j) // 43) + 29
    m = (24 * l) // 709; return 30 * n + j - 30, m, l - (709 * m) // 24

def roll(x, n, f='mean', mp=None):
    r = pd.DataFrame(x).rolling(n, min_periods=mp or max(2, int(n * .6))); return getattr(r, f)().values

def xrank(x, m):
    """rank within the day among the names in mask m, scaled to -0.5..0.5, NaN kept"""
    d = pd.DataFrame(np.where(m, x, np.nan)); return (d.rank(axis=1, pct=True) - .5 - .5 / d.notna().sum(axis=1).clip(lower=1).values[:, None]).values

def total_index(P):
    c = P.close_ff; p = np.vstack([np.full(c.shape[1], np.nan), c[:-1]]); r = (c + np.nan_to_num(P.div)) / p - 1; return r, np.log1p(r)

def features(P, E, I):
    """returns X (dict name -> T x C float32), names of features that are the same for all shares are prefixed m_"""
    T, C = P.close.shape; r, lr = total_index(P); X = {}; c = P.close_ff; tr = P.tradable
    hal = P.tradable & P.halal[None, :] & ~P.fund[None, :] & (P.age >= 20)
    cum = np.nancumsum(np.nan_to_num(lr), 0); fin = np.isfinite(c)
    def ret(n, skip=0):
        a = np.full((T, C), np.nan); a[n:] = cum[n - skip:T - skip] - cum[:T - n]; a[n:][~np.isfinite(c[:T - n])] = np.nan; return a
    for n in (1, 2, 3, 5, 10, 20, 40, 60, 120, 250): X[f'r{n}'] = ret(n)
    X['mom12_1'] = ret(250, 20); X['mom6_1'] = ret(120, 20); X['r5_10'] = ret(10, 5)
    pc = np.vstack([np.full(C, np.nan), c[:-1]])
    ov = np.log(P.open / P.ref); idy = np.log(P.close / P.open); X['gap'] = ov; X['intra'] = idy
    X['cl_vwap'] = np.log(P.close / P.vwap); rng = np.log(P.high / P.low); X['range'] = rng; X['clv'] = np.where(P.high > P.low, (P.close - P.low) / (P.high - P.low) - .5, 0.); X['clv'] = np.clip(X['clv'], -.5, .5); X['clv'][~tr] = np.nan   # an averaged close can lie outside high-low
    for n in (5, 20, 60): X[f'ov{n}'] = roll(ov, n); X[f'in{n}'] = roll(idy, n)
    X['cv5'] = roll(X['cl_vwap'], 5)
    for n in (20, 60, 250):
        h = roll(P.high, n, 'max', 10); l = roll(P.low, n, 'min', 10); X[f'hi{n}'] = np.log(c / h); X[f'lo{n}'] = np.log(c / l)
    X['lu'] = np.where(tr, P.lu_close.astype(float) - P.ld_close, np.nan); lu = P.lu_close.astype(float); ld = P.ld_close.astype(float)
    for n in (5, 20): X[f'lu{n}'] = roll(lu, n, 'sum', n); X[f'ld{n}'] = roll(ld, n, 'sum', n)
    X['to_up'] = np.where(P.up > 0, np.log(P.up / P.close), np.nan); X['hit_up'] = np.where(tr, ((P.high >= P.up - .35 * P.tick) & (P.up > 0)).astype(float), np.nan)
    v = np.where(P.main, np.nan_to_num(P.value), np.nan); m20 = roll(v, 20); lagm = np.vstack([np.full(C, np.nan), P.med20[:-1]])
    X['vr1'] = np.log((v + 1e4) / (lagm + 1e4)); X['vr5'] = np.log((roll(v, 5) + 1e4) / (m20 + 1e4)); X['vr20'] = np.log((m20 + 1e4) / (roll(v, 120) + 1e4)); X['lval'] = np.log(m20 + 1e4)
    X['amihud'] = np.log(roll(np.abs(r) / (v + 1e4), 20) * 1e9 + 1e-3); X['vvol'] = roll(np.log(v + 1e4), 20, 'std')
    for n in (5, 20, 60): X[f'sd{n}'] = roll(lr, n, 'std')
    X['sdr'] = np.log((X['sd5'] + 1e-4) / (X['sd60'] + 1e-4)); X['rng20'] = roll(rng, 20); X['max20'] = roll(r, 20, 'max'); X['min20'] = roll(r, 20, 'min'); X['skew60'] = roll(lr, 60, 'skew')
    X['price'] = np.log(P.raw_close); X['tick'] = P.tick / P.close; X['age'] = np.log1p(np.maximum(P.age, 0)).astype(float)
    dy = roll(np.nan_to_num(P.div) / pc, 250, 'sum', 60); X['dy'] = dy; X['ex5'] = roll(np.nan_to_num(P.div) / pc, 5, 'sum', 1)
    # market and sector states
    w = np.where(hal, r, np.nan); mk = np.nanmean(np.where(hal.any(1)[:, None], w, 0), 1); mk = np.nan_to_num(mk); lm = np.log1p(mk); cm = np.cumsum(lm); X0 = {}
    for n in (1, 5, 20, 60, 250): z = np.full(T, np.nan); z[n:] = cm[n:] - cm[:-n]; X0[f'm_r{n}'] = z
    X0['m_sd20'] = pd.Series(lm).rolling(20).std().values; X0['m_sd60'] = pd.Series(lm).rolling(60).std().values
    nh = np.maximum(hal.sum(1), 1); X0['m_up'] = ((r > 0) & hal).sum(1) / nh; X0['m_lu'] = (P.lu_close & hal).sum(1) / nh; X0['m_ld'] = (P.ld_close & hal).sum(1) / nh
    X0['m_disp'] = np.nanstd(np.where(hal, r, np.nan), axis=1) if hal.any(1).all() else np.array([np.nanstd(np.where(h, x, np.nan)) if h.any() else np.nan for h, x in zip(hal, r)])
    X0['m_ma'] = np.nanmean(np.where(hal, (c > roll(c, 50)).astype(float), np.nan), 1) if hal.any(1).all() else np.array([(x[h]).mean() if h.any() else np.nan for h, x in zip(hal, (c > roll(c, 50)).astype(float))])
    tv = np.nansum(np.where(P.halal, v, 0), 1); X0['m_tv'] = np.log((pd.Series(tv).rolling(5).mean() + 1) / (pd.Series(tv).rolling(60).mean() + 1)).values
    ix = np.log(I['close'].ffill().values.astype(float)); X0['m_tasi200'] = ix - pd.Series(ix).rolling(200, min_periods=60).mean().values
    A = align_ext(P, E)
    for k in ('spx', 'brent'):
        a = np.log(A[k].values)
        for n in (1, 5, 20, 60): z = np.full(T, np.nan); z[n:] = a[n:] - a[:-n]; X0[f'm_{k}{n}'] = z
    X0['m_vix'] = np.log(A['vix'].values)
    d = pd.DatetimeIndex(P.dates); hy, hm, hd = hijri(P.dates); X0['m_dow'] = ((d.dayofweek + 1) % 7).values.astype(float); X0['m_month'] = d.month.values.astype(float); X0['m_dom'] = d.day.values.astype(float); X0['m_hm'] = hm.astype(float)
    for k, z in X0.items(): X[k] = np.repeat(np.asarray(z, float)[:, None], C, 1)
    sec = pd.factorize(P.sector)[0]; S = {n: np.full((T, C), np.nan) for n in (1, 5, 20, 60)}
    for s in np.unique(sec):
        q = sec == s; hh = hal[:, q]; n0 = hh.sum(1)
        a = np.where(n0 >= 2, np.nansum(np.where(hh, r[:, q], 0), 1) / np.maximum(n0, 1), mk); a = np.cumsum(np.log1p(np.nan_to_num(a)))
        for n in S: S[n][n:, q] = (a[n:] - a[:-n])[:, None]
    for n in S: X[f's{n}'] = S[n] - X0[f'm_r{n}'][:, None]; X[f'rs{n}'] = X[f'r{n}'] - S[n]
    # beta to the market, to oil and to the S&P (60 and 120 sessions), and the part of the last market move not yet followed
    def beta(y, x, n):
        x = np.repeat(np.asarray(x, float)[:, None], C, 1); mx = roll(x, n); my = roll(y, n); return (roll(x * y, n) - mx * my) / (roll(x * x, n) - mx * mx + 1e-12)
    X['b60'] = beta(lr, lm, 60); l1 = np.r_[np.nan, lm[:-1]]; X['blag'] = beta(lr, np.nan_to_num(l1), 120); bo = beta(lr, np.nan_to_num(X0['m_brent1']), 120); bs = beta(lr, np.nan_to_num(X0['m_spx1']), 120); X['boil'] = bo; X['bspx'] = bs
    X['iv60'] = np.sqrt(np.maximum(X['sd60'] ** 2 - X['b60'] ** 2 * X0['m_sd60'][:, None] ** 2, 0)); X['lagmkt'] = X['blag'] * lm[:, None]
    y1 = np.vstack([np.full(C, np.nan), lr[:-1]]); X['ac60'] = roll(lr * y1, 60) / (roll(lr * lr, 60) + 1e-9)
    # same month one year ago, the 20 sessions around one year ago (seasonality)
    z = np.full((T, C), np.nan); z[250:] = 0; z[250:] = cum[20:T - 230] - cum[:T - 250]; z[250:][~np.isfinite(c[:T - 250])] = np.nan; X['seas'] = z
    return {k: np.where(np.isfinite(a), a, np.nan).astype(np.float32) for k, a in X.items()}

def target(P, h):
    """total return from the open of t+1 to the open of t+1+h, NaN when either is unknown. The value in row t uses rows up to t+1+h."""
    T, C = P.close.shape; o = np.where(P.tradable, P.open, np.nan); of = pd.DataFrame(o).bfill(limit=10).values      # first open that can be traded, when suspended
    cd = np.cumsum(np.nan_to_num(P.div) / np.where(P.close_ff > 0, P.close_ff, np.nan), 0); cd = np.nan_to_num(cd)
    y = np.full((T, C), np.nan); a = of[1:T - h]; b = of[1 + h:]; y[:T - 1 - h] = b / a - 1 + (cd[1 + h:] - cd[1:T - h]); y[:T - 1 - h][~P.tradable[1:T - h]] = np.nan; return y
