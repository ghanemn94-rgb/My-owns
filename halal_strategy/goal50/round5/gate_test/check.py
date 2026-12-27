import os,sys; B=os.getcwd(); os.environ['COINS_DIR']=B+'/nb/gate'; sys.path[:0]=[B,B+'/lib']; import numpy as np,pandas as pd,evaluate5 as e,coins; from coins import stats
D=coins.load(); m=e.load('tracks/stack'); P0=m.params; sym=np.array([str(x).split('#')[0] for x in np.load('nb/gate/coins.npz')['ent']]); el=pd.read_parquet('nb/gate.parquet').sort_values(['sym','date'])
el['lq']=el.groupby('sym').qv.transform(lambda x:x.rolling(30,min_periods=25).median()); el['age']=el.groupby('sym').cumcount()+1; seen=set(el[(el.age>=90)&(el.lq>=5e5)&(el.date>='2020-12-31')].sym)
fl=[P0(k)['floor'] for k in range(41)]; print('neighbour floors $m: min %.2f max %.2f'%(min(fl)/1e6,max(fl)/1e6)); print('coins in panel',len(set(sym))-1,'whose names I reviewed',len(set(sym)&seen))
def ledger(W,a,b,fee=.0015):
    """own cash-and-units book written apart from coins.sim: weights of close t traded at open t+1"""
    i0=D.idx.searchsorted(pd.Timestamp(a)); i1=D.idx.searchsorted(pd.Timestamp(b),'right')-1; cash=1.; u=np.zeros(D.C.shape[1]); lp=np.zeros(D.C.shape[1]); out=[]
    for t in range(i0,i1+1):
        o=D.O[t]; ok=np.isfinite(o)&(o>0); px=np.where(ok,o,lp); eq=cash+(u*px).sum(); tg=np.nan_to_num(W[t-1])*eq; d=np.where(ok,tg-u*px,0.); d[(~ok)]=0
        s=np.minimum(d,0); cash+=-s.sum()-fee*-s.sum(); by=np.maximum(d,0); k=min(1.,cash/(by.sum()*(1+fee))) if by.sum()>0 else 0; by=by*k; cash-=by.sum()*(1+fee); u=np.where(ok,u+(s+by)/np.where(ok,o,1),u); u[np.abs(u*px)<1e-12]=0
        c=D.C[t]; lp=np.where(np.isfinite(c),c,px); out.append(cash+(u*lp).sum())
    n=np.array([1.]+out); return 100*(n[-1]**(365/(len(n)-1))-1),100*(n/np.maximum.accumulate(n)-1).min()
for div in(1,6):
    def par(d=0,div=div): p=dict(P0(d)); p['floor']=p['floor']/div; return p
    m.params=par; m._weights.cache_clear(); W,_=m._weights(0,('t2',)); un=set()
    for k in range(41): w,_=m._weights(k,('t2',)); un|=set(sym[(np.nan_to_num(w)>.004).any(0)])-seen
    print(f'floor/{div}: names ever held in any of 41 runs but never reviewed:',len(un),sorted(un)[:60])
    for a in('2021-01-01','2022-01-01'): n=m.build(a,'2026-11-30',mods=('t2',)); L=ledger(W,a,'2026-11-30'); print('  ',a[:4],'engine %.1f DD %.0f | own ledger (daily rebalance) %.1f DD %.0f'%(stats(n)['cagr'],stats(n)['dd'],*L))
