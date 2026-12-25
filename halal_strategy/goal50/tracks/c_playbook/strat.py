"""CRYPTO PLAYBOOK BY MARKET STATE. Spot, long-only, never above 100% invested, cash earns 0%. Decide on the UTC close of day t, trade at the open of t+1 (+delay). Checked daily.
Bitcoin's state is read from its close, its 50- and 200-day averages (SMA50, SMA200), two breakout channels and its 20-day volatility:
 channel n/m: switches ON at a close at the n-day closing high, OFF at a close at the m-day closing low. Two speeds: 20/10 and 40/20. TREND = share of the two that is on (0, 1/2, 1), and 0 whenever BTC <= SMA50.
1 STRONG UP     TREND > 0, BTC > SMA200, vol <= 80%   invest TREND. If at least half of the alts beat BTC over 60 days (wide breadth): 1/3 in each of the 3 most traded alts that are strong
                                                       (200 days old, above own SMA50, price in BTC above its own 50-day average); what the alts do not use is in BTC. Narrow breadth: all BTC.
2 HOT UP        same, vol > 80%                        same coins, size cut to 80% / vol.
3 BEAR BOUNCE   TREND > 0, BTC <= SMA200               invest TREND in BTC only (vol cut as in 2).
4 SIDEWAYS      TREND = 0, BTC > SMA200                cash.
5 FALLING       TREND = 0, BTC <= SMA200               cash.
6 CAPITULATION  inside 4 or 5 only: BTC closes at least 2 of its own yearly sigmas (scaled to the window) below its 10-, 20- or 30-day closing high while its 10-day vol is above its 60-day vol and it is below SMA50.
                each window that fires buys 1/3 of the account in BTC, held 7 days, sold early at a close 15% under the entry. TREND > 0 takes over from it.
Orders only when a line is more than 5% of equity off its target, or has to be opened or closed."""
import functools, glob, os
import numpy as np, pandas as pd
import universe as U
from common import DATA
P0 = dict(fast=50, slow=200, a_in=20, a_out=10, b_in=40, b_out=20, vol_cap=.80, vol_n=20, breadth=.50, breadth_n=60, K=3, alt_sma=50, rs=50, liq_n=90, age=200,
          w1=10, w2=20, w3=30, sig=2.0, sig_n=365, v_s=10, v_l=60, hold=7, stop=.15, band=.05)

def neighbour(draw):
    if not draw: return dict(P0)
    r = np.random.default_rng(draw); return {k: max(int(round(v * r.uniform(.8, 1.2))), 2) if isinstance(v, int) else float(v * r.uniform(.8, 1.2)) for k, v in P0.items()}

@functools.lru_cache(maxsize=4)
def data(coins):
    D = U.crypto(coins); V = {}
    for g in sorted(glob.glob(str(DATA / "crypto_pit/*.parquet"))): v = pd.read_parquet(g, columns=["v"]).v; v.index = pd.DatetimeIndex(v.index); V[os.path.basename(g)[:-8]] = v
    D.V = pd.DataFrame({c: V.get(c.split("#")[0], pd.Series(dtype=float)).reindex(D.idx) for c in D.names}, index=D.idx).astype(float); return D

def channel(c, n, m):
    x = pd.Series(c); hi, lo = x.rolling(n, min_periods=n).max().values, x.rolling(m, min_periods=m).min().values
    return pd.Series(np.where(c >= hi, 1., np.where(c <= lo, 0., np.nan))).ffill().fillna(0.).values

def capitulation(c, o, w, p):
    """1 on the closes at which a capitulation trade of look-back w is wanted"""
    x = pd.Series(c); r = np.log(x).diff(); s = r.rolling(p["sig_n"], min_periods=min(200, p["sig_n"])).std().shift(w); drop = np.log(x / x.rolling(w).max())
    T = ((drop <= -p["sig"] * s * w ** .5) & (r.rolling(p["v_s"]).std() > r.rolling(p["v_l"]).std()) & (x < x.rolling(p["fast"]).mean())).values; on = np.zeros(len(c)); act = False; t0 = 0; e = np.inf
    for t in range(len(c)):
        if act:
            if t == t0 + 1: e = o[t]
            act = t - t0 < p["hold"] and c[t] > e * (1 - p["stop"])
        elif T[t]: act, t0, e = True, t, 0.
        on[t] = act
    return on

def signals(D, p):
    """target weights W[t] and state S[t], both from data up to the close of t"""
    C, B = D.C, D.btc; c = C[:, B]; T, N = C.shape; f, s, v = D.sma(p["fast"])[:, B], D.sma(p["slow"])[:, B], D.vol(p["vol_n"])[:, B]
    tr = (channel(c, p["a_in"], p["a_out"]) + channel(c, p["b_in"], p["b_out"])) / 2 * ((c > f) & np.isfinite(s)); X = tr * np.nan_to_num(np.clip(p["vol_cap"] / v, 0, 1)); up = c > s
    el = (D.age >= p["age"]) & np.isfinite(C); el[:, B] = False; r = D.ret(p["breadth_n"]); br = ((r > r[:, [B]]) & el).sum(1) / np.maximum(el.sum(1), 1)
    ratio = pd.DataFrame(C / c[:, None]); q = el & (C > D.sma(p["alt_sma"])) & (ratio > ratio.rolling(p["rs"], min_periods=p["rs"]).mean()).values
    dv = D.V.rolling(p["liq_n"], min_periods=min(60, p["liq_n"])).mean().fillna(0.).values; sc = np.where(q, dv, -np.inf); o = np.argsort(-sc, 1, kind="stable")[:, :p["K"]]; Z = np.zeros((T, N)); np.put_along_axis(Z, o, 1., 1)
    W = Z * q / p["K"] * (up & (br >= p["breadth"]))[:, None]; W[:, B] = 1 - W.sum(1); W *= X[:, None]
    cap = np.mean([capitulation(c, D.O[:, B], p[k], p) for k in ("w1", "w2", "w3")], 0); W[:, B] = np.where(tr == 0, cap, W[:, B])
    S = np.select([~np.isfinite(s), (tr > 0) & up & (v <= p["vol_cap"]), (tr > 0) & up, tr > 0, cap > 0, up], ["0 no data", "1 strong up", "2 hot up", "3 bear bounce", "6 capitulation", "4 sideways"], "5 falling"); return W, S

def simulate(D, W, start, end, fee=.0015, delay=0, band=.05, detail=False):
    idx, C, O = D.idx, D.C, D.O; i0 = max(idx.searchsorted(pd.Timestamp(start)), 1); i1 = idx.searchsorted(pd.Timestamp(end), "right") - 1; N = C.shape[1]; cash, n = 1., np.zeros(N); last = pd.DataFrame(C[:i0]).ffill().fillna(0.).values[-1]; order = None; nav, ex, turn, log = [], [], 0., []
    for t in range(i0 - 1, i1 + 1):
        if order is not None:                                          # yesterday's orders at today's open: sales first, buys limited to the cash there is
            px = np.where(O[t] > 0, O[t], last); sell, buy = order; v = (n * sell * px).sum(); n = n * (1 - sell); cash += v * (1 - fee); b = np.where(O[t] > 0, buy, 0.); need = b.sum() * (1 + fee); b = b * (min(1., cash / need) if need > 0 else 0.); cash -= b.sum() * (1 + fee); n = n + np.where(b > 0, b / np.where(px > 0, px, 1.), 0.); turn += (v + b.sum()) / eq; order = None
        last = np.where(np.isfinite(C[t]), C[t], last); val = n * last; eq = cash + val.sum(); nav.append(eq); ex.append(val.sum() / eq)
        if t == i1: break
        w = np.where(np.isfinite(C[t]), W[max(t - delay, 0)], 0.); cur = val / eq; d = w - cur; go = (np.abs(d) > band) | ((w <= 0) & (cur > 0)) | ((cur <= 0) & (w > .01))
        if go.any():
            over = max(np.where(go, w, cur).sum() - 1, 0)
            if over > 0: go |= d < 0                                   # make room: trim everything that is above target
            sell = np.where(go & (d < 0) & (cur > 0), np.where(w <= 0, 1., -d / np.where(cur > 0, cur, 1.)), 0.); order = (sell, np.where(go & (d > 0), d, 0.) * eq); log.append((idx[t], {D.names[j]: round(float(w[j]), 3) for j in np.flatnonzero(go)}))
    s = pd.Series(nav, index=idx[i0 - 1:i1 + 1]); return dict(nav=s, expo=pd.Series(ex, s.index), turn=turn / (len(s) / 365.25), log=log) if detail else s

def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0):
    D = data(coins); p = neighbour(draw); W, _ = signals(D, p); n = simulate(D, W, start, end, .0015 * fee_mult, delay, p["band"]); return n / n.iloc[0]
