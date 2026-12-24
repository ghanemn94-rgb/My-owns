"""April-December 2026 for F and base. Hourly bars (stop and momentum checks at 10:30 .. 15:30, decisions at the close) until 5-minute history is long enough, then the shipped 5-minute rules (scalper/us_core.py)"""
import sys,os,json,io,contextlib,subprocess,types; sys.path[:0]=["lib","work/imp/final","/home/user/My-owns"]
import numpy as np, importlib.util as u
with contextlib.redirect_stdout(io.StringIO()): s=u.spec_from_file_location("hh","work/imp/final/hourly.py"); H=u.module_from_spec(s); s.loader.exec_module(H)
from scalper import us_core as U, yahoo as Y, live as L, events as V
D=np.datetime64; day,n=H.day,H.n; o_,h_,l_,c_,v_=H.arr(H.B["SPY"]); kinds=[V.kind(x) for x in day.astype(object)]
def sleeve(s,events=True,stop=1.5,risk=.06,cm=1.):
    o,h,l,c,v=H.arr(H.B[s]); cl=c[:,-1]; mv=np.abs(c/o[:,:1]-1); co=H.C[s]*cm; w=(H.ibs(H.B[s])<.3)|(H.sp<.3); g=np.r_[1.,[U.split_adjusted_gap(o[i,0],cl[i-1]) for i in range(1,n)]]; full=g*cl/o[:,0]-1; r=np.zeros(n); left=0.; ev=False; W=np.zeros(n)
    for d in range(21,n):
        dip=left>0 or (d==21 and w[20]); eq=1.; pos=0; hold=0.
        if dip:
            sg=full[d-20:d].std(); x=g[d]*cl[d]/o[d,0]; out=False
            for k in range(6):
                if g[d]*c[d,k]/o[d,0]<1-stop*sg: x=g[d]*o[d,k+1]/o[d,0]; out=True; break
            eq=1+left*(x-1)-(left*x*co if out else 0); hold=0. if out else left*x/eq
        else:
            pc=o[d,0]/g[d]; ub,lb=max(o[d,0],pc),min(o[d,0],pc); sold=False; pv=vv=0; eu=6 if True else 0; ent=0; eb=None
            for k in range(6):
                pv+=(h[d,k]+l[d,k]+c[d,k])/3*v[d,k]; vv+=v[d,k]; m=mv[d-14:d,k].mean(); vw=pv/vv if vv else c[d,k]; up,dn=max(ub*(1+m),vw),min(lb*(1-m),vw); x=c[d,k]; nx=o[d,k+1]
                if pos==1 and x<up or pos==-1 and x>dn: eq*=(1+pos*(nx/ent-1))*(1-co); pos=0; sold=True
                if pos==0 and not sold and (x>up and g[d]>1 or x<dn and g[d]<1): pos=1 if x>up else -1; ent=nx; eq*=1-co; eb=k+1
            if pos: eq*=(1+pos*(cl[d]/ent-1))*(1-co)
            if ev:
                sgap=U.split_adjusted_gap(o_[d,0],c_[d-1,-1]); q=min(eb if eb else 9,4 if kinds[d]=="fomc" else 9); p=sgap*(o_[d,q] if q<7 else c_[d,-1])/o_[d,0]; eq+=3*(p-1)-1.5e-4-(5e-4 if q<7 else 0)*cm; still=q>=7
        nxt=kinds[d+1] if d+1<n else V.kind(V.next_session(day[d].astype(object))); tgt=min(1,risk/full[d-19:d+1].std()) if w[d] else 0.; ne=events and bool(nxt) and not tgt; oe=(not dip) and ev and still
        eq-=abs(tgt-hold)*co+(ne!=oe)*5e-4*cm; r[d]=eq-1; left=tgt; ev=ne; W[d]=tgt
    return r
F=np.column_stack([sleeve(t) for t in("TQQQ","SOXL")]); Bs=np.column_stack([H.sleeve(t,"new") for t in("TQQQ","SOXL")]); F2=np.column_stack([sleeve(t,cm=2.) for t in("TQQQ","SOXL")])
if __name__=="__main__":
    f5={t:Y.cube(json.load(open(f"locked/yahoo/x5_{t}.json"))) for t in("TQQQ","SOXL","SPY")}; old=types.ModuleType("old"); exec(subprocess.run(["git","-C","/home/user/My-owns","show","3a4c133:scalper/us_core.py"],capture_output=True,text=True).stdout,old.__dict__)
    hF,hB=F.copy(),Bs.copy()
    for j,(t,c) in enumerate((("TQQQ",2e-4),("SOXL",5e-4))):
        dd,a,nb=f5[t]; q=np.array(dd,"datetime64[D]"); x=U.run(a,L.match(dd,f5["SPY"]),cost=c,n_bars=nb,event=[V.kind(z) for z in dd])["net"]; y=old.run(a,L.match(dd,f5["SPY"]),cost=c,n_bars=nb)["net"]; i=np.arange(21,len(dd)); p=np.searchsorted(day,q[i]); assert (day[p]==q[i]).all(); F[p,j]=x[i]; i=np.arange(15,len(dd)); Bs[np.searchsorted(day,q[i]),j]=y[i]
    print("5-minute rules from",q[21],"(new)",q[15],"(old)")
    import pickle; sys.path[:0]=["work/imp3/lead"]; from v3 import *
    X=pickle.load(open("work/imp3/lead/REAL.pkl","rb")); z=v3(X,"locked/imp_all",T=.06,L=None); b=e3.run(X); i=np.nonzero((X["day"]>=D("2025-01-02")))[0]; j=np.searchsorted(day,X["day"][i]); print("hourly against minute engine 2025-01..2026-03: new corr",np.corrcoef(hF[j].mean(1),z[i])[0,1].round(3),"mean",(100*hF[j].mean()).round(3),(100*z[i].mean()).round(3),"worst",(100*hF[j].mean(1).min()).round(1),(100*z[i].min()).round(1),"| old corr",np.corrcoef(hB[j].mean(1),b[i])[0,1].round(3),"mean",(100*hB[j].mean()).round(3),(100*b[i].mean()).round(3))
    m=day>=D("2026-04-01"); mo=day[m].astype("datetime64[M]")
    for k,r in(("new",F[m].mean(1)),("old",Bs[m].mean(1)),("new, hourly only",hF[m].mean(1)),("old, hourly only",hB[m].mean(1))): e3.stats(day[m],r,k,skip=0); print("   total %.0f %%"%(100*(np.prod(1+r)-1)),[(str(q)[5:],round(100*(np.prod(1+r[mo==q])-1))) for q in np.unique(mo)])
    np.savez("work/imp3/lead/H26.npz",d=day[m],F=F[m].mean(1),B=Bs[m].mean(1))
