"""PAXG only, Kraken: resting SELL orders far above fair for careless market buyers; the PAXG comes back in PAXGUSD within minutes. Stand-alone, numpy only.

run(prints, start, end, account=1000., case="central", fees="volume") -> dict(fills, days, extra_usd, extra_pct, missing);  summary(result) -> mean, t, worst day ...
  prints : dict name -> array, one row per print: time (s, UTC), price, volume (in the first coin of the pair), side (+1 taker buys, -1 taker sells), market 1 / limit 0, trade id
           (the last two may be missing). PAXGUSD complete, PAXGETH complete, ETHUSD complete or only in the windows of windows() (get them with fetch())
  start, end : seconds UTC, whole days [start, end)
  case   : "central" (1 s delay, 60 % of the volume above us, fee tier moves at once) or "careful" (3 s, 15 %, fee tier by the volume until the last midnight UTC)
  fees   : "volume" (Kraken's tiers by the account's own 30-day volume, starting at 0) or "flat" (always .40/.80 %)
  markets: other split, e.g. {"PAXGETH": 1e9} or {"PAXGETH": 3000., "PAXGXBT": 3000., "PAXGUSD": 1e9} (then PAXGXBT and XBTUSD are needed too)
extra = what the round trips win over just holding the PAXG, in % of the account per calendar day. The account is kept at the same USD size (no compounding).
missing = fills whose coin sale or buy-back found no print at all (window too short): download more and run again."""
import numpy as np
# ---- the numbers of the rule ----
MARKETS = {"PAXGETH": 3000., "PAXGUSD": 1e9}   # USD that rest in each market, filled in this order: the first gets min(account, 3000), the next the rest ("PAXGUSD" = the main pair itself, no coin leg)
COIN = {"PAXGETH": "ETHUSD", "PAXGXBT": "XBTUSD", "PAXGUSD": None}
PROFIT = 100.                     # bp: order price = fair x (1 + total fee of the round trip + PROFIT)
LOOK = 300.                       # s : PAXG side of fair = highest PAXGUSD print of the last LOOK seconds, at least the last print
REFRESH = 10.                     # s : the order is renewed at full multiples of this
PATIENCE = 600.                   # s : a buy-back that would lose waits so long for a better price, then buys at any price
PAUSE = 5.                        # s : rest after the buy-back
AGE_COIN, AGE_PAXG = 120., 3600.  # s : no order if the last print of the coin / of PAXGUSD is older
MIN_USD = 12.                     # smaller fills do not count (Kraken's minimum order is .0012 PAXG)
TIERS = [(0, 40, 80), (2500, 30, 60), (10000, 22, 38), (25000, 20, 35), (50000, 15, 30), (100000, 12, 25), (250000, 10, 22), (500000, 8, 20)]
CASES = {"central": (1., .60, "at once"), "careful": (3., .15, "next day")}

class Book:
    def __init__(s, a):
        a = np.asarray(a, float)
        if a.shape[1] > 5 and len(a):                           # the API repeats the last trade of a page: keep every trade id once (if ids are missing: every row once)
            u = np.unique(a[:, 5], return_index=True)[1]; a = a[u] if len(u) > .9 * len(a) else np.unique(a, axis=0)
        a = a[np.argsort(a[:, 0], kind="stable")]; b = a[:, 3] > 0
        s.t, s.p, s.buy = a[:, 0], a[:, 1], b; s.bt, s.bp, s.bq = a[b, 0], a[b, 1], a[b, 2]; s.st, s.sp, s.sq = a[~b, 0], a[~b, 1], a[~b, 2]
def before(t, T): return np.searchsorted(t, T, "left") - 1      # last print strictly before T
def tier(vol):
    r = TIERS[0]
    for x in TIERS:
        if vol >= x[0]: r = x
    return r[1], r[2]
def take(t, p, q, T, need, limit=np.inf, patience=0., horizon=7200., slip=.005):
    """market order at T: the prints of our side from T on, one after the other, until 'need' is covered. For 'patience' seconds only prints at or below 'limit'.
    What is not covered after 'horizon' costs the last price + slip."""
    i = np.searchsorted(t, T, "left"); n = need; cost = 0.; last = None; te = T
    while need > 1e-12 and i < len(t) and t[i] <= T + patience + horizon:
        if p[i] <= limit or t[i] >= T + patience: w = min(need, q[i]); cost += w * p[i]; need -= w; last = p[i]; te = t[i]
        i += 1
    if last is None: return None, None
    if need > 1e-12: cost += need * last * (1 + slip); te = T + patience + horizon
    return cost / n, te

def run(prints, start, end, account=1000., case="central", fees="volume", markets=None, profit=PROFIT, look=LOOK, refresh=REFRESH, patience=PATIENCE, pause=PAUSE, delay=None, share=None):
    d, sh, mode = CASES[case]; delay = d if delay is None else delay; share = sh if share is None else share; markets = markets or MARKETS; size = {}; left = account
    for m in markets: size[m] = min(left, markets[m]); left -= size[m]
    markets = [m for m in markets if size[m] >= MIN_USD]
    U = Book(prints["PAXGUSD"]); X = {m: Book(prints[m]) if m != "PAXGUSD" else U for m in markets}; C = {m: Book(prints[COIN[m]]) if COIN[m] else None for m in markets}; E = []
    fee = lambda f, m: f[0] + (2 if COIN[m] else 1) * f[1]
    for m in markets:                                           # prints that could lie above the order at the lowest fee
        T = X[m].bt; K = np.floor((T - delay) / refresh) * refresh; i = before(U.bt, K); ok = (i >= 0) & (T >= start) & (T < end); i = np.maximum(i, 0); c = 1.
        if COIN[m]: j = before(C[m].st, K); ok &= j >= 0; j = np.maximum(j, 0); ok &= K - C[m].st[j] <= AGE_COIN; c = C[m].sp[j]
        E += [(T[z], m, z, K[z]) for z in np.flatnonzero(ok & (X[m].bp * c > U.bp[i] * (1 + (fee(TIERS[-1][1:], m) + profit) / 1e4)))]
    E.sort(key=lambda e: e[0]); fills = []; missing = []; late = []; hist = []; busy = {m: -np.inf for m in markets}; seen = dict(busy)
    for T, m, z, K in E:
        if T < busy[m] + delay or T <= seen[m]: continue
        x, c = X[m], C[m]; iu = before(U.t, K); coin = c.sp[before(c.st, K)] if c else 1.
        if K - U.t[iu] > AGE_PAXG: continue
        w0 = np.searchsorted(U.t, K - look, "left"); last = U.bp[before(U.bt, K)]; paxg = max(last, U.p[iu], U.p[w0:iu + 1].max() if w0 <= iu else 0.)
        t1 = T if mode == "at once" else np.floor(T / 86400) * 86400; f = TIERS[0][1:] if fees == "flat" else tier(sum(u for s, u in hist if t1 - 30 * 86400 <= s < t1))
        L = paxg / coin * (1 + (fee(f, m) + profit) / 1e4); mk, tk = f[0] / 1e4, f[1] / 1e4
        if x.bp[z] <= L * (1 + 1e-7): continue
        e = np.searchsorted(x.bt, T + 1., "right"); up = x.bp[z:e] > L * (1 + 1e-7); seen[m] = x.bt[e - 1]     # one sweep: 1 s
        n = min(share * x.bq[z:e][up].sum(), size[m] / last)
        if n * last < MIN_USD: continue
        cp, t0 = 1., T + delay
        if c: cp, t0 = take(c.st, c.sp, c.sq, T + delay, n * L * (1 - mk), horizon=600., slip=-.005)                    # first the coin is sold completely ...
        if cp is None: late.append((m, T)); cp, t0 = take(c.st, c.sp, c.sq, T + delay, n * L * (1 - mk), horizon=1e9, slip=-.005)
        if cp is None: missing.append((m, T)); continue
        usd = n * L * (1 - mk) * cp * (1 - (tk if c else 0.))                                                # USD in hand
        hp, te = take(U.bt, U.bp, U.bq, t0, n, usd / n / (1 + tk), patience)                                  # ... then the PAXG comes back
        if hp is None: hp, te = take(U.bt, U.bp, U.bq, t0, n, horizon=1e9)                                    # hours without any print (first years): the next ones, whenever they come
        if hp is None: missing.append((m, T)); continue
        r = usd / (n * hp * (1 + tk)) - 1; fills.append(dict(time=T, market=m, ounces=n, usd=n * last, order=L, margin_bp=fee(f, m) + profit, fee_bp=fee(f, m), net_bp=r * 1e4, gain_usd=n * last * r, coin_s=t0 - T - delay, wait_s=te - T - delay))
        hist.append((T, (3 if c else 2) * n * last)); busy[m] = max(te, t0) + pause
    N = int(round((end - start) / 86400)); g = np.zeros(N)
    for f in fills: g[int((f["time"] - start) // 86400)] += f["gain_usd"]
    return dict(fills=fills, days=np.datetime64(int(start), "s").astype("datetime64[D]") + np.arange(N), extra_usd=g, extra_pct=g / account * 100, missing=missing, late=late)

def summary(r):
    v = r["extra_pct"]; w = v[:len(v) // 7 * 7].reshape(-1, 7).sum(1); t = lambda z: z.mean() / z.std(ddof=1) * len(z) ** .5 if z.std() > 0 else 0.
    return dict(pct_day=v.mean(), usd_day=r["extra_usd"].mean(), fills=len(r["fills"]), t_day=t(v), t_week=t(w), worst_day=v.min(), without_best3=np.sort(v)[:-3].sum() / len(v), missing=len(r["missing"]))

# ---- which windows of the coin market are needed, and how to get them from Kraken's public API ----
def windows(cross, usd, bars, low=125., before_s=135., after_s=700.):
    """[from, to] times in which the coin market (ETHUSD, XBTUSD) must be known. cross, usd = complete prints of the cross and of PAXGUSD; bars = one row per bar of a coarse coin
    price: opening time (s), high, close, e.g. Binance ETHUSDT klines (1 minute is enough, 1 s gives fewer windows). A print counts if it lies 'low' bp above the LOWEST fair
    price an order could have used that was made up to 15 s before (highest coin price, lowest PAXG side), so the bad case is found too: the coin falls while the order rests.
    The constant error of the coarse price (USDT is not a dollar) is taken out with the median premium of the week around.
    Later prints are used here, but only to decide what is downloaded: run() never sees any of this."""
    x, U, q = Book(cross), Book(usd), np.asarray(bars, float); T = x.t; i = before(U.t, T); j1, j0 = [np.searchsorted(q[:, 0], T - z, "right") - 1 for z in (0., 15.)]; ok = (i >= 0) & (j0 >= 1); i, j0, j1 = np.maximum(i, 0), np.maximum(j0, 1), np.maximum(j1, 1)
    prem = (x.p * q[j1 - 1, 2] / U.p[i] - 1) * 1e4; hour = (T // 3600).astype(int); hs = np.unique(hour[ok]); hm = np.array([np.median(prem[ok & (hour == h)]) for h in hs])
    med = {h: min(np.median(hm[(hs >= h - 84) & (hs <= h + 84)]), hm[(hs >= h - 3) & (hs <= h + 3)].min()) for h in hs}; hi = q[j0, 1].copy()
    for z in range(1, 16): hi = np.maximum(hi, q[np.minimum(j0 + z, j1), 1])
    lb = lambda z: U.bp[np.maximum(before(U.bt, T - z), 0)]; lo = np.minimum(lb(0.), lb(15.)); w0, w1 = np.searchsorted(U.t, T - LOOK), np.searchsorted(U.t, T - 15.)
    lo = np.maximum(lo, [U.p[a:b].max() if b > a else 0. for a, b in zip(w0, w1)]); up = (x.p * hi / lo - 1) * 1e4; out = []
    for k in np.flatnonzero(x.buy & ok):
        if up[k] - med[hour[k]] <= low: continue
        if out and T[k] - before_s <= out[-1][1]: out[-1][1] = T[k] + after_s
        else: out.append([T[k] - before_s, T[k] + after_s])
    return out
def fetch(pair, a, b, pause=2.0):
    """all prints of a Kraken pair in [a, b] from the public Trades endpoint, one request per 2 s"""
    import json, time, urllib.request
    R = []; s = int(a * 1e9)
    while True:
        try: j = json.loads(urllib.request.urlopen(f"https://api.kraken.com/0/public/Trades?pair={pair}&since={s}&count=1000", timeout=40).read())
        except Exception: j = {"error": "no answer"}
        time.sleep(pause)
        if j["error"]: time.sleep(10); continue
        k = [z for z in j["result"] if z != "last"][0]; r = j["result"][k]; R += [[x[2], float(x[0]), float(x[1]), 1. if x[3] == "b" else -1., 1. if x[4] == "m" else 0., float(x[6])] for x in r if x[2] <= b]
        l = int(j["result"]["last"])
        if len(r) < 1000 or l <= s or r[-1][2] >= b: return np.array(R).reshape(-1, 6)
        s = l
def binance_bars(symbol, months, days=()):
    """opening time (s), high, close of Binance's 1-minute klines (ETHUSDT, BTCUSDT); months like "2021-05", days like "2026-12-05" (for a month without a monthly file yet)"""
    import io, urllib.request, zipfile
    R = []
    for kind, z in [("monthly", m) for m in months] + [("daily", d) for d in days]:
        b = urllib.request.urlopen(f"https://data.binance.vision/data/spot/{kind}/klines/{symbol}/1m/{symbol}-1m-{z}.zip", timeout=60).read()
        for x in zipfile.ZipFile(io.BytesIO(b)).read(f"{symbol}-1m-{z}.csv").decode().splitlines():
            x = x.split(",")
            if x[0].isdigit(): R.append((float(x[0]) / (1e6 if len(x[0]) > 14 else 1e3), float(x[2]), float(x[4])))
    return np.array(R)
