"""HINDSIGHT, not evidence: SC6 lost its money on coins ranked >40, seen only after the test. Same frozen rule on the top 20 / top 40 coins by volume."""
import sys; sys.argv = sys.argv[:1]
import panic_test as P; from panic_test import *
P.RUNS = {k: RUNS[k] for k in ("SC6 at 0.20%", "cost 0.40% (2x)", "cost 0/.05", "orders 1 min stale", "must pass bid by 0.2%")}
if __name__ == "__main__":
    U = universe_all(); QS = [q for q in U if q >= "2021"]; W = {"2021-26": ("2021", END), "2022-26": ("2022", END), "2024-26": ("2024", END)} | {str(y): (str(y), f"{y}-12-31") for y in range(2021, 2027)}; out = {}
    for n in (20, 40):
        with ProcessPoolExecutor(4) as ex: R = list(ex.map(one, [(q, U[q][:n]) for q in QS]))
        for k in P.RUNS:
            r = pd.concat([x[2][k][0] for x in R])[:END]; T = pd.concat([x[2][k][1] for x in R]); T = T[T.t <= END]; out[f"top{n} {k}"] = {w: [round(geo(r[a:b]), 4), round(dd(r[a:b]), 1)] for w, (a, b) in W.items()}
            print(f"top-{n} {k:22s}", " | ".join(f"{w} {geo(r[a:b]):6.3f} dd{dd(r[a:b]):4.0f}" for w, (a, b) in W.items()), f"| {len(T) / len(r):.2f}/day {1e4 * T.gross.mean():.0f}bp win {(T.gross > .004).mean():.0%}")
    json.dump(out, open(HERE / "results" / "sc6_posthoc_top_coins.json", "w"), indent=1)
