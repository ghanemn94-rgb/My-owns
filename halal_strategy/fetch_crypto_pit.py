"""Wide Binance spot archive incl. dead/delisted coins -> survivorship-free crypto universe (top-N by trailing 90d dollar volume)."""
import io, time, zipfile, concurrent.futures as cf, sys
import requests, numpy as np, pandas as pd
from common import DATA
OUT = DATA / "crypto_pit"; OUT.mkdir(exist_ok=True)
# ever-large coins by volume/market cap at any time 2017-2026. Excluded by the user's rules: stablecoins, memes, lending (AAVE COMP MKR CRV SNX KAVA YFI), gambling, gold, leveraged tokens
C = """BTC ETH XRP BCC BCHABC BCH ADA LTC XEM XLM IOTA TRX DASH NEO EOS XMR QTUM BTG ETC LSK NANO ICX OMG ZEC BNB STEEM STRAT WAVES SC BTS ZRX REP DCR VEN VET ONT ZIL AE XTZ ATOM ALGO BAT LINK
THETA HBAR MATIC POL SOL DOT UNI AVAX LUNA LUNC FTT FIL ICP AXS SAND MANA GALA FTM S NEAR EGLD KSM RUNE CAKE GRT ENJ HOT FLOW KLAY ONE CELO AR APT OP ARB SUI SEI TIA INJ STX IMX TON TAO RNDR RENDER FET WLD
SUSHI SRM RAY ANKR IOST RVN DGB ZEN STORJ BAND OCEAN LRC BTT TFUEL MASK ENS LDO JASMY ROSE GMT APE CFX JTO PYTH ORDI STRK W ZK NOT EIGEN HNT WTC GAS ELF NULS TOMO DENT KEY CHR COTI SXP""".split()
def one(a):
    c, m = a; u = f"https://data.binance.vision/data/spot/monthly/klines/{c}USDT/1d/{c}USDT-1d-{m}.zip"
    for k in range(4):
        try:
            r = S.get(u, timeout=30)
            if r.status_code == 404: return None
            if r.status_code == 200:
                z = zipfile.ZipFile(io.BytesIO(r.content)); d = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 4, 7]); d["c"] = c; return d
        except Exception: pass
        time.sleep(1 + k)
if __name__ == "__main__":
    S = requests.Session(); S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=40))
    todo = [c for c in C if not (OUT / f"{c}.parquet").exists()]; part, n = int(sys.argv[1]), int(sys.argv[2]); todo = todo[part::n]
    for c in todo:
        with cf.ThreadPoolExecutor(12) as ex: L = [x for x in ex.map(one, [(c, str(p)) for p in pd.period_range("2017-08", "2026-11", freq="M")]) if x is not None]
        if not L: print("none", c); continue
        d = pd.concat(L); d = d[pd.to_numeric(d[0], errors="coerce").notna()]; d[[0, 1, 4, 7]] = d[[0, 1, 4, 7]].astype(float)
        t = d[0].where(d[0] < 1e14, d[0] / 1000); d.index = pd.to_datetime(t, unit="ms").dt.normalize(); d = d[~d.index.duplicated()].sort_index()
        d[[1, 4, 7]].rename(columns={1: "o", 4: "c", 7: "v"}).to_parquet(OUT / f"{c}.parquet")
