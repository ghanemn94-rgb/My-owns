from research_lib import *
from numba import njit
b=C.BTC; V2=V.where(V.notna()|C.isna(),2.5e6); adv=V2.rolling(30,min_periods=20).median(); hist=C.notna().cumsum()
elig=(hist>=200)&(adv>2e6)&C.notna(); ealt=elig.copy(); ealt['BTC']=False; rel=C.div(b,axis=0)
tr=pd.DataFrame(np.maximum(H-L,np.maximum((H-C.shift()).abs(),(L-C.shift()).abs())),C.index,C.columns); atr=tr.rolling(20,min_periods=15).mean()
g50=b>b.rolling(50).mean(); g200=b>b.rolling(200).mean(); vol=np.log(C).diff().rolling(20,min_periods=15).std()*365**.5
def don(x,n,m):
    hi=x.rolling(n,min_periods=n).max(); lo=x.rolling(m,min_periods=m).min(); s=pd.DataFrame(np.nan,x.index,x.columns) if x.ndim==2 else pd.Series(np.nan,x.index)
    s=s.mask(x>=hi,1.).mask(x<=lo,0.); return s.ffill().fillna(0).where(x.notna(),0)
donens=lambda x: sum(don(x,n,n//2) for n in(10,20,30,60,90))/5
ma=rel>rel.rolling(50,min_periods=50).mean(); br=(ma&ealt).sum(axis=1)/ealt.sum(axis=1).clip(lower=1); eb=rel.ETH>rel.ETH.rolling(50).mean()
SC={'m28':C/C.shift(28)-1,'m14':C/C.shift(14)-1}
SC['ens']=sum((C/C.shift(k)-1).where(ealt).rank(axis=1,pct=True) for k in(7,14,28,56,90))/5
SC['vadj']=sum((np.log(C/C.shift(k))/(vol*(k/365)**.5)) for k in(14,28,56))/3
ext50=C/C.rolling(50,min_periods=50).mean()
@njit(cache=True)
def rot(ok,rank,cl,atr,ext,aw,bw,K,Kx,ka,extx,tz,cool,fill):
    T,N=cl.shape; W=np.zeros((T,N)); h=np.zeros(N); hi=np.zeros(N); cd=np.zeros(N); lk=np.zeros(N)
    for t in range(1,T):
        for i in range(N):
            if cd[i]>0: cd[i]-=1
            if h[i]>0:
                hi[i]=max(hi[i],cl[t,i]); 
                if ext[t,i]>extx: lk[i]=1
                stop=cl[t,i]<hi[i]-ka*atr[t,i] or (lk[i]>0 and cl[t,i]<hi[i]*(1-tz))
                if stop: cd[i]=cool
                if stop or not ok[t,i] or not(rank[t,i]<=Kx) or aw[t]<=0: h[i]=0; lk[i]=0
        n=int(h.sum())
        if aw[t]>0:
            for r in range(1,K+1):
                if n>=K: break
                for i in range(N):
                    if rank[t,i]==r and ok[t,i] and h[i]==0 and cd[i]==0: h[i]=1; hi[i]=cl[t,i]; n+=1; lk[i]=0
        s=0.
        for i in range(N): W[t,i]=h[i]/K*aw[t]; s+=W[t,i]
        W[t,0]=bw[t]*(1-aw[t]) + (bw[t]*(aw[t]-s) if fill else 0.)
    return W
def rotator(K=3,Kx=6,ka=99.,capb=1.,vt=0.,ext=99.,tz=.15,cool=0,fill=True,gate='avg',score='ens',btcreg='sma50',thr=.5):
    A={'breadth':(br>thr)*1.,'eth':eb*1.,'both':((br>thr)&eb)*1.,'avg':((br>thr)*1.+eb*1.)/2,'none':b*0+1}[gate]
    B={'sma50':g50*1.,'don20':don(b,20,10),'donens':donens(b),'sma100':(b>b.rolling(100).mean())*1.}[btcreg]
    s=SC[score]; ok=ealt&(C/C.shift(28)>1)&ma; rk=s.where(ok).rank(axis=1,ascending=False,method='first')
    rke=s.where(ealt).rank(axis=1,ascending=False,method='first')
    # entry rank among ok coins; hold while coin still ok and within Kx of ok ranks
    W=pd.DataFrame(rot(ok.to_numpy(),rk.fillna(1e9).to_numpy(),C.to_numpy(),atr.to_numpy(),ext50.fillna(0).to_numpy(),(A*(B>0)).to_numpy(float),np.ones(len(b)),K,Kx,ka,ext,tz,cool,fill),C.index,C.columns)
    W=W.mul(B,axis=0)
    if capb<1: W=W.mul(np.where(g200,1.,capb),axis=0)
    if vt>0: pv=(W*vol).sum(axis=1); W=W.mul((vt/pv.where(pv>0)).clip(upper=1).fillna(1),axis=0)
    return W
