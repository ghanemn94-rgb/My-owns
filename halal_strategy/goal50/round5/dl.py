"""every Binance spot pair quoted in USDT/BTC ever archived (delisted included): daily klines with trade count and taker-buy volume"""
import requests,re,io,zipfile,sys,time,pandas as pd,concurrent.futures as cf,xml.etree.ElementTree as ET
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"; NS={'a':'http://s3.amazonaws.com/doc/2006-03-01/'}; S=requests.Session(); S.mount('https://',requests.adapters.HTTPAdapter(pool_maxsize=80,max_retries=5))
def ls(prefix,delim='/'):
    out=[];m=''
    while 1:
        for k in range(6):
            try: r=S.get(B,params=dict(delimiter=delim,prefix=prefix,marker=m),timeout=40); r.raise_for_status(); break
            except Exception: time.sleep(1+k)
        x=ET.fromstring(r.content); p=[e.find('a:Prefix',NS).text for e in x.findall('a:CommonPrefixes',NS)]; c=[e.find('a:Key',NS).text for e in x.findall('a:Contents',NS)]; out+=p+c
        if x.find('a:IsTruncated',NS).text!='true': return out
        m=x.find('a:NextMarker',NS); m=m.text if m is not None else (p+c)[-1]
def get(k):
    for i in range(6):
        try:
            r=S.get('https://data.binance.vision/'+k,timeout=40)
            if r.status_code==404: return None
            r.raise_for_status(); z=zipfile.ZipFile(io.BytesIO(r.content)); d=pd.read_csv(z.open(z.namelist()[0]),header=None,dtype=str); d=d[d[0].str.isdigit()]; d.columns=['t','o','h','l','c','v','tc','qv','n','tbv','tbq','x'][:d.shape[1]]; d['sym']=k.split('/')[4]; return d.drop(columns=['tc','x'])
        except Exception as e: time.sleep(1+i)
    print('FAILED',k,flush=True); return None
if __name__=='__main__':
    P=[p.split('/')[-2] for p in ls('data/spot/monthly/klines/')]; P=[p for p in P if re.search('(USDT|BTC)$',p) and p not in('USDTBTC',)]; print(len(P),'pairs',flush=True)
    with cf.ThreadPoolExecutor(32) as ex: K=[k for q in ex.map(lambda p: ls(f'data/spot/monthly/klines/{p}/1d/'),P) for k in q if k.endswith('.zip')]
    print(len(K),'files, last month',max(k[-11:-4] for k in K),flush=True); pd.Series(K).to_csv('keys.csv',index=False)
    out=[]
    with cf.ThreadPoolExecutor(64) as ex:
        for i,d in enumerate(ex.map(get,K,chunksize=1)):
            if d is not None: out.append(d)
            if i%4000==0: print(i,flush=True)
    D=pd.concat(out,ignore_index=True)
    for c in D.columns.drop('sym'): D[c]=pd.to_numeric(D[c])
    D['date']=pd.to_datetime(D.t.where(D.t<1e14,D.t//1000),unit='ms').dt.normalize(); D.drop(columns='t').to_parquet('d1.parquet'); print(D.shape,D['sym'].nunique(),D.date.max(),flush=True)
