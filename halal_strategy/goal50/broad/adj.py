import numpy as np,time,duckdb,pyarrow as pa,pyarrow.parquet as pq,pandas as pd; t0=time.time(); D=__import__('os').environ['HALAL_DATA']+'/broad/'
F=np.array([1.5,2,3,4,5,6,7,8,9,10,12,15,20,25,30,35,40,50,60,75,100]); LF=np.log(np.r_[F,1/F]); W=None; SP=[]; bad=[0,0,0]
OFF={}
_o=pd.read_parquet(D+'split.parquet'); _o=_o[(_o.to_factor.astype(float)>0)&(_o.for_factor.astype(float)>0)]
for a,b,c,d in zip(_o.act_symbol,pd.to_datetime(_o.ex_date).values.astype('datetime64[D]'),_o.to_factor.astype(float),_o.for_factor.astype(float)): OFF.setdefault(a,[]).append((b,np.log(c/d)))
# well-known splits missing from both the official table and the volume test
for a,b,f in (('TSLA','2020-08-31',5),('ODFL','2020-03-25',1.5),('ROST','2011-12-16',2),('RES','2012-03-12',1.5),('AME','2012-07-02',1.5),('CERN','2013-07-01',2),('MD','2013-12-20',2),('OTEX','2014-02-19',2)): OFF.setdefault(a,[]).append((np.datetime64(b),np.log(f)))
def med(v,i): lo=v[max(0,i-20):i]; hi=v[i:i+5]; return np.log((np.median(hi)+1)/(np.median(lo)+1)) if len(lo)>4 else np.nan
def one(sym,x):
    x=x.drop_duplicates('date'); mv=x.v.rolling(21,min_periods=5).median(); ch=(x.c/x.c.shift()-1).abs(); x=x[~((x.v<.02*mv)&(ch>.2))]; dt=x.date.values.astype('datetime64[D]'); o,h,l,c,v=(x[k].values.astype(float) for k in 'ohlcv'); cut=np.unique(np.r_[0,np.flatnonzero(np.diff(dt).astype(int)>30)+1,np.searchsorted(dt,np.datetime64('2020-03-02')) if sym=='IR' else 0,len(c)]); out=[]; nn=0
    for e,(a,b) in enumerate(zip(cut[:-1],cut[1:])):                     # a gap over 30 days = a new entity (ticker reuse, relisting)
        if b-a<30: continue
        O,H,L,C,V,T=o[a:b],h[a:b],l[a:b],c[a:b],v[a:b],dt[a:b]; O=np.where(O>0,O,C); sp=np.zeros(b-a); X=-np.log(O[1:]/C[:-1]); Y=-np.log(C[1:]/C[:-1])
        for i in np.flatnonzero(np.abs(X)>.36):
            f=LF[np.abs(X[i]-LF).argmin()]; lv=med(V,i+1)
            off=any(abs((T[i+1]-q).astype(int))<=6 and abs(f-g)<.15 for q,g in OFF.get(sym,()))
            dv=C*V; m0=np.median(dv[max(0,i-19):i+1]); calm=dv[i+1]<2.*m0 and max(H[i+1]/L[i+1]-1,0)<.12       # a real split changes no dollar volume; a crash on news trades several times the usual dollars
            if abs(X[i]-f)<(.03 if abs(f)<.5 else .08) and abs(Y[i]-f)<.25 and (off or (calm and (np.isnan(lv) or abs(lv-f)<abs(lv)))): sp[i+1]=f; SP.append((T[i+1],sym,round(float(np.exp(f)),3),C[i+1]))
        for q,f in OFF.get(sym,()):                                        # official split the volume test missed: accept it where the price jumps by that factor within 6 days
            if abs(f)<.2: continue
            k=np.flatnonzero((np.abs((T[1:]-q).astype(int))<=6)&(np.abs(Y-f)<.2)&(np.abs(X-f)<.2))
            if len(k) and not sp[max(0,k[0]-5):k[0]+7].any(): sp[k[0]+1]=f; SP.append((T[k[0]+1],sym,round(float(np.exp(f)),3),C[k[0]+1]))
        m=np.exp(-np.r_[np.cumsum(sp[::-1])[::-1][1:],0]); r=C[1:]*m[1:]/(C[:-1]*m[:-1])-1; bad[0]+=1; bad[1]+=int((r>1.5).sum()); bad[2]+=int((r<-.7).sum())
        z=np.r_[0,np.flatnonzero(r>2)+1,b-a]                              # an unexplained jump above +200% starts a new entity: nobody is credited with it
        for a1,b1 in zip(z[:-1],z[1:]):
          if b1-a1<30: continue
          w=slice(a1,b1); nn+=1; out.append(pd.DataFrame(dict(date=T[w].astype('datetime64[ns]'),ent=f'{sym}#{nn}',ao=(O*m)[w].astype('f4'),ah=(H*m)[w].astype('f4'),al=(L*m)[w].astype('f4'),ac=(C*m)[w].astype('f4'),c=C[w].astype('f4'),dv=(C*V)[w].astype('f4'))))
    return out
con=duckdb.connect(); con.execute("set threads=1; set memory_limit='1500MB'"); syms=[r[0] for r in con.execute(f"select distinct sym from '{D}raw.parquet' order by 1").fetchall()]
for j in range(0,len(syms),400):
    q=con.execute(f"select * from '{D}raw.parquet' where sym between ? and ? order by sym,date",[syms[j],syms[min(j+399,len(syms)-1)]]).df(); R=[y for s,x in q.groupby('sym',sort=False) for y in one(s,x)]
    t=pa.Table.from_pandas(pd.concat(R,ignore_index=True),preserve_index=False); W=W or pq.ParquetWriter(D+'adj.parquet',t.schema); W.write_table(t)
W.close(); s=pd.DataFrame(SP,columns=['date','sym','f','c']); s.to_parquet(D+'splits_inferred.parquet'); print('inferred',len(s),'forward',int((s.f>1).sum()),'entities',bad[0],'left >+150%',bad[1],'< -70%',bad[2],round(time.time()-t0))
print(s[s.sym.isin(['AAPL','TSLA','NVDA','GE','AMZN','GOOGL','CMG','NFLX','WMT','SHOP','AVGO','TQQQ','C','AIG'])].to_string())
