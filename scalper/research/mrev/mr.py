"""mean-reversion toolkit: data access, numba simulators, portfolio aggregation."""
import os,sys,json
for k in("OMP_NUM_THREADS","POLARS_MAX_THREADS","NUMBA_NUM_THREADS","OPENBLAS_NUM_THREADS"): os.environ.setdefault(k,"1")
import numpy as np, numba as nb
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE+"/../../lib")
from core import STABLE,stats,slip_bps
CACHE=HERE+"/cache"; STEP=300000
EXCL=set(STABLE)|{"USDCUSDT","EURUSDT","PAXGUSDT","XAUTUSDT","XAUUSDT","XAGUSDT"}
ms=lambda s:int(np.datetime64(s,"ms").astype(np.int64))
SPLIT=ms("2023-07-01")
class Store:
    def __init__(s,cache=CACHE):
        s.dir=cache; m=json.load(open(cache+"/_meta.json")); s.syms=[x for x in m["syms"] if x not in EXCL and not x.endswith("SETTLED")]; s.all=m["syms"]; s.meta=m["meta"]; s.d0=m["d0"]
        s.dv=np.load(cache+"/_dv30.npy"); s.age=np.load(cache+"/_age.npy"); jj=[m["syms"].index(x) for x in s.syms]; s.dv=s.dv[:,jj]; s.age=s.age[:,jj]
        r=np.argsort(np.argsort(-s.dv,1),1).astype(np.int32)+1; s.rank=np.where(s.dv>0,r,9999)
    def get(s,x,mmap=False):
        A=np.load(f"{s.dir}/{x}.npy",mmap_mode="r" if mmap else None); return s.meta[x]["t0"],A
    def perbar(s,x,M):
        """expand daily matrix to the bars of symbol x"""
        j=s.syms.index(x); m=s.meta[x]; d=(m["t0"]+np.arange(m["n"])*STEP)//86400000-s.d0; return M[d,j]
@nb.njit(cache=True)
def rmean(x,w):
    """trailing mean over w bars incl. current, nan-safe"""
    n=len(x); r=np.full(n,np.nan); s=0.0; k=0
    for i in range(n):
        if np.isfinite(x[i]): s+=x[i]; k+=1
        if i>=w and np.isfinite(x[i-w]): s-=x[i-w]; k-=1
        if k>=w*0.8 and i>=w-1: r[i]=s/k
    return r
def lagr(c,k):
    r=np.full(len(c),np.nan); r[k:]=c[k:]/c[:-k]-1; return r
@nb.njit(cache=True)
def wick_sim(o,h,l,c,qv,ref,dist,elig,slip,cf,side,lag,thru,tp,hold,stop,cool,stopadd,out):
    """resting limit at ref[i]*(1-side*dist[i]) live only during bar i+lag. returns number of trades. out cols:
    0 entrybar 1 exitbar 2 entry 3 exit 4 gross 5 cost 6 fund 7 reason(1tp 2stop 3time 4gap/end 5 stop in fill bar) 8 dist 9 mae 10 fillbar qv 11 c[fillbar]/entry-1 (side adj)"""
    n=len(c); i=0; m=0; mf=2e-4; tf=5e-4
    while i<n-lag-1:
        j=i+lag
        if not(elig[i] and np.isfinite(ref[i]) and np.isfinite(dist[i]) and np.isfinite(o[j]) and qv[j]>0): i+=1; continue
        L=ref[i]*(1-side*dist[i])
        ext=l[j] if side>0 else h[j]
        if side*(L-ext)/L<thru: i+=1; continue
        # filled (at L even if the bar opened beyond L -> conservative)
        T=L+tp*(ref[i]-L); S=L*(1-side*stop*dist[i]) if stop>0 else (0.0 if side>0 else 1e18)
        px=np.nan; why=0; x=j; mae=side*(ext/L-1); last=c[j]
        if side*(S-ext)>=0: px=S; why=5
        k=j
        while why==0:
            k+=1
            if k>=n: px=last; why=4; x=n-1; break
            if not np.isfinite(o[k]): px=last; why=4; x=k-1; break
            if qv[k]<=0: last=c[k]; continue
            x=k
            if k-j>=hold: px=o[k]; why=3; break
            e=l[k] if side>0 else h[k]; f=h[k] if side>0 else l[k]
            mae=min(mae,side*(e/L-1))
            if side*(S-o[k])>=0: px=o[k]; why=2; break
            if side*(S-e)>=0: px=S; why=2; break
            if side*(f-T)/T>=thru: px=T; why=1; break
            last=c[k]
        g=side*(px/L-1); cost=mf
        if why==1: cost+=mf*px/L
        else:
            sl=slip[i]
            if why==2 or why==5: sl=sl*2+stopadd*(h[x]-l[x])/c[x]
            if why==4: sl=sl*3
            cost+=(tf+sl)*px/L
        fu=side*(cf[x-1]-cf[j-1]) if x>j else 0.0
        out[m,0]=j; out[m,1]=x; out[m,2]=L; out[m,3]=px; out[m,4]=g; out[m,5]=cost; out[m,6]=fu; out[m,7]=why; out[m,8]=dist[i]; out[m,9]=mae; out[m,10]=qv[j]; out[m,11]=side*(c[j]/L-1); m+=1
        if m>=len(out): break
        i=x+cool
    return m
@nb.njit(cache=True)
def mkt_sim(o,h,l,c,qv,sig,slip,cf,tpd,sld,hold,lag,thru,entry_mode,entoff,stopadd,out):
    """signal sig[i] in {-1,0,1} (closed bar i). entry_mode 0: market at open i+lag. 1: limit at c[i]*(1-side*entoff) live during bar i+lag only.
    exits: tp limit at entry*(1+side*tpd[i]) (nan/inf = none), stop at entry*(1-side*sld[i]), exit on opposite/flat handled by hold only."""
    n=len(c); i=0; m=0; mf=2e-4; tf=5e-4
    while i<n-lag-1:
        s=sig[i]; j=i+lag
        if s==0 or not np.isfinite(o[j]) or qv[j]<=0: i+=1; continue
        if entry_mode==0: E=o[j]; ec=tf+slip[i]
        else:
            E=c[i]*(1-s*entoff); ext=l[j] if s>0 else h[j]
            if s*(E-ext)/E<thru: i+=1; continue
            ec=mf
        T=E*(1+s*tpd[i]); S=E*(1-s*sld[i]); px=np.nan; why=0; x=j; last=c[j]; k=j-1 if entry_mode==0 else j
        if entry_mode==1:
            ext=l[j] if s>0 else h[j]
            if s*(S-ext)>=0: px=S; why=5
        while why==0:
            k+=1
            if k>=n: px=last; why=4; x=n-1; break
            if not np.isfinite(o[k]): px=last; why=4; x=k-1; break
            if qv[k]<=0: last=c[k]; continue
            x=k
            if k-j>=hold: px=o[k]; why=3; break
            e=l[k] if s>0 else h[k]; f=h[k] if s>0 else l[k]
            if s*(S-o[k])>=0: px=o[k]; why=2; break
            if s*(S-e)>=0: px=S; why=2; break
            if s*(f-T)/T>=thru: px=T; why=1; break
            last=c[k]
        g=s*(px/E-1); cost=ec
        if why==1: cost+=mf*px/E
        else:
            sl=slip[i]
            if why==2 or why==5: sl=sl*2+stopadd*(h[x]-l[x])/c[x]
            if why==4: sl=sl*3
            cost+=(tf+sl)*px/E
        fu=s*(cf[x-1]-cf[j-1]) if x>j and j>0 else 0.0
        out[m,0]=j; out[m,1]=x; out[m,2]=E; out[m,3]=px; out[m,4]=g; out[m,5]=cost; out[m,6]=fu; out[m,7]=why; out[m,8]=s; out[m,9]=0; out[m,10]=qv[j]; out[m,11]=s*(c[j]/E-1); m+=1
        if m>=len(out): break
        i=x
    return m
@nb.njit(cache=True)
def accept(eb,xb,w,cap,maxper):
    """events sorted by entry bar then ADVERSE order (worst first). returns bool accepted given gross cap (in units of equity)."""
    n=len(eb); a=np.zeros(n,np.bool_); openx=np.full(4096,-1,np.int64); cnt=0; gross=0.0
    for q in range(n):
        # release positions which exited in a bar strictly before this entry bar
        k=0
        while k<cnt:
            if openx[k]<eb[q]: openx[k]=openx[cnt-1]; cnt-=1
            else: k+=1
        if (cnt+1)*w<=cap+1e-9: a[q]=True; openx[cnt]=xb[q]; cnt+=1
    return a
