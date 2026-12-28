# rebuild with every article after a date removed: rows before that date must not change
import subprocess,os,pandas as pd,numpy as np,shutil
B=os.path.dirname(os.path.abspath(__file__)); R=B+'/../../..'
X=pd.read_parquet(R+'/sealed/events.parquet').set_index(['date','ent']); M=pd.read_parquet(R+'/sealed/events_mkt.parquet').set_index('date')
for cut in ['2019-03-01','2021-05-01','2022-11-26','2023-09-22','2025-04-09','2026-09-15']:
    o=B+'/cut'; shutil.rmtree(o,ignore_errors=True); os.makedirs(o)
    r=subprocess.run(['python3',B+'/../build_events.py'],env={**os.environ,'EV_CUT':cut,'EV_OUT':o},capture_output=True,text=True)
    if r.returncode: print(cut,r.stderr[-600:]); continue
    x=pd.read_parquet(o+'/events.parquet'); x=x[x.date<cut].set_index(['date','ent']); y=X[X.index.get_level_values(0)<pd.Timestamp(cut)]
    j=x.index.intersection(y.index); a,b=x.loc[j],y.loc[j,x.columns]; w=~((a.values==b.values)|(np.isnan(a.values)&np.isnan(b.values)))
    m=pd.read_parquet(o+'/events_mkt.parquet').set_index('date'); m=m[m.index<cut]; mm=(m.values!=M.loc[m.index].values).sum()
    d=y.index.difference(x.index); e=x.index.difference(y.index)
    print(cut,'common rows',len(j),'changed cells',int(w.sum()),[c for c in x.columns[w.any(0)]][:8],'| rows only in full',len(d),sorted(set(d.get_level_values(1)))[:12],'only in cut',len(e),'| mkt cells changed',int(mm),flush=True)
    if w.any(): print(a.index[w.any(1)][:6].tolist())
shutil.rmtree(B+'/cut',ignore_errors=True)
