import pandas as pd,sys
d=pd.read_pickle('rev.pkl')
def show(q,n=None,w=150,seed=0):
    x=d[q]
    if n and len(x)>n: x=x.sample(n,random_state=seed).sort_values('ms')
    print('##',int(q.sum()))
    for r in x.itertuples(): print(r.t.strftime('%y%m%d'),r.catalog,'|',r.classes.replace('_or_','/')[:60],'|',r.sub,r.phase[0],'|',r.tks,'|',r.ct[:w])
def cl(c): return d.classes.str.split(';').map(lambda v:c in v)
