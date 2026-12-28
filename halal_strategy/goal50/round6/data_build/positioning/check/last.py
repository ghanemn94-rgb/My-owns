import sys; sys.path.insert(0,'.'); sys.path.insert(0,'..')
from net import *; import numpy as np, build_positioning as b
from concurrent.futures import ThreadPoolExecutor
pd.set_option('display.width',250); pd.set_option('display.max_rows',200)
# 1 one symbol's daily metrics again from nothing
M=pd.read_parquet('../manifest.parquet'); g=M[(M.kind=='metrics')&(M.sym=='TRXUSDT')]; o=pd.read_parquet('../metrics_daily/TRXUSDT.parquet'); K=[(p,k) for p,k in zip(g.per,g.key) if p in set(o.date)]
with ThreadPoolExecutor(30) as ex: n=pd.DataFrame(list(ex.map(lambda x:b.metric_day(*x),K)))
n=n.set_index('date').sort_index(); o=o.set_index('date').sort_index()[n.columns]; num=n.select_dtypes('number').columns; print('TRX from nothing: days',len(n),len(o),'cells that differ',int((~((n[num]==o[num])|(n[num].isna()&o[num].isna()))).values.sum()))
# 2 months in the hourly sample
k=pd.read_parquet('../klines_raw.parquet'); k['date']=pd.to_datetime(k.open_time,unit='ms').astype('datetime64[ns]'); k=k[(k.quote_volume>0)&~k.sym.str.contains('SETT')]; k['m']=k.date.dt.strftime('%Y-%m'); sm=k[['sym','m']].drop_duplicates(); a=sm[(sm.m>='2023-08')&(sm.m<='2023-12')]; s=sm.drop(a.index).sample(700,random_state=3); c=s.m.value_counts(); print('months sampled',len(c)+5,'of',sm.m.nunique(),'missing',sorted(set(sm.m)-set(c.index)-set(a.m)),'least',c.min())
# 3 rows with a gap over 5%: what they are
d=pd.read_parquet('../rows_with_symbol.parquet'); d['date']=d.date.astype('datetime64[ns]'); z=np.load('../../../sealed/coins.npz'); cal=pd.DatetimeIndex(z['cal']).as_unit('ns'); ent=pd.Index(z['ent'].astype(str)); x=d[['date','ent','sym','days_since_perp_listed']].merge(k[['sym','date','close']],on=['sym','date']); x['spot']=z['c'][cal.get_indexer(x.date),ent.get_indexer(x.ent)]; x['b']=x.close/x.sym.map({'1000XECUSDT':1000,'1000BTTCUSDT':1000}).fillna(1)/x.spot-1; x=x[x.b.abs()>.05]
cl=pd.read_csv('../closing_days.csv',parse_dates=['date']); cl=set(zip(cl.sym,cl.date)); x['why']=['closing' if (s,t) in cl else 'FLOW' if e=='FLOW#0' else 'other' for s,t,e in zip(x.sym,x.date,x.ent)]; print(x.why.value_counts().to_dict()); y=x[x.why=='other'].copy()
def idx(r):
    s,t=r; q=csv(f'daily/indexPriceKlines/{s}/1d/{s}-1d-{str(t.date())}.zip',KN); u=g_spot(s,t); return (np.nan if q is None else q.close.iloc[0]),u
def g_spot(s,t):
    m={'1000XECUSDT':'XECUSDT','RAYSOLUSDT':'RAYUSDT','DODOXUSDT':'DODOUSDT'}.get(s,s); r=g_(f'https://data.binance.vision/data/spot/daily/klines/{m}/1d/{m}-1d-{str(t.date())}.zip'); 
    if r is None: return np.nan
    q=zipfile.ZipFile(io.BytesIO(r.content)); return float(q.read(q.namelist()[0]).decode().split('\n')[0].split(',')[4])
import net; g_=net.g
with ThreadPoolExecutor(12) as ex: R=list(ex.map(idx,zip(y.sym,y.date)))
y['index'],y['spot_file']=zip(*R); y['panel_vs_binance_spot']=y.spot/y.spot_file-1; y['perp_vs_index']=y.close/y['index']-1; print(y.sort_values('b',key=abs,ascending=False).drop(columns=['why','sym']).head(30).to_string()); print('panel = Binance spot file within 0.1%',(y.panel_vs_binance_spot.abs()<.001).sum(),'of',y.panel_vs_binance_spot.notna().sum(),len(y)); print('perp within 3% of its own index',(y.perp_vs_index.abs()<.03).sum(),'of',y['index'].notna().sum())
print('BNX taker blank',d[(d.ent=='BNX#0')&d.taker_ratio.isna()&(d.date>='2022-12-01')].date.agg(['min','max','size']).tolist(),'others in Jan 2023',d[(d.date>='2022-12-15')&(d.date<'2023-01-31')&d.taker_ratio.isna()&d.oi_usd.notna()].ent.unique())
