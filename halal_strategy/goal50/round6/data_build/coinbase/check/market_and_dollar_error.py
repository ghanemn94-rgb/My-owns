"""market columns recomputed; error of the dollar-volume estimate on wide-range days"""
import json,pandas as pd,numpy as np,os,requests,time,warnings;warnings.simplefilter('ignore')
R='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/coinbase';S=R+'/../../sealed/'
z=np.load(S+'coins.npz',allow_pickle=True);cal=pd.DatetimeIndex(z['cal']);ent=list(z['ent'].astype(str));C=z['c'];QV=z['qv'];H=np.isfinite(C)
K=pd.read_parquet(S+'coinbase_mkt.parquet').set_index('date');mp=pd.read_csv(R+'/map_coinbase.csv');mp=mp[mp.status=='ok'].set_index('ent')
P=json.load(open(R+'/products.json'));V={}
def tp(d): o,c=d.open,d.close;mx=np.maximum(o,c)*1.5;mn=np.minimum(o,c)/1.5;return np.exp((np.log(o)+np.log(c)+np.log(np.minimum(d.high,mx))+np.log(np.maximum(d.low,mn)))/4)
raw={}
for p in P:
    q=p['quote_currency']
    if q in('USD','USDC','USDT'):
        d=pd.read_csv(f"{R}/candles/{p['id']}.csv");d.index=pd.to_datetime(d.time,unit='s');raw.setdefault(p['base_currency'],{})[q]=d
def main(b): 
    s=None
    for q in('USD','USDC','USDT'):
        if q in raw[b]: x=(raw[b][q].volume*tp(raw[b][q])).reindex(cal);s=x if s is None else s.where(s.notna(),x)
    return s
V={b:main(b) for b in raw};VV=pd.DataFrame(V)
ST={"USDT","USDC","DAI","PAX","BUSD","GUSD","USDS","USD1","PYUSD","EURC","GYEN","XSGD","TGBP","AUDD","UST","MUSD","PAXG"}
allq=VV[[b for b in VV if b not in ST]].sum(axis=1)
pan=pd.Series(0.,cal);seen={}
own=pd.DataFrame(0.,cal,sorted(V))
extra={'G':['GAL'],'GLM':['GNT'],'RNDR':['RENDER'],'MATIC':['POL']}
use=pd.DataFrame(False,cal,sorted(V))
for e,x in mp.coinbase.items():
    for b in x.split('/'): use.loc[H[:,ent.index(e)],b]=True
pan=(VV[sorted(V)].fillna(0)*use).sum(axis=1)
tot=pd.Series(np.nansum(QV,1),cal)
print('all',(K.cb_qv_all_coins/allq-1).abs().max(),'panel',(K.cb_qv_panel_coins/pan-1).abs().max(),((K.cb_qv_panel_coins/pan-1).abs()>1e-6).sum(),K.index[(K.cb_qv_panel_coins/pan-1).abs()>1e-6][:5],'tot',(K.panel_qv/tot-1).abs().max())
rng=np.random.default_rng(3)
for t in rng.choice(np.arange(40,len(cal)),15,replace=False):
    w=slice(t-6,t+1);m=slice(t-29,t+1);ib,ie=ent.index('BTC#0'),ent.index('ETH#0');vb,ve=VV.BTC.values,VV.ETH.values;k=K.iloc[t]
    us=raw['USDT']['USD'].close.reindex(cal).values;bp=raw['BTC']['USD'].close.reindex(cal).values/C[:,ib]-1;ep=raw['ETH']['USD'].close.reindex(cal).values/C[:,ie]-1
    y=[bp[t],bp[w].mean(),(1+bp[t])/us[t]-1,vb[t]/(vb[t]+QV[t,ib]),vb[w].sum()/(vb[w].sum()+np.nansum(QV[w,ib])),vb[m].sum()/(vb[m].sum()+np.nansum(QV[m,ib])),ep[t],ep[w].mean(),ve[m].sum()/(ve[m].sum()+np.nansum(QV[m,ie])),pan.values[w].sum()/tot.values[w].sum(),pan.values[m].sum()/tot.values[m].sum(),allq.values[w].sum()/tot.values[w].sum(),us[t]]
    g=[k.btc_premium,k.btc_premium_7d,k.btc_premium_fx,k.btc_cb_share,k.btc_cb_share_7d,k.btc_cb_share_30d,k.eth_premium,k.eth_premium_7d,k.eth_cb_share_30d,k.cb_vol_ratio_7d,k.cb_vol_ratio_30d,k.cb_all_vol_ratio_7d,k.usdt_usd]
    print(cal[t].date(),'ok' if np.allclose(y,g,rtol=1e-6,atol=1e-10,equal_nan=True) else (y,g))
rows=[]
for e,x in mp.coinbase.items():
    b=x.split('/')[0];j=ent.index(e)
    for q in('USD','USDC','USDT'):
        if q in raw[b]:
            d=raw[b][q];d=d[d.index.isin(cal[H[:,j]])];r=d.high/d.low;rows.append(pd.DataFrame(dict(e=e,pid=f'{b}-{q}',r=r,v=d.volume*tp(d))));break
r=pd.concat(rows);print('coin-days',len(r),{k:int((r.r>k).sum()) for k in(1.2,1.3,1.4,1.5,2,3,5)})
s=requests.Session();s.headers['User-Agent']='research-client/1.0';out=[]
for lo,hi,n in((1.0,1.2,25),(1.2,1.4,25),(1.4,2,30),(2,3,25),(3,1e9,25)):
    x=r[(r.r>lo)&(r.r<=hi)];x=x.sample(min(n,len(x)),random_state=1);er=[]
    for t,w in x.iterrows():
        g=s.get(f'https://api.exchange.coinbase.com/products/{w.pid}/candles',params=dict(granularity=300,start=t.isoformat()+'Z',end=(t+pd.Timedelta(minutes=1435)).isoformat()+'Z'));time.sleep(.2);h=np.array(g.json(),float)
        if h.ndim<2: continue
        q=(h[:,5]*(h[:,1]+h[:,2]+h[:,4]*2)/4).sum();er.append(w.v/q-1)
    er=np.array(er);print('range',lo,hi,'n',len(er),'median abs err %.4f'%np.median(np.abs(er)),'p90 %.3f'%np.quantile(np.abs(er),.9),'min %.3f max %.3f mean %.3f'%(er.min(),er.max(),er.mean()))
