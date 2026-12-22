"""spread estimates per ticker/year from 1-minute trade bars. all as FULL spread in bps unless stated"""
import numpy as np, json
Z=np.load("work/v_exec/cache.npz"); d=Z["d"]; yr=d.astype("datetime64[Y]").astype(int)+1970; out={}
def roll_oc(o,c):          # bounce at c[m]: cov(c-o within bar, o[m+1]-c[m]) = -S^2/4  ; winsorised log returns
    a=np.log(c[:,:-1]/o[:,:-1]); b=np.log(o[:,1:]/c[:,:-1]); k=np.isfinite(a)&np.isfinite(b); a=a[k];b=b[k]
    q=np.quantile(np.abs(b),.995); q2=np.quantile(np.abs(a),.995); a=np.clip(a,-q2,q2); b=np.clip(b,-q,q); cv=np.cov(a,b)[0,1]; return 2e4*np.sqrt(max(-cv,0))
def roll_cc(c):
    r=np.diff(np.log(c),axis=1); a=r[:,:-1]; b=r[:,1:]; k=np.isfinite(a)&np.isfinite(b); a=a[k]; b=b[k]; q=np.quantile(np.abs(a),.99); a=np.clip(a,-q,q); b=np.clip(b,-q,q); cv=np.cov(a,b)[0,1]; return 2e4*np.sqrt(-cv) if cv<0 else -2e4*np.sqrt(cv)
def cs(h,l):               # Corwin-Schultz on adjacent minutes, negative estimates set to 0, averaged; also with negatives kept
    h1,h2,l1,l2=h[:,:-1],h[:,1:],l[:,:-1],l[:,1:]; b=np.log(h1/l1)**2+np.log(h2/l2)**2; g=np.log(np.maximum(h1,h2)/np.minimum(l1,l2))**2
    A=(np.sqrt(2*b)-np.sqrt(b))/(3-2*2**.5)-np.sqrt(g/(3-2*2**.5)); S=2*(np.exp(A)-1)/(1+np.exp(A)); k=np.isfinite(S); return 1e4*np.maximum(S[k],0).mean(), 1e4*S[k].mean()
print("full spread, bps. tick=1c/px; |o-c|x2 = 2*mean|next open - close| (upper-ish); OCroll; CCroll(neg=no bounce found); CS(floor0)/CS(raw); mark = 2*|o-c| only at 30-min marks; mark10=at 10:00; modeC: share of |o-c| =0,<=1c,<=2c,>5c ; USED half-spread bps")
for t in("TQQQ","SOXL","SQQQ","SOXS"):
    O,H,L,C=(Z[f"{t}_{k}"][:,:390] for k in"ohlc")
    for y in np.unique(yr):
        m=yr==y; o,h,l,c=O[m],H[m],L[m],C[m]; px=np.nanmedian(c); tick=1e4*np.nanmean(.01/c)
        dd=np.abs(o[:,1:]-c[:,:-1]); k=np.isfinite(dd); bp=2e4*dd/c[:,:-1]; q=np.nanquantile(bp,.995); oc=np.nanmean(np.minimum(bp,q)); 
        mk=np.arange(30,390,30)-1; bm=np.nanmean(np.minimum(bp[:,mk],q)); b10=np.nanmean(np.minimum(bp[:,29],q)); op5=np.nanmean(np.minimum(bp[:,:5],3*q)); bcl=np.nanmean(np.minimum(bp[:,384:388],q))
        s=np.round(dd[k]*100,2); sh=[(s<.5).mean(),(s<=1.01).mean(),(s<=2.01).mean(),(s>5.01).mean()]
        ro=roll_oc(o,c); rc=roll_cc(c); c0,c1=cs(h,l)
        used=.5*max(tick,ro,min(oc,2*ro if ro>0 else oc))      # half-spread: never below half a tick; consecutive-trade estimates
        used=.5*max(tick,np.median([ro,oc,c0]))
        out[f"{t}_{y}"]=dict(px=float(px),tick=tick,ocroll=ro,oc2=oc,cc=rc,cs=c0,csraw=c1,mark=bm,m10=b10,open5=op5,close=bcl,half=float(used))
        print(f"{t} {y} px {px:7.2f} tick {tick:5.1f} |o-c|x2 {oc:5.1f} OCroll {ro:5.1f} CCroll {rc:6.1f} CS {c0:5.1f}/{c1:5.1f} mark {bm:5.1f} m10 {b10:5.1f} open5 {op5:5.1f} last5 {bcl:5.1f} | "+" ".join(f"{100*x:.0f}" for x in sh)+f" | half {used:5.2f}")
json.dump(out,open("work/v_exec/spread.json","w"))
