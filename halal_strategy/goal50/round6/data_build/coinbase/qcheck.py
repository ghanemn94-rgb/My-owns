"""per-quarter median gap for the mapped pairs; prints the bad quarters"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from search_map import *
d = pd.read_csv(R + "/search_map.csv"); d = d[(d.med < .02) | d.same]; G = {}
for e, b in d[["ent", "base"]].drop_duplicates().values:
    g = pd.Series(np.exp(M[:, bases.index(b)] - LC[:, list(ent).index(e)]) - 1, cal).dropna(); q = g.groupby(g.index.to_period("Q")); x = pd.DataFrame(dict(n=q.size(), med=q.median(), amed=q.apply(lambda v: v.abs().median()), p95=q.apply(lambda v: v.abs().quantile(.95)))); x.insert(0, "base", b); x.insert(0, "ent", e); G[e, b] = x
x = pd.concat(G.values()); x.to_csv(R + "/qcheck.csv")
print("bad quarters (abs median > 1%)"); print(x[x.amed > .01].round(4).to_string())
