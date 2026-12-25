"""development run of night_core on the big panel: how many stocks must be in the pool, how many to buy"""
import sys; sys.path[:0]=["lib","work/r4","work/r4/tug","work/r4/final"]; import numpy as np
from xs4 import load,st,years
import strategy_night as SN, night_core as NC
def prepare(root,top=100,etf="ext_dl/nasdaqtraded.txt",tsig=945):
    P=SN.repair(load(root,etf=etf)); kk=np.nonzero((P.uni(1000)&(P.rk<=top)).any(0))[0]; G=lambda a:np.asarray(a[:,kk]).astype(float); S=lambda a,t:np.asarray(a[:,:,P.ix(t)])[:,kk].astype(float)
    on,idr=G(P.on),G(P.id); on=np.where((on>2)|(G(P.cc)>2),np.nan,on); vol=NC.volatility(on,idr); rk=G(P.rk); pool=P.uni(1000)[:,kk]&(rk<=top)&(vol>.004)
    today=dict(open=G(P.o),p10=S(P.sig,600),p13=S(P.sig,780),p15=S(P.sig,900),now=S(P.sig,tsig),high=S(P.hi,tsig),low=S(P.lo,tsig)); X=NC.features(on,idr,today,S(P.cdv,tsig)/G(P.adv),pool)
    f=G(P.f); fn=np.ones_like(f); fn[:-1]=np.where(np.isfinite(f[1:]),f[1:],1); o=G(P.o); nx=np.full_like(o,np.nan); nx[:-1]=o[1:]
    r=lambda px:(lambda z:np.where(np.abs(z)>1,np.nan,z))(nx/fn/px-1)
    full=np.isfinite(S(P.fil,950)).sum(1)>=.5*np.isfinite(S(P.fil,600)).sum(1); full&=pool.sum(1)>60
    return dict(P=P,kk=kk,X=X,pool=pool,vol=vol,rk=rk,full=full,c=G(P.c),late=S(P.sig,955),r_close=r(G(P.c)),r_late=r(S(P.sig,955)),days=P.days)
def walk(z,lam=1e3,step=21,gap=5,warm=126,mintrain=250,b0=None):
    XX,Xy=NC.moments(z["X"],np.where(z["full"][:,None],z["r_close"],np.nan),z["vol"],z["pool"]); XX[:warm]=0; Xy[:warm]=0; D=len(XX); s=np.full(z["pool"].shape,np.nan); b=b0
    for d in range(warm,D):
        if b0 is None and d>=warm+gap+mintrain and (d-warm-gap-mintrain)%step==0: b=NC.fit(XX[:d-gap].sum(0),Xy[:d-gap].sum(0),lam)
        if b is not None and z["full"][d]: s[d]=np.where(z["pool"][d],z["X"][d]@b,np.nan)
    return s,b,(XX,Xy)
def book(z,s,K,w="eq"):
    W=np.zeros(s.shape)
    for d in np.nonzero(np.isfinite(s).sum(1)>30)[0]:
        g=np.nonzero(np.isfinite(s[d]))[0]; j=g[NC.pick(s[d,g],K)]; W[d,j]=1/K if w=="eq" else np.arange(K,0,-1)/(K*(K+1)/2)
    return W
def net(z,W,late=False,cm=1.):
    """return of the night after day d. Auction in: 0.8 bp + 0.35 cent a share per side. Late: market order at 15:55-15:57, half spread 1 bp + 0.2 bp impact more"""
    px=z["late"] if late else z["c"]; c=2*(.8e-4+.0035/np.where(np.isfinite(px),px,50))+(1.2e-4 if late else 0); r=z["r_late"] if late else z["r_close"]; return (W*(np.nan_to_num(r)-cm*c)).sum(1)
if __name__=="__main__":
    a=np.load("work/r4/lead_acct.npz"); base,wF=a["base"],a["wF"]; idle=wF==0; days=a["days"]; y=days.astype("datetime64[Y]").astype(int)+1970; sh=lambda x:np.r_[0,x[:-1]]
    def line(nm,x):
        out=[]
        for lo,hi in((2017,2020),(2021,2024),(2017,2024)): q=(y>=lo)&(y<=hi)&(days>=np.datetime64("2017-07-10")); s=st(x[q]); out.append(f"{lo%100}-{hi%100}: {s['mean_pct']:.3f} SR {s['sharpe']} dd {s['dd']:.0f}")
        print(f"{nm:46s}"," | ".join(out),"|",years(days,x)[11:],flush=True)
    for top in [int(t) for t in sys.argv[1].split(",")]:
        z=prepare("data/xs",top); s,b,_=walk(z); np.savez_compressed(f"work/r4/final/dev_{top}.npz",s=s.astype(np.float32),kk=z["kk"]); print("pool",top,"stocks ever in it",len(z["kk"]),dict(zip(NC.NAMES,(b*1e4).round(1))))
        s=np.where(z["rk"]<=100,s,np.nan)
        for K,w in((5,"eq"),(10,"eq"),(10,"lin"),(15,"lin")): W=book(z,s,K,w); line(f"every night K{K} {w}",sh(net(z,W))); line(f"live + idle nights K{K} {w}",base+sh(net(z,W)*idle)); line(f"live + idle nights K{K} {w} late",base+sh(net(z,W,True)*idle))
