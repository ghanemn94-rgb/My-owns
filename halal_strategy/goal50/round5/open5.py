"""THE single opening of 2021-01-01..2026-11-30 for round 5. Refuses to run twice or if any frozen file changed.  python3 open5.py <track|mix>"""
import sys,os,hashlib,json,pickle,numpy as np,pandas as pd; B=os.path.dirname(os.path.abspath(__file__)); k=sys.argv[1]; O=f'{B}/v2/opened'; os.makedirs(O,exist_ok=True)
F=json.load(open(B+'/v2/frozen5.json')); md=lambda p: hashlib.md5(open(p,'rb').read()).hexdigest()
for p,h in F.items(): assert md(p)==h,('changed after freeze',p)
assert not os.path.exists(f'{O}/{k}.txt'),'already opened'; assert os.environ['COINS_DIR'].endswith('v2/full')
import evaluate5 as e; from coins import stats,yearly; import coins; D=coins.load(); P=[('2021-01-01','2026-11-30'),('2022-01-01','2026-11-30')]; T=['stack','ranker','adaptive']; K=20      # the mix is a third of each; 'learned' is opened on its own
def mix(N,fee=.0015,every=91):
    r=pd.concat(N,axis=1).dropna().pct_change().fillna(0).values; v=np.ones(3)/3; out=[]
    for i,x in enumerate(r):
        v=v*(1+x); 
        if i and i%every==0: t=v.sum(); v=np.full(3,(t-fee*np.abs(v-t/3).sum())/3)
        out.append(v.sum())
    return pd.Series(out,index=pd.concat(N,axis=1).dropna().index)
def nav(a,b,**q):
    if k!='mix': return M.build(a,b,**q)
    return mix([pickle.load(open(f'{O}/{t}.pkl','rb'))[(a,b,tuple(sorted(q.items())))] for t in T])
if k!='mix': M=e.load(f'{B}/tracks/{k}')
R={}; L=[]
for a,b in P:
    for q in [{}]+[dict(draw=i) for i in range(1,K+1)]+[dict(fee_mult=2.),dict(delay=1)]: R[(a,b,tuple(sorted(q.items())))]=nav(a,b,**q)
    g=lambda **q: R[(a,b,tuple(sorted(q.items())))]; p=stats(g()); x=[stats(g(draw=i)) for i in range(1,K+1)]; c=np.array([z['cagr'] for z in x]); w=stats(e.btc50(D,a,b)); d=g().pct_change().dropna(); f=lambda n:((1+d.drop(d.nlargest(n).index)).prod()**(365.25/len(d))-1)*100
    L.append(f"{k} {a[:7]}..{b[:7]} primary {p['cagr']:.1f}%/yr DD {p['dd']:.0f} Sh {p['sharpe']:.2f} | neighbours median {np.median(c):.1f} (min {c.min():.1f} max {c.max():.1f}) DD {np.median([z['dd'] for z in x]):.0f} | share>=60 {(c>=60).mean():.0%} | 2x cost {stats(g(fee_mult=2.))['cagr']:.1f} | +1 day {stats(g(delay=1))['cagr']:.1f} | without best 10 days {f(10):.1f} | BTC>SMA50 {w['cagr']:.1f} DD {w['dd']:.0f} | years {yearly(g())}")
pickle.dump(R,open(f'{O}/{k}.pkl','wb')); open(f'{O}/{k}.txt','w').write('\n'.join(L)+'\n'); print('\n'.join(L))
