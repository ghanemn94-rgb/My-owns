"""python yget.py list.txt outdir interval from to : raw Yahoo bars, one file per ticker. Prints only counts, never a price"""
import urllib.request,json,time,os,sys,numpy as np
from concurrent.futures import ThreadPoolExecutor
src,out,iv,a,b=sys.argv[1:6]; S=open(src).read().split(); ep=lambda s:int(np.datetime64(s,"s").astype(int))
def one(s):
    f=f"{out}/{s}.npz"
    if os.path.exists(f): return "have"
    err="?"
    for k in range(4):
        try:
            u=f"https://query2.finance.yahoo.com/v8/finance/chart/{s.replace('.','-')}?interval={iv}&period1={ep(a)}&period2={ep(b)}&includePrePost=false&events=div%2Csplit"; r=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=30))["chart"]["result"][0]; q=r["indicators"]["quote"][0]; t=np.array(r["timestamp"]); break
        except KeyError: return "empty"
        except Exception as e:
            err=repr(e)[:40]
            if "404" in err or "400" in err: return "404"
            time.sleep(3*(k+1))
    else: return err
    ev=r.get("events",{}); np.savez(f,t=t,**{k:np.array(q[k],float) for k in("open","high","low","close","volume")},div=np.array([(x["date"],x["amount"]) for x in(ev.get("dividends") or {}).values()],float).reshape(-1,2),spl=np.array([(x["date"],x["numerator"]/x["denominator"]) for x in(ev.get("splits") or {}).values()],float).reshape(-1,2)); return "ok"
with ThreadPoolExecutor(8) as ex: R=list(ex.map(one,S))
print(len(R),{k:R.count(k) for k in set(R)})
