import json,os,glob,itertools,numpy as np,pandas as pd,warnings;warnings.simplefilter('ignore')
P=json.load(open('products.json'));F={};C={}
for p in P:
    f=f"candles/{p['id']}.csv"
    if not os.path.exists(f): continue
    d=pd.read_csv(f)
    if not len(d): print('empty',p['id'],p['status']);continue
    i=pd.to_datetime(d.time,unit='s');F.setdefault(p['base_currency'],{})[p['quote_currency']]=(i.iloc[0].date(),i.iloc[-1].date(),p['status'])
    if p['quote_currency'] in('USD','USDC','USDT') and (p['base_currency'] not in C or p['quote_currency']=='USD'): C[p['base_currency']]=pd.Series(np.log(d.close.values.astype(float)),i)
M=pd.DataFrame(C);b=list(M);A=M.values
for i,j in itertools.combinations(range(len(b)),2):
    g=np.abs(A[:,i]-A[:,j]);n=np.isfinite(g).sum()
    if n>=10 and np.nanmedian(g)<.012 and abs(np.nanmedian(A[:,i]))>.05: print('twin',b[i],b[j],n,round(np.nanmedian(g),4))
r=sorted((min(x[0] for x in v.values()),k,{q:(str(x[0]),str(x[1]),x[2][0]) for q,x in v.items()}) for k,v in F.items())
print(len(r))
# first candle on any quote earlier than first dollar candle by >3d
for d,k,v in r:
    dl=[x[0] for q,x in F[k].items() if q in('USD','USDC','USDT')]
    if dl and (min(dl)-d).days>3: print('early nondollar',k,d,min(dl),v)
    if 'USD' in F[k] and dl and (F[k]['USD'][0]-min(dl)).days>3: print('USD later',k,min(dl),F[k]['USD'][0])
json.dump([(str(a),k) for a,k,_ in r],open('firsts.json','w'))
print(' '.join(f"{k}:{str(a)[2:]}" for a,k,_ in r))
