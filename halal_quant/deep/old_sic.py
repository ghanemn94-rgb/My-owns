import requests, sys, time, json, os
from concurrent.futures import ThreadPoolExecutor
S='/tmp/claude-0/s/634671056335/scratchpad/old'; o=f'{S}/sic.jsonl'; done={json.loads(l)['cik'] for l in open(o)} if os.path.exists(o) else set(); need=[int(x) for x in open(f'{S}/need.txt') if int(x) not in done]; ses=requests.Session(); f=open(o,'a')
def g(c):
    for k in range(4):
        try:
            r=ses.get(f'https://data.sec.gov/submissions/CIK{c:010d}.json',headers={'User-Agent':'research client','Accept-Encoding':'gzip'},timeout=30)
            if r.status_code==200: j=r.json(); return dict(cik=c,sic=j.get('sic'),name=j.get('name'),st=j.get('stateOfIncorporation'),tick=j.get('tickers'))
            if r.status_code==404: return dict(cik=c,sic=None,name=None)
        except Exception as e: pass
        time.sleep(3*(k+1))
    return None
t=time.time(); n=0
for i in range(0,len(need),8):
    t0=time.time()
    with ThreadPoolExecutor(8) as ex: R=list(ex.map(g,need[i:i+8]))
    for r in R:
        if r: f.write(json.dumps(r)+'\n'); n+=1
    f.flush(); time.sleep(max(0,1.05-(time.time()-t0)))
    if i%800==0: print(i,len(need),n,round(time.time()-t),flush=True)
print('done',n,len(need))
