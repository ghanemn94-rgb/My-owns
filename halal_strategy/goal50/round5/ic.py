"""rank IC of every signal with the open(t+1)->open(t+1+h) return, eligible coins only, on the sealed design copy; plus the return of the top tenth minus all, after nothing"""
import os,sys,numpy as np,pandas as pd; S=os.environ.get('BX','.')+'/'; os.environ.setdefault('COINS_DIR',S+'design'); sys.path[:0]=[S,S+'lib']; import coins,feats
D=coins.load(); assert D.idx[-1]<=pd.Timestamp('2020-12-31'); X=feats.build(D); O=pd.DataFrame(D.O).ffill(limit=5); out=[]; y=D.idx.year.values; print('eligible per year',{int(k):int(np.median(D.EL[y==k].sum(1))) for k in np.unique(y)})
for h in(1,3,7,14):
    f=np.log(O.shift(-1-h)/O.shift(-1)).values
    for k,x in X.items():
        m=D.EL&np.isfinite(x)&np.isfinite(f); ok=m.sum(1)>=15; a=pd.DataFrame(np.where(m,x,np.nan)).rank(axis=1,pct=True); b=pd.DataFrame(np.where(m,f,np.nan)).rank(axis=1,pct=True); ic=a.corrwith(b,axis=1).where(ok); s=np.exp(f)-1; mean=np.nanmean(np.where(m,s,np.nan),1); hi=np.nanmean(np.where(m&(a.values>=.9),s,np.nan),1)-mean; lo=np.nanmean(np.where(m&(a.values<=.1),s,np.nan),1)-mean; i=ic.dropna(); nw=i.std()*np.sqrt(h)/np.sqrt(len(i)); g=lambda v:np.nanmean(v[ok.astype(bool)])*1e4/h
        out.append((h,k,i.mean(),i.mean()/nw,*(ic[(y==z)].mean() for z in(2018,2019,2020)),g(hi),g(lo)))
R=pd.DataFrame(out,columns='h signal ic t ic18 ic19 ic20 top_bp_day bottom_bp_day'.split()); R.to_csv(S+'ic_design.csv',index=False)
for h in(1,3,7,14): q=R[R.h==h].copy(); q['a']=q.t.abs(); print(q.nlargest(22,'a').drop(columns='a').round(3).to_string(index=False))
