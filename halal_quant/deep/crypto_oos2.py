"""Frozen all-coins rule VBX2 (deep/crypto_spot.py, unchanged) on 2021-01-01..2026-11-30, run once. OUTSIDE the stock-only mandate.
This rule was never run after 2020. It does hold BTC and ETH part of the time, and their 2021-2026 path was already seen through VBH (0.057% a day), so only the choice among other coins is new.
python3 deep/crypto_oos2.py get      daily bars of all coins, then 1h + 5m only for coin-months near the daily top 12 by traded value
python3 deep/crypto_oos2.py run      one run: base, costs x 2, optimistic"""
import os, sys, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd, crypto_spot as C
P = ('2020-10', '2026-11'); W = ('2021-01-01', '2026-11-30')
# ---- screen for names listed after 2020, written from what each token IS, before any of their prices was opened. LUNA stays in (it was in the 2020 universe; dropping it would be hindsight)
NEW = dict(
 stable='USDE USD1 RLUSD EURI AEUR XUSD BFUSD USTC FRAX KGST RWUSD U'.split(), gold=['XAUT'], wrapped='WBTC WBETH BETH BNSOL WAXP'.split()[:4],
 lending_yield_derivatives='ANC ALPACA CREAM KP3R CVX LDO ENA MORPHO EUL DYDX GMX GNS HFT PERP HYPE ASTER LIT AEVO SYRUP SPELL MIR QI RDNT LISTA PENDLE RESOLV USUAL BIFI BADGER AUTO FLM DF LQTY FXS TRIBE BOND FARM FOR DODO UNFI ALCX TROY EPS BSW DOLO LAYER SOLV AVNT BARD SKY WLFI FF YB TREE HUMA NEXO JTO COW KERNEL PUMP HEMI ONDO CFG PLUME DRIFT KMNO KAVA'.split(),
 gambling=['HMSTR'], meme='SHIB PEPE FLOKI BONK WIF BOME MEME PEOPLE TRUMP PENGU TURBO NEIRO DOGS ACT PNUT TST MUBARAK BROCCOLI714 BANANAS31 GIGGLE TUT ANIME MARSCOIN ORDI NOT 1000SATS 1000CAT 1000CHEEMS 1MBABYDOGE 币安人生 牛来'.split())
COIN_B = 'BNB ARB SHIB AMB BB CKB TRB DGB NUB'.split()                      # every other name ending in B that starts in 2025 or later is a tokenised share or fund: not a coin, left out
def screen():
    for v in NEW.values(): C.EXCL.update(v)
    stock = {s[:-4] for s, m in C.index().items() if m and s[:-4].endswith('B') and s[:-4] not in COIN_B and m[0] >= '2025-01'}; C.EXCL.update(stock); return sorted(stock)
def get():
    print('tokenised shares left out', len(st := screen()), ' '.join(st)); C.download(*P, ivs=('1d',)); rows = []
    for s in sorted(os.listdir(f'{C.DL}/1d')):
        if C.halal(s) and (x := C.read(s, '1d', *P)) is not None and len(x): rows.append(x.qv.astype(float).rename(s).resample('1D').sum(min_count=1))
    q = pd.concat(rows, axis=1); a = q.rolling(30, min_periods=10).mean().where(q.notna()); k = (a.rank(axis=1, ascending=False) <= 12).groupby(a.index.to_period('M')).any(); idx = C.index(); n = 0; need = {}
    for s in k:
        for m in k.index[k[s]]: need.setdefault(s, set()).update(str(m + d) for d in (-2, -1, 0, 1))
    jobs = [(s, iv, m) for s, ms in need.items() for m in ms if m in idx[s] and P[0] <= m <= P[1] for iv in ('1h', '5m')]; print('coins near the top', len(need), 'files', len(jobs), flush=True)
    def one(j):
        s, iv, m = j; p = f'{C.DL}/{iv}/{s}'; f = f'{p}/{m}.zip'
        if os.path.exists(f): return 0
        x = C.get(f'{C.WEB}/data/spot/monthly/klines/{s}/{iv}/{s}-{iv}-{m}.zip')
        if x is None: print('missing', j); return 0
        os.makedirs(p, exist_ok=True); open(f + '.t', 'wb').write(x); os.replace(f + '.t', f); return len(x)
    with C.cf.ThreadPoolExecutor(12) as ex: print('MB', sum(ex.map(one, jobs)) / 1e6)
    json.dump(sorted(need), open(f'{C.WK}/top_2021.json', 'w'))
def run():
    screen(); O = set(json.load(open(f'{C.WK}/top_2021.json'))); C.WK = f'{C.WK}/all'; os.makedirs(C.WK, exist_ok=True); C.build(*P, '1h', only=O); C.build(*P, '5m', only=O); H = C.clean(C.load('1h', *P)); M = C.load('5m', *P); ok = [i for i in range(len(M['syms'])) if np.isfinite(M['c'][:, i]).any()]
    assert len(ok) == len(M['syms']); DS = {o: C.daily(H, o) for o in C.OFFS}; rows = []
    for n, k in (('VBX2', {}), ('VBX2 costs x 2', dict(mult=2.)), ('VBX2 optimistic', dict(level='opt', lag=0))):
        a = C.ens('VBX2', DS, M, win=W, **k); r = a['r']; s = a['s']; rows.append(dict(book=n, day_net=s['us_day'], DD=s['DD'], sharpe=s['sharpe'], trades=len(a['tr']), end_cash=5e4 * (1 + r).prod(), **{f'y{y}': C.us(np.log1p(g).sum(), len(g)) for y, g in r.groupby(r.index.year)})); r.rename('r').to_frame().to_parquet(f'{C.WK}/oos_{n.replace(" ", "_")}.parquet'); a['tr'].to_pickle(f'{C.WK}/oos_tr_{n.replace(" ", "_")}.pkl')
    o = pd.DataFrame(rows).round(3); o.to_csv(f'{C.os.path.dirname(C.os.path.dirname(os.path.abspath(__file__)))}/results/deep/oos_crypto_all.csv', index=False); print(o.to_string())
if __name__ == '__main__': {'get': get, 'run': run}[sys.argv[1]]()
