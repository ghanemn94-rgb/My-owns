"""Daily bars for delisted S&P 500 members missing from Yahoo and the DoltHub dump, aggregated from a
public 1-minute dataset (regular session 09:30-16:00 New York)."""
import concurrent.futures as cf, sys
import duckdb, pandas as pd
from common import DATA
GAPS = """AET AGN ANDV APC BCR BXLT CA CELG CHK COL CPGX CSRA CVC DISCA DNB DO DPS EMC ESRX ETFC EVHC FOX FOXA FTR GAS GGP
HAR HOT IR JNPR LLL LLTC LM LVLT MJN MNK MON NBL NFX PX RAI RHT RTN SCG SE SNI SPLS STI STJ TE TFCF TFCFA TSO TSS TWX UA
VIAB WFM WYN XL YHOO CTRA HOLX DAY SPY""".split()
OUT = DATA / "minute"; OUT.mkdir(exist_ok=True)
def month(m):
    f = OUT / f"{m}.parquet"
    if f.exists(): return m, "cached"
    u = f"https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{m}.parquet"
    c = duckdb.connect(); c.execute("load httpfs; load icu; set enable_progress_bar=false; set threads=2; set TimeZone='UTC'; set http_retries=6")
    lst = ",".join(f"'{t}'" for t in GAPS)
    q = f"""copy (with b as (select ticker sym, timezone('America/New_York', timestamp::timestamp::timestamptz) ts, open, high, low, close, volume
        from '{u}' where ticker in ({lst}))
      select sym, ts::date date, arg_min(open,ts) o, max(high) h, min(low) l, arg_max(close,ts) c, sum(volume) v from b
      where ts::time >= time '09:30' and ts::time < time '16:00' group by 1,2) to '{f}' (format parquet)"""
    try: c.execute(q); return m, "ok"
    except Exception as e: return m, str(e)[:150]
if __name__ == "__main__":
    duckdb.connect().execute("install httpfs; install icu")
    ms = [str(p) for p in pd.period_range("2015-10", "2020-10", freq="M")] + ["2026-01", "2026-02", "2026-03"]
    with cf.ThreadPoolExecutor(8) as ex:
        for r in ex.map(month, ms):
            if r[1] not in ("ok", "cached"): print(r, flush=True)
    print("done")
