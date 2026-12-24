"""Apr-Dec 2026 with Yahoo hourly bars (checks at 10:30..15:30, dip decision at the final close); checked against the minute engine on 2025-01..2026-03"""
import sys,os,json; sys.path[:0]=["lib","work/imp/final","/home/user/My-owns"]
import numpy as np; from scalper import yahoo as Y, us_core as U; from usd import st; import datetime as dt
D=np.datetime64; C={"TQQQ":2e-4,"SOXL":5e-4}
def hb(s):
    f=f"locked/yahoo/h_{s}.json"
    if not os.path.exists(f): json.dump(Y.fetch(s,"60m","730d"),open(f,"w"))
    r=json.load(open(f)); q=r["indicators"]["quote"][0]; R={}
    for i,t in enumerate(r["timestamp"]):
        z=dt.datetime.fromtimestamp(t,Y.NY); m=z.hour*60+z.minute-570
        if 0<=m<390 and m%60==0 and q["open"][i] is not None: R.setdefault(z.date(),{})[m//60]=[q[k][i] or 0 for k in("open","high","low","close","volume")]
    d=sorted(x for x,v in R.items() if 0 in v); A=np.full((len(d),7,5),np.nan)
    for i,x in enumerate(d):
        for k,v in R[x].items(): A[i,k]=v
    return np.array(d,"datetime64[D]"),A
H={s:hb(s) for s in("TQQQ","SOXL","SPY")}; day=H["TQQQ"][0]
for s in H: day=np.intersect1d(day,H[s][0])
B={s:H[s][1][np.searchsorted(H[s][0],day)] for s in H}; n=len(day)
def arr(A):
    o,h,l,c,v=(A[:,:,k].copy() for k in range(5))
    for j in range(1,7): g=np.isnan(c[:,j]); c[g,j]=c[g,j-1]
    for z in(o,h,l): g=np.isnan(z); z[g]=c[g]
    return o,h,l,c,np.nan_to_num(v)
def ibs(A): o,h,l,c,v=arr(A); return (c[:,-1]-l.min(1))/np.maximum(h.max(1)-l.min(1),1e-9)
sp=ibs(B["SPY"])
def sleeve(s,kind):
    o,h,l,c,v=arr(B[s]); cl=c[:,-1]; mv=np.abs(c/o[:,:1]-1); co=C[s]; ib=ibs(B[s])
    if kind=="shipped": x=(c[:,5]-l[:,:6].min(1))/np.maximum(h[:,:6].max(1)-l[:,:6].min(1),1e-9); w=x<.3                       # hourly: price at 15:30 instead of 15:50
    else: w=(ib<.3)|(sp<.3)
    r=np.zeros(n); held=np.r_[False,w[:-1]]
    for d in range(15,n):
        g=U.split_adjusted_gap(o[d,0],cl[d-1]); pc=o[d,0]/g; ub,lb=max(o[d,0],pc),min(o[d,0],pc); pos=0; rt=0; ent=0; eq=g if held[d] else 1.; base=o[d,0]; inside=held[d]; sold=False; pv=vv=0
        for k in range(6):
            pv+=(h[d,k]+l[d,k]+c[d,k])/3*v[d,k]; vv+=v[d,k]; m=mv[d-14:d,k].mean(); vw=pv/vv if vv else c[d,k]; up,dn=max(ub*(1+m),vw),min(lb*(1-m),vw); x=c[d,k]; nx=o[d,k+1]
            if held[d]:
                if inside and x<dn and kind!="new": eq*=nx/base*(1-co); inside=False; sold=True
                continue
            if pos==1 and x<up or pos==-1 and x>dn: eq*=(1+pos*(nx/ent-1))*(1-co); pos=0; sold=True
            if pos==0 and not sold:
                L,S_=x>up,x<dn
                if kind!="shipped": L&=g>1; S_&=g<1
                if L or S_: pos=1 if L else -1; ent=nx; eq*=1-co
        if inside: eq*=cl[d]/base*(1 if w[d] else 1-co)
        elif pos: eq*=(1+pos*(cl[d]/ent-1))*(1-co)
        if w[d] and not inside: eq*=1-co
        r[d]=eq-1
    return r
O={k:(sleeve("TQQQ",k)+sleeve("SOXL",k))/2 for k in("shipped","new","new+cancel")}; Z=np.load("work/imp/final/CANCEL_REAL.npz"); i=np.isin(day,Z["d"])&(day>=D("2025-01-01")); j=np.searchsorted(Z["d"],day[i])
for k in O: print(k,"check 2025-26/03: hourly",st(O[k][i])["mean"],"minute",st(Z[k][j])["mean"],"corr",np.corrcoef(O[k][i],Z[k][j])[0,1].round(3))
m=day>=D("2026-04-01")
for k in O:
    r=O[k][m]; s=st(r); mo=day[m].astype("datetime64[M]"); print(f"{k:11s} 2026-04..{day[-1]} n {len(r)} mean {s['mean']:.3f} geo {s['geo']:.3f} SR {s['sr']} DD {s['dd']} worst {s['worst']} total {100*(np.prod(1+r)-1):.0f}%",[(str(u)[5:],round(100*(np.prod(1+r[mo==u])-1))) for u in np.unique(mo)])
np.savez("work/imp/final/HOURLY.npz",d=day,**{k.replace("+","_"):v for k,v in O.items()})
bh=np.mean([np.r_[0,[U.split_adjusted_gap(arr(B[s])[0][q,0],arr(B[s])[3][q-1,-1])*arr(B[s])[3][q,-1]/arr(B[s])[0][q,0]-1 for q in range(1,n)]] for s in("TQQQ",)],0); print("TQQQ hold total",round(100*(np.prod(1+bh[m])-1)))
