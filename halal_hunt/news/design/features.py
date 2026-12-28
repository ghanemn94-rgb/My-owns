from common import *
def feats(G):
    X=[]
    for e in G.itertuples():
        d=load_minutes(e.event_id); c=d.c.to_numpy(); q=d.qv.to_numpy(); k,f=int(e.k),int(e.f); r=dict(event_id=e.event_id, gp=c[f-1]/c[k]-1, last1=c[f-1]/c[f-2]-1, surge=np.log((q[k+1:f].sum()+1)/((q[max(0,k-1439):k+1].sum()+1)/1440*(f-k-1))), usdst=np.log(q[k+1:f].sum()/(f-k-1)+1))
        X.append(r)
    return G.merge(pd.DataFrame(X),on='event_id')
if __name__=='__main__':
    G=feats(T[T.entry.notna()].copy()); G.to_pickle(OUT/'feat.pkl'); print(G[['gp','last1','surge','usdst']].describe())
