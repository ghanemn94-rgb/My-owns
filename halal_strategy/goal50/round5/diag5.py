"""after the opening: why it failed (description only, nothing is chosen from this)"""
import sys,os; B=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[B,B+'/lib']; import numpy as np,pandas as pd,coins,evaluate5 as e; from coins import stats,yearly
D=coins.load(); m=e.load(B+'/tracks/stack'); T,N=D.C.shape; P=[('2021-01-01','2026-11-30'),('2022-01-01','2026-11-30')]; f=lambda n:f"{stats(n)['cagr']:.1f}%/yr DD {stats(n)['dd']:.0f}"
for mods in (('t1',),('t2',),('t3',)):
    try: print(mods,[f(m.build(a,b,mods=mods)) for a,b in P],yearly(m.build(*P[0],mods=mods)))
    except Exception as x: print(mods,'ERR',x,m.MODS); break
EL=D.EL.copy(); EL[:,D.btc]=False; w=EL/np.maximum(EL.sum(1,keepdims=True),1); print('all eligible alts, equal',[f(coins.sim(D,w,a,b,band=0)) for a,b in P],yearly(coins.sim(D,w,*P[0],band=0)))
W=np.zeros((T,N)); W[:,D.btc]=1; print('BTC held',[f(coins.sim(D,W,a,b)) for a,b in P],yearly(coins.sim(D,W,*P[0]))); print('BTC>SMA50',[f(e.btc50(D,a,b)) for a,b in P],yearly(e.btc50(D,*P[0])))
C=pd.DataFrame(D.C); O=pd.DataFrame(D.O).ffill(limit=5); r28=(C/C.shift(28)-1).values; nh=(C/pd.DataFrame(D.H).rolling(28,min_periods=22).max()).values; fw=(O.shift(-6)/O.shift(-1)-1).values; y=D.idx.year.values
for yr in range(2018,2027):
    q=(y==yr)[:,None]&EL&np.isfinite(fw)&np.isfinite(r28)&np.isfinite(nh); a=q&(r28>0)&(nh>.95); b=q&(r28>0)&(nh<=.95); print(yr,'5-day return: winners at high %.2f%%  winners off high %.2f%%  all %.2f%%  n %d'%(100*fw[a].mean(),100*fw[b].mean(),100*fw[q].mean(),a.sum()))
# hindsight: how many coins themselves made 60% a year
for a,b in P:
    i,j=D.idx.get_loc(pd.Timestamp(a)),D.idx.get_loc(pd.Timestamp(b)); s=D.EL[i-1]; last=pd.DataFrame(D.C[:j+1]).ffill().values[-1]; g=(last/D.C[i-1])[s]; yy=(D.idx[j]-D.idx[i-1]).days/365.25; c=100*(g**(1/yy)-1); o=np.argsort(-c); print(a[:4],'coins tradable at the start',s.sum(),'made>=60%/yr',(c>=60).sum(),'>=20%',(c>=20).sum(),'lost money',(c<0).sum(),'median %.0f%%/yr'%np.median(c),'top',[(D.ent[s][k],round(c[k])) for k in o[:5]])
