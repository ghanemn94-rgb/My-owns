"""Track ALLOCATION - frozen rule: V1 crypto, unchanged, sized on the whole account; in a BTC bear market the half that V1 may never use works in a halal index ETF.
Rules (decide on the UTC close of day t):
 1. V1 (engine_crypto.CP defaults) gives every crypto order, sized on TOTAL equity (crypto + stocks + money in transit), paid only from cash really on the crypto side.
 2. BTC close <= SMA200: V1's own ceiling is 50% of equity, so the crypto side keeps 50% and the rest goes to the halal index ETF. BTC close > SMA200: everything belongs on the crypto side.
 3. Money leaves crypto only at the Sunday close and only if the surplus is above 10% of equity (cash only, coins are never sold for it). It is called back on any day the crypto side is short by more than 10%.
 4. A transfer takes 3 calendar days after the sale: stocks are sold at the next stock open, the money is spendable at the crypto open 3 days later (and the reverse). In transit it earns nothing."""
import functools, warnings, numpy as np
import engine_crypto as EC, universe as U, alloc_engine as A
@functools.lru_cache(maxsize=4)
def data(coins): return U.crypto(coins)
@functools.lru_cache(maxsize=1)
def etf():
    with warnings.catch_warnings(): warnings.simplefilter("ignore"); return A.index_fund()
def build(start, end, coins="user", fee_mult=1.0, delay=0, draw=0, xfer=3, detail=False):
    v1, al = {}, dict(band=.10, xfer=xfer)
    if draw:                                                    # first draws identical to _baseline, so both can be compared draw by draw
        r = np.random.default_rng(draw); j = lambda v: int(round(v * r.uniform(.8, 1.2))); v1 = dict(fast=j(50), slow=j(200), wide=j(75), ema=j(20), breadth_n=j(60), weekday=int(r.integers(0, 7)))
        v1["bear_cap"] = .5 * r.uniform(.8, 1.2); al = dict(band=.10 * r.uniform(.8, 1.2), xfer=j(xfer), weekday=int(r.integers(0, 7)))
    cp = EC.CP(fee=.0015 * fee_mult, delay=delay, **v1); p = A.AP(rho=1., buf=9., volcap=False, fee_c=.0015 * fee_mult, fee_s=.0003 * fee_mult, delay=delay, **al)
    return A.run(data(coins), start, end, cp, p, etf(), detail=detail)
