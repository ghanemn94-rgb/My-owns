import requests, io, zipfile, re, time, threading, pandas as pd
_l=threading.local()
def g(url,**p):
    if not hasattr(_l,'s'): _l.s=requests.Session(); _l.s.headers['User-Agent']='research-client/1.0'
    for k in range(7):
        try:
            r=_l.s.get(url,params=p or None,timeout=60)
            if r.status_code==200: return r
            if r.status_code==404: return None
        except requests.RequestException: pass
        time.sleep(1+k)
    raise RuntimeError(url)
B='https://data.binance.vision/data/futures/um/'
def csv(path,names=None):
    r=g(B+path)
    if r is None: return None
    z=zipfile.ZipFile(io.BytesIO(r.content)); t=z.read(z.namelist()[0]).decode()
    if t[:1].isdigit(): return pd.read_csv(io.StringIO(t),header=None,names=names)
    return pd.read_csv(io.StringIO(t))
KN=['open_time','open','high','low','close','volume','close_time','quote_volume','count','taker_buy_volume','taker_buy_quote_volume','ignore']
def ls(prefix):
    keys,pre,m=[],[],''
    while True:
        t=g('https://s3-ap-northeast-1.amazonaws.com/data.binance.vision',delimiter='/',prefix=prefix,marker=m).text
        keys+=re.findall(r'<Key>(.*?)</Key>',t); pre+=re.findall(r'<CommonPrefixes><Prefix>(.*?)</Prefix>',t)
        if '<IsTruncated>true' not in t: return keys,pre
        m=re.findall(r'<NextMarker>(.*?)</NextMarker>',t)[0]
