import sys; sys.path.insert(0,'/home/user/My-owns/halal_crypto_spot')
from research_lib import *
sys.path.insert(0,'/home/user/My-owns/halal_crypto_spot/research'); from common import *; print(HDR)
# weekday-phase luck of weekly momentum
def wk(m,K,ph,gate): 
    r=m.where(ealt&(m>0)).rank(axis=1,ascending=False); W=((r<=K).astype(float)/K).mul(gate.astype(float),axis=0); W.loc[(np.arange(len(W))+ph)%7!=0]=np.nan; return W.ffill().fillna(0)
for lb in(7,14,28,56):
    m=C/C.shift(lb)-1; x=[run(f'phase{p} mom{lb}',wk(m,3,p,g50),show=False)[1] for p in range(7)]
    g=[s['17-20']['daily_geo'] for s in x]; g2=[s['18-20']['daily_geo'] for s in x]; print(f'mom{lb} weekday phases 17-20: {min(g):.3f}..{max(g):.3f} mean {np.mean(g):.3f} | 18-20: {min(g2):.3f}..{max(g2):.3f} mean {np.mean(g2):.3f}')
# rotation w/ modules
base=dict(K=3,Kx=6,ka=99.,capb=1.,vt=0.,ext=99.,tz=.15,cool=0,fill=True)
def rr(n,**k): p={**base,**k}; return run(n,rotator(**p))
rr('rot base')
for k in(dict(Kx=3),dict(Kx=10),dict(K=1,Kx=3),dict(K=2,Kx=4),dict(K=5,Kx=10),dict(fill=False)): rr(f'rot {k}',**k)
for a in(2.,3.,4.,6.): rr(f'rot atr trail {a}',ka=a)
for c in(0.,.5,): rr(f'rot bear cap {c}',capb=c)
for v in(.5,.7,.9,1.2): rr(f'rot volT {v}',vt=v)
