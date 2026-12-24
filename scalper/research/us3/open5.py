"""opens the sealed sets once, for the frozen candidates of FREEZE5.md only. python3 open5.py <T|V|B>"""
import sys; sys.path[:0]=["work/imp3/lead"]
from v3 import *; import pickle; R="locked/imp_all"; D=np.datetime64; w=sys.argv[1]
L=lambda f:pickle.load(open(f"work/imp3/lead/{f}.pkl","rb"))
def eq(b,x): return b*x.std()/b.std()
def show(n,d,B,C):
    print(f"== {n}  {d[0]} .. {d[-1]}  days {len(d)}"); q=e3.stats(d,B,"base",skip=0)
    for k,x in C.items():
        s=e3.stats(d,x,k,skip=0); b=e3.stats(d,eq(B,x),skip=0,show=False); print(f"      base at the same volatility: DD {b['dd']:.1f} worst {b['worst']:.1f} CVaR1 {b['cvar']:.1f}  -> CVaR {'better' if s['cvar']>b['cvar'] else 'WORSE'} | worst day {'better' if s['worst']>b['worst'] else 'WORSE'} | DD {'better' if s['dd']>b['dd'] else 'WORSE'} | Sharpe {s['sr']-q['sr']:+.2f}",flush=True)
def ev(n,d,x):
    e=x["extra"]; f=x["flag"]; print(f"      events {n}: total {100*e.sum():+.1f} % (holiday {100*e[x['prehol']].sum():+.1f}, FOMC {100*e[x['fomc']].sum():+.1f}), days at work {int((np.abs(e)>0).sum())}, t {e.mean()/e.std()*len(e)**.5:.1f}, worst {100*e.min():.1f}")
def cands(X): c=dict(T=.04,D=1.5,L=.6); r,i=v3(X,R,parts=True); return {"C2 risk layer only":i["core"],"A = C2 + events":r,"F0 = 6 %, no cap, stop":v3(X,R,T=.06,L=None,events=False),"F = F0 + events":v3(X,R,T=.06,L=None),"A at 2x cost":v3(X,R,cm=2)},CA.strat(X,R)[1]
if w=="T":
    P=[]
    for f,per in(("T2",[("T2 1999-2010 (synthetic)",D("1999-01-01"),D("2010-03-11"),20)]),("REAL",[("T1 2010-2015",D("2010-03-01"),D("2016-01-01"),20),("T3 2025-01..2026-03",D("2025-01-01"),D("2026-04-01"),0)])):
        X=L(f); d=X["day"]; B=e3.run(X); B2=e3.run(X,cm=2); C,x=cands(X)
        for n,a,b,s in per:
            i=np.nonzero((d>=a)&(d<b))[0][s:]; show(n,d[i],B[i],{k:v[i] for k,v in C.items()}); e3.stats(d[i],B2[i],"base at 2x cost",skip=0); ev(n,d[i],{k:x[k][i] for k in("extra","flag","prehol","fomc")}); P.append((d[i],B[i],{k:v[i] for k,v in C.items()},{k:x[k][i] for k in("extra","flag","prehol","fomc")}))
        del X
    o=np.argsort([str(p[0][0]) for p in P]); cat=lambda g:np.concatenate([g(P[i]) for i in o]); show("ALL SEALED YEARS, main pairs",cat(lambda p:p[0]),cat(lambda p:p[1]),{k:cat(lambda p:p[2][k]) for k in P[0][2]}); ev("all",None,{k:cat(lambda p:p[3][k]) for k in P[0][3]})
if w=="V":
    for f,n in(("V1","V1 five new pairs 2010-2015"),("V3","V3 five new pairs 2025-01..2026-03")): X=L(f); d=X["day"]; C,x=cands(X); show(n,d[20:],e3.run(X)[20:],{k:v[20:] for k,v in C.items()})
if w=="B":
    X=L("REAL"); d=X["day"]; A=v3(X,R); F=v3(X,R,T=.06,L=None)
    for n,r in(("A",A),("F",F)):
        y,leg=btc(X,R,r)
        for q,a,b in(("2015",D("2015-03-16"),D("2016-01-01")),("2025-01..2026-03",D("2025-01-01"),D("2026-04-01"))): i=(d>=a)&(d<b); print(q,n,"bitcoin leg total %.1f %%"%(100*leg[i].sum())); e3.stats(d[i],r[i],"   without",skip=0); e3.stats(d[i],y[i],"   with bitcoin",skip=0)
    z=np.load(R+"/BTCUSD.npz"); c=z["d"][(z["d"]>=D("2024-11-01"))]; day=c[np.is_busday(c.astype("datetime64[D]"))].astype("datetime64[D]"); b,rb=DV.btc_weight(day,R,.005,.25,(30,60,90,180),30,"BTCUSD"); h=np.r_[0,b[:-1]]; leg=h*rb-np.abs(b-h)*1e-3
    for q,a in(("2025-01-01..2026-12-23",D("2025-01-01")),("2026-04-01..2026-12-23",D("2026-04-01"))): i=day>=a; print("leg alone",q,"total %.1f %%, Sharpe %.2f, mean weight %.2f; always-held bitcoin %.0f %%"%(100*leg[i].sum(),leg[i].mean()/leg[i].std()*252**.5,h[i].mean(),100*(np.prod(1+rb[i])-1)))
