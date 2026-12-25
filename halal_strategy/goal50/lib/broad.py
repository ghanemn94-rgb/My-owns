"""Whole US market, 2011 on, delisted names included. Everything on day t uses data known at the close of t; orders fill at the open of t+1.
load() -> D with D.idx (trading days), D.ent (entity 'SYM#k'; a >30-day gap or ticker reuse is a new entity), matrices days x entities:
 O,C split-adjusted open/close; P raw close; DV raw dollar volume; OK rough point-in-time AAOIFI screen (activity, debt, cash, interest income; accounts used 100 days after period end, or from the filing date where known);
 LIQ point-in-time liquidity (60-day median dollar volume > $20m, raw price >= $5, 252 days of history); GROW yoy revenue growth, ACC its change (both lagged the same way); SIC industry code. D.EL = OK & LIQ = what may be bought.
sim(D, W, start, end, ...) -> NAV of target weights W[t] (decided at close t). Long only, no leverage, cash 0%. A name that stops trading is cashed at its last close, with a 30% loss if it was in distress (halved in 60 days or below $3)."""
import numpy as np, pandas as pd, functools
from common import DATA
class _D: pass
@functools.lru_cache(maxsize=1)
def load():
    z = np.load(str(DATA / "broad.npz")); D = _D(); D.idx = pd.DatetimeIndex(z["cal"]); D.ent = z["ent"].astype(str); D.sic = z["sic"]
    for k in ("O", "C", "P", "DV", "GROW", "ACC"): setattr(D, k, z[k].astype("f8"))
    D.OK = z["OK"]; h = np.isfinite(D.C); D.LIQ = (pd.DataFrame(D.DV).rolling(60, min_periods=50).median().values > 2e7) & (D.P >= 5) & (pd.DataFrame(h).rolling(260, min_periods=1).sum().values >= 245)
    D.EL = D.OK & D.LIQ; D.CF = pd.DataFrame(D.C).ffill(limit=5).values; D.last = np.where(h.any(0), len(D.idx) - 1 - h[::-1].argmax(0), -1); D.last[D.last >= len(D.idx) - 6] = len(D.idx) + 9
    D.spy = D.C[:, list(D.ent).index("SPY#1")]; return D
def index_ew(D, start, end, step=21):
    """equal-weight book of everything eligible, reset every `step` days: the plain halal whole-market benchmark"""
    W = np.zeros(D.C.shape); w = np.zeros(D.C.shape[1])
    for t in range(len(D.idx)):
        if t % step == 0: e = D.EL[t]; w = e / max(e.sum(), 1)
        W[t] = w
    return sim(D, W, start, end, band=0.0, hold_between=step)
def sim(D, W, start, end, fee=.0010, delay=0, band=.02, detail=False, hold_between=None):
    """fee per side: .0010 is the default here (mid caps); also report .0003, the user's figure"""
    i0 = max(D.idx.searchsorted(pd.Timestamp(start)), 1); i1 = D.idx.searchsorted(pd.Timestamp(end), "right") - 1; N = D.C.shape[1]; cash, n = 1., np.zeros(N); last = pd.DataFrame(D.C[:i0]).ffill().fillna(0.).values[-1]; order = None; nav, ex, log, turn = [], [], [], 0.
    for t in range(i0 - 1, i1 + 1):
        o = D.O[t]
        if order is not None:
            sell, buy = order; g = np.isfinite(o) & (o > 0); s = np.where(g, sell, 0.); v = (n * s * np.where(g, o, 0.)).sum(); n = n * (1 - s); cash += v * (1 - fee); b = np.where(g, buy, 0.); need = b.sum() * (1 + fee); b = b * (min(1., cash / need) if need > 0 else 0.); cash -= b.sum() * (1 + fee); n = n + np.where(b > 0, b / np.where(g, o, 1.), 0.); turn += (v + b.sum()) / eq; order = None
        last = np.where(np.isfinite(D.C[t]), D.C[t], last); dead = (n > 0) & (D.last <= t)
        for j in np.flatnonzero(dead): p60 = D.CF[max(t - 60, 0), j]; bad = (D.P[min(D.last[j], t), j] < 3) or (np.isfinite(p60) and last[j] < .5 * p60); cash += n[j] * last[j] * (.7 if bad else 1.) * (1 - fee); n[j] = 0
        val = n * last; eq = cash + val.sum(); nav.append(eq); ex.append(val.sum() / eq)
        if t == i1: break
        if hold_between and (t % hold_between): continue
        w = np.where(np.isfinite(D.C[t]) & (D.last > t), W[max(t - delay, 0)], 0.); w = np.where(np.isfinite(D.C[t]) | (val <= 0), w, val / eq); cur = val / eq; d = w - cur; go = (np.abs(d) > band) | ((w <= 0) & (cur > 0)) | ((cur <= 0) & (w > 1e-4))
        if go.any():
            if max(np.where(go, w, cur).sum() - 1, 0) > 0: go |= d < 0
            sell = np.where(go & (d < 0) & (cur > 0), np.where(w <= 0, 1., -d / np.where(cur > 0, cur, 1.)), 0.); order = (sell, np.where(go & (d > 0), d, 0.) * eq); log.append((D.idx[t], {D.ent[j]: round(float(w[j]), 3) for j in np.flatnonzero(go)}))
    s = pd.Series(nav, D.idx[i0 - 1:i1 + 1]); return dict(nav=s, expo=pd.Series(ex, s.index), turn=turn / (len(s) / 252), log=log) if detail else s
