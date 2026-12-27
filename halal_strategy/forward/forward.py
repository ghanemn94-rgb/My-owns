"""Forward test on paper. Rules frozen on 2026-12-27, before the first day counted; no money, no orders, no account is touched.
usage: python3 forward.py            fetches closed daily candles from Binance's public data service and prints, for each rule, the result since START and what it holds now. Writes log.json.
Rules: D1 = the adopted crypto rule (19 coins, start in cash). CALM = module t2 of round 5 (5 calm leaders, only while most coins rise). BTC50 = bitcoin while above its 50-day average, as the yardstick. AI = the assistant's own judgement, written in ai_decisions.json before it counts (it cannot be tested on the past, because the assistant knows the past).
Decide at the UTC close of day t, fill at the open of t+1, 0.15% a side, cash 0%. Everything is recomputed from public prices each time, so a missed day cannot be hidden or repaired."""
import os, sys, json, time, hashlib, tempfile, concurrent.futures as cf, numpy as np, pandas as pd, requests
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); R5 = ROOT + "/goal50/round5"; START = "2026-12-28"; U = "https://data-api.binance.vision/api/v3/"; S = requests.Session()
S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=16, max_retries=3)); FROZEN = json.load(open(HERE + "/frozen.json")) if os.path.exists(HERE + "/frozen.json") else None
FILES = ["goal50/round5/tracks/stack/strat.py", "goal50/round5/lib/coins.py", "engine_crypto.py", "goal50/round5/screen.py", "goal50/round5/screen_base.py"]
D1COINS = "BTC ETH SOL XRP ADA LINK LTC XLM BCH FIL VET ATOM ALGO HBAR DOT AVAX NEAR ICP SUI".split()
md5 = lambda p: hashlib.md5(open(p, "rb").read()).hexdigest()
def get(path, **q):
    for i in range(6):
        r = S.get(U + path, params=q, timeout=40)
        if r.status_code == 200: return r.json()
        time.sleep(5 * (i + 1) if r.status_code in (418, 429) else 1 + i)
    raise RuntimeError(f"{path} {q} {r.status_code}")
def klines(p, now):
    d = pd.DataFrame(get("klines", symbol=p, interval="1d", limit=1000)); d = d[d[6] < now] if len(d) else d       # closed days only
    return None if not len(d) else pd.DataFrame({k: d[i].astype(float).values for k, i in dict(o=1, h=2, l=3, c=4, qv=7, n=8, tbq=10).items()}, index=pd.to_datetime(d[0], unit="ms"))
def panel(bases, pairs, now, out):
    want = [b + q for b in bases for q in ("USDT", "BTC") if b + q in pairs]
    with cf.ThreadPoolExecutor(12) as ex: K = {p: k for p, k in zip(want, ex.map(lambda p: klines(p, now), want)) if k is not None}
    cal = K["BTCUSDT"].index; b = K["BTCUSDT"]; ent = [x for x in bases if x + "USDT" in K]; A = {k: np.full((len(cal), len(ent)), np.nan) for k in ("o", "h", "l", "c", "qv", "n", "tbq")}
    for j, x in enumerate(ent):
        u = K[x + "USDT"].reindex(cal); v = K.get(x + "BTC"); u.loc[~((u.c > 0) & (u.o > 0))] = np.nan
        if v is not None and x != "BTC":                                                                      # volume counts both pairs, as in the research panel
            v = v.reindex(cal); f = u.c.notna(); u.loc[f, "qv"] += (v.qv * b.c).fillna(0)[f]; u.loc[f, "tbq"] += (v.tbq * b.c).fillna(0)[f]; u.loc[f, "n"] += v.n.fillna(0)[f]
        for k in A: A[k][:, j] = u[k].values
    os.makedirs(out, exist_ok=True); np.savez(out + "/coins.npz", cal=cal.values, ent=np.array([e + "#0" for e in ent]), usdt=np.isfinite(A["c"]), **A); return cal, ent
def ai_book(D, ent, allowed):
    """the assistant's own written decisions. One made on day d counts from the close of d, so it is filled at the open of d+1. Between decisions only its written triggers act; the last one that fires holds."""
    J = json.load(open(os.environ.get("FWD_AI", HERE + "/ai_decisions.json"))); ts = [pd.Timestamp(j["decided_at"]).tz_localize(None) for j in J]; assert ts == sorted(ts), "decisions out of order"
    W = np.zeros(D.C.shape); ix = {x: i for i, x in enumerate(ent)}; sma = lambda c, n: pd.Series(D.C[:, ix[c]]).rolling(int(n)).mean().values
    for k, j in enumerate(J):
        a = D.idx.searchsorted(ts[k].normalize()); b = D.idx.searchsorted(ts[k + 1].normalize()) if k + 1 < len(J) else len(D.idx); cur = j["weights"]
        for t in range(a, b):
            for g in j.get("triggers", []):
                c = D.C[t, ix[g["coin"]]]
                if (c < g["level"]) if g["close"] == "below" else (c > sma(g["coin"], g["level"])[t]): cur = g["weights"]
            assert set(cur) <= set(allowed) and sum(cur.values()) <= 1 and min([0, *cur.values()]) >= 0, "coin not allowed, or more than 100%"
            for x, w in cur.items(): W[t, ix[x]] = w
    return W
def main(freeze=False, start=START):
    info = get("exchangeInfo", permissions="SPOT")["symbols"]; pairs = {s["symbol"] for s in info if s["quoteAsset"] in ("USDT", "BTC")}; bases = sorted({s["baseAsset"] for s in info if s["quoteAsset"] == "USDT"}); now = get("time")["serverTime"]
    if freeze:
        sys.path.insert(0, R5); import screen; json.dump(dict(frozen_at=str(pd.Timestamp(now, unit="ms")), start=START, md5={f: md5(ROOT + "/" + f) for f in FILES}, allowed=[b for b in bases if screen.why(b) == ""], seen=bases), open(HERE + "/frozen.json", "w")); return print("frozen", len(bases))
    for f, h in FROZEN["md5"].items(): assert md5(ROOT + "/" + f) == h, ("rule file changed after the freeze", f)
    new = sorted(set(bases) - set(FROZEN["seen"])); tmp = os.environ.get("FWD_CACHE") or tempfile.mkdtemp(); cal, ent = panel(FROZEN["allowed"], pairs, now, tmp); os.environ["COINS_DIR"] = tmp; os.environ.setdefault("HALAL_DATA", tempfile.mkdtemp())
    sys.path[:0] = [ROOT, R5 + "/lib"]; import importlib.util, coins, engine_crypto as EC; sp = importlib.util.spec_from_file_location("stack", R5 + "/tracks/stack/strat.py"); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    D = coins.load(); end = str(cal[-1].date()); W, _ = m._weights(0, ("t2",)); c = pd.Series(D.C[:, D.btc]); B = np.zeros(D.C.shape); B[:, D.btc] = (c > c.rolling(50).mean()).values; A = ai_book(D, ent, FROZEN["allowed"]); ix = [ent.index(x) for x in D1COINS]
    F = dict(close=pd.DataFrame(D.C[:, ix], cal, D1COINS), open=pd.DataFrame(D.O[:, ix], cal, D1COINS)); DC = EC.CryptoData(frames=F); names = lambda w: {str(D.sym[j]): round(float(w[j]), 3) for j in np.argsort(-w) if w[j] > .004}
    res = dict(last_closed_day=end, start=start, new_coins_not_screened=new, targets_after_last_close=dict(CALM=names(W[-1]), BTC50=names(B[-1]), AI=names(A[-1])))
    if cal[-1] >= pd.Timestamp(start):
        nav = dict(D1=EC.run(DC, start, end, EC.D1, cap=1.), CALM=coins.sim(D, W, start, end), BTC50=coins.sim(D, B, start, end), AI=coins.sim(D, A, start, end)); res["days"] = int((cal[-1] - pd.Timestamp(start)).days + 1)
        res["result"] = {k: dict(total_pct=round(100 * (n.iloc[-1] / n.iloc[0] - 1), 2), worst_fall_pct=round(100 * (n / n.cummax() - 1).min(), 2)) for k, n in nav.items()}; res["daily"] = {k: {str(d.date()): round(float(v / n.iloc[0]), 5) for d, v in n.items()} for k, n in nav.items()}
    if start == START: json.dump(res, open(HERE + "/log.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "daily"}, indent=1)); return res, D, W
if __name__ == "__main__": main(freeze="--freeze" in sys.argv, start=os.environ.get("FWD_START", START))          # another start date is only for checking the tool; it is not logged
