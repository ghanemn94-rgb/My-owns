"""Brain "online": keeps a running, slowly forgetting score of every expert's realised results and moves its trust towards those that earned.
Once a day at 00:00 UTC (cost 0.15%). An expert with NaN sleeps: it gets no trust and no score until it wakes.
1 SCORE   net_i = expert i's return since yesterday at 0.15% cost / Bitcoin's own daily volatility. Discounted sum (half-life MEM days) / sqrt(discounted number of days, at least 90).
2 TRUST   q_i ~ exp(ETA * score_i) over the awake experts (Hedge with discounting, so trust never locks in and never reaches zero).
3 VOTE    s = sum of q_i * (weight_i - that expert's own usual weight, a discounted average with half-life MEM). s > 0: the trusted experts are more invested than they usually are.
4 PRESS   wish = 0.5 + s / (PRESS * usual size of s), cut to [0, 1]. The plain average of the experts is rarely above 0.6, so without this step the account would sit mostly in cash.
5 CASH    a second Hedge between the wish and cash, scored on the wish's own paper result (half-life GUARD days): cash = 1 / (1 + exp(CASH * score)). It steps aside when the brain itself has stopped earning.
6 BAND    trade only if the target moved by BAND or more, or reached 0 or 1.
Everything is learned from rows of lib.gross that are already closed at the decision. The settings below were chosen on 2014-2019 (2018-2019 counting most); 2020 was looked at once, afterwards."""
import numpy as np, pandas as pd, lib
DECIDE = "1D"; MEM, ETA, PRESS, BAND, GUARD, CASH, WARM = 730, 2., 1.5, .25, 365, 4., 365


def _sum(x, half):
    """Discounted running sum and discounted count of the non-NaN rows, down each column."""
    k = .5 ** (1 / half); ok = ~np.isnan(x); v = np.where(ok, x, 0.); s, n = np.zeros(x.shape), np.zeros(x.shape); a = b = np.zeros(x.shape[1])
    for t in range(len(x)): a = k * a + v[t]; b = k * b + ok[t]; s[t] = a; n[t] = b
    return s, n


def _score(net, half): s, n = _sum(net, half); return s / np.sqrt(np.maximum(n, 90))


def _band(x):
    y = np.zeros(len(x)); cur = 0.
    for t, v in enumerate(x):
        if abs(v - cur) >= BAND or (v != cur and v in (0., 1.)): cur = v
        y[t] = cur
    return y


def _net(P, D, vol):
    """Net result, in units of Bitcoin's daily volatility, of holding the daily weights P (rows = 00:00 UTC decisions). Row d uses only 4h rows closed before decision d, so the last 4 hours arrive a day later."""
    g = lib.gross(P.reindex(D.bars("4h").index).ffill(), D).shift(1); day = np.searchsorted(P.index, g.index); g = g[day < len(P)]; day = day[day < len(P)]
    g = g.fillna(0.).groupby(day).sum().reindex(range(len(P)), fill_value=0.).to_numpy(); p = P.shift(1); c = (p - P.shift(2).fillna(0.)).abs(); return (g - lib.DAILY * c.fillna(0.).to_numpy()) / vol[:, None]


def trust(D, E, eta=None):
    """Daily table of trust per expert, with the pieces needed for the vote."""
    P = E[E.index.hour == 20]; r = np.log(D.bars("1D")["c"]).diff().reindex(P.index.floor("D")); vol = r.ewm(halflife=60, min_periods=30).std().shift(1).to_numpy()
    net = np.where(P.shift(1).isna(), np.nan, _net(P, D, vol)); sc = _score(net, MEM); q = np.where(P.isna(), 0., np.exp((ETA if eta is None else eta) * sc)); return P, vol, q / np.maximum(q.sum(1, keepdims=True), 1e-12)


def weights(D, E, q=None, eta=None, parts=False):
    P, vol, q0 = trust(D, E, eta); q = q0 if q is None else q; x = P.to_numpy(float)
    s, n = _sum(x, MEM); vote = (q * np.where(np.isnan(x), 0., x - s / np.maximum(n, 1e-12))).sum(1); s, n = _sum(vote[:, None] ** 2, MEM); size = np.sqrt(s / n)[:, 0]
    wish = np.clip(.5 + vote / np.maximum(PRESS * size, 1e-6), 0., 1.); wish[:WARM] = 0.
    own = _net(pd.DataFrame({"w": _band(wish)}, P.index), D, vol); own[:WARM + 1] = np.nan; keep = 1 / (1 + np.exp(-CASH * _score(own, GUARD)[:, 0]))
    w = pd.Series(_band(wish * keep), P.index).reindex(E.index).ffill().fillna(0.); return (w, pd.DataFrame(q, P.index, E.columns), pd.DataFrame({"vote": vote, "wish": wish, "keep": keep}, P.index)) if parts else w
