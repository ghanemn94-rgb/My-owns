"""python seal.py xs|listing|dip : run a frozen sleeve on the full data, save the series sealed, print ONLY the dev-period comparison"""
import sys,json,os; k=sys.argv[1]; P={"xs":"work/xs","listing":"work/event","dip":"work/gold"}[k]; sys.path[:0]=["lib",P]; import core,numpy as np
core.STABLE.extend(x for x in json.load(open("work/final/tradfi.json")) if x not in core.STABLE)
import importlib; S=importlib.import_module({"xs":"strategy","listing":"strategy","dip":"strategy"}[k]); R=sys.argv[2] if len(sys.argv)>2 else "work/final/full"
kw=dict(sleeve="listing") if k=="listing" else {}
d,r=S.daily_returns(R,**kw); np.savez(f"work/final/sealed_{k}.npz",d=d,r=r)
f={"xs":"work/xs/dev_daily.csv","listing":"work/event/dev_daily_listing.csv","dip":"work/gold/dev_daily.csv"}[k]; C=np.genfromtxt(f,delimiter=",",skip_header=1,dtype=None,encoding=None); cd=np.array([x[0] for x in C],dtype="datetime64[D]"); cr=np.array([float(x[1]) for x in C]); c,i,j=np.intersect1d(d,cd,return_indices=True); m=(c<np.datetime64("2025-06-20"))&(c>=d[0]+45); print(k,len(d),d[0],d[-1],"dev days",len(c),"max diff to Jun-20",np.abs(r[i]-cr[j])[m].max(),"corr",np.corrcoef(r[i][m],cr[j][m])[0,1],"mean",100*r[i][m].mean(),100*cr[j][m].mean())
