import sys; sys.path[:0]=["work/usfinal"]; from rob import *
import engine
S={t:Sym(t) for t in("TQQQ","SOXL")}
# latency: fills k minutes later than next-minute open
def late(s,k):
    M=mat(s.tk); K=s.P.shape[1]; cl=M["c"][:,-1]; st=M["o"][:,::30].copy(); st[:,1:]=M["o"][:,30+k::30][:,:K-1]; px=np.concatenate([st,cl[:,None]],1); z=Sym.__new__(Sym); z.__dict__.update(s.__dict__); z.seg=px[:,1:]/px[:,:-1]-1; return z
for k in(1,3,5): S3={t:late(s,k) for t,s in S.items()}; d,r=port(S3,scale=.04); rep(f"vt .04 latency +{k}min",r,d)
d,r=port(S,scale=.04); r0=r
for a,b in(("2016","2021"),("2022","2024")): m=(d>=np.datetime64(a))&(d<np.datetime64(str(int(b)+1))); s=stats(r[m],252); print(a,b,{k:round(float(v),3) for k,v in s.items() if k in("mean_day_pct","sharpe","t","maxdd_pct")})
x=np.sort(r)[::-1]; n=len(x)//100; rr=r.copy(); rr[np.argsort(-r)[:n]]=0; rep("vt .04 without best 1% days",rr,d)
rng=np.random.default_rng(1); B=[]; L=20
for _ in range(2000):
    i=(rng.integers(0,len(r),len(r)//L+1)[:,None]+np.arange(L)).ravel()[:len(r)]%len(r); B.append(r[i].mean()*100)
print("block bootstrap mean %/day 5/50/95:",np.percentile(B,[5,50,95]).round(3))
# permutation: randomise the sign of momentum days, keep dip
P0={t:s.P.copy() for t,s in S.items()}; Z=[]
for _ in range(200):
    for t,s in S.items(): s.P=P0[t][rng.permutation(len(s.P))]
    Z.append(port(S,scale=.04)[1].mean()*100)
for t,s in S.items(): s.P=P0[t]
print("momentum paths shuffled across days: mean",np.mean(Z).round(3),"95pct",np.percentile(Z,95).round(3),"actual",round(100*r.mean(),3))
Z=[]
for _ in range(300):
    q=[]
    for t,s in S.items(): g=(s.ibs<.3)*1.; q.append((pnl(s,dip=g[rng.permutation(len(g))])*vt(s,.04))[np.isin(s.d,d)])
    Z.append(np.mean(q)*100)
print("dip days shuffled: mean",np.mean(Z).round(3),"95pct",np.percentile(Z,95).round(3))
for nm,kw in(("mom only",dict(wd=0)),("dip only",dict(wm=0)),("both",{})): d,r=port(S,scale=.04,**kw); rep("vt .04 "+nm,r,d)
