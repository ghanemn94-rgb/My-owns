"""Night book: long 10 / short 10 of the 100 most traded US stocks from the closing auction to the next opening auction.
daily(panel_dir, leg="night", ...) -> days, net daily return booked on the exit day, extras (gross exposure, weights, coefficients).

At `tsig` (15:45, because NYSE takes market-on-close orders until 15:50) every stock gets 20 known features (list in `features`): its own past overnight returns (last night, 1 night ago, 2-4, 5-20, 21-62, 63-251 nights ago),
its own past open-to-close returns (1, 2-4, 5-20, 21-62, 63-251 days ago), today's path (open->10:00, 10:00->13:00, 13:00->15:00, 15:00->now, place of the price in the day range),
beta, residual volatility, size rank, volume against normal. Returns are clipped at 10 % and measured against the mean of the universe (1000 most liquid stocks, price > 5, 60 days old).
Each feature is turned into a rank -0.5..0.5 inside that universe. One linear score = sum of rank x coefficient.
Coefficients: weighted (1/volatility) ridge regression of the beta-adjusted next overnight return on the ranks, inside the `train` most traded stocks, on ALL past days up to 5 days ago, refitted every 21 trading days.
Buy the k best, short the k worst among the `top` most traded stocks, equal weights gross/(2k), market-on-close; close everything market-on-open. No trade on half days.
leg="open": same machine on yesterday's data for the open->10:00 return (market-on-open in, market order at 10:00 out)."""
import sys,os,json
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(H,"..","..","..","lib"))
import numpy as np
from xs4 import load,trade,cost,st,years
nan=np.nan
def lag(x,k):
    z=np.full_like(x,nan); z[k:]=x[:-k]; return z
def lead(x):
    z=np.full_like(x,nan); z[:-1]=x[1:]; return z
def rmean(x,k,minp):
    a=np.where(np.isfinite(x),x,0).astype(np.float64); n=np.isfinite(x).astype(np.float64); A=np.cumsum(a,0); M=np.cumsum(n,0); A[k:]-=A[:-k].copy(); M[k:]-=M[:-k].copy()
    return np.where(M>=minp,A/np.maximum(M,1),nan).astype(np.float32)
def rstd(x,k,minp): return np.sqrt(np.maximum(rmean(x*x,k,minp)-rmean(x,k,minp)**2,0))
def rank(x,U):
    y=np.where(U&np.isfinite(x),x,np.inf); o=np.argsort(y,1,kind="stable"); r=np.empty(y.shape,np.int32); np.put_along_axis(r,o,np.broadcast_to(np.arange(y.shape[1],dtype=np.int32),y.shape),1)
    n=(y<np.inf).sum(1)[:,None]; return np.where((y<np.inf)&(n>20),r/np.maximum(n-1,1)-.5,0).astype(np.float32)     # missing -> neutral 0
def umean(x,U): n=U&np.isfinite(x); return (np.where(n,x,0).sum(1)/np.maximum(n.sum(1),1))[:,None].astype(np.float32)
clip=lambda x,c=.1:np.clip(np.where(np.abs(x)>1,nan,x),-c,c)
span=lambda x,j,k:rmean(lag(x,j),k-j,max(1,int((k-j)*.4)))      # mean of the values j..k-1 days ago
def repair(P):
    """the panel misses a few reverse splits (GE 2021-08-02, 1 for 8): open / previous close above 2.5 and within 6 % of a usual split ratio -> split"""
    import copy
    with np.errstate(all="ignore"): r=P.o/P.pc
    f=np.ones_like(r)
    for q in (3,4,5,6,7,8,10,12,15,20,25,30,40,50,75,100): f=np.where((r>2.5)&(np.abs(np.log(np.where(r>0,r,1)/q))<.06),q,f)
    if (f!=1).any(): P=copy.copy(P); P.f=(P.f*f).astype(np.float32); P.pc=(P.pc*f).astype(np.float32); P.on=P.o/P.pc-1; P.cc=P.c/P.pc-1
    return P
def features(P,k,leg,tsig=945):
    G=lambda a:np.asarray(a[:,k]); S=lambda a,t:np.asarray(a[:,:,P.ix(t)])[:,k]
    on,id_,cc,o,c,f=[G(x) for x in(P.on,P.id,P.cc,P.o,P.c,P.f)]; rk=P.rk[:,k].astype(np.float32); on=np.where((on>2)|(cc>2),nan,on)
    vol=lag(rstd(np.clip(cc,-.3,.3),63,30),1); U=P.uni(1000)[:,k]&(vol>.004); dm=lambda x:clip(x)-umean(clip(x),U); dO,dI,dC=dm(on),dm(id_),dm(cc)
    y=clip(cc); mk=np.broadcast_to(umean(y,U),y.shape); mk=np.where(np.isfinite(y),mk,nan).astype(np.float32); a,b,ab,bb=[rmean(v,252,60) for v in(y,mk,y*mk,mk*mk)]; beta=lag((ab-a*b)/np.maximum(bb-b*b,1e-9),1)
    s,s10,s13,s15=[S(P.sig,t) for t in(tsig,600,780,900)]; hi,lo=S(P.hi,tsig),S(P.lo,tsig); adv=G(P.adv)
    with np.errstate(all="ignore"):
        F={"on0":dO,"on1":lag(dO,1),"on2_4":span(dO,2,5),"on5_20":span(dO,5,21),"on21_62":span(dO,21,63),"on63_251":span(dO,63,252),"id1":lag(dI,1),"id2_4":span(dI,2,5),"id5_20":span(dI,5,21),"id21_62":span(dI,21,63),"id63_251":span(dI,63,252),
           "p0930":s10/o-1,"p1000":s13/s10-1,"p1300":s15/s13-1,"p1500":s/s15-1,"rangepos":(s-lo)/(hi-lo),"dvshock":np.log(S(P.cdv,tsig)/adv)}
        if leg=="open":
            f30=dm(s10/o-1); F={n:lag(v,1) for n,v in F.items()}; F.update(id0=lag(dI,1),f30_5=lag(rmean(f30,5,3),1),f30_63=lag(rmean(f30,63,30),1),p1550=lag(np.clip(c/s-1,-.05,.05),1))
        F.update(beta=beta,ivol=lag(rstd(dC,63,37),1),size=-rk)
    X=np.stack([rank(v,U) for v in F.values()],-1); return X,list(F),dict(U=U,rk=rk,vol=vol,beta=beta,o=o,c=c,f=f,s=s)
def daily(panel_dir="data/xs",leg="night",gross=2.,k=10,top=100,train=100,lam=1e3,step=21,gap=5,warm=126,mintrain=250,cm=1.,late=0,borrow=.03,etf="ext_dl/nasdaqtraded.txt",coef=None,drop=(),maxprice=np.inf,exit_open=600,tsig=945,detail=False,P=None,cache=None):
    """warm: days before the first training row; mintrain: training days needed before the first trade. coef: dict name->bp or a json file with it, to use fixed coefficients instead of the walk-forward fit (for a panel too short to train on; night_coef_dev.json holds the fit on all data up to 2024-12).
    late=1: night leg bought by market order at 15:55 instead of the auction; open leg closed one snapshot later. cm: multiplies the cost paid. drop: features left out"""
    P=repair(P or load(panel_dir,etf=etf)); kk=np.nonzero(P.uni(1000).any(0))[0]
    key=(leg,tsig)
    if cache is not None and key in cache: X,names,Z=cache[key]
    else:
        X,names,Z=features(P,kk,leg,tsig)
        if cache is not None: cache[key]=(X,names,Z)
    if drop: ii=[i for i,n in enumerate(names) if n not in drop]; X=X[...,ii]; names=[names[i] for i in ii]
    U,rk,vol,o,c=Z["U"],Z["rk"],Z["vol"],Z["o"],Z["c"]; D,N,K=X.shape; f55=np.asarray(P.fil[:,:,P.ix(950)])[:,kk]; f10=np.asarray(P.fil[:,:,P.ix(600)])[:,kk]; full=np.isfinite(f55).sum(1)>=.5*np.isfinite(f10).sum(1)
    if leg=="night": fn=lead(Z["f"]); fn=np.where(np.isfinite(fn),fn,1); R=lead(o)/fn/c-1; use=full
    else: R=np.asarray(P.fil[:,:,P.ix(exit_open)])[:,kk]/o-1; use=np.ones(D,bool)
    R=np.where(np.abs(R)>1,nan,R); Y=R-np.nan_to_num(Z["beta"],nan=1.)*umean(clip(R),U); XX=np.zeros((D,K,K)); Xy=np.zeros((D,K)); ntr=0
    for d in range(warm,D):
        g=U[d]&(rk[d]<=train)&np.isfinite(Y[d])
        if not use[d] or g.sum()<50: continue
        x=X[d,g].astype(float); x-=x.mean(0); t=np.clip(Y[d,g],-.08,.08).astype(float); t-=t.mean(); w=1/np.maximum(vol[d,g],.005).astype(float); w/=w.mean(); XX[d]=(x*w[:,None]).T@x; Xy[d]=(x*w[:,None]).T@t
    W=np.zeros((D,len(P.tk)),np.float32); B=np.full((D,K),nan); coef=json.load(open(coef)) if isinstance(coef,str) else coef; b=None if coef is None else np.array([coef.get(n,0.) for n in names])/1e4; pred=np.full((D,N),nan,np.float32)
    for d in range(warm,D):
        if coef is None and d>=warm+gap+mintrain and (d-warm-gap-mintrain)%step==0: b=np.linalg.solve(XX[:d-gap].sum(0)+lam*np.eye(K),Xy[:d-gap].sum(0))      # rows up to d-gap-1: their exits are known
        if b is None or not use[d]: continue
        B[d]=b*1e4; g=np.nonzero(U[d]&(rk[d]<=top)&(Z["s"][d]<=maxprice if leg=="night" else np.isfinite(vol[d])))[0]
        if len(g)<3*k: continue
        p=X[d,g]@b; pred[d,g]=p; q=g[np.argsort(p,kind="stable")]; W[d,kk[q[-k:]]]=gross/2/k; W[d,kk[q[:k]]]=-gross/2/k
    if leg=="night":
        r,ge,i=trade(P,W,955 if late else 960,570,overnight=True,kin="mid" if late else "close",kout="moo",cm=cm,detail=detail); fee=np.r_[0,(np.abs(W)*(W<0)).sum(1)[:-1]]*borrow/252; r=r-fee; i["short"]=i["short"]-fee
    else: r,ge,i=trade(P,W,570,int(P.T[P.ix(exit_open)+late]),kin="moo",cm=cm,detail=detail)
    return P.days,r,dict(gross_exposure=ge,info=i,W=W,coef=B,names=names,pred=pred,kk=kk,P=P,Z=Z)
if __name__=="__main__":
    leg,a,b=sys.argv[1:4]; d,r,x=daily(leg=leg); m=(d>=np.datetime64(a))&(d<=np.datetime64(b)); i=x["info"]; w=np.abs(x["W"]).sum(1); w=np.r_[0,w[:-1]] if leg=="night" else w
    print(leg,st(r[m]),years(d[m],r[m]),"| gross bp per $ %.1f cost %.1f"%(1e4*i["gross"][m].sum()/w[m].sum(),1e4*i["cost"][m].sum()/w[m].sum()))
