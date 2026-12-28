"""Market state added to the scores. Exploration as it was run; predictions are read from the folder B_DIR."""
import os, sys; DIR = os.environ.get('B_DIR', '/tmp/claude-0/s/746854440310/scratchpad/design_b/')
from acct import *
D=DIR + 'pred/'; P=load_panel(); X=features(P,load_ext(),load_index(dates=P.dates)); T,C=P.close.shape
L=lambda m: np.load(D+m+'.npy').astype(float)
p={h:L(f'gbm_dem_{h}') for h in (1,3,5,10,20)}
SC={'p3':p[3]/3,'p5':p[5]/5,'e135':(p[1]+p[3]/np.sqrt(3)+p[5]/np.sqrt(5))/3/np.sqrt(5)*1.0,'e3_10':(p[3]/3+p[5]/5+p[10]/10)/3,'e_all':(p[1]/1+p[3]/3+p[5]/5+p[10]/10+p[20]/20)/5}
for k,s in SC.items(): print(k,'sd per day bp',1e4*np.nanstd(s[P.i0:]))
em=np.cumsum(np.log1p(np.nan_to_num(X['m_r1'][:,0]))); b=np.clip(np.nan_to_num(X['b60'],nan=1.),.3,2.)
st={'none':np.zeros(T),'r5':np.where(X['m_r5'][:,0]>0,1.,-1.),'ma10':np.where(em>pd.Series(em).rolling(10).mean().values,1.,-1.),'ma20':np.where(em>pd.Series(em).rolling(20).mean().values,1.,-1.)}
rows=[]
def go(s,k,dl,out,inn,mv=None,**kw):
    s=np.where(universe(P,mv or minval(k)),s,np.nan); kth=-np.sort(-np.nan_to_num(s,nan=-9.),1)[:,k-1]; ex=(~(s>=kth[:,None]-dl)|(s<out))&P.tradable; en=np.where(s>inn,s,np.nan); o={}
    for sp in ('A','B','all'):
        a,z=parts(P)[sp]
        for cst in (0.,.002):
            R=simulate_slots(P,en,ex,slots=k,cost=cst,start=a,end=z,**kw); o[sp+('0' if cst==0 else '')]=pday(R['equity'])
    q=summ(R); o.update(avg=q['avg'],dd=q['dd'],n=q['n'],tr=q['tr'],pos=R['npos'].mean()/k); return o
if __name__=='__main__':
    for sn in SC:
        sd=np.nanstd(SC[sn][P.i0:])
        for tn in st:
            for mu in ((0.,) if tn=='none' else (.0008,.0015)):
                s=SC[sn]+mu*st[tn][:,None]*b
                for k in (1,3,5):
                    for dl in (1.,2.):
                        for out,inn in ((-9,-9),(-.0005,.0005),(0,.001)): 
                            rows.append(dict(sc=sn,tm=tn,mu=mu,k=k,dl=dl,out=out,inn=inn,**go(s,k,dl*sd,out,inn)))
    R=pd.DataFrame(rows); R['mn']=R[['A','B']].min(axis=1); R.to_csv(DIR + 'timing.csv',index=False); pd.set_option('display.width',220)
    print(len(R)); print(R.sort_values('mn',ascending=False).head(25).round(3).to_string(index=False)); print(R.groupby(['tm','mu','out'])[['A','B','all','dd']].median().round(3)); print(R.groupby(['sc','k','dl'])[['A','B','all','dd']].median().round(3))
