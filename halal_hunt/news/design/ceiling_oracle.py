from common import *
from news import candidates as C
G=pd.read_pickle(OUT/'feat.pkl'); G=G[~G.stamp_late]; U=G[G.kind!='delisting']; hs=[5,15,60,240,1440,4320,10080]; X=U[[f'r{h}' for h in hs]]; b=X.max(axis=1); W=U[b>.004].copy(); W['bh']=[hs[i] for i in np.argmax(X[b>.004].fillna(-9).to_numpy(),axis=1)]
for fm in (5,30): line(f'ORACLE winners + best of 7 holds, fill {fm} min',simulate(mk(W,hold=W.bh.values),fill_minutes=fm))
W2=U[U.r240>.004]; line('ORACLE winners hold 240, fill 30 min',simulate(mk(W2,hold=240),fill_minutes=30))
for nm,f in C.CANDIDATES.items():
    for fm in (1,2,5,10,20,30): line(f'{nm} fill {fm}',simulate(f(),fill_minutes=fm))
try: C.run('N1_binance_listing',sealed=True); print('SEAL BROKEN')
except PermissionError as e: print('seal holds:',e)
