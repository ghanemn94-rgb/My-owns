"""final numbers of the one-decision version. writes the daily series to the path in argv[1]"""
import sys,os; sys.path[:0]=["work/imp3/lead"]
from v3 import *; import pickle; D=np.datetime64; R="locked/imp_all"; CF="work/imp3/lead/FIN4.npz"; mu=e3.mom_unit; zero=lambda X,j,k=386,*a,**q:(np.zeros(len(X["day"])),)+tuple(mu(X,j,k)[1:])
def new(X,cm=1.,D_=None): e3.mom_unit=zero; r,i=RK.strat(X,R,T=.06,D=D_,L=None,cm=cm); e3.mom_unit=mu; return i["sleeves"].sum(1)/len(X["P"])          # half of the money each, always
if not os.path.exists(CF):
    X=pickle.load(open("work/imp3/lead/REAL.pkl","rb")); o=dict(d=X["day"],new=new(X),new2=new(X,2.),stop=new(X,1.,1.5),prev=e3.run(X),prev2=e3.run(X,cm=2.))
    for k in(379,381,383,384,385,387,388): e3.mom_unit=zero; o[f"k{k}"]=RK.strat(X,R,T=.06,D=None,L=None,k=k)[0]; e3.mom_unit=mu
    for p in X["P"]: p["cl"]=p["cl"]+.015/np.maximum(p["L"]["o"][:,0],.5); p["ci"]=p["ci"]+.015/np.maximum(p["I"]["o"][:,0],.5)
    o["newA"]=new(X); o["prevA"]=e3.run(X); np.savez(CF,**o); del X
Z=dict(np.load(CF)); a=Z["d"]>=D("2010-04-09"); h=np.load("work/imp3/lead/H26S.npz"); old=np.genfromtxt("work/imp3/lead/us_daily3.csv" if os.path.exists("work/imp3/lead/us_daily3.csv") else "/home/user/My-owns/scalper/results/us_daily.csv",delimiter=",",names=True,dtype=None,encoding=None)
d=np.r_[Z["d"][a],h["d"]]; F=np.r_[Z["new"][a],h["F"]]; F2=np.r_[Z["new2"][a],h["F2"]]; B=np.r_[Z["prev"][a],h["B"]]; H=np.r_[old["buy_hold_50_50"][:a.sum()],h["H"]]; assert (old["date"].astype("datetime64[D]")==d).all(); y=d.astype("datetime64[Y]").astype(int)+1970; ST=Z["stop"][a]
def g(r): e=np.cumprod(1+r); m=max(1,round(len(r)/100)); return f"mean {100*r.mean():.3f} geo {100*np.log1p(r).mean():.3f} a year {100*(np.exp(252*np.log1p(r).mean())-1):.0f}% SR {r.mean()/r.std()*252**.5:.2f} DD {100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min():.1f} worst {100*r.min():.1f} CVaR1 {100*np.sort(r)[:m].mean():.1f}"
T=dict(np.load("work/imp3/lead/SIMPLE_T2.npz")); q=T["d"]>=D("1999-04-08"); un=(y<2016)|(y>=2025); S1,S3=(dict(np.load(f"work/imp3/lead/SIMPLE_{k}.npz")) for k in("V1","V3"))
print("1999-2010"); [print("  ",n,g(T[k][q])) for n,k in(("new","dip_s6"),("previous","one"),("new 2x","dip_s62"),("previous 2x","one2"))]; print("   careful",g(.5*T["dip_s6"][q]))
for n,p in(("2010-15",y<2016),("2016-24",(y>=2016)&(y<2025)),("2025-26",y>=2025),("2010-26",y>0),("outside, real",un)): print(n); [print("  ",k,g(x[p])) for k,x in(("new",F),("balanced",.75*F),("careful",.5*F),("new 2x cost",F2),("previous",B),("hold",H))]
for n,z in(("five funds 2010-15",S1),("five funds 2025-26/03",S3)): print(n); [print("  ",k,g(z[c][20:])) for k,c in(("new","dip_s6"),("new 2x","dip_s62"),("previous","one"),("previous 2x","one2"),("hold","hold"))]
r=lambda k,p:Z[k][a][p[:a.sum()]]; m=un[:a.sum()]
print("to 2026-03: outside design, cost cases (mean, Sharpe)"); [print("  ",k,g(r(k,un))) for k in("new","new2","newA","prev","prev2","prevA","stop")]; print("to 2026-03, all"); [print("  ",k,g(r(k,y>0))) for k in("new","new2","newA","prev","prev2","prevA","stop")]
print("minutes: mean of the average 2016-24",np.mean([100*Z[k][(Z["d"]>=D("2016-01-01"))&(Z["d"]<D("2025-01-01"))].mean() for k in Z if k[0]=="k" or k=="new"]).round(3),"outside",np.mean([100*Z[k][a][m].mean() for k in Z if k[0]=="k" or k=="new"]).round(3),[(k,(100*Z[k][a][m].mean()).round(3)) for k in Z if k[0]=="k" or k=="new"])
def dd(x): e=np.cumprod(1+x); return 100*(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min()
print("year new(mean) DD | careful | previous | hold")
for u in np.unique(y): p=y==u; t=lambda x:100*(np.prod(1+x[p])-1); print(u,f"{t(F):.0f} ({100*F[p].mean():.2f}) {dd(F[p]):.0f} | {t(.5*F):.0f} {dd(.5*F[p]):.0f} | {t(B):.0f} | {t(H):.0f}")
rng=np.random.default_rng(0); L=21
def boot(x,b=5000): s=rng.integers(0,len(x)-L,(b,252//L)); return x[(s[:,:,None]+np.arange(L)).reshape(b,-1)]
for lab,x in(("real outside",F[un]),("outside with 1999-2010",np.r_[T["dip_s6"][q],F[un]]),("previous, real outside",B[un])):
    for k,s in(("full",1.),("balanced",.75),("careful",.5)): b=boot(s*x); t=np.prod(1+b,1)-1; print(lab,k,"P(mean>=.3)",(b.mean(1)>=.003).mean().round(3),"P(loss year)",(t<0).mean().round(2),"median",round(100*np.median(t)),"5% year",round(100*np.percentile(t,5)))
def pair(f,b,n=4000,L=21): N=len(f); s=rng.integers(0,N-L,(n,N//L)); i=(s[:,:,None]+np.arange(L)).reshape(n,-1); u,v=f[i],b[i]; m=max(1,i.shape[1]//100); q=(u.mean(1)/u.std(1)-v.mean(1)/v.std(1))*252**.5; k=u.std(1)/v.std(1); c=100*(np.sort(u,1)[:,:m].mean(1)-k*np.sort(v,1)[:,:m].mean(1)); return f"Sharpe diff {np.median(q):.2f} [{np.percentile(q,5):.2f}, {np.percentile(q,95):.2f}], tail at equal volatility {np.median(c):.1f} [{np.percentile(c,5):.1f}, {np.percentile(c,95):.1f}]"
print("real outside",pair(F[un],B[un])); print("1999-2010",pair(T["dip_s6"][q],T["one"][q])); print("five funds",pair(np.r_[S1["dip_s6"][20:],S3["dip_s6"][20:]],np.r_[S1["one"][20:],S3["one"][20:]])); print("2010-26",pair(F,B)); m2=un[:a.sum()]; print("real outside at 2x cost, to 2026-03",pair(Z["new2"][a][m2],Z["prev2"][a][m2])); print("five funds 2x",pair(np.r_[S1["dip_s62"][20:],S3["dip_s62"][20:]],np.r_[S1["one2"][20:],S3["one2"][20:]])); print("1999-2010 2x",pair(T["dip_s62"][q],T["one2"][q]))
p=y>=2025; x=np.sort(F[p])[::-1]; print("2025-26 without best 5 days",(100*x[5:].sum()/len(x)).round(3),"growth",[round(float(np.prod(1+k*F)),1) for k in(1,.75,.5)],"prev",np.prod(1+B).round(1),"hold",np.prod(1+H).round(1),"days < -10 %",int((F<-.1).sum()),int((B<-.1).sum()),"share of days with a position",(np.abs(F)>1e-9).mean().round(2)); e=np.cumprod(1+F); pk=np.maximum.accumulate(e); uw=0; best=0
for i in range(len(e)): uw=0 if e[i]>=pk[i] else uw+1; best=max(best,uw)
print("longest under water",best,"sessions")
if len(sys.argv)>1: np.savetxt(sys.argv[1],np.column_stack([d.astype(str)]+[np.char.mod("%.6f",k) for k in(F,.75*F,.5*F,B,H)]),fmt="%s",delimiter=",",header="date,full,balanced,careful,previous_version_full,buy_hold_50_50",comments="")
