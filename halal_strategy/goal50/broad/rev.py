import requests,pandas as pd,time
H={"User-Agent":"halal-backtest-research/1.0"}; D=__import__('os').environ['HALAL_DATA']+'/broad/'; out=[]
for tag in ("Revenues","RevenueFromContractWithCustomerExcludingAssessedTax","SalesRevenueNet","NetIncomeLoss"):
    for y in range(2010,2027):
        for q in(1,2,3,4):
            if (y,q)>(2026,3): continue
            for k in range(4):
                t=time.time()
                try:
                    r=requests.get(f"https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/USD/CY{y}Q{q}.json",headers=H,timeout=60)
                    if r.status_code==200: x=pd.DataFrame(r.json()["data"])[["cik","start","end","val"]]; x["tag"]=tag; x["per"]=f"{y}Q{q}"; out.append(x); break
                    if r.status_code==404: break
                except Exception: pass
                time.sleep(2**k)
            time.sleep(max(0,.6-(time.time()-t)))
d=pd.concat(out,ignore_index=True); d.to_parquet(D+'rev.parquet'); print('rev',d.shape,d.groupby('tag').size().to_dict())
