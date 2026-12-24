"""Improved system on 1-minute bars. One code for every period. Sleeves TQQQ/SQQQ and SOXL/SOXS, half of the money each.
options: k     decision minute for the dip (379 = 15:50, 386 = 15:57), fill fk minutes later (open), 0 = last price
         mom   None | "old" (shipped rule: both directions, may cancel a dip position) | "gap" (only on days without a dip position, only in the direction of the opening gap, one entry a day)
         trend share of idle money that follows the trend (TQQQ, close to close, E*V); the rest of the idle money is what momentum may use
         spy   a weak SPY close also switches on both sleeves
data: D = dict(day, TQQQ,SQQQ,SOXL,SOXS,QQQ,(SPY): dict of (days,390) o,h,l,c,v, o = next traded open; adj: total-return factor per day for overnight returns)"""
import numpy as np, numba as nb
CL={"TQQQ":2e-4,"SOXL":5e-4}; CI=5e-4; PAIR=(("TQQQ","SQQQ"),("SOXL","SOXS")); MAS=(20,50,100,200)
@nb.njit
def band(o,h,l,c,v,pc,last,mode,flat,delay):
    """position held from the open of minute m; 13 checks a day (every 30 minutes, 14-day average move)"""
    D=o.shape[0]; P=np.zeros((D,391),np.int8); mv=np.abs(c/o[:,:1]-1)
    for d in range(14,D):
        ub=max(o[d,0],pc[d]); lb=min(o[d,0],pc[d]); gu=o[d,0]>pc[d]; gd=o[d,0]<pc[d]; pos=0; rt=0; pv=0.; vv=0.
        for m in range(last[d]-delay):
            pv+=(h[d,m]+l[d,m]+c[d,m])/3*v[d,m]; vv+=v[d,m]
            if (m+1)%30==0:
                w=pv/vv if vv>0 else c[d,m]; s=mv[d-14:d,m].mean(); U=max(ub*(1+s),w); B=min(lb*(1-s),w); x=c[d,m]
                if (pos==1 and x<U) or (pos==-1 and x>B): pos=0
                if mode==2:
                    if pos==0 and rt<1 and flat[d]:
                        if x>U and gu: pos=1; rt+=1
                        elif x<B and gd: pos=-1; rt+=1
                elif x>U: pos=1
                elif x<B: pos=-1
            P[d,m+1+delay]=pos
        P[d,last[d]+1:]=0
    return P
def run(X,k=379,fk=0,mom="old",trend=0.,spy=False,cancel=False,cm=1.,delay=1,th=.30,vt=.40,parts=False):
    day=X["day"]; n=len(day); a=np.arange(n); half=X["half"]; last=np.where(half,209,389); kk=np.where(half,k-180,k); mk=np.arange(390)[None]<=kk[:,None]
    def ibs(M): lo=np.where(mk,M["l"],np.inf).min(1); hi=np.where(mk,M["h"],-np.inf).max(1); return (M["c"][a,kk]-lo)/np.maximum(hi-lo,1e-9)
    S=ibs(X["SPY"]) if spy else None; ok=np.column_stack([X["ok"][t] for t,_ in PAIR]); ns=np.maximum(ok.sum(1),1); q=X["QQQ"]; qn=X["qtr"]*q["c"][a,kk]/q["c"][a,last]; E=np.zeros(n); H=np.r_[X.get("qhist",np.zeros(0)),X["qtr"]]; h0=len(H)-n; cs=np.r_[0,np.cumsum(H)]
    for z in MAS: e=np.arange(h0+1,h0+n+1); s=np.where(e>=z,(cs[e]-cs[np.maximum(e-z,0)]+qn-X["qtr"])/z,np.inf); E+=(qn>s)/len(MAS)
    out=np.zeros((n,2)); ex=np.zeros((n,2)); tov=np.zeros(n); dips=np.zeros((n,2),bool); IDLE=np.zeros((n,2))
    for j,(t,iv) in enumerate(PAIR):
        M,I=X[t],X[iv]; c=CL[t]*cm; ci=CI*cm; O=M["o"][:,0]; C=M["c"][a,last]; F=M["o"][a,np.minimum(kk+1+fk-1,last)] if fk else C; on=X["on"][t]; pc=O/(1+on); w=(ibs(M)<th)&ok[:,j]
        if spy: w|=(S<th)&ok[:,j]
        w&=np.r_[ok[1:,j],True]; dips[:,j]=w; held=np.r_[False,w[:-1]]; Cb=I["c"][a,last]; mode={None:0,"old":1,"gap":2}[mom]
        P=band(M["o"],M["h"],M["l"],M["c"],M["v"],pc,last,mode,~held&ok[:,j],delay) if mode else np.zeros((n,391),np.int8); Q=band(M["o"],M["h"],M["l"],M["c"],M["v"],pc,last,1,held,delay) if cancel else P
        for d in range(1,n):
            if not ok[d,j]: continue
            eq=1.; p=P[d]
            if held[d]:                                             # position bought yesterday near the close at F[d-1]
                eq*=C[d-1]/F[d-1]*(1+on[d]); e=O[d]; x=np.nonzero(Q[d][:last[d]+1]<0)[0] if mode==1 or cancel else []
                if len(x): eq*=M["o"][d,x[0]]/e*(1-c); held_=False      # shipped rule: a sell signal closes the dip position, no new intraday position that day
                else: held_=True
                if held_:
                    eq*=F[d]/e
                    if not w[d]: eq*=1-c
                elif w[d]: eq*=1-c
                ex[d,j]=1
            else:
                r=1.
                if mode:
                    pos=0; ent=0.; sold=False; g=np.nonzero(np.diff(np.r_[0,p[:last[d]+1],0]))[0]
                    for m in g:
                        want=p[m] if m<=last[d] else 0
                        if pos: Y=M if pos==1 else I; px=Y["o"][d,m] if m<=last[d] else (C[d] if pos==1 else Cb[d]); r*=px/ent*(1-(c if pos==1 else ci)); pos=0; sold=True
                        if want and not sold: Y=M if want==1 else I; ent=Y["o"][d,m]; r*=1-(c if want==1 else ci); pos=want
                share=1-trend; eq*=1+share*(r-1); IDLE[d,j]=1
                if w[d]: eq*=1-c
            out[d,j]=eq-1
    # trend part: own ledger, weight set at the decision, TQQQ from F to F
    M=X["TQQQ"]; F=M["o"][a,np.minimum(kk+fk,last)] if fk else M["c"][a,last]; C=M["c"][a,last]; rT=np.r_[0,(C[:-1]/F[:-1]*(1+X["on"]["TQQQ"][1:])*F[1:]/M["o"][1:,0])-1]; rc=np.r_[0,(1+X["on"]["TQQQ"][1:])*C[1:]/M["o"][1:,0]-1]; v=np.zeros(n); u=np.nan
    for i in range(n):
        if ok[i,0] and i: u=rc[i]**2 if not np.isfinite(u) else u+2/21*(rc[i]**2-u)
        v[i]=u
    W=trend*(1-(dips.sum(1)/ns))*E*np.nan_to_num(np.minimum(1,vt/np.sqrt(np.maximum(v,1e-8)*252)))*ok[:,0]; p=np.r_[0,W[:-1]]; g=p*rT; tr=g-np.abs(W-p*(1+rT))*CL["TQQQ"]*cm; r=(out*ok).sum(1)/ns+tr
    if parts: return r,dict(sleeves=out,trend=tr,W=W,dips=dips,E=E)
    return r
