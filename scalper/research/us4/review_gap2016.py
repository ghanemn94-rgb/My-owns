import sys; sys.path[:0]=["lib","work/r4","work/r4/tug","work/r4/final","work/r4/att_stats"]; import xs4, run_dev, trees, v2, resource, os; import numpy as np, night_core as NC, lightgbm as lgb
from v2 import market; a,b=int(sys.argv[1]),int(sys.argv[2])
class load2(xs4.load):
    def __init__(s,out,etf="ext_dl/nasdaqtraded.txt",mm="r"):
        s.out=out; s.days=np.load(f"{out}/days.npy")[a:b]; s.tk=np.load(f"{out}/tk.npy"); s.T=xs4.T; adv=np.load(f"{out}/adv.npy",mmap_mode="r")[a:b]; pc=np.load(f"{out}/pc.npy",mmap_mode="r"); full=np.load(f"{out}/c.npy",mmap_mode="r"); s.age0=np.isfinite(full[:a]).sum(0) if a else 0
        E=set()
        for ln in open(etf,encoding="utf8"):
            p=ln.split("|")
            if len(p)>6 and p[5]=="Y": E.add(p[1].strip())
        x=f"{out}/etf_extra.npy"
        if os.path.exists(x): E|=set(np.load(x).tolist())
        s.etf=np.array([t in E for t in s.tk]); r=np.where(s.etf[None],np.nan,adv); rk=np.argsort(np.argsort(-np.nan_to_num(r,nan=-1),1,kind="stable"),1,kind="stable")+1; rk=np.where(np.isfinite(r),rk,9999)
        keep=((rk<=310).any(0))|np.isin(s.tk,["SPY"]); s.tk=s.tk[keep]; s.etf=s.etf[keep]; s.rk=rk[:,keep].astype(np.int32); s.age0=s.age0[keep] if a else 0
        for k in("o","h","l","c","dv","adv","pmv","pmh","pml","f","pc"): setattr(s,k,np.array(np.load(f"{out}/{k}.npy",mmap_mode="r")[a:b][:,keep]))
        for k in("sig","fil","hi","lo","cdv"): setattr(s,k,np.array(np.load(f"{out}/{k}.npy",mmap_mode="r")[a:b][:,keep]))
        s.on=s.o/s.pc-1; s.id=s.c/s.o-1; s.cc=s.c/s.pc-1; s.age=s.age0+np.cumsum(np.isfinite(s.c),0)-1
run_dev.load=load2
z,s=v2.scores("data/xs",[f"work/r4/att_stats/h_{q}.txt" for q in(1,2,3)]); W=run_dev.book(z,s,10,"lin"); n=run_dev.net(z,W,True); d=z["days"]; h2=(W>0).any(1); del z
z=run_dev.prepare("data/xs",100); b1=np.load("work/r4/att_stats/h_ridge.npy"); s1=np.where(z["pool"]&z["full"][:,None],z["X"]@b1,np.nan); n1=run_dev.net(z,run_dev.book(z,s1,10,"lin"),True); p=np.isfinite(s1); ew=run_dev.net(z,np.where(p,1/np.maximum(p.sum(1,keepdims=True),1),0),True)
np.savez(f"work/r4/att_stats/gap_{a}.npz",days=d,v2=n,v1=n1,pool=ew,have=h2&p.any(1)); print(a,b,d[0],d[-1],"mem",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e6)
