"""One-time opening of round 6. python3 open6.py <track>  (needs frozen6.json; refuses a second run or a changed file). python3 open6.py --mix after all tracks."""
import os, sys, json, hashlib, pickle, time; R = os.path.dirname(os.path.abspath(__file__)); DR = os.environ.get("OPEN_DRY"); os.environ["COINS_DIR"] = R + ("/dry" if DR else "/sealed"); OUT = R + ("/dryopen" if DR else "/opened"); os.makedirs(OUT, exist_ok=True); sys.path[:0] = [R, R + "/lib"]
import numpy as np, pandas as pd, coins, evaluate6 as ev; from coins import stats, yearly
F = json.load(open(R + "/frozen6.json")); bad = [f for f, h in F["md5"].items() if hashlib.md5(open(R + "/" + f, "rb").read()).hexdigest() != h]; assert not bad, bad
W = [("2024-01-01", "2026-11-30"), ("2021-01-01", "2026-11-30"), ("2022-01-01", "2026-11-30")]; t = sys.argv[1]; f = f"{OUT}/{'mix' if t == '--mix' else t}.txt"; assert not os.path.exists(f), "already opened"; K = int(os.environ.get("OPEN_DRAWS", 20)); D = coins.load(); L = []
def say(*a): print(*a, flush=True); L.append(" ".join(map(str, a)))
if t == "--mix":
    P = {k: pickle.load(open(f"{OUT}/{k}.pkl", "rb")) for k in F["tracks"]}
    def mix(N):
        X = pd.concat(N, axis=1); g = np.arange(len(X)) // 91; cur = 1.; o = []
        for q in np.unique(g): Y = X[g == q] if q == 0 else X.iloc[np.flatnonzero(g == q)[0] - 1:np.flatnonzero(g == q)[-1] + 1]; z = (Y / Y.iloc[0]).mean(axis=1) * cur; cur = z.iloc[-1]; o.append(z if q == 0 else z.iloc[1:])
        return pd.concat(o)
    for a, b in W: n = mix([P[k][a][0] for k in P]); c = np.array([stats(mix([P[k][a][d] for k in P]))["cagr"] for d in range(1, K + 1)]); say(f"{a[:4]} MIX primary {stats(n)['cagr']:.1f} DD {stats(n)['dd']:.0f} | neighbours median {np.median(c):.1f} (10th {np.percentile(c,10):.1f} 90th {np.percentile(c,90):.1f}) >=60: {(c>=60).mean():.0%} | {yearly(n)}")
else:
    m = ev.load(R + "/tracks/" + t); T0 = time.time(); N = {a: {} for a, _ in W}
    for d in range(K + 1):
        for a, b in W: N[a][d] = m.build(a, b, draw=d)
    pickle.dump(N, open(f"{OUT}/{t}.pkl", "wb")); V = np.nan_to_num(m.weights(0)); V = V / np.maximum(V.sum(1, keepdims=True), 1.); np.savez_compressed(f"{OUT}/{t}_w.npz", w=V.astype("f4")); e = V.sum(1); on = e > .05; k = int(np.median((V[on] > .002).sum(1))); rng = np.random.default_rng(6); E = D.EL
    for a, b in W:
        n = N[a][0]; c = np.array([stats(N[a][d])["cagr"] for d in range(1, K + 1)]); dd = np.median([stats(N[a][d])["dd"] for d in range(1, K + 1)]); Q = []
        for _ in range(200):
            Z = np.where(E, np.repeat(rng.random((len(e) // 7 + 1, E.shape[1])), 7, 0)[:len(e)], -1); r = np.argsort(np.argsort(-Z, 1), 1); B = ((r < k) & E).astype(float); B /= np.maximum(B.sum(1, keepdims=True), 1); Q.append(stats(coins.sim(D, B * e[:, None], a, b))["cagr"])
        g = stats(ev.btc50(D, a, b)); al = E / np.maximum(E.sum(1, keepdims=True), 1)
        say(f"{a[:4]} {t}: primary {stats(n)['cagr']:.1f} DD {stats(n)['dd']:.0f} | neighbours median {np.median(c):.1f} (10th {np.percentile(c,10):.1f} 90th {np.percentile(c,90):.1f}) >=60: {(c>=60).mean():.0%} DD {dd:.0f} | 0.30% {stats(m.build(a,b,fee_mult=2.))['cagr']:.1f} | +1 day {stats(m.build(a,b,delay=1))['cagr']:.1f} | random {k} same gate median {np.median(Q):.1f} 95th {np.percentile(Q,95):.1f} | all coins under the gate {stats(coins.sim(D, al * e[:,None], a, b))['cagr']:.1f} | BTC>SMA50 {g['cagr']:.1f} DD {g['dd']:.0f} | in market {e[D.idx >= a].mean():.0%} | {yearly(n)}")
    say(f"minutes {(time.time()-T0)/60:.1f}")
open(f, "w").write("\n".join(L) + "\n")
