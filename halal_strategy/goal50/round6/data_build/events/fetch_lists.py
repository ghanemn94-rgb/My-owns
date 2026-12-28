import requests,json,time,os,sys
D=os.path.dirname(os.path.abspath(__file__))+'/lists'; os.makedirs(D,exist_ok=True)
S=requests.Session(); S.headers['User-Agent']='research-client/1.0'
U='https://www.binance.com/bapi/composite/v1/public/cms/article/list/query'
def get(c,n):
    for k in range(8):
        try:
            r=S.get(U,params=dict(type=1,catalogId=c,pageNo=n,pageSize=50),timeout=40)
            if r.status_code==200:
                j=r.json()
                if j.get('code')=='000000': return j
            print('retry',c,n,r.status_code,r.text[:100],flush=True)
        except Exception as e: print('err',c,n,repr(e)[:150],flush=True)
        time.sleep(20*(k+1))
    raise SystemExit('fail %s %s'%(c,n))
for c in (48,49,93,161,157,128):
    n=1;tot=None
    while True:
        f=f'{D}/{c}_{n:03d}.json'
        if os.path.exists(f): j=json.load(open(f))
        else:
            j=get(c,n); json.dump(j,open(f,'w')); time.sleep(1.3)
        cats=j['data']['catalogs']; a=cats[0]['articles'] if cats else []
        if cats: tot=cats[0]['total']
        if not a: break
        if n*50>=(tot or 0): break
        n+=1
    print(c,tot,n,flush=True)
