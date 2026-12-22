"""reference implementation of the interface: V1 crypto alone"""
import numpy as np, pandas as pd, functools
import engine_crypto as EC, universe as U
@functools.lru_cache(maxsize=4)
def data(coins): return U.crypto(coins)
def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0):
    kw = {}
    if draw: r = np.random.default_rng(draw); j = lambda v: int(round(v * r.uniform(.8, 1.2))); kw = dict(fast=j(50), slow=j(200), wide=j(75), ema=j(20), breadth_n=j(60), weekday=int(r.integers(0, 7)))
    n = EC.run(data(coins), start, end, EC.CP(fee=.0015 * fee_mult, delay=delay, **kw)); return n / n.iloc[0]
