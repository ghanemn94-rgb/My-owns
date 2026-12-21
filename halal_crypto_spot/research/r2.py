import sys; sys.path.insert(0,'/home/user/My-owns/halal_crypto_spot')
from research_lib import *
# do ALTS carry timing premium over BTC? cross-sectional momentum & breadth gate
b=C.BTC; V2=V.where(V.notna()|C.isna(),2.5e6); adv=V2.rolling(30,min_periods=20).median(); hist=C.notna().cumsum()
elig=(hist>=200)&(adv>2e6)&C.notna(); ealt=elig.copy(); ealt['BTC']=False
print('eligible alts by yr',ealt.sum(axis=1).groupby(ealt.index.year).mean().round(1).to_dict()); print(HDR)
rel=C.div(b,axis=0); btcup=b>b.rolling(50).mean()
def topk(score,cond,K,reb=1,gross=None):
    s=score.where(cond); r=s.rank(axis=1,ascending=False); W=(r<=K).astype(float)/K
    if gross is not None: W=W.mul(gross,axis=0)
    if reb>1:
        W=W.copy(); W.loc[np.arange(len(W))%reb!=0]=np.nan; W=W.ffill()
    return W.fillna(0)
run('EW all alts (weekly)',topk(-C*0,ealt,1000).pipe(lambda w: ealt.div(ealt.sum(axis=1).clip(lower=1),axis=0)))
run('EW alts, BTC>SMA50',ealt.div(ealt.sum(axis=1).clip(lower=1),axis=0).mul(btcup,axis=0))
for lb in(7,14,28,56,90):
    for K in(3,): 
        m=C/C.shift(lb)-1
        run(f'alt mom{lb} top{K} BTC>50 & >0 wk',topk(m,ealt&(m>0),K,7,btcup.astype(float)))
        run(f'incl BTC mom{lb} top{K} wk',topk(m,elig&(m>0),K,7,btcup.astype(float)))
ma=rel>rel.rolling(50).mean(); br=(ma&ealt).sum(axis=1)/ealt.sum(axis=1).clip(lower=1)
print('breadth quantiles',br['2017':].quantile([.1,.25,.5,.75,.9]).round(2).tolist())
for g in(.4,.5,.6,.7):
    alt=br>g; m=C/C.shift(28)-1; A=topk(m,ealt&(m>0)&ma,3,1).mul((btcup&alt).astype(float),axis=0); B=one(btcup&~alt); run(f'BTC / alts top3 when breadth>{g}',A+B)
eb=rel.ETH
for n in(20,50,100):
    alt=eb>eb.rolling(n).mean(); A=topk(m,ealt&(m>0)&ma,3,1).mul((btcup&alt).astype(float),axis=0); run(f'BTC / alts top3 when ETHBTC>SMA{n}',A+one(btcup&~alt))
