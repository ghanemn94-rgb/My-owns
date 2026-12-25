# Rough point-in-time AAOIFI screen for the whole market. Accounting values come without file dates, so each is used only 100 days after its period end. Output: wide boolean on the calendar + sic + cik
import numpy as np,pandas as pd,json,sys,ast; sys.path.insert(0,str(__import__('pathlib').Path(__file__).resolve().parents[2])); D=__import__('os').environ['HALAL_DATA']+'/broad/'
z=np.load(D+'wide.npz'); cal=pd.DatetimeIndex(z['cal']); E=z['ent']; P,AC,DV=z['c'],z['ac'],z['dv']; have=np.isfinite(AC); first,last=have.argmax(0),len(cal)-1-have[::-1].argmax(0)
s=pd.read_parquet(D+'subs.parquet'); M={}
for r in s.itertuples():
    for p,(a,b) in json.loads(r.pref).items(): M.setdefault(p,[]).append((pd.Timestamp(a),pd.Timestamp(b),r.cik,1))
    for t in (r.tickers if r.tickers is not None else []): M.setdefault(str(t).upper().replace('-','.'),[]).append((pd.Timestamp('2026-01-01'),pd.Timestamp('2026-12-01'),r.cik,2))
CT={}                                              # current ticker -> CIK (listed companies only)
for r in s.itertuples():
    for t in (r.tickers if r.tickers is not None else []): CT.setdefault(str(t).upper().replace('-','.'),r.cik)
SP={}                                              # exact CIKs of index members, with the year their membership row ends where the ticker was reused
for k,v in pd.read_pickle(__import__('os').environ['HALAL_DATA']+'/sharia.pkl')['cik'].items():
    if pd.notna(v): SP.setdefault(k.split('~')[0],[]).append(((pd.Timestamp(k.split('~')[1]+'-28') if '~' in k else pd.Timestamp('2030-01-01')),int(v)))
has=set(s.cik[[len(t)>0 if t is not None else False for t in s.tickers]]); ck=np.full(len(E),-1); how={k:0 for k in('index','current','filing','none')}; EndD=len(cal)-1
RT=['']*len(E)
for j,e in enumerate(E):
    t=e.split('#')[0]; a,b=cal[first[j]],cal[last[j]]; alive=last[j]>EndD-30; q=[(d,c) for d,c in SP.get(t,[]) if (alive and d.year==2030) or (not alive and d.year<2030 and abs((d-b).days)<400)]
    if q: ck[j]=q[0][1]; how['index']+=1; continue
    if alive and t in CT: ck[j]=CT[t]; how['current']+=1; continue                             # still trading at the end of the prices: the SEC's own ticker list decides
    RT[j]='filing'; best=None                                                                  # stopped or renamed (also after the last price, so nobody is dropped for a later takeover): the ticker prefix in the company's own report file names, dates must overlap
    for x,y,c,k in (M.get(t) or M.get(t.split('.')[0]) or []):
        if k!=1 or (len(t)<=2 and c in has) or (alive and y<pd.Timestamp('2025-03-01')): continue
        ov=(min(b,y+pd.Timedelta(days=120))-max(a,x-pd.Timedelta(days=150))).days
        if ov<(.5 if len(t)<=3 else .15)*(b-a).days: continue
        if ov>0 and (best is None or ov>best[0]): best=(ov,c)
    if best: ck[j]=best[1]; how['filing']+=1
    else: how['none']+=1
liq=(pd.DataFrame(DV).rolling(60,min_periods=50).median().values>2e7)&(P>=5); w=liq.sum(0)
print(how); 
for y in range(2012,2027):
    i=np.flatnonzero(cal.year==y); q=liq[i].any(0); d=q&(last<len(cal)-30); print(y,'liquid',int(q.sum()),'mapped %.2f'%(ck[q]>0).mean(),'| later-dead',int(d.sum()),'mapped %.2f'%((ck[d]>0).mean() if d.any() else 0),end=' ; ')
print()
import sharia as SH; sic=pd.to_numeric(s.set_index('cik').sic,errors='coerce').fillna(0).astype(int); sc=np.array([sic.get(c,0) if c>0 else 0 for c in ck]); XS={2080,2084,2085,7993,7948}; act=np.array([bool(c>0 and not(6000<=x<6500) and x!=6770 and x!=6221 and x not in SH.EX_SIC and x not in XS and x not in SH.STRICT_SIC and x>0) for c,x in zip(ck,sc)])
f=pd.read_parquet(D+'frames.parquet'); f=f[f.cik.isin(set(ck))]; f['end']=pd.to_datetime(f.end); f['use']=f.end+pd.Timedelta(days=100)
def wide(tag,how='last'):
    x=f[f.tag==tag].sort_values('end').drop_duplicates(['cik','use'],keep='last').pivot(index='use',columns='cik',values='val'); return x.reindex(x.index.union(cal)).ffill(limit=None).reindex(cal)
def grp(tags,fn):
    L=[wide(t) for t in tags if (f.tag==t).any()]; c=sorted(set(ck[ck>0])); A=np.stack([l.reindex(columns=c).values for l in L]); return pd.DataFrame(fn(A),cal,c)
mx=lambda A:np.nanmax(np.nan_to_num(A,nan=0),0); sm=lambda A:np.nansum(A,0)
lt=grp(['LongTermDebt'],mx); nc=grp(['LongTermDebtNoncurrent','ConvertibleNotesPayableNoncurrent'],mx); cu=grp(['LongTermDebtCurrent','DebtCurrent'],mx); st=grp(['ShortTermBorrowings'],mx); debt=np.maximum(lt+st,nc+np.maximum(cu,st))
cash=np.maximum(grp(['CashAndCashEquivalentsAtCarryingValue'],mx)+grp(['ShortTermInvestments','MarketableSecuritiesCurrent','AvailableForSaleSecuritiesDebtSecuritiesCurrent'],mx),grp(['CashCashEquivalentsAndShortTermInvestments'],mx))+grp(['MarketableSecuritiesNoncurrent','LongTermInvestments'],mx)
ie=grp(['InterestExpense'],mx); known=grp(['LongTermDebt','LongTermDebtNoncurrent','ConvertibleNotesPayableNoncurrent','LongTermDebtCurrent','DebtCurrent','ShortTermBorrowings'],lambda A:np.isfinite(A).any(0)); debt=debt.where(known.values.astype(bool),ie.values/.045)
# extra names: gold, gambling, pawn and consumer loans, cannabis, alcohol, tobacco, and funds that share an operating company's file prefix
XT=set(SH.EX_TICK)|set(SH.STRICT_TICK)|set('HL SSRM RGLD IIPR CHDN FCFS CRON CGC TLRY ACB SNDL LGF.A LGF.B SGMS LNW CONN VAC TPB UVV MGPI EEM EDC CWI E ET GOLD TGH INDV'.split()); act&=np.array([e.split('#')[0] not in XT for e in E])
rev=grp(['Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet'],mx); inc=grp(['InvestmentIncomeInterest'],mx); dep=grp(['Deposits','PremiumsEarnedNet'],mx); assets=wide('Assets').reindex(columns=debt.columns); sh=wide('EntityCommonStockSharesOutstanding').reindex(columns=debt.columns)
ok=np.zeros(P.shape,bool)
for j,c in enumerate(ck):
    if not act[j]: continue
    sj=sh[c].values; m=pd.Series(P[:,j]*sj).rolling(252,min_periods=60).mean().values; a=np.isfinite(assets[c].values)&np.isfinite(m)&(m>0)
    ok[:,j]=a&(debt[c].values<=.30*m)&(cash[c].values<=.30*m)&(inc[c].values<=.05*np.maximum(rev[c].values,1))&(dep[c].values<=0)
print('halal and liquid per year',{y:int((ok&liq)[cal.year==y].sum(1).mean()) for y in range(2012,2027)})
ok[:,[i for i,e in enumerate(E) if e=='S#1']]=False; ok[np.ix_(cal>='2025-05-01',[i for i,e in enumerate(E) if e.split('#')[0]=='B'])]=False      # S#1 is Sprint, not the company matched; the ticker B passed from Barnes to a gold miner
np.savez_compressed(D+'halal.npz',ok=ok,cik=ck,sic=sc,route=np.array(RT))
H=pd.read_pickle(__import__('os').environ['HALAL_DATA']+'/sharia.pkl'); PM=pd.read_pickle(__import__('os').environ['HALAL_DATA']+'/panel.pkl')['member']; cols={c.split('~')[0]:c for c in H['ok'].columns}; A=[]
for y in ('2018-06-01','2022-06-01','2024-06-03'):
    t=pd.Timestamp(y); i=cal.get_loc(t); mm=PM.loc[t].fillna(False).astype(bool); a=b=n=0; x01=x10=0; B10=[]
    for j,e in enumerate(E):
        c=cols.get(e.split('#')[0])
        if c and have[i,j] and mm.get(c,False): n+=1; u,v=bool(ok[i,j]),bool(H['ok'].at[t,c]); a+=u==v; x01+=(not u)&v; x10+=u&(not v); (B10.append(c) if u and not v else 0)
    print(y,'S&P names',n,'same verdict as the exact screen %.2f'%(a/n),'exact halal but rough not',x01,'rough halal but exact not',x10,B10[:45])
