import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import pandas as pd,numpy as np,json,urllib.request
from data import load; from strategies import FINAL; from engine import simulate
D=load('2026-12-20'); C=D['close']; O=D['open']
# 1 independent source check on several coins/dates (Coinbase), incl. 2026
def cb(p,a,b):
    r=json.loads(urllib.request.urlopen(urllib.request.Request(f'https://api.exchange.coinbase.com/products/{p}/candles?granularity=86400&start={a}&end={b}',headers={'User-Agent':'x'}),timeout=30).read()); return pd.Series({pd.Timestamp(x[0],unit='s'):x[4] for x in r}).sort_index()
for p in('BTC','ETH','SOL','LTC','XRP','FET','BCH'):
    for a,b in(('2023-05-01','2023-12-31'),('2026-04-01','2026-12-20')):
        try: s=cb(p+'-USD',a,b); q=(C[p].reindex(s.index)/s-1).abs(); print(p,a,f'n={len(s)} median diff {q.median():.4%} max {q.max():.3%}',end=' | ')
        except Exception as e: print(p,a,repr(e)[:60],end=' | ')
    print()
print('BTC yr-end',{y:round(C.BTC[:f'{y}-12-31'].iloc[-1]) for y in range(2020,2027)})
# 2 S2 2023 drawdown forensic: independent P&L re-computation from exposures
R=simulate(FINAL['S2 Trend Leaders'](D),D,'2021-01-01'); r=R.eq.pct_change()
y=R.eq['2023']; dd=y/y.cummax()-1; print('S2 2023 peak',y[:dd.idxmin()].idxmax().date(),round(y.max()),'trough',dd.idxmin().date(),round(y[dd.idxmin()]),round(dd.min(),3))
pk=y[:dd.idxmin()].idxmax(); t=R.trades[(R.trades.exit>=pk)&(R.trades.entry<=dd.idxmin())].groupby('coin').pnl.sum().sort_values(); print('losers in that DD',t.head(10).round().to_dict()); print('n trades',len(R.trades[(R.trades.exit>=pk)&(R.trades.entry<=dd.idxmin())]))
print('worst days',{str(k.date()):round(v,3) for k,v in r.nsmallest(8).items()})
# 3 any held coin with suspicious one-day jump
rr=C.pct_change(fill_method=None); H=R.expo>0.01; x=rr.reindex(H.index).where(H).stack(); print('largest held jumps',{f'{a.date()} {b}':round(v,2) for (a,b),v in pd.concat([x.nlargest(6),x.nsmallest(8)]).items()})
# 4 forced delisting liquidations in OOS
for n,f in FINAL.items():
    R=simulate(f(D),D,'2021-01-01'); q=[(c,str(e.date())) for c,e in zip(R.trades.coin,R.trades.exit) if pd.isna(O[c].get(e,np.nan))]; print(n,'delist exits',q)
# 5 full independent re-implementation of S3-style accounting: compounding of weights (pandas, no engine)
W=FINAL['S3 Majors Core'](D); w=W[['BTC','ETH']].shift(1); 
cc=(C/C.shift()-1)[['BTC','ETH']]; oc=(C/O-1)[['BTC','ETH']]; co=(O/C.shift()-1)[['BTC','ETH']]
p=((1+(w.shift(1)*co).sum(axis=1))*(1+(w*oc).sum(axis=1))*(1-.0015*(w-w.shift(1)).abs().sum(axis=1)))['2021':]
print('S3 end engine',round(simulate(W,D,'2021-01-01').eq.iloc[-1]),'engine band0',round(simulate(W,D,'2021-01-01',band=0.).eq.iloc[-1]),'independent pandas (daily rebal)',round(50000*p.prod()))
