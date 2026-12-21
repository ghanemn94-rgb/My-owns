import sys; sys.path.insert(0,'/home/user/My-owns/halal_crypto_spot')
from research_lib import *
b=C.BTC; print(HDR)
run('BTC buy&hold',one(b>0))
for n in (10,20,30,50,75,100,150,200): run(f'BTC>SMA{n}',one(b>b.rolling(n).mean()))
for f,s in ((5,20),(10,30),(10,50),(20,50),(20,100),(50,200)): run(f'EMA{f}>{s}',one(b.ewm(span=f).mean()>b.ewm(span=s).mean()))
def don(x,n,m):
    hi=x.rolling(n).max(); lo=x.rolling(m).min(); s=pd.Series(np.nan,x.index); s[x>=hi]=1; s[x<=lo]=0; return s.ffill().fillna(0)
for n,m in ((10,5),(20,10),(30,15),(55,20),(100,50)): run(f'Donch {n}/{m}',one(don(b,n,m)))
for n in (7,14,28,60,90): run(f'TSMOM {n}',one(b>b.shift(n)))
ens=sum((b>b.rolling(n).mean()).astype(float) for n in(10,20,50,100,200))/5; run('SMA ensemble 10-200',one(ens))
ens2=sum(don(b,n,n//2) for n in(10,20,30,60,90))/5; run('Donch ensemble',one(ens2))
vol=np.log(b).diff().rolling(20).std()*365**.5
for t in(.4,.6,.8,1.): run(f'Donch-ens volT{t}',one(ens2*(t/vol).clip(upper=1)))
for t in(.4,.6,.8,1.): run(f'SMA50 volT{t}',one((b>b.rolling(50).mean())*(t/vol).clip(upper=1)))
