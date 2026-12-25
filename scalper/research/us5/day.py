"""development years only: long-only daytime leg. Buy K of the 100 most traded stocks at time E, sell at 15:55. Trees, same recipe as the night model, other target and only facts known at E"""
import sys; sys.path[:0]=["lib","work/r4","work/r4/tug","work/r4/final"]; from trees2 import *
import os
def day_facts(z,E):
    P,kk,pool=z["P"],z["kk"],z["pool"]; G=lambda a:np.asarray(a[:,kk]).astype(float); S=lambda a,t:np.asarray(a[:,:,P.ix(t)])[:,kk].astype(float)
    on,idr=G(P.on),G(P.id); on=np.where((on>2)|(G(P.cc)>2),np.nan,on); dm=lambda x:(lambda y:y-np.nanmean(np.where(pool,y,np.nan),1,keepdims=True))(np.clip(np.where(np.abs(x)>1,np.nan,x),-.1,.1)); n,i=dm(on),dm(idr); L=NC.lag; span=lambda x,a,b:NC.rolling_mean(L(x,a),b-a,max(1,int((b-a)*.4)))
    c,o=G(P.c),G(P.o); s15,s10=S(P.sig,900),S(P.sig,600); late=L(dm(c/s15-1),1); early=dm(s10/o-1); rng=L((c-G(P.l))/(G(P.h)-G(P.l)),1)
    F=[n,L(n,1),span(n,2,5),span(n,5,21),span(n,21,63),span(n,63,252),L(i,1),span(i,2,5),span(i,5,21),span(i,21,63),span(i,63,252),late,span(late,1,20),rng,span(early,1,20),np.log(np.maximum(G(P.pmv),1)/G(P.adv)),L(G(P.dv)/G(P.adv),1),z["vol"]]
    if E>570:
        px=S(P.sig,E); hi,lo=S(P.hi,E),S(P.lo,E); F+=[dm(px/o-1),(px-lo)/(hi-lo),S(P.cdv,E)/G(P.adv)]; e=dm(px/o-1); F+=[span(e,1,20)]
    j=int(np.nonzero(P.tk=="SPY")[0][0]); cc=np.nan_to_num(np.asarray(P.c[:,j])/np.asarray(P.pc[:,j])-1); lc=np.r_[0,cc[:-1]]; cs=np.cumsum(lc); w=lambda k:cs-np.r_[np.zeros(k),cs[:-k]]; vol=np.r_[np.full(20,.01),[lc[q-20:q+1].std() for q in range(20,len(lc))]]
    gap=np.asarray(P.o[:,j])/np.asarray(P.pc[:,j])-1; now=(np.asarray(P.sig[:,j,P.ix(E)])/np.asarray(P.o[:,j])-1) if E>570 else gap*0; disp=np.nanstd(np.where(pool,np.clip(on,-.3,.3),np.nan),1)
    M=np.nan_to_num(np.column_stack([gap,now,w(1),w(5),w(21),vol,disp])); X=np.stack([NC.rank(f,pool) for f in F],-1); return np.concatenate([X,np.repeat(M[:,None],X.shape[1],1)],-1)
def target(z,E,X=955):
    P,kk=z["P"],z["kk"]; a=np.asarray(P.fil[:,:,P.ix(E)])[:,kk].astype(float); b=np.asarray(P.fil[:,:,P.ix(X)])[:,kk].astype(float); r=b/a-1; return np.where(np.abs(r)>.6,np.nan,r),a
if __name__=="__main__":
    z=prepare("data/xs",300); y=z["days"].astype("datetime64[Y]").astype(int)+1970; idle=None
    a=np.load("work/r4/lead_acct.npz"); print(a.files)
    for E in [int(x) for x in sys.argv[1].split(",")]:
        X=day_facts(z,E); r,px=target(z,E); q=dict(z,X=X,r_close=r); s=np.mean([tree_scores(q,seed=k,threads=4) for k in (1,2,3)],0); np.savez_compressed(f"work/r5/day_{E}.npz",s=s.astype(np.float32),r=r.astype(np.float32),px=px.astype(np.float32),rk=z["rk"].astype(np.float32),days=z["days"],tk=z["P"].tk[z["kk"]],vol=z["vol"])
        s=np.where(z["rk"]<=100,s,np.nan); v=(z["days"]>=np.datetime64("2017-07-10"))
        ic=np.array([np.corrcoef(np.argsort(np.argsort(s[d][g])),np.argsort(np.argsort(r[d][g])))[0,1] if (g:=np.isfinite(s[d])&np.isfinite(r[d])).sum()>40 else np.nan for d in range(len(s))]); print(E,"IC by year",{k:round(float(np.nanmean(ic[y==k])),3) for k in range(2017,2025)})
        for K in(5,10,20):
            W=book(z,s,K,"lin"); g=(W*np.nan_to_num(r)).sum(1); pool=np.nanmean(np.where(np.isfinite(s),r,np.nan),1); print(E,K,"gross bp",[round(1e4*np.nanmean(g[v&m]),1) for m in(y<2021,y>2020)],"minus pool",[round(1e4*np.nanmean((g-pool)[v&m]),1) for m in(y<2021,y>2020)],"by year",{k:round(1e4*float(np.nanmean(g[v&(y==k)])),1) for k in range(2017,2025)},flush=True)
