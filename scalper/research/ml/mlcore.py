"""Pooled crypto panel dataset (features/targets) for walk-forward ML.  All features at row i use bars <= i; targets start at open of row i+1."""
import os
for k in("OMP_NUM_THREADS","NUMBA_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","POLARS_MAX_THREADS"): os.environ.setdefault(k,"1")
import sys,math,hashlib,json,numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(HERE,"..","..","lib"))
from core import *
from numba import njit
STEP=4; TOPK=80; HS=(4,8,24,72)
XF=["ret1","ret4","ret8","ret24","ret72","ret168","ret336","ret720","vol","volr24","vr1","vr4","vr24","vr168","size",
    "tbi1","tbi4","tbi24","tbi72","tbi168","fund8","fund24","fund72","fund168","dfund","hi168","lo168","hi720","lo720","tsz24","amih","beta","ivol","max168","skew168","seas","age"]
@njit(cache=True)
def _sym(o,h,l,c,qv,n,tbq,fund,rb,rows,HS,out,Y):
    T=len(c); cr=np.zeros(T+1); lp=np.zeros(T); last=np.nan; r=np.zeros(T); age=np.zeros(T)
    cq=np.zeros(T+1); ct=np.zeros(T+1); cn=np.zeros(T+1); cf=np.zeros(T+1); c2=np.zeros(T+1); ca=np.zeros(T+1); cb=np.zeros(T+1); cbb=np.zeros(T+1); a=0
    for i in range(T):
        if np.isfinite(c[i]):
            if np.isfinite(last): r[i]=math.log(c[i]/last)
            last=c[i]; a+=1
        age[i]=a; lp[i]=last; q=qv[i] if np.isfinite(qv[i]) else 0.; tb=tbq[i] if np.isfinite(tbq[i]) else 0.; nn=n[i] if np.isfinite(n[i]) else 0.; f=fund[i] if np.isfinite(fund[i]) else 0.
        cr[i+1]=cr[i]+r[i]; cq[i+1]=cq[i]+q; ct[i+1]=ct[i]+tb; cn[i+1]=cn[i]+nn; cf[i+1]=cf[i]+f; c2[i+1]=c2[i]+r[i]*r[i]; ca[i+1]=ca[i]+abs(r[i]); cb[i+1]=cb[i]+r[i]*rb[i]; cbb[i+1]=cbb[i]+rb[i]*rb[i]
    for m in range(len(rows)):
        i=rows[m]; e=i+1; x=out[m]; S=lambda C,k: C[e]-C[max(e-k,0)]
        v=math.sqrt(max(S(c2,336)/336,1e-8)); k=0
        for w in (1,4,8,24,72,168,336,720): x[k]=S(cr,w)/(v*math.sqrt(w)); k+=1
        x[k]=v; k+=1
        x[k]=math.log(max(math.sqrt(S(c2,24)/24),1e-5)/v); k+=1
        b=max(S(cq,720)/720,1.)
        for w in (1,4,24,168): x[k]=math.log(max(S(cq,w)/w,1.)/b); k+=1
        x[k]=math.log(b*24); k+=1
        for w in (1,4,24,72,168): x[k]=2*S(ct,w)/max(S(cq,w),1.)-1; k+=1
        for w in (8,24,72,168): x[k]=S(cf,w)*24/w; k+=1
        x[k]=S(cf,24)-S(cf,168)/7; k+=1
        hh=-1e30; ll=1e30; mx=-1.; s3=0.; mu=S(cr,168)/168; j0=max(i-719,0)
        for j in range(i,j0-1,-1):
            if np.isfinite(h[j]): hh=max(hh,h[j]); ll=min(ll,l[j])
            if j>i-168: mx=max(mx,r[j]); s3+=(r[j]-mu)**3
            if j==max(i-167,j0): x[k]=math.log(lp[i]/hh)/v; x[k+1]=math.log(lp[i]/ll)/v
        x[k+2]=math.log(lp[i]/hh)/v; x[k+3]=math.log(lp[i]/ll)/v; k+=4
        x[k]=math.log(max(S(cq,24),1.)/max(S(cn,24),1.)/max(S(cq,720)/max(S(cn,720),1.),1e-9)); k+=1
        x[k]=math.log(max(S(ca,168),1e-9)/max(S(cq,168),1.)); k+=1
        be=S(cb,720)/max(S(cbb,720),1e-9); x[k]=be; k+=1
        x[k]=math.sqrt(max(S(c2,720)-be*be*S(cbb,720),1e-9)/720); k+=1
        x[k]=mx/v; k+=1
        s2=max(S(c2,168)/168-mu*mu,1e-9); x[k]=s3/168/s2**1.5; k+=1
        se=0.
        for d in range(1,15):                      # same next-4h clock window on the previous 14 days (bars i+1-24d .. i+4-24d, all <= i)
            z=e-24*d
            if z>=0: se+=cr[z+4]-cr[z]
        x[k]=se/14/(v*2); k+=1
        x[k]=math.log(age[i]/24+1); k+=1
        for q in range(len(HS)):
            H=HS[q]; 
            if e+H>=T or not np.isfinite(o[e]): Y[m,q]=np.nan; continue
            px=o[e+H] if np.isfinite(o[e+H]) else lp[e+H-1]
            Y[m,q]=px/o[e]-1-(cf[e+H]-cf[e])
def key(root):
    d=os.path.abspath(os.path.join(root,"panel","1h")); s=os.stat(d+"/c.npy"); return hashlib.md5(f"{d}|{s.st_size}|{s.st_mtime_ns}|{open(d+'/meta.json').read()}|{TOPK}|{STEP}|{open(__file__).read()}".encode()).hexdigest()[:16]
def build(root,cache=True,verbose=False):
    """long table: ti(row index in 1h panel), sj(symbol col), X raw features [M,F], Y raw forward returns after funding [M,H]"""
    f=os.path.join(HERE,"cache",f"ds_{key(root)}.npz"); p=Panel("1h",root=os.path.join(root,"panel"))
    if cache and os.path.exists(f):
        z=np.load(f); return p,{k:z[k] for k in z.files}
    mask,v=universe(p,TOPK,exclude=STABLE); del v; T=len(p.t); hr=(p.t//3600000)%24; rows=np.nonzero((hr%STEP==STEP-1)&(np.arange(T)>=720+24*2))[0]
    sub=mask[rows]; del mask; ii,jj=np.nonzero(sub); M=len(ii); X=np.empty((M,len(XF)),np.float32); Y=np.empty((M,len(HS)),np.float32)
    cb=np.asarray(p.c[:,p.ix["BTCUSDT"]],np.float64); rb=np.zeros(T); lb=np.log(cb); rb[1:]=np.nan_to_num(lb[1:]-lb[:-1])
    A={k:np.asarray(getattr(p,k)).T.copy() for k in("o","h","l","c","qv","n","tbq","fund")}
    for j in np.unique(jj):
        k=np.nonzero(jj==j)[0]; x=np.empty((len(k),len(XF))); y=np.empty((len(k),len(HS)))
        _sym(*[A[a][j].astype(np.float64) for a in("o","h","l","c","qv","n","tbq","fund")],rb,rows[ii[k]].astype(np.int64),np.array(HS),x,y); X[k]=x; Y[k]=y
    D=dict(ti=rows[ii].astype(np.int32),sj=jj.astype(np.int32),X=X,Y=Y)
    if cache: np.savez(f,**D)
    return p,D
def groups(ti):
    u,s=np.unique(ti,return_index=True); return u,np.r_[s,len(ti)]
@njit(cache=True)
def xrank(X,s):
    """cross-sectional ranks in [-.5,.5] per timestamp group"""
    R=np.zeros(X.shape,np.float32)
    for g in range(len(s)-1):
        a,b=s[g],s[g+1]; n=b-a
        if n<2: continue
        for f in range(X.shape[1]):
            o=np.argsort(X[a:b,f])
            for r in range(n): R[a+o[r],f]=r/(n-1)-.5
    return R
@njit(cache=True)
def demean(y,s,clip):
    z=np.empty_like(y)
    for g in range(len(s)-1):
        a,b=s[g],s[g+1]; m=0.; n=0
        for i in range(a,b):
            if np.isfinite(y[i]): m+=min(max(y[i],-clip),clip); n+=1
        m=m/max(n,1)
        for i in range(a,b): z[i]=min(max(y[i],-clip),clip)-m if np.isfinite(y[i]) else np.nan
    return z
