"""Free non-price data used only as signals. usage: HALAL_DATA=<dir> python3 fetch_alt.py   -> $HALAL_DATA/alt/*.parquet (daily, index = date)"""
import os
A = os.environ["HALAL_DATA"] + "/alt"; os.makedirs(A, exist_ok=True); os.chdir(A)
import requests, pandas as pd, io, zipfile, concurrent.futures as cf, time
def cm(assets, metrics, start="2012-01-01"):
    u="https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"; p=dict(assets=assets,metrics=metrics,frequency="1d",start_time=start,page_size=10000,paging_from="start"); out=[]
    while u:
        r=requests.get(u,params=p,timeout=90)
        if r.status_code!=200: print(r.status_code,r.text[:300]); return None
        j=r.json(); out+=j["data"]; u=j.get("next_page_url"); p=None; time.sleep(.7)
    return pd.DataFrame(out)
c=requests.get("https://community-api.coinmetrics.io/v4/catalog-v2/asset-metrics?assets=btc,eth",timeout=60).json()["data"]
av={a["asset"]:sorted(m["metric"] for m in a["metrics"] if any(f["frequency"]=="1d" for f in m["frequencies"])) for a in c}
for k,v in av.items(): print(k,len(v),v)
M=[m for m in ("CapMVRVCur","AdrActCnt","TxCnt","FlowInExNtv","FlowOutExNtv","FeeTotNtv","HashRate","CapMrktCurUSD","SplyExNtv","TxTfrValAdjUSD","NVTAdj") if m in av["btc"]]
for a in ("btc","eth"):
    d=cm(a,",".join(m for m in M if m in av[a])); 
    if d is not None: d.to_parquet(f"cm_{a}.parquet"); print(a,d.shape,d.time.iloc[[0,-1]].tolist())
s=requests.get("https://stablecoins.llama.fi/stablecoincharts/all",timeout=90).json(); s=pd.Series({pd.to_datetime(int(x["date"]),unit="s"):sum(x["totalCirculatingUSD"].values()) for x in s}); s.to_frame("usd").to_parquet("stable.parquet"); print("stable",len(s),s.index[0],s.iloc[-1])
f=requests.get("https://api.alternative.me/fng/?limit=0",timeout=60).json()["data"]; f=pd.Series({pd.to_datetime(int(x["timestamp"]),unit="s"):float(x["value"]) for x in f}).sort_index(); f.to_frame("fng").to_parquet("fng.parquet"); print("fng",len(f),f.index[0])
def fr(k):
    r=requests.get(f"https://data.binance.vision/data/futures/um/monthly/fundingRate/BTCUSDT/BTCUSDT-fundingRate-{k}.zip",timeout=60)
    if r.status_code!=200: return None
    z=zipfile.ZipFile(io.BytesIO(r.content)); return pd.read_csv(z.open(z.namelist()[0]))
with cf.ThreadPoolExecutor(4) as ex: L=[x for x in ex.map(fr,[str(p) for p in pd.period_range("2019-09","2026-11",freq="M")]) if x is not None]
d=pd.concat(L); d.index=pd.to_datetime(d.iloc[:,0],unit="ms"); d.iloc[:,-1].astype(float).to_frame("rate").to_parquet("funding.parquet"); print("funding",d.shape,d.index[0],d.index[-1])
T = {}
for a in ("btc", "eth"):
    d = pd.read_parquet(f"cm_{a}.parquet"); d.index = pd.to_datetime(d.time).dt.tz_localize(None).dt.normalize()
    T[f"onchain_{a}"] = d.drop(columns=[c for c in d.columns if c in ("time", "asset") or "-status" in c]).apply(pd.to_numeric, errors="coerce")
T["stablecoins"] = pd.read_parquet("stable.parquet"); T["fear_greed"] = pd.read_parquet("fng.parquet")
f = pd.read_parquet("funding.parquet"); f = f[~f.index.duplicated()]; T["btc_funding"] = f.rate.groupby(f.index.normalize()).mean().to_frame("rate")
for k, v in T.items(): v = v[~v.index.duplicated()].sort_index(); v.index.name = "date"; v.to_parquet(k + ".parquet")
