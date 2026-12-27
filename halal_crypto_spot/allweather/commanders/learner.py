"""THE LEARNING COMMANDER: no fixed table says which play is good. At the start of every month it looks again at what each play really earned, after cost, in each phase, and gives every play a size from 0 to 100% for every phase. Spot, long only, weight in [0, 1].

EVIDENCE = closed trades of the plays, on paper, at 0.20% per side, whether or not the commander took them. So a play that is switched off is still watched and can come back.
  A trade belongs to the phase in which it STARTED. Its result is measured in normal daily moves of that day (N, phases.py), so that the wild early years do not count more than the quiet later ones. A trade loses half of its weight every 4 years.
SIZE of a play in a phase:
  overall  = sum of all its results / (number of trades + 10)                                    few trades: pulled to zero
  estimate = (sum of its results in this phase + 10 x overall) / (trades in this phase + 10)     few trades in the phase: pulled to the play's overall result
  proof    = estimate / (typical size of one trade / square root of (trades in this phase + 10))
  size     = proof, not under 0 and not over 1. Proof 1 or more: full size. Proof 0.4: 40%. Zero or less: the play is OFF in this phase. No finished trade in this phase yet: off.
SPECIALISTS. Plays that are versions of one idea share one vote: each gets a share of the account in proportion to its proof. The five specialists:
  trend (snowball versions), burst (breakouts), dip (panic buying), turn (wild range under its average), crash (one purchase per crash).
  The account follows the specialist who asks for the most (the largest, never the sum). So when one lets go while another wants the coins, nothing is sold.
A TRADE GETS ITS SIZE WHEN IT STARTS and keeps it to its own end, also when the phase or the month changes. Changes smaller than 20% of the account are not traded, except the last sale to zero and the last step to 100%.
THE WHOLE SYSTEM IS WATCHED TOO: a paper account follows all of the above. If at a month start it has earned nothing over the last 12 months, new trades are half as large until it earns again.

WHAT HAPPENS IN EACH PHASE (which plays may start there is written in the plays; how much they get is learned)
  hot_up      trend all-in and riding; breakouts; panic scalps. The largest of them counts.
  calm_up     the snowball: half first, all after the price has proved it; breakouts; panic scalps.
  recovery    half-size trend starts; breakouts that need a move twice as large.
  wild_range  the turn (only under the 50-day average) and panic buying. No breakouts, no trend starts.
  crash       one half-size purchase per crash, short panic trades. Nothing buys strength.
  down        cash, except breakouts that need a large move and leave within 18 hours.
  calm_range  cash. Nothing starts here; trades from other phases only finish.

HOW MUCH THE LEARNING IS WORTH: it does NOT raise the return. The same plays without learning (all on, equal shares) earned more on paper, because their authors had picked them on these same years. Learning is an insurance: in made-up worlds
where every edge dies in 2016 it lost 0.027% a day against 0.088% without learning and watching; where edges are alive only 40% of the time it earned 0.090 against 0.112. Learning blind to the phases was about as good per unit of risk.
RESULT, % of the account per day net of 0.20% per side, 2014-17 / 2018-19 / 2020, worst fall 2014-20:
  this file 0.300 / 0.221 / 0.171, -35%.   no learning 0.344 / 0.251 / 0.198, -44%.   hold in the three up phases 0.238 / 0.035 / 0.253, -59%.   hold 0.203 / -0.088 / 0.381, -83%.
Rules and numbers were chosen on 2012-2019 and in the made-up worlds, about 125 settings; 2020 was opened once, afterwards, and changed nothing here. The plays themselves were picked on 2013-2019, so every figure before 2020 is flattered.
WARNING: on 12 March 2020 it lost 22.7% in one day, because the panic trade in 'crash' had earned well for years and had size 62%. The learner switched that trade off from April 2020 on: it learns AFTER the loss, not before it.
The watch over the whole system halved the size in July 2020 only on this clock; on other starting hours it fired in up to 17 months.
AVERAGE OF 8 STARTING HOURS: 0.272 / 0.164 / 0.169, worst fall -35%. On 3 of the 8, 12 March 2020 cost about 35%. This file is tested for information only, not as the main system.
EXACT TERMS: a trade = from zero back to zero; result = log return of the play's own account / N at the start; typical size = root mean square of all the play's results in all phases; share of a play among similar ones = size x its proof / sum of their proofs; the watch compares the account without the watch with 365 days earlier."""
import numpy as np, pandas as pd, numba as nb, lib, phases
SPECIALISTS = {"trend": ("snowball.up_snow", "snowball.up_confirm", "snowball.up_full", "snowball.hot_ride", "snowball.calm_snow", "snowball.rec_half"), "burst": ("scalper.brk", "scalper.vote", "scalper.ride", "bear.down_burst"),
               "dip": ("scalper.flush", "ranger.scalp"), "turn": ("ranger.turn",), "crash": ("bear.crash_half",)}      # left out: joined columns (all, wild, wild_scalp, bear_all), which repeat these, and value_panic, which has two trades in eight years: nothing to learn from
PLAYS = [p for s in SPECIALISTS.values() for p in s]; WHO = np.array([k for k, s in enumerate(SPECIALISTS.values()) for _ in s]); DAY = 288
HALF_LIFE, PULL, FULL, STEP, YEAR, LESS = 4 * 365, 10, 1., .20, 365, .5        # days; trades; proof for full size; smallest change; days looked back on the whole system; size after a bad year


@nb.njit(cache=True)
def _trades(w, eq, p):
    """Closed trades of one play: first decision bar, bar in which the last coin was sold, phase at the start, net log result."""
    out = []; a = -1
    for t in range(len(w) - 1):
        if a < 0 and w[t] > 0: a = t
        elif a >= 0 and w[t] <= 0: out.append((a, t + 1, p[a], np.log(eq[t + 1] / eq[a]))); a = -1
    return out


@nb.njit(cache=True)
def _follow(W, A, month, p, who, step):
    """W[bar, play] = what the plays ask for; A[month, phase, play] = sizes. Returns the weight of the account."""
    g = np.zeros(W.shape[1]); out = np.zeros(len(W)); cur = 0.
    for t in range(len(W)):
        ask = np.zeros(who.max() + 1)
        for v in range(W.shape[1]):
            if W[t, v] <= 0: g[v] = 0.; continue
            if t == 0 or W[t - 1, v] <= 0: g[v] = A[month[t], p[t], v] if p[t] >= 0 else 0.
            ask[who[v]] += g[v] * W[t, v]
        x = min(1., ask.max())
        if abs(x - cur) >= step or x <= 1e-9 or x >= 1 - 1e-9: cur = x
        out[t] = cur
    return out


def sizes(T, first):
    """The learning. T = trades (play v, sold b, phase p, result y in N); first = first bar of each month. Uses only trades sold before that bar."""
    A = np.zeros((len(first), len(phases.NAMES), len(PLAYS))); b, y, key = T["b"].to_numpy(), T["y"].to_numpy(), (T["p"] * len(PLAYS) + T["v"]).to_numpy()
    for m, t in enumerate(first):
        u = b < t; age = .5 ** ((t - b[u]) / DAY / HALF_LIFE); add = lambda x: np.bincount(key[u], age * x, A[m].size).reshape(A[m].shape)
        n, s, q = add(1.), add(y[u]), add(y[u] ** 2); overall = s.sum(0) / (n.sum(0) + PULL); typical = np.sqrt(q.sum(0) / np.maximum(n.sum(0), 1e-9)) + 1e-9
        proof = np.maximum((s + PULL * overall) / (n + PULL) / (typical / np.sqrt(n + PULL)), 0.) * (n > 0); share = np.stack([proof[:, WHO == k].sum(1) for k in range(len(SPECIALISTS))], 1)[:, WHO]
        A[m] = np.minimum(proof / FULL, 1.) * proof / np.maximum(share, 1e-9)
    return A


def learn(D, P=None, X=None):
    """-> weight before and after the watch over the whole system, sizes[month, phase, play], first bar of each month, factor of each month."""
    b = D.bars("5min"); i = b.index; P = lib.phase5(D) if P is None else P; X = lib.plays(D) if X is None else X; W = X[PLAYS].to_numpy(float); o, c = b["o"].to_numpy(float), b["c"].to_numpy(float)
    p = P.map({n: k for k, n in enumerate(phases.NAMES)}).fillna(-1).to_numpy().astype(np.int64); N = lib.to5(phases.features(D)["N"], "4h", D).to_numpy(); q = i.year * 12 + i.month; month = np.asarray(q - q[0]).astype(np.int64); first = np.flatnonzero(np.diff(month, prepend=-1))
    T = pd.DataFrame([(v, *t) for v in range(len(PLAYS)) for t in _trades(W[:, v], lib._run(o, c, W[:, v], lib.BRIEF)[0], p)], columns=["v", "a", "b", "p", "y"]); T = T[T["p"] >= 0]; T["y"] /= N[T["a"]]
    A = sizes(T, first); paper = _follow(W, A, month, p, WHO, STEP); e = np.log(lib._run(o, c, paper, lib.BRIEF)[0]); known = first - 1; before = known - YEAR * DAY
    f = np.where((before >= 0) & (e[known] < e[np.maximum(before, 0)]), LESS, 1.); return pd.Series(paper, i), pd.Series(_follow(W, A * f[:, None, None], month, p, WHO, STEP), i), A, first, f


def weights(D, P=None, X=None): return learn(D, P, X)[1]
