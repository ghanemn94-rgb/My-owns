# fetches article detail for codes listed in a text file (one per line), 1 request per 1.3 s
import requests,json,time,os,sys
B=os.path.dirname(os.path.abspath(__file__)); D=B+'/detail'; os.makedirs(D,exist_ok=True)
S=requests.Session(); S.headers['User-Agent']='research-client/1.0'
U='https://www.binance.com/bapi/composite/v1/public/cms/article/detail/query'
codes=[x.strip() for x in open(sys.argv[1]) if x.strip()]
n=0
for c in codes:
    f=f'{D}/{c}.json'
    if os.path.exists(f): continue
    for k in range(8):
        try:
            r=S.get(U,params=dict(articleCode=c),timeout=40)
            if r.status_code==200 and r.json().get('code')=='000000':
                d=r.json()['data']; keep={k2:d.get(k2) for k2 in ('id','title','code','publishDate','lastUpdateTime','version','firstCatalogId','firstCatalogName','body','pairs')} if d else None
                json.dump(keep,open(f,'w')); break
            print('retry',c,r.status_code,flush=True)
            S.close(); S=requests.Session(); S.headers['User-Agent']='research-client/1.0'
        except Exception as e: print('err',c,repr(e)[:120],flush=True)
        time.sleep(60*(k+1))
    n+=1; time.sleep(2.4)
    if n%100==0: print(n,flush=True)
print('done',n)
