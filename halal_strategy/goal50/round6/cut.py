"""python3 cut.py : makes design/ from sealed/ - nothing after 2023-12-31, and no trace of coins that did not exist by then."""
import numpy as np, pandas as pd, glob, os; R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); CUT=pd.Timestamp('2023-12-31'); z=np.load(R+'/sealed/coins.npz'); cal=pd.DatetimeIndex(z['cal']); k=cal<=CUT; live=np.isfinite(z['c'][k]).any(0)
np.savez_compressed(R+'/design/coins.npz',**{a:(z[a][k] if a=='cal' else z[a][live] if a=='ent' else z[a][k][:,live]) for a in z.files}); E=set(z['ent'][live].astype(str)); print('coins',k.sum(),live.sum(),'of',len(live))
for f in sorted(glob.glob(R+'/sealed/*.parquet')):
    d=pd.read_parquet(f); d=d[d.date<=CUT]; d=d[d.ent.isin(E)] if 'ent' in d else d; d.to_parquet(R+'/design/'+os.path.basename(f)); print(os.path.basename(f),d.shape,d.date.min(),d.date.max())
