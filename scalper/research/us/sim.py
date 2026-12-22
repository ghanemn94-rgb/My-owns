"""share-based two-sleeve simulator with real inverse ETFs, per-share commissions, spreads, delays, settlement rules"""
import sys,json,os,numpy as np
sys.path[:0]=["lib","work/usfinal"]
from engine import mompos,F
from us1 import prep
from core import stats
H=np.datetime64("2025-01-01"); PAIR={"TQQQ":"SQQQ","SOXL":"SOXS"}; K=13
Z=np.load("work/v_exec/cache.npz"); DAY=Z["d"]; YR=DAY.astype("datetime64[Y]").astype(int)+1970; SP=json.load(open("work/v_exec/spread.json"))
def filled(t):
    M={k:Z[f"{t}_{k}"][:,:390].copy() for k in"ohlcv"}; last=np.array([np.nonzero(np.isfinite(r))[0][-1] for r in M["c"]]); M["v"]=np.nan_to_num(M["v"]); c=M["c"]
    for i in np.nonzero(np.isnan(c[:,0]))[0]:
        f=np.nonzero(np.isfinite(c[i]))[0][0]; c[i,0]=M["o"][i,f]          # leading gap: first real open
    for j in range(1,390): g=np.isnan(c[:,j]); c[g,j]=c[g,j-1]
    for k in"ohl": g=np.isnan(M[k]); M[k][g]=c[g]
    M["last"]=last; M["d"]=DAY; return M
def half_days():
    v=Z["TQQQ_v"][:,:390]; a=np.nansum(v[:,215:385],1)/np.nansum(v[:,:205],1); return a<.08
HALF=half_days()
class S:
    """sleeve inputs. nofix=True -> exactly the engine's signals (half days traded to 15:59 on after-hours prints)"""
    def __init__(s,t,fixhalf=False,look=14):
        s.t=t; s.inv=PAIR[t]; M=filled(t); 
        if fixhalf:
            for i in np.nonzero(HALF)[0]:
                for k in"ohlc": M[k][i,210:]=M["c"][i,209]
                M["v"][i,210:]=0; M["last"][i]=209
        s.M=M; pc,sp=prep(M); s.P=mompos(M["o"],M["h"],M["l"],M["c"],M["v"],M["last"],pc,sp,look,1.0,30,K)
        s.cm=np.where(HALF&fixhalf,209,389)                    # last tradable minute
        if fixhalf: s.P[HALF,7:]=0
        cl=M["c"][:,-1]; j=np.r_[1,M["o"][1:,0]/cl[:-1]]
        for i in np.nonzero((j>1.6)|(j<.62))[0]: j[i]/=F[np.argmin(np.abs(np.log(F/j[i])))]
        s.on=j-1; s.cl=cl; D=len(cl); a=np.arange(D)
        k=np.where(HALF&fixhalf,199,np.minimum(M["last"],379)); hi=np.array([M["h"][i,:k[i]+1].max() for i in a]); lo=np.array([M["l"][i,:k[i]+1].min() for i in a]); s.ibs=(M["c"][a,k]-lo)/np.maximum(hi-lo,1e-9)
        s.I=filled(s.inv); s.bh=(1+s.on)*cl/M["o"][:,0]-1
        # raw next-available opens (NaN if no trade) for realistic fills
        s.raw={x:Z[f"{x}_o"][:,:390] for x in(t,s.inv)}; s.auc={x:Z[f"{x}_o"][:,390] for x in(t,s.inv)}
    def fill(s,x,d,m,stale):
        """price of a market order sent at minute m of day d. stale=True copies the engine (last close if no bar)"""
        M=s.M if x==s.t else s.I; m=min(m,s.cm[d])
        if stale: return M["o"][d,m]
        r=s.raw[x][d]
        for q in range(m,s.cm[d]+1):
            if np.isfinite(r[q]): return r[q]
        return M["c"][d,s.cm[d]]
def comm(sh,px,br):
    if br is None: return 0.
    rate,mn,cap,vat=br[:4]; return min(max(mn,rate*sh),cap*sh*px)*(1+vat)
LOW=(.0035,.35,.01,0.); ABY=(.015,1.89,.05,0.); ABY1=(.0075,.945,.05,0.); ABYV=(.015,1.89,.05,.15); LOWX=(.0065,.35,.01,0.)
def hs(x,d,px,mode,mult=1.,tod=0):
    """half spread as a fraction of price"""
    if mode=="none": return 0.
    if isinstance(mode,float): return mode
    e=SP[f"{x}_{YR[d]}"]; f=e["open5"]/e["oc2"] if tod==1 else e["m10"]/e["oc2"] if tod==2 else 1.; return mult*max(.005/px, .5e-4*(e["ocroll"]+e["oc2"])/2*max(f,1))
def sim(s,A=25000.,br=None,sp="none",flat=0.,inv=True,short=True,long_=True,delay=0,stale=True,close="last",dipx="close",dip=True,mom=True,cash=False,whole=True,th=.3,smult=1.,maxrt=99,firstk=1,A_path=None,dipe="close",strict=False):
    """returns dict: ret (per day / account A, sleeve = A/2 notional -> sleeve return on A/2), cost parts, orders, gfv.  All P&L divided by A/2 = sleeve equity.
    inv: shorts by buying inverse ETF; else short the ETF itself.  close: last|m1559|auction"""
    D=len(DAY); ret=np.zeros(D); cst=np.zeros(D); spc=np.zeros(D); orders=np.zeros(D); gfv=np.zeros(D); turn=np.zeros(D); N0=A/2; pos=0; sh=0.; mark=0.; g=(s.ibs<th)&dip; T=s.t; V=s.inv if inv else s.t
    def trade(d,x,q,px,free=False,tod=0):       # q shares at reference px -> cost in $
        c=comm(q,px,br); h=0. if free else hs(x,d,px,sp,smult,tod)*q*px+flat*q*px; cst[d]+=c; spc[d]+=h; orders[d]+=1; turn[d]+=q*px; return c+h
    for d in range(15,D):
        N=N0 if A_path is None else A_path[d]/2; pl=0.; sold=False; bought_unsettled=False; dp=pos==1
        if pos==1:
            pl+=sh*mark*s.on[d]; sh=sh*mark*(1+s.on[d])/s.M["o"][d,0]; mark=s.M["o"][d,0]
            if dipx=="open": c=trade(d,T,sh,mark,False,1); pl-=c; pos=0; sh=0; sold=True; dp=False
        if dipe=="open" and g[d-1]:
            px=s.fill(T,d,0,stale); sh=np.floor(N/px) if whole else N/px
            if sh>0: pl-=trade(d,T,sh,px,False,1); mark=px; pos=1; dp=True
        cm=s.cm[d]; rt=0
        for k in range(1,K+1):
            last_=k==K; 
            if not last_:
                m=30*k+delay
                if m>=cm: continue
                p=s.P[d,k] if mom else 0
                if k<firstk: p=0
                if p<0 and not short: p=0
                if p>0 and not long_: p=0
                w=int(np.clip(p+(1 if dp else 0),-1,1))
                if dipx!="close" and dipx!="open" and dp and m>=dipx: dp=False; w=int(np.clip(p,-1,1))
                if cash and w!=0 and w!=pos and (sold or pos!=0): w=0      # would need unsettled proceeds
                if w!=pos and w!=0 and rt>=maxrt: w=0
            else: w=1 if (g[d] and dipe=="close") else 0
            if last_ and strict and w==1 and pos!=1 and (sold or pos==-1): w=0      # broker allows buys with settled cash only
            if w==pos: continue
            for side in(0,1):
                x=T if (pos if side==0 else w)==1 else V
                if side==0 and pos==0 or side==1 and w==0: continue
                free=False
                if last_:
                    if close=="last": px=(s.M if x==T else s.I)["c"][d,cm]
                    elif close=="m1559": px=s.fill(x,d,cm,stale)
                    else:
                        px=s.auc[x][d] if cm==389 else np.nan; free=True
                        if not np.isfinite(px): px=(s.M if x==T else s.I)["c"][d,cm]; free=False
                else: px=s.fill(x,d,m,stale)
                if side==0:                                        # close existing
                    sgn=1 if (pos==1 or inv) else -1; pl+=sgn*sh*(px-mark); pl-=trade(d,x,sh,px,free,2 if (not last_ and k==1) else 0)
                    if bought_unsettled: gfv[d]+=1
                    pos=0; sh=0.; sold=True; bought_unsettled=False
                else:
                    sh=N/px; sh=np.floor(sh) if whole else sh
                    if sh<=0: continue
                    pl-=trade(d,x,sh,px,free,2 if (not last_ and k==1) else 0); mark=px; pos=w; rt+=1; bought_unsettled=sold and not last_
        if pos!=0:                                                 # carried overnight, mark at close
            c=s.cl[d]; pl+=sh*(c-mark); mark=c
        ret[d]=pl/N
    return dict(ret=ret,comm=cst/N0,spr=spc/N0,orders=orders,gfv=gfv,turn=turn/N0)
def port(SS,**k):
    R=[sim(s,**k) for s in SS]; return {q:(R[0][q]+R[1][q])/2 if q not in("orders","gfv") else R[0][q]+R[1][q] for q in R[0]}
def two(r):
    a=DAY<H; m=np.arange(len(r))>=20; o=[]
    for q in(a&m,~a): x=r[q]; st=stats(x,252); o+=[st["mean_day_pct"],st["geo_day_pct"],st["sharpe"],st["maxdd_pct"],st["worst_day"]]
    return o
def line(nm,R,G=None):
    o=two(R["ret"]); a=(DAY<H)&(np.arange(len(DAY))>=20); c=(R["comm"]+R["spr"])*1e4; s=f"{nm:52s} DEV {o[0]:.3f}/{o[1]:.3f} SR {o[2]:.2f} DD {o[3]:.0f} | HOLD {o[5]:.3f}/{o[6]:.3f} SR {o[8]:.2f} DD {o[7+1]:.0f}" if False else f"{nm:52s} DEV {o[0]:.3f} g{o[1]:.3f} SR {o[2]:.2f} DD {o[3]:.0f} | HOLD {o[5]:.3f} g{o[6]:.3f} SR {o[7]:.2f} DD {o[8]:.0f} w{o[9]:.0f} | cost bp/d dev {c[a].mean():.1f} (com {1e4*R['comm'][a].mean():.1f}) hold {c[DAY>=H].mean():.1f} (com {1e4*R['comm'][DAY>=H].mean():.1f}) | ord/d {R['orders'][a].mean():.2f}/{R['orders'][DAY>=H].mean():.2f} turn {R['turn'][a].mean():.2f}"
    if G is not None: g=two(G["ret"]); s+=f" | cost share dev {100*(1-o[0]/g[0]):.0f}% hold {100*(1-o[5]/g[5]):.0f}%"
    print(s,flush=True); return o
