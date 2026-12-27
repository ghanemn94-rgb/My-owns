"""Signals known at the close of t, each as days x coins. Families: price trend, reversal, risk, volume, order flow (trade count, taker share, trade size), structure (age, liquidity), relation to BTC."""
import numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore')
def F(x): return pd.DataFrame(x)
def build(D):
    C=F(D.C); O=F(D.O); H=F(D.H); L=F(D.L); QV=F(D.QV); N=F(D.N); TB=F(D.TBQ); r=np.log(C/C.shift()); b=r[D.btc]; X={}; lv=np.log(C)
    for k in(1,2,3,5,7,14,21,30,60,90,120): X[f'ret{k}']=lv-lv.shift(k)
    X['ret30_skip7']=lv.shift(7)-lv.shift(37); X['ret90_skip30']=lv.shift(30)-lv.shift(120)
    for k in(20,50,100): X[f'sma{k}']=C/C.rolling(k,min_periods=int(.8*k)).mean()-1
    for k in(20,55,100): h=H.rolling(k,min_periods=int(.8*k)).max(); l=L.rolling(k,min_periods=int(.8*k)).min(); X[f'chan{k}']=(C-l)/(h-l)
    X['fromhigh365']=C/C.rolling(365,min_periods=90).max()-1; X['fromlow90']=C/C.rolling(90,min_periods=60).min()-1
    v=r.rolling(30,min_periods=24).std(); X['vol30']=v; X['vol7_30']=r.rolling(7,min_periods=6).std()/v; X['max7']=r.rolling(7,min_periods=6).max(); X['max30']=r.rolling(30,min_periods=24).max(); X['min30']=r.rolling(30,min_periods=24).min(); X['skew30']=r.rolling(30,min_periods=24).skew()
    X['clv']=((C-L)/(H-L)); X['clv7']=X['clv'].rolling(7,min_periods=5).mean(); X['range7']=np.log(H/L).rolling(7,min_periods=5).mean(); X['parkinson_vs_close']=np.log(H/L).rolling(14,min_periods=10).mean()/r.abs().rolling(14,min_periods=10).mean(); X['upwick7']=((H-np.maximum(C,O))/(H-L)).rolling(7,min_periods=5).mean(); X['lowick7']=((np.minimum(C,O)-L)/(H-L)).rolling(7,min_periods=5).mean()
    q30=QV.rolling(30,min_periods=24).mean(); X['vshock1']=np.log(QV/q30); X['vshock7']=np.log(QV.rolling(7,min_periods=6).mean()/q30); X['vtrend']=np.log(q30/QV.rolling(90,min_periods=70).mean()); X['liq']=np.log(q30); X['amihud']=np.log((r.abs()/QV).rolling(30,min_periods=24).mean()); X['cv_vol']=QV.rolling(30,min_periods=24).std()/q30
    n30=N.rolling(30,min_periods=24).mean(); X['nshock1']=np.log(N/n30); X['nshock7']=np.log(N.rolling(7,min_periods=6).mean()/n30); sz=QV/N; X['size7_30']=np.log(sz.rolling(7,min_periods=6).mean()/sz.rolling(30,min_periods=24).mean()); X['tradesize']=np.log(sz.rolling(30,min_periods=24).mean()); X['tbshare1']=TB/QV; X['tbshare7']=TB.rolling(7,min_periods=6).sum()/QV.rolling(7,min_periods=6).sum(); X['tbshare30']=TB.rolling(30,min_periods=24).sum()/QV.rolling(30,min_periods=24).sum(); X['tb7_30']=X['tbshare7']-X['tbshare30']
    X['corr_rv30']=r.rolling(30,min_periods=24).corr(np.log(QV)); X['flow_divergence']=X['tb7_30'].rank(axis=1,pct=True)-X['ret7'].rank(axis=1,pct=True)
    B=F(np.repeat(b.values[:,None],C.shape[1],1)); m=lambda a:a.rolling(60,min_periods=45).mean(); cov=m(r*B)-m(r)*m(B); var=m(B*B)-m(B)**2; be=cov/var; X['beta60']=be; e=r-be.shift()*B; X['idvol30']=e.rolling(30,min_periods=24).std(); 
    for k in(3,7,30): X[f'resid{k}']=e.rolling(k,min_periods=int(.8*k)).sum()
    X['corrbtc60']=r.rolling(60,min_periods=45).corr(B); d=B.where(B<0); X['downbeta']=(r.where(B<0)*d).rolling(90,min_periods=20).mean()/(d*d).rolling(90,min_periods=20).mean(); X['lagbeta']=r.rolling(60,min_periods=45).corr(B.shift())
    X['age']=np.log(F(D.AGE)); up=(r>0).astype(float).where(r.notna()); X['updays14']=up.rolling(14,min_periods=10).mean(); X['btcpair_only']=F((~D.USDT).astype(float)); dow=np.array([x.dayofweek for x in D.idx])
    s=r.copy(); X['sameday']=pd.concat([s[dow==k].rolling(8,min_periods=6).mean().shift(1).reindex(s.index) for k in range(7)]).groupby(level=0).sum(min_count=1).shift(-1) if False else X['updays14']*np.nan
    X.pop('sameday'); return {k:v.replace([np.inf,-np.inf],np.nan).values.astype('f4') for k,v in X.items()}
