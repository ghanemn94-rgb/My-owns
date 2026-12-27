"""Correction run: the 17 names that some of the 41 settings held although their names had not been reviewed are taken out (doubtful means out). Nothing else changes."""
import os,sys; B=os.getcwd(); os.environ['COINS_DIR']=B+'/nb/gate2'; import numpy as np; z=dict(np.load('nb/gate/coins.npz')); s=np.array([str(x).split('#')[0] for x in z['ent']]); OUT="CROSS GMMT JULD JUM MAK MOTG MV NAOS NVIR OAS PRL RON ROOT STAR TAG WHALE WOD".split()
import pandas as pd; el=pd.read_parquet('nb/gate.parquet').sort_values(['sym','date']); el['lq']=el.groupby('sym').qv.transform(lambda x:x.rolling(30,min_periods=25).median()); el['age']=el.groupby('sym').cumcount()+1; seen=set(el[(el.age>=90)&(el.lq>=5e5)&(el.date>='2020-12-31')].sym)
k=np.array([x=='BTC' or x in seen for x in s]); print('names left',len(set(s[k]))-1,'of the 17 still in:',[x for x in OUT if x in set(s[k])])          # only reviewed names stay
os.makedirs('nb/gate2',exist_ok=True); np.savez_compressed('nb/gate2/coins.npz',**{a:(b if a=='cal' else b[k] if a=='ent' else b[:,k]) for a,b in z.items()})
src=open('nb/run_gate.py').read().replace("/nb/gate'","/nb/gate2'"); exec(src)
