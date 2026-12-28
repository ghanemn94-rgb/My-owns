import numpy as np,pandas as pd
z=np.load('/tmp/claude-0/s/003151423616/scratchpad/r6/sealed/coins.npz',allow_pickle=True)
cal=pd.DatetimeIndex(z['cal']);ent=z['ent'].astype(str);C=z['c'];QV=z['qv'];h=np.isfinite(C);AGE=h.cumsum(0)
LQ=pd.DataFrame(QV).rolling(30,min_periods=25).median().values;EL=h&(AGE>=90)&(LQ>=3e6)
r=pd.DataFrame(dict(ent=ent,first=[cal[np.flatnonzero(h[:,j])[0]].date() for j in range(len(ent))],last=[cal[np.flatnonzero(h[:,j])[-1]].date() for j in range(len(ent))],n=h.sum(0),el=EL.sum(0),usdt=z['usdt'].sum(0),c0=[C[np.flatnonzero(h[:,j])[0],j] for j in range(len(ent))],c1=[C[np.flatnonzero(h[:,j])[-1],j] for j in range(len(ent))]))
r['dead']=r['last']<cal[-1].date();r.to_csv('/tmp/claude-0/s/003151423616/scratchpad/r6/raw/coinbase/panel_ents.csv',index=False)
print(r.dead.sum(),(r.dead&(r.el>0)).sum(),(r.el>0).sum());pd.set_option('display.width',250);pd.set_option('display.max_rows',999)
m=r[r.ent.str.split('#').str[0].duplicated(keep=False)|r.ent.str.split('#').str[0].isin('MATIC POL AI AIGENSYN TON GRAM DYDX CELO VELODROME LIT RENDER RNDR EGLD ERD GAL G BEAMX BEAM GLM GNT RONIN MNT CORE LIGHTER TBTC DATA STX S FTM SONIC MANA PLA STRK JUP BNB OMNI NOM TIA AWE STPT ARK KNC POLY POLYX REN KEEP NU T SUPER MULTI FET OCEAN DAR D QUICK BTT A EOS W ZK ME RAD FIDA ACA XTZ HNT IOTX HYPER SIGN LA'.split())]
print(m.to_string())
