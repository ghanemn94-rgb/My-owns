import sys; sys.path.insert(0,'/home/user/My-owns/halal_crypto_spot')
from research_lib import *
from numba import njit
b=C.BTC; V2=V.where(V.notna()|C.isna(),2.5e6); adv=V2.rolling(30,min_periods=20).median(); hist=C.notna().cumsum()
elig=(hist>=200)&(adv>2e6)&C.notna(); rel=C.div(b,axis=0)
tr=pd.DataFrame(np.maximum(H-L,np.maximum((H-C.shift()).abs(),(L-C.shift()).abs())),C.index,C.columns); atr=tr.rolling(20,min_periods=15).mean()
@njit(cache=True)
def slots(entry,score,cl,atr,exitc,on,K,k_atr,maxhold):
    T,N=cl.shape; W=np.zeros((T,N)); held=np.zeros(N); hi=np.zeros(N); age=np.zeros(N)
    for t in range(1,T):
        for i in range(N):
            if held[i]>0:
                hi[i]=max(hi[i],cl[t,i]); age[i]+=1
                if not(cl[t,i]==cl[t,i]) or cl[t,i]<hi[i]-k_atr*atr[t,i] or exitc[t,i] or not on[t] or age[i]>=maxhold: held[i]=0
        n=int(held.sum())
        if on[t]:
            s=np.where(entry[t]&(held==0),score[t],-1e18); s=np.where(s==s,s,-1e18)
            while n<K:
                j=int(np.argmax(s))
                if s[j]<=-1e17: break
                held[j]=1; hi[j]=cl[t,j]; age[j]=0; n+=1; s[j]=-1e18
        for i in range(N): W[t,i]=held[i]/K
    return W
def brk(n,vs,relf,gate,K,ka,mh=9999,x=10,incl_btc=True):
    e=elig&(C>=H.shift().rolling(n,min_periods=n).max())
    if vs: e&=(V2>vs*V2.shift().rolling(20,min_periods=15).mean())
    if relf: e&=(rel>=rel.rolling(n,min_periods=n).max())
    if not incl_btc: e['BTC']=False
    if relf and incl_btc: e['BTC']=elig.BTC&(C.BTC>=H.BTC.shift().rolling(n).max())
    ex=(C<=C.rolling(x).min()) if x else C*0>1
    sc=(C/C.shift(28)-1)
    return pd.DataFrame(slots(e.to_numpy(),sc.to_numpy(),C.to_numpy(),atr.to_numpy(),ex.to_numpy(),gate.to_numpy(),K,ka,mh),C.index,C.columns)
g0=b>0; g50=b>b.rolling(50).mean(); g100=b>b.rolling(100).mean(); print(HDR)
for n in(10,20,30,55): run(f'brk{n} noVol gate50 K3 atr3',brk(n,0,False,g50,3,3.))
for vs in(1.5,2,3): run(f'brk20 vol{vs} gate50 K3 atr3',brk(20,vs,False,g50,3,3.))
for vs in(0,2): run(f'brk20 vol{vs} +REL high gate50 K3',brk(20,vs,True,g50,3,3.))
run('brk20 no gate',brk(20,2,False,g0,3,3.)); run('brk20 gate100',brk(20,2,False,g100,3,3.))
for ka in(2.,4.,5.,99.): run(f'brk20 vol2 gate50 atr{ka}',brk(20,2,False,g50,3,ka))
for K in(1,2,5,8): run(f'brk20 vol2 gate50 K{K}',brk(20,2,False,g50,K,3.))
run('brk20 alts only',brk(20,2,False,g50,3,3.,incl_btc=False)); run('brk20 x5',brk(20,2,False,g50,3,3.,x=5)); run('brk20 x20',brk(20,2,False,g50,3,3.,x=20))
