from common import *
G=pd.read_pickle(OUT/'feat.pkl'); G=G[~G.stamp_late&(G.quote=='USD')&(G.ts>='2018')].copy()
L=G[G.k2.isin(['new_spot','new_pair_krw','futures','roadmap','wallet_added'])|(G.k2=='new_pair')].copy()
L['grp']=np.where(L.k2.isin(['new_spot','new_pair_krw']),L.exchange+' spot',L.exchange+' '+L.k2)
L['b']=pd.cut(L.gp,[-1,.05,.1,.15,.2,.25,.3,.4,2])
for m in (60,240): L[f'c{m}']=L[f'r{m}'].clip(-.5,.5)
nb=L[~((L.exchange=='Binance')&(L.k2=='new_spot'))]
print('all but Binance listings, by causal move before the order'); show(nb.groupby('b',observed=True),['r5','r15','r60','r240','r1440'],'gp')
for g,x in nb.groupby('grp'): 
    if (x.gp>.1).sum()>5: print(g); show(x[x.gp>.05].groupby('b',observed=True),['r15','r60','r240'],'gp')
z=nb[(nb.gp>.12)&(nb.gp<.3)]; print('0.12..0.30 by year'); show(z.groupby('y'),['r15','r60','r240'],'y'); z['s']=pd.cut(z.usd_day,[0,1e6,1e7,3e7,1e8,1e12]); show(z.groupby('s',observed=True),['r15','r60','r240'],'size')
b=G[(G.exchange=='Binance')&(G.k2=='new_spot')].copy(); b['b']=pd.cut(b.gp,[-1,.0,.03,.08,.15,.3,2]); show(b.groupby('b',observed=True),['r15','r60','r240'],'BIN gp')
