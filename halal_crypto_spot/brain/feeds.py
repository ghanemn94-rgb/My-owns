"""Builds the data files. `python3 feeds.py design` stops everything at 2020-12-31. `python3 feeds.py full` runs only after FROZEN_BRAIN.json is committed.
Prices: Bitstamp BTCUSD minutes to 2017-08-17 04:00, then Binance BTCUSDT minutes, stored as 5-minute bars.
Other information (signals only, nothing else is traded). Every row is stamped with the time from which it may be used, set later than its real publication time."""
import sys, io, json, time, pathlib, subprocess, urllib.request, zipfile, numpy as np, pandas as pd
HERE = pathlib.Path(__file__).resolve().parent; RAW = HERE.parent / "data" / "raw"; OUT = RAW / "brain"; OUT.mkdir(exist_ok=True)
CM = ["CapMVRVCur", "AdrActCnt", "TxCnt", "HashRate", "FeeTotNtv", "IssTotNtv", "SplyCur", "PriceUSD"]      # exchange flows are left out: they are revised after the fact


def get(u, tries=6):
    for k in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "btc-research-script/1.0"}), timeout=90).read()
        except Exception as e: err = e; time.sleep(4 * (k + 1))
    raise RuntimeError(f"{u}: {err}")


def price(end):
    A = ["o", "h", "l", "c", "v"]; P = [pd.read_parquet(RAW / "btc_bitstamp_1m.parquet")[A][:"2017-08-17 03:59"]]
    for m in pd.date_range("2017-08-01", end, freq="MS"):
        a = np.load(RAW / "m1" / f"BTC_{str(m)[:7]}.npy")[:, :5].astype(float); P.append(pd.DataFrame(a, pd.date_range(m, periods=len(a), freq="min"), A)["2017-08-17 04:00":])
    P[0][["o", "h", "l", "c"]] *= P[1]["o"].dropna().iloc[0] / P[0]["c"].dropna().iloc[-1]                # join the two exchanges without a fake jump (2.7%)
    d = pd.concat(P)[:end]; r = d.resample("5min").agg({"o": "first", "h": "max", "l": "min", "c": "last", "v": "sum"}); last = r["c"].last_valid_index(); r = r[:last]; c = r["c"].ffill(); e = r["c"].isna(); r["c"] = c
    for k in "ohl": r[k] = r[k].where(~e, c)
    r["v"] = r["v"].fillna(0.); return r


def feeds(end):
    D = pd.Timedelta(days=1); F = {}; u = f"https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics={','.join(CM)}&frequency=1d&page_size=10000&start_time=2010-07-18&end_time={end[:10]}"; j = json.loads(get(u)); rows = j["data"]
    while j.get("next_page_url"): j = json.loads(get(j["next_page_url"])); rows += j["data"]
    x = pd.DataFrame(rows); x.index = pd.to_datetime(x["time"]).dt.tz_localize(None).dt.as_unit("us") + 2 * D; F["chain"] = x[CM].astype(float)                       # day T is complete at T+1 ~03:00; used from T+2 00:00
    x = pd.DataFrame(json.loads(get("https://api.alternative.me/fng/?limit=0&format=json"))["data"]); x.index = pd.to_datetime(x["timestamp"].astype(int), unit="s").dt.as_unit("us") + D / 2; F["fear"] = x[["value"]].astype(float).rename(columns={"value": "fng"}).sort_index()
    x = pd.DataFrame(json.loads(get(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Bitcoin/daily/2015070100/{end[:10].replace('-', '')}00"))["items"]); x.index = pd.to_datetime(x["timestamp"].str[:8]).dt.as_unit("us") + 2 * D; F["wiki"] = x[["views"]].astype(float)
    x = pd.read_csv(io.BytesIO(get(f"https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?format=csvdata&startPeriod=2011-01-01&endPeriod={end[:10]}"))); x.index = pd.to_datetime(x["TIME_PERIOD"]).dt.as_unit("us") + D; F["eurusd"] = x[["OBS_VALUE"]].astype(float).rename(columns={"OBS_VALUE": "eurusd"}).dropna()
    Y = []
    for y in range(2011, int(end[:4]) + 1): Y.append(pd.read_csv(io.BytesIO(get(f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type=daily_treasury_real_yield_curve&field_tdr_date_value={y}&page&_format=csv"))))
    x = pd.concat(Y); x.columns = [c.strip().upper() for c in x.columns]; x.index = pd.to_datetime(x["DATE"]).dt.as_unit("us") + 2 * D; F["realyield"] = x[["5 YR", "10 YR"]].astype(float).rename(columns={"5 YR": "ry5", "10 YR": "ry10"}).sort_index()
    for n, f in (("vix", "VIX"), ("spx", "SPX")):
        x = pd.read_csv(io.BytesIO(get(f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{f}_History.csv"))); x.index = pd.to_datetime(x["DATE"]).dt.as_unit("us") + D; F[n] = x[[x.columns[-1]]].astype(float).set_axis([n], axis=1)["2011":]
    return {k: v[~v.index.duplicated()].sort_index()[:pd.Timestamp(end)] for k, v in F.items()}


if __name__ == "__main__":
    part = sys.argv[1]; end = {"design": "2020-12-31 23:59", "full": "2026-12-23 23:59"}[part]
    if part == "full": import lib; assert lib.unlocked(), "freeze and commit first"
    p = price(end); p.to_parquet(OUT / f"{part}_5m.parquet"); print("price", p.index[0], p.index[-1], len(p)); j = np.log(p.c).diff(); print("splice jump", round(float(j["2017-08-17 04:00"]), 4), "| 5-min moves >15%:", int((j.abs() > .15).sum()))
    for k, v in feeds(end).items(): v.to_parquet(OUT / f"{part}_{k}.parquet"); g = v.index.to_series().diff().max(); print(f"{k:10s}", v.index[0].date(), v.index[-1], len(v), "NaN", int(v.isna().sum().sum()), "longest gap", g)
