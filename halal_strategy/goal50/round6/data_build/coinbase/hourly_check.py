"""how good is coins x typical daily price as dollar volume? compare with the sum over hourly candles"""
import requests,time,pandas as pd,sys,os
sys.argv=sys.argv[:1];R=os.path.dirname(os.path.abspath(__file__));s=requests.Session();s.headers['User-Agent']='research-client/1.0'
src=open(R+'/build_coinbase.py').read().split('prod = {}')[0];g={'__file__':R+'/build_coinbase.py'};exec(src,g)
for p in ('BTC-USD','SOL-USD','DOT-USD','ZEC-USD','MASK-USD','FIDA-USD'):
    for a in ('2021-10-20','2022-11-05','2024-03-01','2025-10-05'):
        a=pd.Timestamp(a);b=a+pd.Timedelta(days=11,hours=23);r=s.get(f'https://api.exchange.coinbase.com/products/{p}/candles',params=dict(granularity=3600,start=a.isoformat()+'Z',end=b.isoformat()+'Z'));time.sleep(.4)
        h=pd.DataFrame(r.json(),columns='time low high open close volume'.split())
        if not len(h): continue
        h['q']=h.volume*(h.low+h.high+h.open+h.close)/4;h['d']=pd.to_datetime(h.time,unit='s').dt.floor('D').astype('datetime64[ns]');q=h.groupby('d').q.sum();v=h.groupby('d').volume.sum();d=g['read'](p).reindex(q.index);e=d.volume*d.p/q-1
        print(p,str(a)[:10],len(q),'median abs err %.4f max %.4f  coin volume daily/hourly %.4f'%(e.abs().median(),e.abs().max(),(d.volume/v).median()))
