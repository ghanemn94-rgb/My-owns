"""Averages of models, buffer, smoothing, market state. Exploration as it was run; predictions are read from the folder B_DIR."""
import os, sys; DIR = os.environ.get('B_DIR', '/tmp/claude-0/s/746854440310/scratchpad/design_b/')
from acct import *; from ic import daily_ic
S=DIR
P=load_panel(); X=features(P,load_ext(),load_index(dates=P.dates)); T,C=P.close.shape
L=lambda m,d='pred': np.load(f'{S}{d}/{m}.npy').astype(float)
def z(a): s=np.nanstd(a,1,keepdims=True); return (a-np.nanmean(a,1,keepdims=True))      # day-demeaned
D={h:L(f'gbm_dem_{h}') for h in (1,3,5,10,20)}; R={h:L(f'gbm_rank_{h}') for h in (1,3,5,10,20)}
def rs(h): r=R[h]; return r*np.nanstd(D[h][P.i0:])/np.nanstd(r[P.i0:])
SC={'d35':(D[3]/3+D[5]/5)/2,'d3_10':(D[3]/3+D[5]/5+D[10]/10)/3,'d1_10':(D[1]/1+D[3]/3+D[5]/5+D[10]/10)/4,'dr3_10':sum(D[h]/h+rs(h)/h for h in (3,5,10))/6,'dr1_10':sum(D[h]/h+rs(h)/h for h in (1,3,5,10))/8,
 'big':(D[3]/3+D[5]/5+D[10]/10+L('gbm_demL_3','pred3')/3+L('gbm_demL_5','pred3')/5+L('gbm_demB_5','pred2')/5+L('gbm_demS5_5','pred2')/5+rs(3)/3+rs(5)/5)/9}
em=np.cumsum(np.log1p(np.nan_to_num(X['m_r1'][:,0]))); ma=lambda n: np.where(em>pd.Series(em).rolling(n).mean().values,1.,-1.); b60=np.clip(np.nan_to_num(X['b60'],nan=1.),.3,2.)
def go(s,k,dl,out,inn,mv=None,ema=0,full=True,**kw):
    if ema: s=np.where(np.isfinite(s),pd.DataFrame(s).ewm(halflife=ema,ignore_na=False).mean().values,np.nan)
    s=np.where(universe(P,mv or minval(k)),s,np.nan); kth=-np.sort(-np.nan_to_num(s,nan=-9.),1)[:,k-1]; ex=(~(s>=kth[:,None]-dl)|(s<out))&P.tradable; en=np.where(s>inn,s,np.nan); o={}
    for sp in ('A','B','all'):
        a,e=parts(P)[sp]
        for cst in ((0.,.002,.004) if full else (.002,)):
            R0=simulate_slots(P,en,ex,slots=k,cost=cst,start=a,end=e,**kw); o[sp+{0.:'0',.002:'',.004:'x2'}[cst]]=pday(R0['equity'])
            if cst==.002: q=summ(R0)
    o.update(avg=q['avg'],dd=q['dd'],n=q['n'],tr=q['tr']); return o
if __name__=='__main__':
    U=universe(P,3e6); yr=pd.DatetimeIndex(P.dates).year.values; rows=[]
    for n,s in SC.items(): ic=daily_ic(s,target(P,5),U); print(n,'IC5 by year',{int(y):round(np.nanmean(ic[(yr==y)&(np.arange(T)>=P.i0)]),3) for y in range(2010,2021)},'sd bp',round(1e4*np.nanstd(s[P.i0:]),2))
    for n,s in SC.items():
        sd=np.nanstd(s[P.i0:])
        for tm in ('none','ma10'):
            s1=s+(.0008*ma(10)[:,None]*b60 if tm=='ma10' else 0.)
            for k in (3,5,8,12):
                for dl in (.5,1.,1.5,2.):
                    for ema in (0,1,3):
                        rows.append(dict(sc=n,tm=tm,k=k,dl=dl,ema=ema,**go(s1,k,dl*sd,*((0.,.001) if tm=='ma10' else (-9,-9)),ema=ema)))
    Q=pd.DataFrame(rows); Q['mn']=Q[['A','B']].min(axis=1); Q.to_csv(S+'ens.csv',index=False); pd.set_option('display.width',220); print(len(Q)); print(Q.sort_values('mn',ascending=False).head(20).round(3).to_string(index=False)); print(Q.sort_values('all0',ascending=False).head(6).round(3).to_string(index=False))
    for g in ('sc','tm','k','dl','ema'): print(Q.groupby(g)[['A0','A','Ax2','B0','B','Bx2','all','allx2','dd']].median().round(3))
