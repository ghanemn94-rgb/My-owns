"""light trees + six facts about the whole market (the same for every stock that day), so that the weight of a fact may depend on the market"""
from trees import *
def market(z,tsig=945):
    P=z["P"]; j=int(np.nonzero(P.tk=="SPY")[0][0]); c,pc,o=[np.asarray(a[:,j]).astype(float) for a in(P.c,P.pc,P.o)]; s=np.asarray(P.sig[:,j,P.ix(tsig)]).astype(float); cc=np.nan_to_num(c/pc-1); lagc=np.r_[0,cc[:-1]]; cs=np.cumsum(lagc); w=lambda n:cs-np.r_[np.zeros(n),cs[:-n]]
    vol=np.r_[np.full(20,.01),[lagc[i-20:i+1].std() for i in range(20,len(lagc))]]; ns=np.asarray(P.sig[:,:,P.ix(tsig)])[:,z["kk"]]/np.asarray(P.pc[:,z["kk"]])-1; ns=np.where(z["pool"],np.clip(ns,-.3,.3),np.nan); disp=np.nanstd(ns,1); F=np.column_stack([o/pc-1,s/o-1,w(5),w(21),vol,np.nan_to_num(disp)]); return np.nan_to_num(np.broadcast_to(F[:,None,:],(len(F),len(z["kk"]),6)))
if __name__=="__main__":
    for top in [int(x) for x in sys.argv[1].split(",")]:
        z=prepare("data/xs",top); r=walk(z)[0]; M=market(z); s=tree_scores(z,raw=M); rk=lambda x:NC.rank(x,np.isfinite(x)); b=np.where(np.isfinite(r)&np.isfinite(s),rk(r)+rk(s),np.nan); report(z,{f"trees+market pool {top}":s,f"ridge + trees+market pool {top}":b}); np.savez_compressed(f"work/r4/final/treem_{top}.npz",s=s.astype(np.float32),r=r.astype(np.float32),kk=z["kk"])
