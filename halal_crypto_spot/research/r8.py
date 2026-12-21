import sys; sys.path[:0]=['/home/user/My-owns/halal_crypto_spot','/home/user/My-owns/halal_crypto_spot/research']
from tl import *; print(HDR); part=sys.argv[1]
G={f'don{n}/{n//2}':don(b,n,n//2) for n in(14,20,26,34,45,60)}; G['donens']=dB; G['g50*g']=g50*1.
def ens3(ns): return sum(don(b,n,n//2) for n in ns)/len(ns)
G['ens(15,20,30)']=ens3((15,20,30)); G['ens(15,30,60)']=ens3((15,30,60))
if part=='a':
    for k,g in G.items(): run(f'TL relw N5/10 top30 gate {k}',TL(5,10,relw=True,gate=g,topn=30))
    g=G['ens(15,30,60)']
    for tv in(.2,.3,.4,.7): run(f'TL gate ens3 tv{tv}',TL(5,10,tv,relw=True,gate=g,topn=30))
    for N,Nx in((3,6),(4,8),(6,12),(8,16)): run(f'TL gate ens3 N{N}/{Nx}',TL(N,Nx,relw=True,gate=g,topn=30))
    for c in(0.,.5): run(f'TL gate ens3 capb{c}',TL(5,10,relw=True,gate=g,topn=30,capb=c))
    run('TL gate ens3 norel',TL(5,10,gate=g,topn=30))
if part=='b':
    import common
    liq=adv.where(elig).rank(axis=1,ascending=False)
    def RR(g,K=4,Kx=10,ivol=False,capb=1.,topn=30,ext=99.,tz=.2,gate='avg',vt=0.,score='ens',thr=.5,ka=99.):
        A={'breadth':(br>thr)*1.,'eth':eb*1.,'avg':((br>thr)*1.+eb*1.)/2}[gate]
        ok=ealt&(liq<=topn)&(C/C.shift(28)>1)&ma; rk=SC[score].where(ok).rank(axis=1,ascending=False,method='first').fillna(1e9)
        W=pd.DataFrame(rot(ok.to_numpy(),rk.to_numpy(),C.to_numpy(),atr.to_numpy(),ext50.fillna(0).to_numpy(),(A*(g>0)).to_numpy(float),np.ones(len(b)),K,Kx,ka,ext,tz,0,True),C.index,C.columns).mul(g,axis=0)
        if ivol: # per-coin vol cap: risk per slot never above tv
            a=W.drop(columns='BTC'); a2=a*(ivol/vol.drop(columns='BTC')).clip(upper=1).fillna(0); W=pd.concat([W.BTC,a2],axis=1)[W.columns]
        if capb<1: W=W.mul(np.where(g200,1.,capb),axis=0)
        if vt>0: pv=(W*vol).sum(axis=1); W=W.mul((vt/pv.where(pv>0)).clip(upper=1).fillna(1),axis=0)
        return W
    for k,g in G.items(): run(f'RR K4/10 gate {k}',RR(g))
    g=G['ens(15,30,60)']
    for K,Kx in((3,8),(5,10),(6,12)): run(f'RR ens3 K{K}/{Kx}',RR(g,K,Kx))
    for iv in(.6,.8,1.,1.3): run(f'RR ens3 ivol{iv}',RR(g,ivol=iv))
    for c in(0.,.5): run(f'RR ens3 capb{c}',RR(g,capb=c))
    for e,z in((2.,.15),(2.,.25),(2.5,.2)): run(f'RR ens3 toplock{e}/{z}',RR(g,ext=e,tz=z))
    for t in(.35,.65): run(f'RR ens3 breadth thr{t}',RR(g,thr=t))
    for gg in('breadth','eth'): run(f'RR ens3 altgate {gg}',RR(g,gate=gg))
    for v in(.6,.8): run(f'RR ens3 volT{v}',RR(g,vt=v))
if part=='c':
    g=G['ens(15,30,60)']; volb=vol.BTC
    for nm,x in {'donens(10-90)':dB,'ens3(15,30,60)':g,'don20':G['don20/10']}.items():
        for t in(.6,.8,1.): run(f'BTC {nm} vt{t}',one(x*(t/volb).clip(upper=1)))
    # Core: BTC trend + ETH/BTC tilt (top-2 majors only)
    e=C.ETH; ge=ens3((15,30,60))*0+sum(don(e,n,n//2) for n in(15,30,60))/3; ve=vol.ETH
    for t in(.6,.8,1.):
        W=one(g*(t/volb).clip(upper=1)); w2=(ge*(t/ve).clip(upper=1)).where(eb,0)*(g>0); W['ETH']=.5*w2; W['BTC']=W['BTC']*(1-.5*(w2>0)); run(f'BTC core + ETH tilt when ETHBTC up vt{t}',W)
        run(f' .. bearcap .5 vt{t}',W.mul(np.where(g200,1.,.5),axis=0))
