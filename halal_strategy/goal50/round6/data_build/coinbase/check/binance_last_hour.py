"""days whose last hour has no Binance BTC trade: there the panel close is not a 24:00 price"""
import requests,io,zipfile,pandas as pd,os,time
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/coinbase/check/bn/';os.makedirs(D,exist_ok=True);s=requests.Session();s.headers['User-Agent']='research-client/1.0';out=[]
for m in pd.period_range('2017-08','2026-11',freq='M'):
    f=f'{D}BTCUSDT-1h-{m}.zip'
    if not os.path.exists(f):
        r=s.get(f'https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-{m}.zip',timeout=60);time.sleep(.15)
        if r.status_code!=200: print(m,r.status_code);continue
        open(f,'wb').write(r.content)
    z=zipfile.ZipFile(f);d=pd.read_csv(z.open(z.namelist()[0]),header=None);d=d[pd.to_numeric(d[0],errors='coerce').notna()].astype(float);out.append(d)
d=pd.concat(out);t=d[0].where(d[0]<1e14,d[0]/1000);d.index=pd.to_datetime(t,unit='ms').astype('datetime64[ns]');d=d[d[8]>0];d.to_pickle(D+'btc1h.pkl')
h=d.index;last=pd.Series(h.hour,h).groupby(h.floor('D')).max();n=pd.Series(1,h).groupby(h.floor('D')).size()
print('days',len(last),'last hour before 23:',last[last<23].to_dict());print('days with fewer than 24 hours',n[n<24].to_dict())
