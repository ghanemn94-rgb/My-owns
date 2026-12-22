"""Apr-Dec 2026, causal: hourly bars with IBS known at 15:30 until exact 5m bars start, then the exact 5m rule. Costs: 1bp or half a cent + $0.0035/share; shorts pay double (inverse ETF)."""
import sys; sys.path[:0]=["work/usfinal","/home/user/My-owns","lib"]; from yahoo import *
import inspect
src=inspect.getsource(hourly).replace("def hourly","def hc").replace("hi=a[\"h\"].max(1); lo=a[\"l\"].min(1); ibs=(cl-lo)/np.maximum(hi-lo,1e-9)","hi=a[\"h\"][:,:6].max(1); lo=a[\"l\"][:,:6].min(1); ibs=(a[\"c\"][:,5]-lo)/np.maximum(hi-lo,1e-9)").replace("*2.5e-4","*0").replace("return d,","return d,P,W,dip,cl,seg,gap,tr,")
assert "[:,:6]" in src; exec(src)
def cst(P,W,dip,cl):
    q=(np.maximum(.005,1e-4*cl)+.0035)/cl; w=np.concatenate([dip[:,None],W],1); e=np.concatenate([w[1:,:1],np.zeros((1,1))]); w2=np.concatenate([w,e],1); t=np.abs(np.diff(w2,axis=1)); sh=(np.minimum(w2[:,1:],0)-np.minimum(w2[:,:-1],0)); return ((t+np.abs(sh))*q[:,None]).sum(1)
def go(short=True):
    H=[];F5=[]
    for t in("TQQQ","SOXL"):
        d,P,W,dip,cl,seg,gap,tr,_,b=hc(t); W=W if short else np.maximum(W,0); H.append(dip*gap+(W*seg).sum(1)-cst(P,W,dip,cl))
        d5,a,nb_=load(t,"5m",5); a2=U.fill(a); x=U.run(a,n_bars=nb_,cost=0); W5=x["W"] if short else np.maximum(x["W"],0); c5=a2["c"][:,-1]; px=np.concatenate([a2["o"][:,::6],c5[:,None]],1); s5=px[:,1:]/px[:,:-1]-1; g5=np.r_[0,[U.split_adjusted_gap(a2["o"][i,0],c5[i-1])-1 for i in range(1,len(c5))]]; F5.append(x["dip"]*g5+(W5*s5).sum(1)-cst(None,W5,x["dip"],c5))
    h=np.mean(H,0); f=np.mean(F5,0); s0=d5[15]; k=(d>=np.datetime64("2026-04-01"))&(d<s0); m=d5>=s0; m[-1]=m[-1]; return np.r_[d[k],d5[m]],np.r_[h[k],f[m]],s0
o={}
for n,s in(("full",True),("long",False)):
    d,r,s0=go(s); o[n]=r; o["days"]=d; pr("causal "+n,d,r,"2026-04-01","2026-12-22"); y=np.sort(r)[::-1]; print("  t",round(r.mean()/r.std()*len(r)**.5,2),"w/o best day",round(100*y[1:].mean(),3)); mo=d.astype("datetime64[M]"); print("  ",[(str(u)[2:],round(100*(np.prod(1+r[mo==u])-1),1)) for u in np.unique(mo)])
print("exact 5m from",s0); np.savez("work/final/us_new.npz",**o)
