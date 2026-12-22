"""per-symbol contiguous 5m grid cache. fields: 0o 1h 2l 3c 4qv 5n 6tbq 7cumfund(through end of bar i). meta: t0. Also daily trailing-volume matrix."""
import os,sys,glob,json
for k in("OMP_NUM_THREADS","POLARS_MAX_THREADS","NUMBA_NUM_THREADS","OPENBLAS_NUM_THREADS"): os.environ[k]="1"
import numpy as np, polars as pl
STEP=300000
def load_sym(root,s,src="um5m_dev",step=STEP):
    d=pl.read_parquet(f"{root}/{src}/{s}.parquet"); t=d["t"].to_numpy(); t0=int(t[0]); n=int((t[-1]-t0)//step+1); ix=((t-t0)//step).astype(np.int64)
    A=np.zeros((8,n),np.float32); A[:4]=np.nan
    for j,k in enumerate(("o","h","l","c","qv","n","tbq")): A[j,ix]=d[k].to_numpy().astype(np.float32)
    f=f"{root}/funding_dev/{s}.parquet"
    if os.path.exists(f):
        q=pl.read_parquet(f); ft=(q["t"].to_numpy()+30000)//60000*60000; k=(ft-1-t0)//step; ok=(k>=0)&(k<n); x=np.zeros(n); np.add.at(x,k[ok],q["fr"].to_numpy()[ok]); A[7]=np.cumsum(x)
    return t0,A
def build(root,out):
    os.makedirs(out,exist_ok=True); meta={}; dv={}
    for f in sorted(glob.glob(f"{root}/um5m_dev/*.parquet")):
        s=os.path.basename(f)[:-8]; t0,A=load_sym(root,s); np.save(f"{out}/{s}.npy",A); meta[s]=dict(t0=t0,n=A.shape[1])
        d=(t0+np.arange(A.shape[1])*STEP)//86400000; u,st=np.unique(d,return_index=True); dv[s]=(u,np.add.reduceat(A[4].astype(float),st))
    syms=list(meta); d0=min(v[0][0] for v in dv.values()); d1=max(v[0][-1] for v in dv.values()); Q=np.full((d1-d0+2,len(syms)),np.nan)
    for j,s in enumerate(syms): u,q=dv[s]; Q[u-d0,j]=q
    # trailing 30d mean volume using days < D (min 14 days of history)
    ok=np.isfinite(Q); c=np.cumsum(np.nan_to_num(Q),0); a=np.cumsum(ok,0); V=np.full(Q.shape,np.nan)
    V[1:]=c[:-1]; V[31:]-=c[:-31]; m=a.astype(float).copy(); M=np.zeros(Q.shape); M[1:]=m[:-1]; M[31:]-=m[:-31]; age=np.zeros(Q.shape); age[1:]=a[:-1]
    V=np.where((M>=14),V/np.maximum(M,1),0.0)
    np.save(out+"/_dv30.npy",V.astype(np.float32)); np.save(out+"/_age.npy",age.astype(np.float32)); json.dump(dict(syms=syms,d0=int(d0),meta=meta),open(out+"/_meta.json","w"))
if __name__=="__main__": build(sys.argv[1] if len(sys.argv)>1 else "data","work/mrev/cache"); print("cache ok")
