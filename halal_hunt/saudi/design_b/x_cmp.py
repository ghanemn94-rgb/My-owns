"""Rank correlation, mean return of the top names and buffered accounts of saved predictions. Exploration as it was run; predictions are read from the folder B_DIR."""
import os, sys; DIR = os.environ.get('B_DIR', '/tmp/claude-0/s/746854440310/scratchpad/design_b/')
from acct import *; from ic import daily_ic; import glob
S=DIR
P=load_panel(); U=universe(P,3e6); yr=pd.DatetimeIndex(P.dates).year.values; ok=np.arange(len(yr))>=P.i0; A=ok&(yr<2017); B=yr>=2017
nob=np.zeros(P.open.shape,bool); nob[:-1]=P.lu_open[1:]|~P.tradable[1:]
def rep(nm,p,h):
    y=target(P,h); ic=daily_ic(p,y,U); yy=np.where(nob,np.nan,y); r=pd.DataFrame(np.where(U,p,np.nan)).rank(axis=1,ascending=False,method='first').values
    o='IC %.3f|%.3f '%(np.nanmean(ic[A]),np.nanmean(ic[B]))+' '.join('top%d %.1f|%.1f'%(k,1e4*np.nanmean(yy[A][r[A]<=k])/h,1e4*np.nanmean(yy[B][r[B]<=k])/h) for k in (1,3,5,10))
    q=[]
    for k in (3,5,10):
        s=np.where(universe(P,minval(k)),p,np.nan); sd=np.nanstd(p[P.i0:]); kth=-np.sort(-np.nan_to_num(s,nan=-9.),1)[:,k-1]; ex=~(s>=kth[:,None]-sd)&P.tradable
        q.append('k%d '%k+'|'.join('%.3f'%pday(simulate_slots(P,s,ex,slots=k,cost=c,start=parts(P)[sp][0],end=parts(P)[sp][1])['equity']) for sp in 'AB' for c in (0,.002)))
    print(f'{nm:14s}',o,' || ',' '.join(q),flush=True)
if __name__=='__main__':
    for f in sorted(glob.glob(S+'pred*/'+sys.argv[1])):
        nm=os.path.basename(f)[:-4]; rep(nm,np.load(f).astype(float),int(nm.split('_')[2]))
