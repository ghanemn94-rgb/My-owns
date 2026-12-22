"""Combine the two sleeves: untouched 25k+25k, or 50/50 reset every six months (transfer costs charged on both sides)."""
import numpy as np, pandas as pd
import engine_stocks as ES, engine_crypto as EC
from metrics import *
from common import RESULTS
S_END, C_END = "2026-12-18", "2026-12-18"
PERIODS = {"design 2017-2020": ("2017-01-01", "2020-12-31"), "test 2021-2026": ("2021-01-01", "2026-12-18")}
def align(s, c):
    cal = pd.date_range(max(s.index[0], c.index[0]), min(s.index[-1], c.index[-1])); return s.reindex(cal, method="ffill"), c.reindex(cal, method="ffill")
def combine(s, c, months=0, w=.5, cost_s=.0003, cost_c=.0015, cap=50000., turn=1.0):
    s, c = align(s, c); rs, rc = s.pct_change().fillna(0).values, c.pct_change().fillna(0).values; a, b = cap * w, cap * (1 - w); out = [cap]; paid = 0.; n = 0
    reb = set()
    if months:
        k = s.index[0] + pd.DateOffset(months=months)
        while k <= s.index[-1]: reb.add(k.normalize()); k += pd.DateOffset(months=months)
    for i in range(1, len(s)):
        a *= 1 + rs[i]; b *= 1 + rc[i]
        if s.index[i] in reb:                       # worst case: the moved amount is fully invested on both sides
            mv = abs(a - w * (a + b)); f = mv * (cost_s + cost_c) * turn; t = a + b - f; a, b = w * t, (1 - w) * t; paid += f; n += 1
        out.append(a + b)
    return pd.Series(out, index=s.index), n
