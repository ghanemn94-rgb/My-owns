import sys,json; sys.path[:0]=["/home/user/My-owns"]
import numpy as np; from scalper import us_core as U, yahoo as Y, live as L
f={s:Y.cube(json.load(open(f"/tmp/claude-0/s/079399616019/scratchpad/locked/yahoo/x5_{s}.json"))) for s in("TQQQ","SOXL","SPY")}
c=np.genfromtxt("scalper/results/us_daily.csv",delimiter=",",names=True,dtype=None,encoding=None); old=dict(zip(c["date"],c["full"])); prev=dict(zip(c["date"],c["previous_version_full"]))
R=[]; I=[]
for s,k in(("TQQQ",2e-4),("SOXL",5e-4)): d,a,nb=f[s]; x=U.run(a,L.match(d,f["SPY"]),cost=k,n_bars=nb); R.append(x["net"]); I.append(x)
r=np.mean(R,0); print("sessions",len(d),d[0],d[-1],"nb",sorted(set(nb)))
for i,q in enumerate(d):
    if i>=15: print(q,f"now {100*r[i]:+.2f} TQQQ {100*R[0][i]:+.2f} SOXL {100*R[1][i]:+.2f} | csv {100*old.get(str(q),np.nan):+.2f} prev {100*prev.get(str(q),np.nan):+.2f} | ibs T {I[0]['ibs'][i].round(2)} S {I[1]['ibs'][i,0]:.2f}")
g=lambda v:100*(np.prod(1+np.array(v))-1); print("total from 15:",g(r[15:]),"from 20:",g(r[20:]),"csv prev from 15:",g([prev[str(q)] for q in d[15:] if str(q) in prev]),"from 20:",g([prev[str(q)] for q in d[20:] if str(q) in prev]))
