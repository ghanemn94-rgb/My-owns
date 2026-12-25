# official split list (thin before 2020; adj.py infers the rest from prices) from the public DoltHub database post-no-preference/stocks
import requests,pandas as pd,time,os
U="https://www.dolthub.com/api/v1alpha1/post-no-preference/stocks/master"; out=[]
for o in range(0,6000,1000):
    for k in range(5):
        try: j=requests.get(U,params={"q":f"select * from `split` order by act_symbol,ex_date limit 1000 offset {o}"},timeout=170).json()
        except Exception: j={}
        if j.get("query_execution_status") in("Success","RowLimit"): out+=j["rows"]; break
        time.sleep(3)
d=pd.DataFrame(out).drop_duplicates(); d.to_parquet(os.environ["HALAL_DATA"]+"/broad/split.parquet"); print(d.shape)
