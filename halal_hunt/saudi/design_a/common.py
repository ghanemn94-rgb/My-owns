"""Shared research helpers of angle (a), design period only: features, forward returns, event tables."""
import sys; sys.path.insert(0, '/home/user/My-owns/halal_hunt/saudi')
import numpy as np, pandas as pd
from lib import *
EXT = ROOT + '/ext/'
SPLIT = np.datetime64('2017-01-01')
HS = (1, 2, 3, 5, 10, 20, 60)

def tr_open(P):
    """index of the value of one share bought at an open, dividends added on the ex-date; open carried forward over days without trade"""
    o = pd.DataFrame(P.open).ffill().values; r = np.full_like(o, np.nan); r[1:] = (o[1:] + P.div[1:]) / o[:-1]
    return np.nancumprod(np.where(np.isfinite(r), r, 1.), axis=0) * np.where(np.isfinite(o), 1, np.nan)

class Study:
    def __init__(s, P, U):
        s.P, s.U = P, U; T, C = P.close.shape; G = tr_open(P); s.F = {}; s.A = {}
        can = np.zeros((T, C), bool); can[:-1] = P.tradable[1:] & ~P.lu_open[1:]; s.can = can
        s.dead = np.isfinite(P.close_ff) & (np.arange(T)[:, None] >= P.exit_row[None, :]) & (P.exit_pay[None, :] == 0)
        G = np.where(s.dead, 0., G)                                         # a share that died is worth 0
        for h in HS:
            f = np.full((T, C), np.nan); f[:T - 1 - h] = G[1 + h:] / np.where(G[1:T - h] > 0, G[1:T - h], np.nan) - 1
            f = np.where(can, f, np.nan); b = np.nanmean(np.where(U, f, np.nan), axis=1) if h else 0
            s.F[h] = f; s.A[h] = f - b[:, None]
        s.per = [(P.i0, int(np.searchsorted(P.dates, SPLIT))), (int(np.searchsorted(P.dates, SPLIT)), T)]
    def row(s, M, name='', hs=HS, abn=True):
        """M: bool T x C event at the close of t. Prints mean forward % (abnormal to the equal-weight universe) and t (clustered by day), both parts"""
        M = M & s.U; out = [f'{name:34s}']
        for i0, i1 in s.per:
            m = np.zeros_like(M); m[i0:i1] = M[i0:i1]; n = m.sum(); nf = (m & s.can).sum(); out.append(f'n={n:5d} buy{100 * nf / max(n, 1):4.0f}% ')
            for h in hs:
                X = np.where(m, (s.A if abn else s.F)[h], np.nan); d = np.nansum(X, 1); k = np.isfinite(X).sum(1); N = k.sum()
                if N < 10: out.append('    -     '); continue
                mu = d.sum() / N; e = d - mu * k
                # Newey-West over h days on the daily sums
                v = (e ** 2).sum()
                for L in range(1, h): v += 2 * (1 - L / h) * (e[L:] * e[:-L]).sum()
                out.append(f'{100 * mu:6.2f}({mu * N / np.sqrt(max(v, 1e-12)):4.1f})')
            out.append(' | ')
        print(' '.join(out), flush=True)
    def head(s, hs=HS): print(' ' * 34, ' n/buyable  ', ' '.join(f'   h={h:<3d}  ' for h in hs), ' | same 2017-20')

def rk(X, U):
    """percentile rank inside the universe, by day"""
    return pd.DataFrame(np.where(U, X, np.nan)).rank(axis=1, pct=True).values
def roll(X, n, f='mean', mp=None): return getattr(pd.DataFrame(X).rolling(n, min_periods=mp or n), f)().values
def lag(X, n=1):
    Y = np.full_like(np.asarray(X, float), np.nan); Y[n:] = X[:-n]; return Y
def lagb(X, n=1): Y = np.zeros_like(X); Y[n:] = X[:-n]; return Y
def streak(B):
    """number of consecutive True up to and including the row"""
    c = np.zeros(B.shape, int); k = np.zeros(B.shape[1], int)
    for t in range(len(B)): k = np.where(B[t], k + 1, 0); c[t] = k
    return c
def cc(P):
    """close to close total return, using the reference (previous close)"""
    c = P.close_ff; r = np.full_like(c, np.nan); r[1:] = (c[1:] + P.div[1:]) / c[:-1] - 1; return r
def next_date(dates):
    """the next calendar day on which the exchange can open: Saturday-Wednesday until 2013-06-28, Sunday-Thursday after"""
    d = pd.DatetimeIndex(dates) + pd.Timedelta(days=1); out = []
    for x in d:
        while x.weekday() in ((3, 4) if x < pd.Timestamp('2013-06-29') else (4, 5)): x += pd.Timedelta(days=1)
        out.append(x)
    return np.array(out, dtype='datetime64[D]')
def ext(name, dates):
    """close of an outside market as known before the open that follows row t: last close dated before the next possible session"""
    x = pd.read_csv(EXT + name + '.csv', parse_dates=['date']); i = np.searchsorted(x.date.values.astype('datetime64[D]'), next_date(dates)) - 1
    return np.where(i >= 0, x.close.values[np.maximum(i, 0)], np.nan)
