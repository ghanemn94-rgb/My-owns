import re; src=open("work/final/us_new.py").read().split("o={}")[0]; exec(src)
def one(t):
    d,P,W,dip,cl,seg,gap,tr,_,b=hc(t); W=np.array([U.cash_rule(w,s) for w,s in zip(W,dip)]); H=dip*gap+(W*seg).sum(1)-cst(P,W,dip,cl); v=np.r_[np.nan,cl[1:]/cl[:-1]-1]
    j=np.nonzero(np.abs(v)>.45)[0]; v[j]=[U.split_adjusted_gap(1+v[i],1.)-1 for i in j]
    d5,a,nb_=load(t,"5m",5); a2=U.fill(a); x=U.run(a,n_bars=nb_,cost=0,cash=True); W5=x["W"]; c5=a2["c"][:,-1]; px=np.concatenate([a2["o"][:,::6],c5[:,None]],1); s5=px[:,1:]/px[:,:-1]-1; g5=np.r_[0,[U.split_adjusted_gap(a2["o"][i,0],c5[i-1])-1 for i in range(1,len(c5))]]; F=x["dip"]*g5+(W5*s5).sum(1)-cst(None,W5,x["dip"],c5)
    s0=d5[15]; k=(d>=np.datetime64("2026-04-01"))&(d<s0); m=d5>=s0; dd=np.r_[d[k],d5[m]]; vm=dict(zip(d,v)); return dd,np.r_[H[k],F[m]],np.array([vm.get(q,np.nan) for q in dd]),(d,v),s0
R=[one(t) for t in("TQQQ","SOXL")]; print("days",len(R[0][0]),R[0][0][0],R[0][0][-1],"exact 5m from",R[0][4]); r=(R[0][1]+R[1][1])/2; print("mean %",round(100*r.mean(),3),"SR",round(r.mean()/r.std()*252**.5,2),"worst",round(100*r.min(),1)); np.savez("work/final/us_sl_b.npz",d=R[0][0],A=np.array([R[0][1],R[1][1]]),V=np.array([R[0][2],R[1][2]]))
