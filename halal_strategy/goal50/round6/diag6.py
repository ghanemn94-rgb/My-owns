"""Description after the opening of round 6. Nothing here can count as a pass."""
import os,sys; R=os.path.dirname(os.path.abspath(__file__)); os.environ['COINS_DIR']=R+'/sealed'; sys.path[:0]=[R,R+'/lib']; import numpy as np,pandas as pd,coins,info; from coins import stats,yearly
D=coins.load(); E=D.EL; W=[('2021-01-01','2023-12-31'),('2024-01-01','2026-11-30')]; f=lambda n:f"{stats(n)['cagr']:.0f}% DD {stats(n)['dd']:.0f}"
c=pd.Series(D.C[:,D.btc]); up=(c>c.rolling(50).mean()).values
BAND=dict(crowd=.005,news=.002)          # each track's own trade threshold
def only(e): V=np.zeros(D.C.shape); V[:,D.btc]=e; return V
al=E/np.maximum(E.sum(1,keepdims=True),1); print('all eligible coins, always held:',[f(coins.sim(D,al,a,b,band=0)) for a,b in W],'| under BTC>SMA50:',[f(coins.sim(D,al*up[:,None],a,b,band=.002)) for a,b in W],'| BTC itself under BTC>SMA50:',[f(coins.sim(D,only(up*1.),a,b)) for a,b in W],'| BTC held:',[f(coins.sim(D,only(np.ones(len(c))),a,b)) for a,b in W])
for t in sys.argv[1:]:
    w=np.load(f'opened/{t}_w.npz')['w'].astype(float); e=np.minimum(w.sum(1),1); print(t,'own book',[f(coins.sim(D,w/np.maximum(w.sum(1,keepdims=True),1),a,b,band=BAND.get(t,.02))) for a,b in W],'| same timing, bitcoin only',[f(coins.sim(D,only(e),a,b)) for a,b in W],'| on days BTC<SMA50 only: book',[f(coins.sim(D,w*(~up)[:,None]/np.maximum(w.sum(1,keepdims=True),1),a,b,band=BAND.get(t,.02))) for a,b in W],'bitcoin',[f(coins.sim(D,only(e*~up),a,b)) for a,b in W])
i=D.idx.searchsorted(pd.Timestamp('2024-01-01')); k=np.flatnonzero(E[i-1]); last=np.array([D.C[i:,j][np.isfinite(D.C[i:,j])][-1] if np.isfinite(D.C[i:,j]).any() else np.nan for j in k]); y=(D.idx[-1]-D.idx[i]).days/365.25; g=100*((last/D.O[i,k])**(1/y)-1); o=np.argsort(-g); print('held from 2024-01-01:',len(k),'coins; >=60%/yr:',int((g>=60).sum()),'>=20%:',int((g>=20).sum()),'>0:',int((g>0).sum()),'median %.0f%%'%np.nanmedian(g),[(D.sym[k[j]],round(g[j])) for j in o[:6]])
M=info.market(D,'positioning'); s=pd.Series(M['fund_share_neg']).rolling(7).mean().values; on=(~up)&(s>=.4)
O=D.O; nx=np.full(O.shape,np.nan); nx[:-8]=O[8:]/O[1:-7]-1; ew=np.nanmean(np.where(E,nx,np.nan),1); b=nx[:,D.btc]
for a,z in W: q=(D.idx>=a)&(D.idx<=z)&np.isfinite(ew); st=on&q; print(a[:4],'washed-out days',int(st.sum()),'next 7 days: coins %.1f%% btc %.1f%%'%(100*ew[st].mean(),100*b[st].mean()),'| other falling days: coins %.1f%% btc %.1f%%'%(100*ew[q&~up&~on].mean(),100*b[q&~up&~on].mean()))
