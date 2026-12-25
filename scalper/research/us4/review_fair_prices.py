"""combined system under harder price assumptions"""
import numpy as np,pandas as pd,sys,os; sys.path.insert(0,"work/r4/att_prices"); from a4 import load; A="work/r4/att_prices/"; D=np.datetime64
def S(r): e=np.cumprod(1+r); return f"{100*r.mean():.3f}/{r.mean()/r.std()*252**.5:.2f}/{100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min():.0f}"
hc={2005:1.0,2006:.95,2007:.9,2008:1.0,2009:.7}; sh=lambda x:np.r_[0,x[:-1]]
for tag in sys.argv[1:]:
    T0=load(tag); L=len(np.load(A+f"days_{tag}.npy")); y=T0.d.dt.year
    for v in("V1","V2"):
        z=np.load(f"work/r4/final/out_{tag}_{v}.npz"); T=T0[T0["w"+v]>0]; w=T["w"+v].values; yy=T.d.dt.year.values; px=T.p1555.fillna(50).values; com=2*.0035/px; claim=2*.8e-4+com+1.2e-4; hs=np.maximum(np.maximum(1e-2*np.array([hc.get(q,.6) for q in yy])/px,2.2e-4),np.where((yy==2008)|(yy==2009),3.5e-4,0)); hard=hs+com+1e-4
        bk=lambda x,e,c:np.bincount(T.di,w*(np.nan_to_num((lambda u:np.where(np.abs(u)>1,np.nan,u))((T[x]/T.f/T[e]-1).values))-c),minlength=L)
        V={"claimed prices and cost, 2 splits fixed":bk("o0","p1555",claim),"bought 15:57, NYSE auction minute":bk("auc3","b957",claim),"+ published spreads (BASE)":bk("auc3","b957",hard),"BASE, auction missed, 9:31 market order, 2 x half spread":bk("s571","b957",3*hs+com),"BASE, sold 9:35, half spread":bk("s575","b957",2*hs+com),"BASE, sold 9:45":bk("s585","b957",2*hs+com)}
        t=z["t"]; lv=z["live"]; m=t&np.isfinite(lv)&(z["days"]>=D("2010-04-09"))
        print(f"== {tag} {v}: shipped alone {S(lv[m])}")
        for k,x in V.items(): print(f"   {k:58s} every night {S(sh(x)[t])} | idle part {100*sh(x*z['idle'])[m].mean():.3f} | combined {S((lv+sh(x*z['idle']))[m])}")
        np.savez(A+f"base_{tag}_{v}.npz",days=z["days"],m=m,t=t,live=lv,base=sh(V["+ published spreads (BASE)"]*z["idle"]),baseall=sh(V["+ published spreads (BASE)"]),late=sh(V["BASE, sold 9:35, half spread"]*z["idle"]),c=sh(V["claimed prices and cost, 2 splits fixed"]*z["idle"]))
