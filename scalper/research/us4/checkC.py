"""c2 on exactly the nights of openC, whatever history Yahoo has (2 years): is the April-December 2026 result robust to small changes in how the facts are measured?"""
import warnings; warnings.simplefilter("ignore")
src=open("work/r4/live/c2.py").read(); a=src.index("for lab,model in"); exec(src[:a])
z=np.load("work/r4/final/out_C_V2.npz"); zd=z["days"]; TF={}
for i,d in enumerate(days[:-1]):
    if D64(d) in zd and Y.close_minute(d)==390 and i>=260: TF[i]=(np.array([facts(s,d) for s in sym],float).T,facts("SPY",d))
print("nights with facts",len(TF),"openC nights",len(zd),"first",days[min(TF)],"history sessions before it",min(TF))
v=z["t"]; L=z["live"]; base=z["night"]; sh=lambda x:np.r_[0,x[:-1]]
import scalper.night as NN; med=NN.pools
def mean20(A):
    o,c,dv=A; add=lambda x:np.vstack([x,np.full(x.shape[1],np.nan)]); adv=C.lag(C.rolling_mean(add(dv),20,10),1); order=np.argsort(np.argsort(-np.nan_to_num(adv,nan=-1),1,kind="stable"),1,kind="stable")+1; age=np.cumsum(np.isfinite(add(c)),0); return adv,order,(C.lag(add(c),1)>5)&(age>=60)
OUT={}
for ml,model in(("frozen","work/r4/live/model24.npz"),("refit","/home/user/My-owns/scalper/night_model.npz")):
    for pl,pf in(("median21",med),("mean20",mean20)):
        for hl,H0 in(("all history",10**6),("200 sessions",200)):
            C.MODEL=model; NN.pools=pf; R=np.zeros(len(zd)); Pq=np.zeros(len(zd))
            for i,(T,sp) in TF.items():
                if not np.isfinite(sp[4]): continue
                a=max(0,i-min(H0,360)); s,order=NN.scores(A[:,a:i],T,(B[0,a:i],B[1,a:i],sp[0],sp[4])); u=(order<=100)&np.isfinite(s); b=C.pick(np.where(u,s,-np.inf)); r=A[0,i+1]/A[1,i]-1; c=2*(.8e-4+.0035/A[1,i])+1.2e-4; k=int(np.nonzero(zd==D64(days[i]))[0][0]); R[k]=(C.WEIGHTS*(np.nan_to_num(r[b])-c[b])).sum(); Pq[k]=(np.nan_to_num(r[u])-c[u]).mean()
            n=sh(R)[v]; g=sh(R*z["idle"])[v]; OUT[ml,pl,hl]=R; print(f"{ml:7s}{pl:9s}{hl:13s} every night {100*n.mean():.3f}  same 100 {100*sh(Pq)[v].mean():.3f}  diff t {tstat(n-sh(Pq)[v]):.1f} | idle part {100*g.mean():.3f}  combined {100*(L[v]+g).mean():.3f}  corr with openC every night {np.corrcoef(R,base)[0,1]:.2f}",flush=True)
np.savez("work/r4/live/c3.npz",**{"_".join(k).replace(" ","_"):x for k,x in OUT.items()})
