"""rebuild with everything after a cut-off day deleted and compare with the full build (run build_coinbase.py <day> cut_<day> first)"""
import os,glob,pandas as pd,numpy as np
R=os.path.dirname(os.path.abspath(__file__));S=R+'/../../sealed/';D=pd.read_parquet(S+'coinbase.parquet').set_index(['date','ent']).sort_index();K=pd.read_parquet(S+'coinbase_mkt.parquet').set_index('date')
for p in sorted(glob.glob(R+'/cut_*')):
    c=p[-10:];d=pd.read_parquet(p+'/coinbase.parquet').set_index(['date','ent']).sort_index();k=pd.read_parquet(p+'/coinbase_mkt.parquet').set_index('date')
    f=D[D.index.get_level_values(0)<=c]; m=sorted(set(f.index)^set(d.index)); j=f.index.intersection(d.index)
    x=~np.isclose(f.loc[j].values.astype(float),d.loc[j].values.astype(float),rtol=1e-9,atol=1e-9,equal_nan=True)
    y=~np.isclose(K[:c].values.astype(float),k.values.astype(float),rtol=1e-7,atol=1e-9,equal_nan=True)
    print(c,len(f),len(d),'only in one',len(m),sorted({e for _,e in m})[:5],'cells differ',x.sum(),sorted(set(j[x.any(1)].get_level_values(1))),'mkt differ',y.sum(),list(K.columns[y.any(0)]))
