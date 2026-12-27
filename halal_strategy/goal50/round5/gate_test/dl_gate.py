"""Gate spot daily candles of every coin name (delisted too) that never had a Binance spot pair. Probe every 4th month, then fetch all months of coins that ever traded >= $0.3m a day in a probed month."""
import requests,gzip,io,re,time,sys,numpy as np,pandas as pd,concurrent.futures as cf
S=requests.Session(); S.mount('https://',requests.adapters.HTTPAdapter(pool_maxsize=100,max_retries=4)); cur=S.get('https://api.gateio.ws/api/v4/spot/currencies',timeout=60).json(); names={c['currency'] for c in cur}; pd.DataFrame([dict(sym=c['currency'],name=c.get('name',''),delisted=c['delisted'],chain=c.get('chain',''),category='|'.join(map(str,c.get('category') or [])),sec=(c.get('tokenized_security_info') or {}).get('underlying','')) for c in cur]).to_csv('nb/gate_names.csv',index=False)
b=set(pd.read_csv('keys.csv').iloc[:,0].str.split('/').str[4].str.replace('(USDT|BTC)$','',regex=True)); N=sorted(n for n in names if n not in b and not re.search(r'\d[LS]$',n) and n not in('USDT','USD')); M=[str(p).replace('-','') for p in pd.period_range('2020-08','2026-11',freq='M')]; print(len(N),len(M),flush=True)
def get(a):
    n,m=a
    for i in range(5):
        try:
            r=S.get(f'https://download.gatedata.org/spot/candlesticks_1d/{m}/{n}_USDT-{m}.csv.gz',timeout=30)
            if r.status_code==404: return a,None
            if r.status_code==200: d=np.genfromtxt(io.BytesIO(gzip.decompress(r.content)),delimiter=',',ndmin=2); return a,d[:,:6]
        except Exception: pass
        time.sleep(1+i)
    return a,'fail'
def run(J,tag):
    o={};bad=0;t=time.time()
    with cf.ThreadPoolExecutor(96) as ex:
        for i,(a,d) in enumerate(ex.map(get,J)):
            if isinstance(d,str): bad+=1
            elif d is not None and len(d): o[a]=d
            if i%10000==0: print(tag,i,len(J),len(o),bad,round(time.time()-t),flush=True)
    print(tag,'done',len(o),'failed',bad,flush=True); return o
pr=M[1::4]; O=run([(n,m) for n in N for m in pr],'probe'); vol={}
for (n,m),d in O.items(): vol[n]=max(vol.get(n,0),np.nanmedian(d[:,1]*d[:,2]))
K=sorted(n for n,v in vol.items() if v>=3e5); print('coins ever seen',len(vol),'liquid enough to fetch',len(K),flush=True)
hit={}
for (n,m) in O: hit.setdefault(n,[]).append(M.index(m))
J=[(n,M[i]) for n in K for i in range(max(0,min(hit[n])-4),min(len(M),max(hit[n])+5)) if (n,M[i]) not in O]; O2=run(J,'fill'); R=[]
for (n,m),d in {**O,**O2}.items():
    if n in set(K): x=pd.DataFrame(d,columns=['t','v','c','h','l','o']); x['sym']=n; R.append(x)
D=pd.concat(R,ignore_index=True); D['date']=pd.to_datetime(D.t,unit='s').dt.normalize(); D['qv']=D.v*(D.o+D.h+D.l+D.c)/4; D.drop(columns='t').drop_duplicates(['sym','date']).to_parquet('nb/gate.parquet'); print(D.shape,D.sym.nunique(),flush=True)
