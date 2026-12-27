"""hourly candles of every allowed pair (USDT and BTC quoted, dead ones included), turned into per-day shape features at download time. Definitions = research/pick/intra2.py. No return after the day itself is computed."""
import re,sys,io,zipfile,time,pickle,numpy as np,pandas as pd,requests,concurrent.futures as cf,warnings; warnings.filterwarnings('ignore'); import os; D0=os.environ.get('BX','.')+'/'; import screen; assert hasattr(screen,'DOUBT')
Q=requests.Session(); Q.mount('https://',requests.adapters.HTTPAdapter(pool_maxsize=80,max_retries=5)); K=[k for k in pd.read_csv(D0+'keys.csv').iloc[:,0].astype(str) if screen.why(re.sub('(USDT|BTC)$','',k.split('/')[4]))=='']; bad=[]
def grid(k):
    k=k.replace('/1d/','/1h/').replace('-1d-','-1h-')
    for i in range(6):
        try:
            r=Q.get('https://data.binance.vision/'+k,timeout=60)
            if r.status_code==404: return None
            r.raise_for_status(); z=zipfile.ZipFile(io.BytesIO(r.content)); d=pd.read_csv(z.open(z.namelist()[0]),header=None,dtype=str); d=d[d[0].str.isdigit()][[0,1,2,3,4,7,8,10]].astype(float).values; break
        except Exception: time.sleep(1+i)
    else: bad.append(k); return None
    t=d[:,0]; t=np.where(t>1e14,t/1e6,t/1e3).astype('int64')//3600; dd=t//24; u=np.unique(dd); G=np.full((len(u),24,7),np.nan); G[np.searchsorted(u,dd),t%24]=d[:,1:]; return u,G
B={}
for k in [k for k in K if k.split('/')[4]=='BTCUSDT']:
    u,G=grid(k); B.update(dict(zip(u.tolist(),G[:,:,3])))
print('BTC days',len(B),flush=True)
def one(k):
    x=grid(k); s=k.split('/')[4]
    if x is None: return None
    u,M=x
    if s.endswith('BTC'): b=np.array([B.get(int(i),np.full(24,np.nan)) for i in u]); b=pd.DataFrame(b).ffill(axis=1).bfill(axis=1).values; M=M.copy(); M[:,:,:4]*=b[:,:,None]; M[:,:,4]*=b; M[:,:,6]*=b
    o,c,qv,n,tb=M[:,:,0],M[:,:,3],M[:,:,4],M[:,:,5],M[:,:,6]; hrs=np.isfinite(c).sum(1); r=np.log(c/o); r=np.where(np.isfinite(r),r,0); rv=(r**2).sum(1); f={'hours':hrs}
    f['asia']=r[:,0:8].sum(1); f['us']=r[:,13:21].sum(1); f['late6']=r[:,18:].sum(1); f['jump']=((r**2*(r>0)).sum(1)-(r**2*(r<0)).sum(1))/(rv+1e-9); f['maxhr']=r.max(1); f['acf']=(r[:,1:]*r[:,:-1]).sum(1)/(rv+1e-9)
    qv=np.nan_to_num(qv); tot=qv.sum(1)+1e-9; tb=np.nan_to_num(tb); f['conc']=qv.max(1)/tot; f['vwapgap']=np.log(c[:,23]/((qv*np.nan_to_num(c)).sum(1)/tot)); f['tb6']=tb[:,18:].sum(1)/(qv[:,18:].sum(1)+1e-9); f['tbs']=tb.sum(1)/tot
    im=tb/(qv+1e-9)-.5; sz=qv/(np.nan_to_num(n)+1e-9); big=sz>=np.quantile(sz,.75,axis=1,keepdims=True); f['xsz']=(im*big*qv).sum(1)/((big*qv).sum(1)+1e-9); w=qv[:,1:5].sum(1); f['e1']=np.where(w>0,(np.nan_to_num(c[:,1:5])*qv[:,1:5]).sum(1)/np.maximum(w,1e-9),np.nan)
    return pd.DataFrame(f).assign(pair=s,date=pd.to_datetime(u,unit='D'))
out=[]
with cf.ThreadPoolExecutor(64) as ex:
    for i,x in enumerate(ex.map(one,K)):
        if x is not None: out.append(x)
        if i%4000==0: print(i,len(K),flush=True)
A=pd.concat(out,ignore_index=True); A['pair']=A.pair.astype('category'); A.to_parquet(D0+'hf/daily.parquet'); print(A.shape,A.date.min(),A.date.max(),'failed',len(bad),bad[:5],flush=True)
