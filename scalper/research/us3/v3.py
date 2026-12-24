"""v3 = base signals (optionally averaged over 8 minutes and thresholds .20-.40) + constant risk budget and stop (risk researcher) + scheduled events for idle money (calendar researcher)"""
import sys,os,importlib.util as iu; S="/tmp/claude-0/s/079399616019/scratchpad/"; sys.path[:0]=[S+"work/imp3/lead"]
import numpy as np,e3
def load(k):
    p=S+f"work/imp3/{k}"; sys.path.insert(0,p); m=iu.spec_from_file_location("st_"+k,p+"/strategy.py"); o=iu.module_from_spec(m); m.loader.exec_module(o); return o
RK,CA,SM=load("risk"),load("calendar"),load("smooth")
def ramp_w(X,k=386,window=8,lo=.2,hi=.4): return SM.weights(X,range(k-window+1,k+1),lo,hi,("hl",))*np.column_stack([p["ok"] for p in X["P"]])
def v3(X,droot,smooth=False,T=.04,D=1.5,L=.6,events=True,k=386,cm=1.,start=29,every=30,N=20,window=8,parts=False):
    w=ramp_w(X,k,window) if smooth else None; r,i=RK.strat(X,droot,T=T,D=D,L=L,k=k,cm=cm,w=w,start=start,every=every,N=N); x=CA.strat(X,droot,k=k,cm=cm,w=w)["extra" if 0 else 1]["extra"] if events else 0.
    return (r+x,dict(i,extra=x,core=r)) if parts else r+x
DV=load("diversify")
def btc(X,droot,r,cb=1e-3,cm=1.):
    """share b (0-25 %) of the account in Bitcoin while its trend is up, the system runs on the rest. The resize cost of the system part is charged like a full position: conservative"""
    b,rb=DV.btc_weight(X["day"].astype("datetime64[D]"),droot,.005,.25,(30,60,90,180),30,"BTCUSD"); h=np.r_[0,b[:-1]]; g=(1-h)*r+h*rb; dr=h*(1+rb)/(1+g); return g-np.abs(b-dr)*cb*cm-np.abs(b-h)*4e-4*cm,h*rb-np.abs(b-dr)*cb*cm
