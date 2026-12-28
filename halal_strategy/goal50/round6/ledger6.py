"""Own cash-and-units book, written apart from coins.sim: sells first, weights of close t filled at the open of t+1, trades under `band` of equity skipped, a coin gone for 5 days cashed at 90%."""
import os,sys; R=os.path.dirname(os.path.abspath(__file__)); os.environ['COINS_DIR']=R+'/sealed'; sys.path[:0]=[R,R+'/lib']; import numpy as np,pandas as pd,pickle,coins; from coins import stats
D=coins.load(); BAND=dict(crowd=.005,news=.002,fusion=.005)
def book(W,a,b,band,fee=.0015):
    i0=D.idx.searchsorted(pd.Timestamp(a)); i1=D.idx.searchsorted(pd.Timestamp(b),'right')-1; u={}; lp={}; gone={}; cash=1.; out=[1.]
    for t in range(i0,i1+1):
        w=W[t-1]; px=lambda j:D.O[t,j] if np.isfinite(D.O[t,j]) else lp[j]; eq=cash+sum(n*px(j) for j,n in u.items()); buy={}
        for j in set(u)|set(np.flatnonzero(w>0)):
            if not np.isfinite(D.O[t,j]): continue
            d=w[j]*eq-u.get(j,0)*D.O[t,j]
            if d<0 and (w[j]<=0 or -d>band*eq): cash+=-d*(1-fee); u[j]+=d/D.O[t,j]; u.pop(j) if w[j]<=0 else None
            elif d>0 and (j not in u or d>band*eq): buy[j]=d
        need=sum(buy.values())*(1+fee); k=min(1.,cash/need) if need>0 else 0
        for j,d in buy.items(): cash-=k*d*(1+fee); u[j]=u.get(j,0)+k*d/D.O[t,j]; lp.setdefault(j,D.O[t,j])
        for j in list(u):
            if np.isfinite(D.C[t,j]): lp[j]=D.C[t,j]; gone[j]=0
            else:
                gone[j]=gone.get(j,0)+1
                if gone[j]>=5: cash+=u.pop(j)*lp[j]*.9*(1-fee)
        out.append(cash+sum(n*lp[j] for j,n in u.items()))
    return np.array(out)
for t in('fusion','crowd','dollar','business','news'):
    W=np.load(f'opened/{t}_w.npz')['w'].astype(float); W/=np.maximum(W.sum(1,keepdims=True),1); n=pickle.load(open(f'opened/{t}.pkl','rb'))['2024-01-01'][0]; m=book(W,'2024-01-01','2026-11-30',BAND.get(t,.02)); print(t,'engine %.2f%% own ledger %.2f%% largest gap %.1e'%(stats(n)['cagr'],100*(m[-1]**(365.25/(len(m)-1))-1),np.abs(m/n.values-1).max()))
