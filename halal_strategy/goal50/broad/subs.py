# per company: SIC, current tickers, filing dates, and the ticker prefix used in the file names of its own 10-K/10-Q reports (a point-in-time ticker, works for delisted companies)
import requests,pandas as pd,time,threading,re,json
from concurrent.futures import ThreadPoolExecutor
H={"User-Agent":"halal-backtest-research/1.0"}; L=threading.Lock(); T=[0.]; D=__import__('os').environ['HALAL_DATA']+'/broad/'
def get(u):
    for k in range(5):
        with L: w=max(0,T[0]+.125-time.time()); T[0]=time.time()+w
        time.sleep(w)
        try: r=requests.get(u,headers=H,timeout=60)
        except Exception: time.sleep(2**k); continue
        if r.status_code==200: return r.json()
        if r.status_code==404: return None
        time.sleep(2**k)
def one(c):
    j=get(f"https://data.sec.gov/submissions/CIK{c:010d}.json")
    if not j: return None
    b=j["filings"]["recent"]; P=[]; F=[]
    for fo,fd,rd,doc in zip(b["form"],b["filingDate"],b["reportDate"],b["primaryDocument"]):
        if fo in("10-K","10-Q","20-F","40-F","10-KT"):
            F.append((fd,rd,fo)); m=re.match(r"^([a-z]{1,5})(?:[-_.][ab])?-?_?(?:20\d\d|\d{4,8})",doc.lower())
            if m: P.append((m.group(1).upper(),rd))
    x={}
    for p,rd in P: x.setdefault(p,[rd,rd]); x[p][0]=min(x[p][0],rd); x[p][1]=max(x[p][1],rd)
    return dict(cik=c,name=j["name"],sic=j.get("sic"),tickers=j.get("tickers"),former=[f["name"] for f in j.get("formerNames",[])],pref=json.dumps(x),filings=json.dumps(F),country=(j.get("addresses",{}).get("business") or {}).get("stateOrCountry"))
f=pd.read_parquet(D+'frames.parquet'); a=f[f.tag=='Assets'].groupby('cik').val.max(); C=[int(c) for c in a.index[a>=8e7]]; print(len(C),flush=True)
with ThreadPoolExecutor(8) as ex: R=[r for r in ex.map(one,C) if r]
pd.DataFrame(R).to_parquet(D+'subs.parquet'); print('done',len(R))
