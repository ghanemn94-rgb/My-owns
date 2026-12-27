"""independent dollar ledger (share counts, plain loops, no shared engine) for the central setting of each opened track: decide at close t, fill at the open of t+1"""
import os,sys,pickle,numpy as np,pandas as pd; B=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[B,B+'/lib']; k=sys.argv[1]; Z=np.load(os.environ['COINS_DIR']+'/coins.npz'); idx=pd.DatetimeIndex(Z['cal']); O,C=Z['o'].astype('f8'),Z['c'].astype('f8')
import evaluate5 as e; m=e.load(f'{B}/tracks/{k}'); x3=None; band=.02
if k=='stack': W,x3=m._weights(0,tuple(m.MODS))
elif k=='adaptive': W=m.target(); band=.005
else: W=m.weights(0)
W=np.nan_to_num(np.asarray(W,'f8')); a,b=sys.argv[2],sys.argv[3]; i0,i1=idx.get_loc(pd.Timestamp(a)),idx.get_loc(pd.Timestamp(b)); cash=25000.; sh={}; last={}; miss={}; nav=[25000.]; trades=0; fees=0.
for t in range(i0): 
    for j in np.flatnonzero(np.isfinite(C[t])): last[j]=C[t,j]
for t in range(i0,i1+1):
    w=W[t-1]; px=lambda j: O[t,j] if np.isfinite(O[t,j]) else last[j]; eq=cash+sum(n*px(j) for j,n in sh.items()); buy=[]
    for j in sorted(set(sh)|set(np.flatnonzero(w>0))):
        if not np.isfinite(O[t,j]): continue
        d=w[j]*eq-sh.get(j,0.)*O[t,j]
        if d<0 and (w[j]<=0 or -d>band*eq):
            cash-=d*(1-.0015); fees-=d*.0015; trades+=1; sh[j]+=d/O[t,j]
            if w[j]<=0: del sh[j]
        elif d>0 and w[j]>0 and (j not in sh or d>band*eq): buy.append((j,d))
    need=sum(d for _,d in buy)*1.0015; f=min(1.,max(cash,0)/need) if need>0 else 0
    for j,d in buy: cash-=f*d*1.0015; fees+=f*d*.0015; trades+=1; sh[j]=sh.get(j,0.)+f*d/O[t,j]
    for j in np.flatnonzero(np.isfinite(C[t])): last[j]=C[t,j]; miss[j]=0
    for j in list(sh):
        if not np.isfinite(C[t,j]):
            miss[j]=miss.get(j,0)+1
            if miss[j]>=5: cash+=sh.pop(j)*last[j]*.9*(1-.0015); print('dead coin cashed',Z['ent'][j],idx[t].date())
    v=cash+sum(n*last[j] for j,n in sh.items())
    if x3 is not None: x=v*x3[t-1]*(m.FEE3-m.FEE); s=1-x/v; cash*=s; sh={j:n*s for j,n in sh.items()}; v-=x     # the bounce module's extra cost
    nav.append(v)
n=pd.Series(nav,idx[i0-1:i1+1]); r=m.build(a,b); g=np.abs(n/25000/r-1).max(); y=(n.index[-1]-n.index[0]).days/365.25
print(f'{k} ledger: $25,000 -> ${n.iloc[-1]:,.0f}  {100*((n.iloc[-1]/25000)**(1/y)-1):.2f}%/yr, engine {100*(r.iloc[-1]**(1/y)-1):.2f}, largest gap {g:.1e}, trades {trades}, largest sum of weights {W.sum(1).max():.4f}')
