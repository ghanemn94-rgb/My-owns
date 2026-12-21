import sys; sys.path[:0]=['/home/user/My-owns/halal_crypto_spot','/home/user/My-owns/halal_crypto_spot/research']
from common import *; print(HDR)
DE=donens(C); isb=pd.Series(C.columns=='BTC',C.columns); g100=b>b.rolling(100).mean(); dB=donens(b)
@njit(cache=True)
def pick(rk,ok,N0,Nx):
    T,N=rk.shape; H=np.zeros((T,N)); h=np.zeros(N)
    for t in range(T):
        for i in range(N):
            if h[i]>0 and not(ok[t,i] and rk[t,i]<=Nx): h[i]=0
        n=int(h.sum())
        for r in range(1,N0+1):
            if n>=N0: break
            for i in range(N):
                if rk[t,i]==r and ok[t,i] and h[i]==0: h[i]=1; n+=1
        H[t]=h
    return H
def TL(N0=5,Nx=5,tv=.5,cap=.34,topn=20,relw=False,gate=g50*1.,mom=28,smin=0.,capb=1.,pv=0.,sc='de'):
    liq=adv.where(elig).rank(axis=1,ascending=False); u=elig&(liq<=topn); s=DE.where(u,0)
    if relw: s=s.where(ma|isb,0)
    m=C/C.shift(mom)-1 if mom>0 else sum((C/C.shift(k)-1).where(u).rank(axis=1,pct=True) for k in(7,14,28,56,90))/5
    key=(s*1000+m) if sc=='de' else m
    ok=(s>smin); rk=key.where(ok).rank(axis=1,ascending=False,method='first').fillna(1e9)
    h=pd.DataFrame(pick(rk.to_numpy(),ok.to_numpy(),N0,Nx),C.index,C.columns)
    w=(h*s*tv/vol).clip(upper=cap).fillna(0); w=w.div(w.sum(axis=1).clip(lower=1),axis=0).mul(gate,axis=0)
    if capb<1: w=w.mul(np.where(g200,1.,capb),axis=0)
    return w
R=lambda n,**k: run('TL '+n,TL(**k))
R('base5'); R('hyst Nx8',Nx=8); R('hyst Nx10',Nx=10); R('hyst Nx15',Nx=15); R('N3 Nx6',N0=3,Nx=6); R('N4 Nx8',N0=4,Nx=8); R('N8 Nx15',N0=8,Nx=15)
for t in(10,15,30,40): R(f'top{t}liq Nx10',Nx=10,topn=t)
for tv in(.2,.3,.8): R(f'tv{tv} Nx10',Nx=10,tv=tv)
R('cap.25',Nx=10,cap=.25); R('cap.5',Nx=10,cap=.5)
R('relw',Nx=10,relw=True); R('relw N3',N0=3,Nx=6,relw=True)
R('gate donensBTC',Nx=10,gate=dB); R('gate sma100',Nx=10,gate=g100*1.); R('gate don20',Nx=10,gate=don(b,20,10)); R('capb.5',Nx=10,capb=.5); R('relw capb.5',Nx=10,relw=True,capb=.5)
for m in(14,56,0): R(f'mom{m}',Nx=10,mom=m)
R('score=mom only',Nx=10,sc='m')
