"""info.py - non-price information aligned to the coin panel.  load(D, 'positioning') -> dict name -> matrix days x coins;  market(D, 'positioning') -> dict name -> vector (from <fam>_mkt.parquet).
Files <COINS_DIR>/<fam>.parquet have columns date, ent, features. Row `date`=t may only hold what was public at the close (24:00 UTC) of day t."""
import os, numpy as np, pandas as pd, functools
def load(D, fam):
    d = pd.read_parquet(f"{os.environ['COINS_DIR']}/{fam}.parquet"); d = d[d.ent.isin(D.ent) & d.date.isin(D.idx)]; i = D.idx.get_indexer(d.date); j = pd.Index(D.ent).get_indexer(d.ent); out = {}
    for c in d.columns.difference(["date", "ent"]): M = np.full(D.C.shape, np.nan); M[i, j] = pd.to_numeric(d[c], errors="coerce").values; out[c] = M
    return out
def market(D, fam):
    d = pd.read_parquet(f"{os.environ['COINS_DIR']}/{fam}_mkt.parquet").set_index("date").reindex(D.idx); return {c: d[c].values.astype(float) for c in d.columns}
