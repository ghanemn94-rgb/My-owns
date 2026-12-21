import sys; sys.path[:0]=['/home/user/My-owns/halal_crypto_spot','/home/user/My-owns/halal_crypto_spot/research']
from research_lib import *; from common import don
import glob
# 4H bars, IS only (hard cut 2020-12-31), 0.20%/side
def load4(syms): 
    X={a:pd.read_parquet(f'/home/user/My-owns/halal_crypto_spot/data/raw/binance_4h/{a}USDT.parquet')[:'2020-12-31 23:59'] for a in syms}
    ix=pd.date_range('2017-08-17 04:00','2020-12-31 20:00',freq='4h'); return {f:pd.DataFrame({a:X[a][f].reindex(ix) for a in syms}).ffill(limit=6) for f in('open','high','low','close')}
D4=load4(['BTC','ETH']); c4=D4['close']; vol4=np.log(c4).diff().rolling(120).std()*(365*6)**.5
def stat4(n,w,cost=.002):
    W=pd.DataFrame(0.,c4.index,c4.columns); 
    for k,v in w.items(): W[k]=v
    R=simulate(W.fillna(0),D4,'2017-08-17 08:00',cost=cost); 
    e=R.eq.resample('1D').last(); r=e.pct_change().dropna(); out=[]
    for a,z in (('2017-10','2020-12'),('2018','2018'),('2019','2019'),('2020','2020'),('2018','2020')):
        x=r[a:z]; q=(1+x).cumprod(); out+= [f"{100*(q.iloc[-1]**(1/len(x))-1):6.3f}/{x.mean()/x.std()*365**.5:5.2f}/{100*(q/q.cummax()-1).min():4.0f}"]
    with open(LOG,'a') as f: f.write(json.dumps({'name':'4h '+n,'sharpe':float(r.mean()/r.std()*365**.5),'sharpe_18_20':float(r['2018':].mean()/r['2018':].std()*365**.5),'cagr':0,'dd':0})+'\n')
    print(f"{n:30s}",' '.join(out),f"trades {len(R.trades)}")
print(f"{'geo%/d / Sharpe / DD':30s} 17Q4-20 | 2018 | 2019 | 2020 | 18-20")
b=c4.BTC; e=c4.ETH; print('daily-bar reference: Donch-ens volT.8 18-20 = 0.137/1.57/-28')
stat4('BTC hold',{'BTC':b>0})
for n,m in((20,10),(40,20),(60,30),(120,60),(180,60),(240,120)): stat4(f'BTC 4h don{n}/{m}',{'BTC':don(b,n,m)})
for f,s in((12,48),(20,80),(30,120),(60,180)): stat4(f'BTC 4h EMA{f}/{s}',{'BTC':b.ewm(span=f).mean()>b.ewm(span=s).mean()})
en=lambda x:sum(don(x,n,n//2) for n in(60,120,180,360,540))/5
stat4('BTC 4h donens(10-90d)',{'BTC':en(b)}); stat4('BTC 4h donens volT.8',{'BTC':en(b)*(.8/vol4.BTC).clip(upper=1)})
en3=lambda x:sum(don(x,n,max(n//3,6)) for n in(60,120,180,360,540))/5
stat4('BTC 4h fast exit n/3 ens',{'BTC':en3(b)}); 
stat4('BTC+ETH 50/50 ens',{'BTC':.5*en(b),'ETH':.5*en(e)}); stat4('BTC+ETH 50/50 ens fastexit',{'BTC':.5*en3(b),'ETH':.5*en3(e)})
