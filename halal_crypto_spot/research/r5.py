import sys; sys.path.insert(0,'/home/user/My-owns/halal_crypto_spot')
from research_lib import *
sys.path.insert(0,'/home/user/My-owns/halal_crypto_spot/research'); from common import *; print(HDR)
# cross-asset trend ensemble (every eligible coin scored on its own Donchian ensemble), inverse-vol weights
DE=donens(C); 
def tens(topn=20,tv=.5,nmax=None,gate=None,cap=.34,relw=False,sc=None):
    liq=adv.where(elig).rank(axis=1,ascending=False); u=elig&(liq<=topn); s=(DE if sc is None else sc).where(u,0)
    if relw: s=s.where(ma|(pd.Series(C.columns=='BTC',C.columns)),0)
    w=(s*tv/vol).clip(upper=cap); 
    if nmax: r=(s*1000+C/C.shift(28)).where(s>0).rank(axis=1,ascending=False); w=w.where(r<=nmax,0)
    w=w.fillna(0); tot=w.sum(axis=1); w=w.div(tot.clip(lower=1),axis=0)
    if gate is not None: w=w.mul(gate,axis=0)
    return w
for n in(5,10,20,40): run(f'trendens top{n}liq tv.5',tens(n))
for tv in(.15,.25,1.): run(f'trendens top20 tv{tv}',tens(20,tv))
run('trendens top20 gate50',tens(20,.5,gate=g50*1.)); run('trendens top20 rel',tens(20,.5,relw=True)); run('trendens top20 rel gate50',tens(20,.5,relw=True,gate=g50*1.))
for m in(3,5,8): run(f'trendens top20 nmax{m} gate50',tens(20,.5,m,gate=g50*1.))
# washout / capitulation module, standalone on BTC, ETH and alts
def hold(sig,d): return sig.astype(float).rolling(d,min_periods=1).max()
r5=C/C.shift(5)-1; dd90=C/C.rolling(90,min_periods=60).max()-1
for th in(-.25,-.35):
    for d in(5,20): run(f'BTC washout 5d<{th} hold{d}',one(hold(r5.BTC<th,d)))
for n,dn in((200,.6),(200,.7)): run(f'BTC deep Mayer<{dn} hold60',one(hold(b/b.rolling(n).mean()<dn,60)))
z=V2/V2.rolling(20).mean()
for th in(-.35,-.5):
    for d in(5,20):
        h=hold((r5<th)&(z>1.5)&elig,d).where(C.notna(),0)*elig; run(f'any-coin washout 5d<{th} vol hold{d}',h.div(h.sum(axis=1).clip(lower=3),axis=0))
# reversal bounce after capitulation: wait for close>SMA10 again
