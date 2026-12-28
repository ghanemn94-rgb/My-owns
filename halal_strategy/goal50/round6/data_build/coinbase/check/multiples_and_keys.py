"""multiples: constant ratio between any unmapped panel coin and any Coinbase base; renames with redenomination; double counting; keys"""
import numpy as np,pandas as pd,glob,os,warnings;warnings.simplefilter('ignore')
R='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/coinbase';S=R+'/../../sealed/'
z=np.load(S+'coins.npz',allow_pickle=True);cal=pd.DatetimeIndex(z['cal']);ent=list(z['ent'].astype(str));C=np.log(z['c']);mp=pd.read_csv(R+'/map_coinbase.csv').set_index('ent')
fs={}
for f in glob.glob(R+'/candles/*.csv'):
    b,q=os.path.basename(f)[:-4].rsplit('-',1)
    if q in('USD','USDC','USDT'):
        d=pd.read_csv(f)
        if len(d): fs.setdefault(b,{})[q]=pd.Series(np.log(d.close.values),pd.to_datetime(d.time,unit='s'))
bs=sorted(fs);M=[]
for b in bs:
    s=None
    for q in('USD','USDC','USDT'):
        if q in fs[b]: s=fs[b][q] if s is None else s.combine_first(fs[b][q])
    M.append(s.reindex(cal).values)
M=np.array(M).T
for e in ent:
    st=mp.status.get(e,'?')
    if st=='ok': continue
    g=C[:,[ent.index(e)]]-M;n=np.isfinite(g).sum(0);k=np.flatnonzero(n>=10)
    if not len(k): continue
    m=np.nanmedian(g[:,k],0);mad=np.nanmedian(np.abs(g[:,k]-m),0);o=np.argsort(mad)[:2]
    for u in o:
        if mad[u]<.02: print(e,bs[k[u]],'n',n[k[u]],'ratio %.5g'%np.exp(m[u]),'mad %.4f'%mad[u],st[:30])
D=pd.read_parquet(S+'coinbase.parquet');K=pd.read_parquet(S+'coinbase_mkt.parquet')
print(D.dtypes.to_string());print(K.dtypes.iloc[:2]);print('dup',D.duplicated(['date','ent']).sum(),'inf',np.isinf(D.select_dtypes('number').values).sum(),np.isinf(K.select_dtypes('number').values).sum())
H=np.isfinite(C);px=pd.DataFrame(H,cal.astype('datetime64[ns]'),ent).stack();px=set(px[px].index);kk=set(zip(D.date,D.ent));print('panel days',len(px),'rows',len(kk),'rows outside panel',len(kk-px),'panel days without row',len(px-kk),sorted({e for _,e in px-kk}))
print('K dates equal cal',(pd.DatetimeIndex(K.date)==cal).all())
# two ents with the same product on the same day
d=D[(D.cb_qv>0)].copy();u=mp.coinbase.dropna();u=u[mp.status=='ok'];b={}
for e,x in u.items():
    for p in x.split('/'): b.setdefault(p,[]).append(e)
for p,es in b.items():
    if len(es)>1:
        w=d[d.ent.isin(es)].groupby('date').ent.nunique();print(p,es,'days with two',int((w>1).sum()),(str(w[w>1].index.min())[:10],str(w[w>1].index.max())[:10]) if (w>1).any() else '')
c=D[D.cb_qv>0].groupby(['date','cb_qv']).size();print('identical cb_qv on the same day in two ents',(c>1).sum())
