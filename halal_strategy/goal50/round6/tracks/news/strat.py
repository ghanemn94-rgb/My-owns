"""Track news. One broad coin book, held only while bitcoin AND the equal-weight coin market are above their 50- and 100-day means.
Exchange announcements do two things: (1) BRAKE: half size while the exchange publishes more than on 80% of the last 365 days (30-day article count = late, crowded market);
(2) SELL THE NEWS: coins are left out for a while after an upgrade date, airdrop snapshot notice, swap/rename, removal from margin/loans, risk label, and for good after a delisting notice.
No pick among the rest: none of the news signals (nor momentum) picked better than chance, so every other eligible coin gets the same weight.
Row t uses only what was public at the close of t. A coin never named by the exchange is neutral (stays in); no rule asks that a value exists."""
import numpy as np, pandas as pd, coins, info
BASE = dict(g1=50, g2=100, count=30, look=365, busy=.80, size=.50, step=7, phase=0, cap=.10, K=0, after_up=7, air_lo=7, air_hi=35, after_swap=28, after_marg=28, after_risk=56, band=.002, brake=True, news=True)
WIN = dict(g1=.3, g2=.3, count=.3, look=.3, after_up=.3, air_lo=.3, air_hi=.3, after_swap=.3, after_marg=.3, after_risk=.3)
def params(draw=0):
    p = dict(BASE)
    if draw:
        g = np.random.default_rng(1000 + draw)
        for k, s in WIN.items(): p[k] = int(round(BASE[k] * g.uniform(1 - s, 1 + s)))
        p["busy"] = g.uniform(.70, .90); p["size"] = g.uniform(.35, .65); p["step"] = int(g.integers(5, 10)); p["phase"] = int(g.integers(0, p["step"])); p["cap"] = g.uniform(.07, .13); p["band"] = g.uniform(.001, .003)
    return p
_c = {}
def data():
    D = coins.load()
    if _c.get("id") is not D:
        E = info.load(D, "events"); on = lambda *k: sum((np.nan_to_num(E[c]) > 0) for c in k) > 0
        _c.update(id=D, D=D, air=on("ev_airdrop_support") & ~on("ev_airdropped_token"), swap=on("ev_token_swap_or_rename"), risk=on("ev_risk_label_added", "ev_monitoring_tag_added"),
                  marg=on("ev_margin_futures_loan_delist", "evb_margin_futures_loan_delist"), out=on("ev_delisting_spot", "evb_main_pair_removed"), up=np.nan_to_num(E["days_to_upgrade"], nan=99.), art=np.nan_to_num(info.market(D, "events")["mkt_articles_1d"]))
        r = D.C[1:] / D.C[:-1] - 1; e = D.EL[:-1]; x = np.zeros(len(D.C)); n = e.sum(1); x[1:] = np.where(n > 0, np.nansum(np.where(e, r, 0), 1) / np.maximum(n, 1), 0); _c["ew"] = np.cumprod(1 + x)
    return _c
def recent(x, hi, lo=0):
    """event between lo and hi-1 days ago"""
    y = pd.DataFrame(x.astype(np.float32)); y = y.shift(lo).fillna(0) if lo else y; return y.rolling(max(int(hi - lo), 1), min_periods=1).max().values > 0
def above(x, n): s = pd.Series(x); return (s > s.rolling(n).mean()).values
def gate(p): c = data(); b = c["D"].C[:, c["D"].btc]; return above(b, p["g1"]) & above(b, p["g2"]) & above(c["ew"], p["g1"]) & above(c["ew"], p["g2"])
def busy(p): return np.nan_to_num(pd.Series(data()["art"]).rolling(p["count"]).sum().rolling(p["look"], min_periods=180).rank(pct=True).values) > p["busy"]
def banned(p):
    c = data(); u = c["up"]; return ((u <= 0) & (u > -p["after_up"])) | recent(c["air"], p["air_hi"], p["air_lo"]) | recent(c["swap"], p["after_swap"]) | recent(c["marg"], p["after_marg"]) | recent(c["risk"], p["after_risk"])
def book(p, expo=None, bad=None, score=None):
    """expo, bad, score replace the exposure, the exclusion matrix and the pick (used by the kill tests)"""
    c = data(); D = c["D"]; T, N = D.C.shape; gone = recent(c["out"], 400)
    if bad is None: bad = banned(p) if p["news"] else np.zeros((T, N), bool)
    if expo is None: expo = gate(p) * (np.where(busy(p), p["size"], 1.) if p["brake"] else 1.)
    el = D.EL & ~gone & ~bad; W = np.zeros((T, N)); cur = np.zeros(N); last = None; day = (D.idx - pd.Timestamp("2017-01-02")).days.values    # calendar clock, does not depend on the first data day
    for t in range(T):
        if expo[t] <= 0: cur = np.zeros(N); last = None; continue
        q = (day[t] - p["phase"]) // p["step"]
        if q != last:                                                                                      # new week, or the gate has just opened: write the list
            last = q; j = np.flatnonzero(el[t]); cur = np.zeros(N)
            if len(j) >= 5:
                if p["K"]: j = j[np.argsort(-score[t, j], kind="stable")[:p["K"]]]
                cur[j] = min(1. / len(j), p["cap"])
        else: cur = np.where(gone[t] | bad[t] | ~D.EL[t], 0., cur)                                           # news during the week, or no longer eligible (so it can never be topped up): sold at the next open, cash until the next list
        W[t] = cur * expo[t]
    return W
def weights(draw=0): return book(params(draw))
def build(start, end, fee_mult=1.0, delay=0, draw=0): p = params(draw); return coins.sim(coins.load(), book(p), start, end, fee=.0015 * fee_mult, delay=delay, band=p["band"])
