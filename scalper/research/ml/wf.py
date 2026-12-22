"""walk-forward training + event-level simulator"""
from mlcore import *
import lightgbm as lgb
DAY=86400000
def state_feats(p,D,u,s):
    """market state per timestamp (same for every name): BTC trend/vol, ETH-BTC, universe mean/dispersion/funding, clock"""
    X=D["X"]; f=lambda k:X[:,XF.index(k)].astype(np.float64); n=np.diff(s); mean=lambda a:np.add.reduceat(np.nan_to_num(a),s[:-1])/n
    c=np.asarray(p.c[:,p.ix["BTCUSDT"]],np.float64); l=np.log(c); e=np.log(np.asarray(p.c[:,p.ix["ETHUSDT"]],np.float64)); r=np.r_[0,np.nan_to_num(np.diff(l))]; C2=np.r_[0,np.cumsum(r*r)]
    lag=lambda a,k: a[u]-a[np.maximum(u-k,0)]; v=np.sqrt((C2[u+1]-C2[np.maximum(u+1-336,0)])/336); v1=np.sqrt((C2[u+1]-C2[np.maximum(u+1-24,0)])/24)
    vol=f("vol"); q=np.log(np.maximum(np.asarray(roll_sum(p.qv[:,[p.ix["BTCUSDT"],p.ix["ETHUSDT"]]],24).sum(1)),1)); q30=np.log(np.maximum(roll_sum(p.qv[:,[p.ix["BTCUSDT"],p.ix["ETHUSDT"]]],720).sum(1)/30,1))
    tb=roll_sum(p.tbq[:,p.ix["BTCUSDT"]][:,None],24)[:,0]/np.maximum(roll_sum(p.qv[:,p.ix["BTCUSDT"]][:,None],24)[:,0],1)*2-1
    fb=roll_sum(p.fund[:,p.ix["BTCUSDT"]][:,None],72)[:,0]/3
    r24=f("ret24"); m24=mean(r24); hr=((p.t[u]//3600000+1)%24); dow=((p.t[u]//DAY+3)%7)
    S=np.stack([lag(l,4)/(v*2),lag(l,24)/(v*24**.5),lag(l,168)/(v*168**.5),lag(l,720)/(v*720**.5),v,np.log(np.maximum(v1,1e-6)/v),(lag(e,24)-lag(l,24))/(v*24**.5),(lag(e,168)-lag(l,168))/(v*168**.5),m24,np.sqrt(np.maximum(mean(r24**2)-m24**2,0)),mean(f("ret168")),mean((f("ret168")>0)*1.),mean(f("fund24")),mean(f("fund168")),mean(vol),mean(f("volr24")),q[u]-q30[u],tb[u],fb[u],mean(f("hi168")),hr,dow],1).astype(np.float32)
    return np.nan_to_num(S)
SF=["b4","b24","b168","b720","bvol","bvolr","e24","e168","m24","disp","m168","breadth","mf24","mf168","mvol","mvolr","bvr","btb","bfund","mhi","hour","dow"]
LP=dict(objective="regression",learning_rate=.03,num_leaves=15,min_data_in_leaf=3000,feature_fraction=.5,bagging_fraction=.5,bagging_freq=1,lambda_l2=10.,max_bin=63,num_threads=1,verbose=-1,deterministic=True,force_row_wise=True)
NT=300; RETRAIN=91; MINTRAIN=365; EMB=48; HL=365.; RIDGE=.01
def folds(t,start_ms=None):
    """prediction blocks: first starts MINTRAIN days after first sample; each RETRAIN days"""
    a=(t[0]+DAY-1)//DAY*DAY+MINTRAIN*DAY; b=[]
    while a<=t[-1]: b.append((a,a+RETRAIN*DAY)); a+=RETRAIN*DAY
    return b
def ridge_fit(A,y,w,lam=RIDGE):
    w=w/w.sum(); mx=(A*w[:,None]).sum(0); my=(y*w).sum(); G=np.zeros((A.shape[1],)*2); b=np.zeros(A.shape[1])
    for i in range(0,len(A),100000): 
        q=A[i:i+100000].astype(np.float64)-mx; ww=w[i:i+100000,None]; G+=q.T@(q*ww); b+=(q*ww).T@(y[i:i+100000]-my)
    c=np.linalg.solve(G+lam*np.eye(len(b)),b); return c,my-mx@c
def wf_predict(t,ti,A_r,A_l,y,H,n_of,models=("ridge","lgb"),log=None,seed=0,sub=None):
    """t: ms per 1h panel row. ti row per sample. returns dict model->pred (nan where no prediction). training rows must have fully realised targets EMB hours before the block"""
    tt=t[ti]; P={m:np.full(len(ti),np.nan,np.float32) for m in models}; imp=0
    w0=1./n_of
    for a,b in folds(tt):
        tr=np.nonzero((tt+(1+H+1+EMB)*3600000<=a)&np.isfinite(y))[0]; te=np.nonzero((tt>=a-3600000)&(tt<b-3600000))[0]   # sample row at hour 23 decides at 00:00
        if len(te)==0: continue
        w=(w0[tr]*.5**((a-tt[tr])/DAY/HL)).astype(np.float64)
        if "ridge" in P: c,i0=ridge_fit(A_r[tr],y[tr],w); P["ridge"][te]=A_r[te]@c+i0
        if "lgb" in P:
            m=lgb.train(dict(LP,seed=seed),lgb.Dataset(A_l[tr],y[tr],weight=w/w.mean(),free_raw_data=True),NT); P["lgb"][te]=m.predict(A_l[te],num_threads=1); imp=imp+m.feature_importance("gain")
        if log: print(log,np.datetime64(int(a),"ms").astype("datetime64[D]"),"train",len(tr),"test",len(te),flush=True)
    return P,imp
@njit(cache=True)
def sim(o,c,fund,slip,rows,G,lo,hi,band,fee,cm,delay):
    """targets at sampled row rows[k] (known at close) -> trade at open of rows[k]+1+delay. lo/hi [K,N]: no-trade interval; w clipped into [lo-band,hi+band].. plain target: lo=hi.
    returns hourly gross,cost,fund,turn,lev,expo,ntrades and per-symbol pnl"""
    T,N=o.shape; w=np.zeros(N); out=np.zeros((T,7)); sp=np.zeros(N); k=0; K=len(rows)
    for i in range(T):
        while k<K and rows[k]+1+delay<i: k+=1
        reb=k<K and rows[k]+1+delay==i; cost=0.; tu=0.; nt=0
        for j in range(N):
            if not np.isfinite(o[i,j]):
                if w[j]!=0: q=abs(w[j]); cost+=q*(fee+slip[i-1,j])*cm/1e4; tu+=q; sp[j]-=q*(fee+slip[i-1,j])*cm/1e4; w[j]=0; nt+=1
                continue
            if reb:
                a,b=lo[k,j],hi[k,j]; x=w[j]
                if a==b and band>0: y=a if (abs(x-a)>band or (a==0 and x!=0)) else x
                else: y=min(max(x,a),b)
                if y!=x: d=abs(y-x); z=d*(fee+slip[i-1,j])*cm/1e4; cost+=z; tu+=d; sp[j]-=z; w[j]=y; nt+=1
        g=0.; f=0.; L=0.; E=0.
        for j in range(N):
            if w[j]!=0:
                L+=abs(w[j]); E+=w[j]; nx=o[i+1,j] if i+1<T and np.isfinite(o[i+1,j]) else c[i,j]; r=nx/o[i,j]-1; r=r if np.isfinite(r) else 0.
                g+=w[j]*r; f+=w[j]*fund[i,j]; sp[j]+=w[j]*(r-fund[i,j]); w[j]*=1+r
        for j in range(N): w[j]/=(1+g)
        out[i,0]=g; out[i,1]=cost; out[i,2]=f; out[i,3]=tu; out[i,4]=L; out[i,5]=E; out[i,6]=nt
    return out,sp
class Sim:
    def __init__(s,p):
        s.p=p; s.o=np.array(p.o); s.c=np.array(p.c); s.f=np.nan_to_num(np.array(p.fund)); q=np.array(p.qv); C=np.zeros(q.shape[1]); W=168; s.slip=np.empty_like(q)
        q=np.nan_to_num(q)
        for i in range(len(q)):
            C+=q[i]; 
            if i>=W: C-=q[i-W]
            s.slip[i]=slip_bps(C/7)
        s.N=q.shape[1]; s.t=p.t
    def run(s,rows,lo,hi=None,band=0.,fee=5.,cm=1.,delay=0):
        x,sp=sim(s.o,s.c,s.f,s.slip,rows.astype(np.int64),1.,lo,lo if hi is None else hi,band,fee,cm,delay)
        return dict(net=x[:,0]-x[:,1]-x[:,2],gross=x[:,0],cost=x[:,1],fund=x[:,2],turn=x[:,3],lev=x[:,4],expo=x[:,5],nt=x[:,6],t=s.t,sp=sp)
def dense(ti,sj,v,u,N,fill=0.):
    W=np.full((len(u),N),fill,np.float32); W[np.searchsorted(u,ti),sj]=v; return W
def rank_target(score,vol,ti,sj,u,s,N,minn=20,power=1.):
    """rank score -> inverse-vol, dollar neutral .5/.5"""
    r=xrank(np.nan_to_num(score)[:,None].astype(np.float32),s)[:,0]; r=np.sign(r)*np.abs(r)**power; x=np.where(np.isfinite(score),r/vol,0.); n=np.diff(s); g=np.repeat(np.arange(len(u)),n)
    P=np.bincount(g,np.maximum(x,0),len(u)); Q=np.bincount(g,np.maximum(-x,0),len(u)); w=.5*np.maximum(x,0)/np.maximum(P,1e-12)[g]-.5*np.maximum(-x,0)/np.maximum(Q,1e-12)[g]
    w[(n<minn)[g]]=0; return dense(ti,sj,w,u,N)
def stag(W,S):
    k=max(1,S//STEP); C=np.cumsum(W,0,dtype=np.float64); R=C.copy(); R[k:]=C[k:]-C[:-k]; return (R/k).astype(np.float32)
def rep(name,r,t0,split,quiet=False,tr=1):
    u,dr=daily(r["t"],r["net"]); k=u>=t0//DAY; u,dr=u[k],dr[k]; m=r["t"]>=t0; h=24
    a=dr[u<split//DAY]; b=dr[u>=split//DAY]; sr=lambda x:x.mean()/x.std()*365**.5 if len(x)>5 and x.std()>0 else np.nan; st=stats(dr,365,tr); y=(u.astype("datetime64[D]")).astype("datetime64[Y]").astype(int)+1970
    tu=r["turn"][m].mean()*h; gr=(r["gross"][m]-r["fund"][m]).mean()*h
    if not quiet: print(f"{name:34s} D {100*a.mean():6.3f}%/{sr(a):5.2f} C {100*b.mean():6.3f}%/{sr(b):5.2f} | all {100*dr.mean():.3f}% SR {sr(dr):.2f} DD {st['maxdd_pct']:.0f} | lev {r['lev'][m].mean():.2f} to/d {tu:.2f} edge/turn {1e4*gr/max(tu,1e-9):.1f}bp cost {1e4*r['cost'][m].mean()*h/max(tu,1e-9):.1f}bp | "+" ".join(f"{q%100}:{sr(dr[y==q]):.2f}" for q in np.unique(y)),flush=True)
    return u,dr
