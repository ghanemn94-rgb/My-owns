# wide float32 matrices for names that were ever in the point-in-time liquid universe
import duckdb,numpy as np,pandas as pd,time; t0=time.time(); D=__import__('os').environ['HALAL_DATA']+'/broad/'
c=duckdb.connect(); c.execute("set threads=2; set memory_limit='4GB'")
cal=pd.DatetimeIndex(c.execute(f"select date,count(*) n from '{D}adj.parquet' group by 1 having n>1500 order by 1").df().date); print(len(cal),cal[0],cal[-1])
E=[r[0] for r in c.execute(f"select ent from '{D}adj.parquet' group by ent having count(*)>=260 order by 1").fetchall()]; ix={e:i for i,e in enumerate(E)}; M={k:np.full((len(cal),len(E)),np.nan,'f4') for k in('ao','ac','c','dv')}
for j in range(0,len(E),500):
    q=c.execute(f"select date,ent,ao,ac,c,dv from '{D}adj.parquet' where ent between ? and ?",[E[j],E[min(j+499,len(E)-1)]]).df(); q=q[q.ent.isin(ix)&q.date.isin(cal)]; a,b=cal.get_indexer(q.date),q.ent.map(ix).values
    for k in M: M[k][a,b]=q[k].values
np.savez(D+'wide.npz',**M,ent=np.array(E),cal=cal.values); print(len(E),round(time.time()-t0))
