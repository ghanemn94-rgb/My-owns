"""How much crypto for how much pain: the adopted plan with 50/75/100% crypto, V1 and D1, on the user's coins and on the survivorship-free list.
Not a search: only the crypto weight moves. Rest of the money: half momentum K=12, half SPUS. Medians over 40 neighbouring parameter draws."""
import json, warnings; from final import *; import robustness as R; from multiprocessing import Pool
warnings.filterwarnings("ignore"); PER = ("2021-01-01", "2026-11-30"); S, C = draws(); W = (.5, .75, 1.)
def job(i):
    s = ES.run(R.DS, *PER, ES.SP(**S[i], K=12, rank_out=24)); h = etf(R.DS, "SPUS", *PER); o = []
    for ds, D in (("user", R.DC), ("pit", R.DP)):
        for nm, b in (("V1", {}), ("D1", dict(use_bear=False, use_volcap=False))):
            v = EC.run(D, *PER, EC.CP(**{**C[i], **b}))
            for w in W:
                n = mix([s, h, v], [(1 - w) / 2, (1 - w) / 2, w], 6, [FS, FS, FC]); a, z = stats(n, 365), stats(sub(n, "2022-01-01"), 365); k = pd.date_range(n.index[0], n.index[-1] - pd.DateOffset(months=12), freq="MS"); r = np.array([n.asof(d + pd.DateOffset(months=12)) / n.asof(d) - 1 for d in k])
                o.append((nm, w, ds, i, a["CAGR"], a["MaxDD"], a["Final"], z["CAGR"], (r >= .5).mean(), (r < 0).mean()))
    R.DS._c.clear(); return o
if __name__ == "__main__":
    with Pool(4, R.init) as p: d = pd.DataFrame(sum(p.map(job, range(40), chunksize=1), []), columns="rule w coins i cagr dd final from22 y50 yneg".split())
    P = d[d.i == 0].set_index(["rule", "w", "coins"]).drop(columns="i"); M = d.groupby(["rule", "w", "coins"])[["cagr", "dd", "from22"]].median().add_suffix("_med"); T = P.join(M); T["share_ge50"] = d.assign(k=d.cagr >= .5).groupby(["rule", "w", "coins"]).k.mean(); T.round(4).to_csv(RESULTS / "dial.csv"); print((T.assign(final=T.final / 1e5) * 100).round(1).to_string())
