"""Night stocks: which stocks to own from the closing bell to the next opening bell, on evenings when neither fund is bought. Only numpy, shared by the research, the paper account and the live signal.

Pool: the 300 most traded US stocks (median dollar volume of the last 21 sessions, price above 5 USD, no funds). Every stock gets 18 facts known at 15:45: its own past overnight and daytime moves, today's path,
volume and risk. Each fact becomes a rank inside the pool (-0.5 .. 0.5). Six facts about the whole market are added. A fixed set of decision trees turns the 24 numbers into a score.
Buy the 10 best of the 100 most traded stocks with 18 %, 16 %, ... 2 % of the money, sell everything in the next opening auction."""
import os, warnings
import numpy as np

POOL, TOP, K = 300, 100, 10
WEIGHTS = np.arange(K, 0, -1)/(K*(K+1)/2)               # 10:9:...:1
MODEL = os.path.join(os.path.dirname(__file__), "night_model.npz")
FACTS = ["on0", "on1", "on2_4", "on5_20", "on21_62", "on63_251", "id1", "id2_4", "id5_20", "id21_62", "id63_251", "p0930", "p1000", "p1300", "p1500", "rangepos", "dvshock", "vol"]
MARKET = ["spy_night", "spy_day", "spy_5", "spy_21", "spy_vol", "spread_of_stocks"]


def lag(x, k):
    z = np.full(x.shape, np.nan); z[k:] = x[:-k]; return z


def rolling_mean(x, k, least):
    """mean of the last k rows, today included; NaN with fewer than `least` values"""
    m = np.isfinite(x); a = np.cumsum(np.where(m, x, 0.), 0); n = np.cumsum(m, 0).astype(float)
    a[k:] -= a[:-k].copy(); n[k:] -= n[:-k].copy(); return np.where(n >= least, a/np.maximum(n, 1), np.nan)


def rank(x, pool):
    """position of every pool member in the pool, -0.5 (lowest) .. 0.5 (highest); missing = 0"""
    out = np.zeros(x.shape)
    for d in range(len(x)):
        g = np.nonzero(pool[d] & np.isfinite(x[d]))[0]
        if len(g) > 20: out[d, g[np.argsort(x[d, g], kind="stable")]] = np.arange(len(g))/(len(g)-1)-.5
    return out


def volatility(night, day):
    """typical daily move over the 63 sessions before today"""
    return lag(np.sqrt(np.maximum(rolling_mean(np.clip((1+night)*(1+day)-1, -.3, .3)**2, 63, 30), 0)), 1)


def stock_facts(night, day, today, volume_ratio, pool, rows=None):
    """night, day: (days, stocks) overnight and open-to-close returns, split adjusted; the row of `night` for today is known, the one of `day` is not used.
    today: dict of (days, stocks) prices open, p10, p13, p15 (at 10:00, 13:00, 15:00), now, high, low. volume_ratio: dollars traded today / typical day. rows: return only the last `rows` days"""
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        dm = lambda x: (lambda y: y-np.nanmean(np.where(pool, y, np.nan), 1, keepdims=True))(np.clip(np.where(np.abs(x) > 1, np.nan, x), -.1, .1))
        n, i, t = dm(night), dm(day), today; span = lambda x, a, b: rolling_mean(lag(x, a), b-a, max(1, int((b-a)*.4)))          # mean of the values a .. b-1 days ago
        F = [n, lag(n, 1), span(n, 2, 5), span(n, 5, 21), span(n, 21, 63), span(n, 63, 252), lag(i, 1), span(i, 2, 5), span(i, 5, 21), span(i, 21, 63), span(i, 63, 252),
             t["p10"]/t["open"]-1, t["p13"]/t["p10"]-1, t["p15"]/t["p13"]-1, t["now"]/t["p15"]-1, (t["now"]-t["low"])/(t["high"]-t["low"]), volume_ratio, volatility(night, day)]
    k = -(rows or len(pool)); return np.stack([rank(f[k:], pool[k:]) for f in F], -1)


def market_facts(spy_open, spy_close, spy_now, moves, pool):
    """spy_*: one value per day (the close of today is not used). moves: (days, stocks) price now / yesterday's close - 1"""
    prev = np.r_[np.nan, spy_close[:-1]]; past = np.r_[0, np.nan_to_num(spy_close/prev-1)[:-1]]; s = np.cumsum(past); w = lambda n: s-np.r_[np.zeros(n), s[:-n]]          # past[d]: SPY's return of day d-1
    vol = np.r_[np.full(20, .01), [past[i-20:i+1].std() for i in range(20, len(past))]]
    with warnings.catch_warnings(): warnings.simplefilter("ignore", RuntimeWarning); spread = np.nanstd(np.where(pool, np.clip(moves, -.3, .3), np.nan), 1)
    return np.nan_to_num(np.column_stack([spy_open/prev-1, spy_now/spy_open-1, w(5), w(21), vol, spread]))


def predict(model, X):
    """expected extra overnight return in basis points: the average of the boosted models"""
    X = np.asarray(X, np.float32).astype(float); out = np.zeros(len(X))
    for f, h, c, v in zip(model["feature"], model["threshold"], model["child"], model["value"]):
        n = np.zeros(len(X), int)                          # node of every stock; a negative number is a leaf
        while (n >= 0).any(): i = np.nonzero(n >= 0)[0]; k = n[i]; n[i] = c[k, (X[i, f[k]] > h[k]).astype(int)]
        out += v[-1-n]
    return out/int(model["models"])


def pick(score): return np.argsort(-score, kind="stable")[:K]
