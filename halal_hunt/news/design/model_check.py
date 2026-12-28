from common import *
from sklearn.linear_model import RidgeCV
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import RandomForestRegressor
G=pd.read_pickle(OUT/'feat.pkl'); G=G[(G.quote=='USD')&~G.stamp_late&(G.ts>='2018')].copy()
X=pd.DataFrame({'gp':G.gp.clip(-.3,1),'gp2':G.gp.clip(-.3,1)**2,'last1':G.last1.clip(-.1,.2),'surge':G.surge,'usdst':G.usdst,'pre60':G.pre60.clip(-.2,.3),'pre1440':G.pre1440.clip(-.5,1),'pre4320':G.pre4320.clip(-.5,1.5),'b1440':G.bpre1440,'b4320':G.bpre4320,'lusd':np.log(G.usd_day+1),'vol':G.vol1d.clip(0,5)})
hrs=((G.trade_start-G.ts).dt.total_seconds()/3600).clip(0,30).fillna(-1); X['hrs']=hrs
for ex in ('Binance','Coinbase','Upbit','Bithumb'):
    for k in G.k2.unique():
        z=((G.exchange==ex)&(G.k2==k)); 
        if z.sum()>12: X[f'{ex}_{k}']=z.astype(float)
X['multi']=(G.n_coins>1).astype(float)
for m in (15,60,240,1440):
    y=(G[f'r{m}']-.004).clip(-.4,.6); ok=y.notna()
    for name,mod in (('ridge',make_pipeline(StandardScaler(),RidgeCV(np.logspace(0,5,20)))),('rf',RandomForestRegressor(400,min_samples_leaf=15,max_features=.4,n_jobs=2,random_state=1))):
        for how in ('loyo','walk'):
            P=pd.Series(np.nan,index=G.index)
            for yy in range(2018,2025):
                tr=ok&((G.y!=yy) if how=='loyo' else (G.y<yy)); te=ok&(G.y==yy)
                if tr.sum()<150: continue
                P[te]=mod.fit(X[tr],y[tr]).predict(X[te])
            g=P.notna(); r=G[f'r{m}'][g]-.004; p=P[g]; ic=pd.Series(p).corr(r,method='spearman'); out=[]
            for q in (.0,.01,.02,.03,.05): z=p>q; out.append(f'p>{q}: n{int(z.sum())} avg {100*r[z].mean():.2f} med {100*r[z].median():.2f}')
            D=G[g&(P>.01)]; s=simulate(mk(D,hold=m))['stats'] if len(D) else {'per_day_pct':0,'trades':0}; s2=simulate(mk(D,hold=m),part=1e9)['stats'] if len(D) else {'per_day_pct':0}
            print(m,name,how,f'IC {ic:.3f}',' | '.join(out),f"|| acct p>1%: {s['per_day_pct']:.3f} n {s['trades']} uncapped {s2['per_day_pct']:.3f}")
            if how=='loyo' and m==240: G[f'P_{name}']=P; print(G[P>.02].groupby(['exchange','k2']).size().to_dict())
