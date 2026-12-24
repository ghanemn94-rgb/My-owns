"""Engine for round 3. One clean, causal simulator for every period and every long/inverse ETF pair.
build(minute_root, daily_root, pairs, d0, d1) -> X ; synth(...) -> the same X from index ETFs before the 3x ETFs existed
unit returns per day (net of nothing):  dip_unit(X,j,k)  = long ETF from the fill at minute k+1 of day d-1 to the fill at minute k+1 of day d
                                        mom_unit(X,j,k)  = the gap-direction momentum trade of day d, net of its own costs, flat at k+1 when asked
run(X, w, ...) puts them together:  sleeve return = w[d-1]*dip + (1-w[d-1])*mom - cost of |change of w|
Fixes against m2.py: previous close known at the open, NYSE half-day calendar, one-minute delay also for the dip fill, momentum is flat before a dip is bought,
no day is switched off with later information, cost per side = max(base, half a cent / price), base doubles while the 20-day median dollar volume is below 30M."""
import numpy as np, numba as nb, polars as pl, datetime as dt, sys
sys.path[:0]=["work/imp/final","lib"]
import data as D0
BASE={"TQQQ":2e-4,"QQQ":1e-4,"SPY":1e-4,"IWM":1e-4}
SPL=np.array([1/25,1/20,1/15,1/12,1/10,1/8,1/7,1/6,1/5,1/4,1/3,.5,2/3,1,1.5,2,3,4,5,6,7,8,10,12,15,20,25])
def cal_half(day):
    o=np.zeros(len(day),bool)
    for i,x in enumerate(day.astype(object)): o[i]=(x.month==11 and x.weekday()==4 and 23<=x.day<=29) or ((x.month,x.day)==(12,24) and x.weekday()<5) or ((x.month,x.day)==(7,3) and x.weekday()<4)
    return o
def build(mroot,droot,pairs=(("TQQQ","SQQQ"),("SOXL","SOXS")),d0=None,d1=None,cut=None,alias=None,index="SPY"):
    need=sorted({t for p in pairs for t in p if t}|{index,"SPY","QQQ"})+list(alias or {}); R=D0.mats(mroot,need,d0,d1)
    for a,b in (alias or {}).items():
        if a in R: k=~np.isin(R[a]["d"],R[b]["d"]) if b in R else np.ones(len(R[a]["d"]),bool); Y={z:np.concatenate([R[b][z],R[a][z][k]]) if b in R else R[a][z] for z in("d",)+tuple("ohlcv")}; o=np.argsort(Y["d"]); R[b]={z:v[o] for z,v in Y.items()}
    day=np.intersect1d(R["SPY"]["d"],R["QQQ"]["d"])
    if cut is not None: day=day[(day>=cut[0])&(day<cut[1])]
    p=D0.ret(droot,"SPY",day); day=day[np.isfinite(p)]; n=len(day); pick=lambda t:{k:R[t][k][np.searchsorted(R[t]["d"],day)] for k in"ohlcv"}
    half=cal_half(day)|D0.halfdays(pick("QQQ"),day); last=np.where(half,209,389); a=np.arange(n); X=dict(day=day,half=half,last=last,pairs=pairs,P=[],SPY=D0.clean(pick("SPY"),half),QQQ=D0.clean(pick("QQQ"),half))
    def full(t):
        if t is None or t not in R: return None,np.zeros(n,bool)
        i=np.isin(day,R[t]["d"]); M={k:np.full((n,390),1. if k!="v" else 0.) for k in"ohlcv"}; c=D0.clean({k:R[t][k][np.searchsorted(R[t]["d"],day[i])] for k in"ohlcv"},half[i])
        for k in"ohlcv": M[k][i]=c[k]
        return M,i
    for t,iv in pairs:
        M,i=full(t); I,ii=full(iv); z=np.load(f"{droot}/{t}.npz"); q=np.searchsorted(z["d"],day); g=(q<len(z["d"]))&(z["d"][np.minimum(q,len(z["d"])-1)]==day); q=np.minimum(q,len(z["d"])-1); yc=np.where(g,z["close"][q],np.nan); ya=np.where(g,z["adj"][q],np.nan)
        C=M["c"][a,last].copy(); O=M["o"][:,0]; ok=i&g; f=np.full(n,1.); f[1:]=(C[1:]/C[:-1])/(yc[1:]/yc[:-1]); s=SPL[np.argmin(np.abs(np.log(SPL)[None]-np.log(np.nan_to_num(f,nan=1.))[:,None]),1)]; s=np.where(np.abs(np.log(np.nan_to_num(f,nan=1.)))<.18,1.,s)       # price factor of a split between d-1 and d
        lvl=np.where(ok,C/np.where(ok,yc,1),np.nan); med=np.array([np.nanmedian(lvl[max(0,x-2):x+3]) if ok[x] else np.nan for x in a]); bad=ok&(np.abs(lvl/med-1)>.01); C[bad]=(yc*med)[bad]          # minute feed ended early: official close
        dv=np.r_[1.,(ya[1:]/ya[:-1])/(yc[1:]/yc[:-1])]; dv=np.where(np.isfinite(dv)&(np.abs(dv-1)>2e-4),dv,1.)
        pc=np.r_[np.nan,C[:-1]*s[1:]]; on=np.where(ok&np.r_[False,ok[:-1]],O/pc*dv-1,0.); dvol=np.where(ok,(M["c"]*M["v"]).sum(1),np.nan); md=np.array([np.nanmedian(dvol[max(0,x-20):x]) if x and np.isfinite(dvol[max(0,x-20):x]).any() else 0. for x in a])
        X["P"].append(dict(t=t,iv=iv,L=M,I=I,ok=ok&np.r_[False,ok[:-1]],iok=ii,C=C,pc=pc,on=on,cl=np.maximum(BASE.get(t,5e-4)*np.where((md<3e7)&(t not in BASE),2,1),.005/np.maximum(O,.5)),ci=np.maximum(5e-4*np.where(md<3e7,2,1),.005/np.maximum(I["o"][:,0],.5)) if I is not None else np.full(n,1.)))
    return fin(X)
def synth(mroot,droot,d0,d1,cut,alias=None,rf=None):
    """1999-2010: 3x / -3x minute bars from QQQ and SMH"""
    Z=D0.build(mroot,droot,d0,d1,cut,False,alias,rf); day=Z["day"]; n=len(day); half=Z["half"]|cal_half(day); last=np.where(half,209,389); a=np.arange(n); X=dict(day=day,half=half,last=last,pairs=(("TQQQ","SQQQ"),("SOXL","SOXS")),P=[],SPY=Z["SPY"],QQQ=Z["QQQ"])
    for t,iv in X["pairs"]: M,I=Z[t],Z[iv]; O=M["o"][:,0]; on=Z["on"][t]; ok=Z["ok"][t]; X["P"].append(dict(t=t,iv=iv,L=M,I=I,ok=ok&np.r_[False,ok[:-1]],iok=ok,C=M["c"][a,last],pc=O/(1+on),on=on,cl=np.full(n,BASE.get(t,5e-4)),ci=np.full(n,5e-4)))
    return fin(X)
def fin(X):
    n=len(X["day"]); a=np.arange(n)
    for p in X["P"]:
        r=np.where(p["ok"],(1+p["on"])*p["C"]/p["L"]["o"][:,0]-1,np.nan); p["r"]=r; k=np.nonzero(np.isfinite(r))[0]; s=np.full(n,np.nan)
        for i in range(20,len(k)): s[k[i]]=r[k[i-20:i]].std()             # 20-day volatility known before the open of day d
        p["sig"]=s
    return X
def kk(X,k): return np.where(X["half"],k-180,k)
def price(X,M,k): return M["c"][np.arange(len(X["day"])),kk(X,k)]            # last price at decision minute k (386 = 15:57)
def fill(X,j,k): return X["P"][j]["L"]["o"][np.arange(len(X["day"])),np.minimum(kk(X,k)+2,X["last"])]          # open of the minute after the next = one full minute later
def ibs(X,M,k): m=np.arange(390)[None]<=kk(X,k)[:,None]; lo=np.where(m,M["l"],np.inf).min(1); hi=np.where(m,M["h"],-np.inf).max(1); return (price(X,M,k)-lo)/np.maximum(hi-lo,1e-9)
def ibs_etf(X,j,k): return ibs(X,X["P"][j]["L"],k)
def dip_unit(X,j,k,stop=None,every=30):
    """return of 1 unit of the long ETF from fill to fill. stop: array/number, sell when the price at a check (every `every` minutes) is below entry*(1-stop) [entry = yesterday's fill], filled one minute later. -> r, exited (bool)"""
    p=X["P"][j]; n=len(X["day"]); F=fill(X,j,k); O=p["L"]["o"][:,0]; base=np.ones(n); base[1:]=p["C"][:-1]/F[:-1]*(1+p["on"][1:]); end=base*F/O; out=np.zeros(n,bool)
    if stop is not None:
        s=np.broadcast_to(stop,(n,)); K=kk(X,k)
        for d in range(1,n):
            if not np.isfinite(s[d]): continue
            for m in range(0,K[d]-1,every):                                 # m = 0: first minute after the open
                if base[d]*p["L"]["c"][d,m]/O[d]<1-s[d]: end[d]=base[d]*p["L"]["o"][d,m+2]/O[d]; out[d]=True; break
    return np.where(p["ok"],end-1,0.),out
@nb.njit
def _mom(o,h,l,c,v,io,pc,last,flatm,ok,iok,cl,ci,look,every,mult):
    n=o.shape[0]; R=np.zeros(n); S=np.zeros(n,np.int8); mv=np.abs(c/o[:,:1]-1); E=np.zeros((n,2),np.int64)
    for d in range(look,n):
        if not ok[d]: continue
        ub=max(o[d,0],pc[d]); lb=min(o[d,0],pc[d]); g=o[d,0]-pc[d]; pos=0; done=False; pv=0.; vv=0.; ent=0.; end=flatm[d]
        for m in range(end-1):
            pv+=(h[d,m]+l[d,m]+c[d,m])/3*v[d,m]; vv+=v[d,m]
            if (m+1)%every==0:
                w=pv/vv if vv>0 else c[d,m]; s=mult*mv[d-look:d,m].mean(); U=max(ub*(1+s),w); B=min(lb*(1-s),w); x=c[d,m]
                if (pos==1 and x<U) or (pos==-1 and x>B): px=o[d,m+2] if pos==1 else io[d,m+2]; R[d]=px/ent*(1-(cl[d] if pos==1 else ci[d]))*(1-(cl[d] if pos==1 else ci[d]))-1; pos=0; E[d,1]=m+2
                if pos==0 and not done:
                    if x>U and g>0: pos=1; done=True; ent=o[d,m+2]; S[d]=1; E[d,0]=m+2
                    elif x<B and g<0 and iok[d]: pos=-1; done=True; ent=io[d,m+2]; S[d]=-1; E[d,0]=m+2
        if pos: px=o[d,end] if pos==1 else io[d,end]; cc=cl[d] if pos==1 else ci[d]; R[d]=px/ent*(1-cc)*(1-cc)-1; E[d,1]=end
    return R,S,E
def mom_unit(X,j,k=386,look=14,every=30,mult=1.):
    """-> net return of the day's momentum trade, side, (entry, exit) minute. Always flat at the dip fill minute"""
    p=X["P"][j]; M,I=p["L"],p["I"]; e=np.minimum(kk(X,k)+2,X["last"]); return _mom(M["o"],M["h"],M["l"],M["c"],M["v"],I["o"] if I is not None else M["o"],np.nan_to_num(p["pc"]),X["last"],e,p["ok"],p["iok"],p["cl"],p["ci"],look,every,mult)
def signal(X,k=386,th=.30,spy=True):
    s=ibs(X,X["SPY"],k); return np.column_stack([((ibs_etf(X,j,k)<th)|(spy&(s<th)))&X["P"][j]["ok"] for j in range(len(X["P"]))]).astype(float)
def run(X,w=None,k=386,mom=True,stop=None,every=30,cm=1.,size=None,unit=None,parts=False):
    """w[d,j] = share of sleeve j that sits in the long ETF from the fill of day d to the fill of day d+1 (default: base rule). size[d,j]: scale of everything, known at the decision of day d-1.
    -> daily net return of the portfolio (equal split over the sleeves that exist)"""
    n=len(X["day"]); J=len(X["P"]); w=signal(X,k) if w is None else w; out=np.zeros((n,J)); ex=np.zeros((n,J)); okm=np.column_stack([p["ok"] for p in X["P"]])
    for j,p in enumerate(X["P"]):
        st=stop[j] if isinstance(stop,(list,tuple)) else stop; u,x=dip_unit(X,j,k,st,every) if unit is None else unit[j]; m=mom_unit(X,j,k)[0] if mom is True else np.zeros(n) if mom is False or mom is None else mom[j]; c=p["cl"]*cm; m=m-(cm-1)*2*p["cl"]*(m!=0)
        h=np.r_[0,w[:-1,j]]*p["ok"]; drift=np.where(x,0,h*(1+u)/(1+h*u)); out[:,j]=h*u+(1-h)*m-np.where(x,h*c,0)-np.abs(np.where(p["ok"],w[:,j],0)-drift)*c; ex[:,j]=h
    if size is not None: out*=size
    ns=np.maximum(okm.sum(1),1); r=(out*okm).sum(1)/ns
    return (r,dict(sleeves=out,w=w,ok=okm,exposure=(ex*okm).sum(1)/ns)) if parts else r
def stats(d,r,name="",skip=20,show=True):
    d,r=d[skip:],r[skip:]; e=np.cumprod(1+r); pk=np.maximum.accumulate(np.r_[1,e])[1:]; q=np.sort(r); k=max(1,len(r)//100); s=dict(mean=100*r.mean(),geo=100*(e[-1]**(1/len(r))-1),sr=r.mean()/r.std()*252**.5,dd=100*(e/pk-1).min(),worst=100*q[0],cvar=100*q[:k].mean(),no1=100*q[:-k].sum()/len(r),vol=100*r.std()); s["calmar"]=((1+s["geo"]/100)**252-1)/-(s["dd"]/100)
    if show: print(f"{name:32s} mean {s['mean']:.3f} geo {s['geo']:.3f} vol {s['vol']:.2f} SR {s['sr']:.2f} DD {s['dd']:.1f} worst {s['worst']:.1f} CVaR1 {s['cvar']:.1f} calmar {s['calmar']:.2f} no1% {s['no1']:.3f}",flush=True)
    return s
def years(d,r): y=d.astype("datetime64[Y]").astype(int)+1970; return " ".join(f"{q}:{100*r[y==q].mean():.2f}" for q in np.unique(y))
