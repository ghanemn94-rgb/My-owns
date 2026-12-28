"""Accounts that switch only when a held share falls a buffer below the k-th best score. Exploration as it was run; predictions are read from the folder B_DIR."""
import os, sys; DIR = os.environ.get('B_DIR', '/tmp/claude-0/s/746854440310/scratchpad/design_b/')
from acct import *
D=DIR + 'pred/'; P=load_panel(); rows=[]
def hy(p,k,dl,mv,emin=-9.):
    s=np.where(universe(P,mv),p,np.nan); kth=-np.sort(-np.nan_to_num(s,nan=-9.),1)[:,k-1]; ex=~(p>=kth[:,None]-dl)&P.tradable; return np.where(s>emin,s,np.nan),ex
if __name__=='__main__':
    for m in ('gbm_dem_1','gbm_dem_3','gbm_dem_5','gbm_dem_10','gbm_dem_20','gbm_rank_5','gbm_rank_10'):
        p=np.load(D+m+'.npy').astype(float); sd=np.nanstd(p[P.i0:]); 
        for k in (1,3,5,10):
            for q in (.5,1,2,3,4):
                s,ex=hy(p,k,q*sd,minval(k)); o={}
                for sp in ('A','B','all'):
                    a,b=parts(P)[sp]
                    for cst in (0.,.002):
                        R=simulate_slots(P,s,ex,slots=k,cost=cst,start=a,end=b); o[sp+('0' if cst==0 else '')]=pday(R['equity'])
                z=summ(R); rows.append(dict(m=m,k=k,dl=q,**o,avg=z['avg'],dd=z['dd'],n=z['n'],tr=z['tr']))
    R=pd.DataFrame(rows); R['mn']=R[['A','B']].min(axis=1); pd.set_option('display.width',200); print(R.sort_values('mn',ascending=False).head(30).round(3).to_string(index=False)); R.to_csv(DIR + 'hyst.csv',index=False)
    print(R.sort_values('all',ascending=False).head(12).round(3).to_string(index=False))
