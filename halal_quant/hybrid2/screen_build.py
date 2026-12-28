"""Statement data behind screen.py (v2 halal screen).   python3 screen_build.py all      then   python3 screen.py build <era>
extract   SEC financial statement data sets 2013q1-2026q3 (public copy on huggingface): balance sheet / income statement lines with their PRINTED labels, undimensioned facts, revenue by segment member -> W/ext/<q>_{sub,pre,num,seg}.parquet (400 MB)
measure   debt and cash by label or tag (custom tags are caught by the label), liabilities no line explains, interest income -> W/ext/<q>_meas.parquet
lines     share of revenue of every segment / product / customer group and whether its name points to finance, vice, media or defence -> W/seg_all.parquet
filings   one row per filing: debt2 cash2 ii2 (interest share of income), rb (basic shares / share count used by the old cap), stale (share count unknown) -> W/filings.parquet
Everything is dated by the acceptance time of the filing."""
import pickle, io, zipfile, requests, sys, re, os, time, json, glob, numpy as np, pandas as pd
S='/tmp/claude-0/s/634671056335/scratchpad'; W=f'{S}/work/hyb2/screen'; B='https://huggingface.co/datasets/dragonlimited/Dragon-Finance-Equities/resolve/main/'
FORMS={b'10-K',b'10-Q',b'10-K/A',b'10-Q/A',b'10-KT',b'10-QT',b'20-F',b'40-F',b'6-K',b'20-F/A',b'8-K',b'S-1',b'S-1/A',b'S-4',b'424B3'}
XT=re.compile(rb'^(InterestPaid|InterestExpense|InterestIncome|InvestmentIncome|LongTermDebt$|LongTermDebtNoncurrent$|LongTermDebtCurrent$|DebtCurrent$|DebtInstrumentCarryingAmount$|FinanceLeaseLiability|CapitalLeaseObligations|ConvertibleNotesPayable|ConvertibleDebt|NotesPayable$|LoansPayable$|SecuredDebt$|SeniorNotes$|LineOfCredit$|LongTermLineOfCredit$)')
RV=re.compile(rb'^(Revenues?$|RevenueFromContractWithCustomer|SalesRevenue|RevenuesNetOfInterestExpense|.*Revenues?$)'); AX=(b'BusinessSegments=',b'ProductOrService=',b'ProductsAndServices=',b'MajorCustomers=',b'ContractWithCustomerSalesChannel=',b'IndustrySector=',b'TypeOfCustomer')
def extract(q):
    """one quarter: reads its zip out of the archive by byte range (index.pkl: quarter -> archive, offset, size) and keeps the panel companies"""
    o=f'{W}/ext/{q}'
    if os.path.exists(o+'_seg.parquet'): return
    t=time.time(); I=pickle.load(open(f'{W}/index.pkl','rb')); C=set(int(c) for c in pd.read_parquet(f'{S}/panel/meta.parquet',columns=['cik']).cik); p,off,z=I[q]
    for k in range(6):
        r=requests.get(B+p,headers={'Range':f'bytes={off}-{off+z-1}','User-Agent':'research client'},timeout=300)
        if r.status_code==206 and len(r.content)==z: break
        time.sleep(5*(k+1))
    Z=zipfile.ZipFile(io.BytesIO(r.content)); f=Z.open('sub.txt'); h=f.readline().rstrip(b'\r\n').split(b'\t'); ix={k:h.index(k) for k in (b'adsh',b'cik',b'name',b'sic',b'form',b'period',b'accepted',b'countryba')}; per={}; sub=[]
    for l in f:
        a=l.rstrip(b'\r\n').split(b'\t')
        if int(a[ix[b'cik']]) in C and a[ix[b'form']] in FORMS and a[ix[b'period']]: per[a[ix[b'adsh']]]=a[ix[b'period']]; sub.append([a[ix[k]].decode('utf8','replace') for k in ix])
    pd.DataFrame(sub,columns=[k.decode() for k in ix]).to_parquet(o+'_sub.parquet')
    f=Z.open('pre.txt'); f.readline(); pre=[]; tg={}
    for l in f:
        ad=l[:20]
        if ad not in per: continue
        a=l.rstrip(b'\r\n').split(b'\t'); s=a[3]
        if s in (b'BS',b'IS',b'CI') or (s==b'CF' and b'nterest' in a[8]): pre.append((ad.decode(),s.decode(),int(a[1]),int(a[2]),int(a[4] or 0),a[6].decode(),a[8].decode('utf8','replace')[:120])); tg.setdefault(ad,set()).add(a[6])
    f=Z.open('num.txt'); f.readline(); num=[]; seg=[]
    for l in f:
        ad=l[:20]
        if ad not in per: continue
        a=l.split(b'\t')
        if a[3]!=per[ad] or a[7] or not a[8] or a[5]!=b'USD': continue
        if not a[6]:
            if a[1] in tg.get(ad,()) or XT.match(a[1]): num.append((ad.decode(),a[1].decode(),int(a[4]),float(a[8])))
        elif RV.match(a[1]) and any(x in a[6] for x in AX): seg.append((ad.decode(),a[1].decode(),int(a[4]),a[6].decode('utf8','replace')[:300],float(a[8])))
    pd.DataFrame(pre,columns='adsh stmt report line inpth tag label'.split()).to_parquet(o+'_pre.parquet'); pd.DataFrame(num,columns='adsh tag qtrs value'.split()).to_parquet(o+'_num.parquet'); pd.DataFrame(seg,columns='adsh tag qtrs seg value'.split()).to_parquet(o+'_seg.parquet'); print(q,len(sub),len(pre),len(num),len(seg),round(time.time()-t),flush=True)
r_=lambda s: re.compile(s,re.I)
DL=r_(r'\bdebt|borrowing|borrowed|notes? payable|\bloans?\b|credit facilit|lines? of credit|revolv|convertible|\bnotes\b|debenture|commercial paper|mortgage|(finance|financing|capital|capitalized) leases?|obligations? under (capital|finance)|financing (obligation|liabilit|arrangement)|term facility|credit agreement|\bbonds?\b|overdraft|floor ?plan|long[- ]term obligations?|bank (advances|credit)|securitization|sale[- ]leaseback')
DT=r_(r'Debt|Borrowing|NotesPayable|LoansPayable|LineOfCredit|LinesOfCredit|ConvertibleNotes|SeniorNotes|CommercialPaper|FinanceLeaseLiability|CapitalLeaseObligation|TermLoan|RevolvingCredit|FinancingObligation')
DX=r_(r'^less|receivable|issuance cost|financing costs?|preferred|warrant|derivative|embedded|\btax|interest payable|accrued interest|operating lease|\basset|allowance|make[- ]whole|accrued (expenses|liabilities|compensation)|right[- ]of[- ]use|unamortized|held for sale'); CUT=r_(r',?\s*\b(net of|net|less|excluding|exclusive|including|inclusive|includes)\b.+$')
CL=r_(r'\bcash\b|securities|investments?\b|time deposit|certificates? of deposit|treasury (bill|sec)|bank deposits?|deposits with banks|interest[- ]bearing deposit|funds (held|receivable)|(client|customer|settlement|trust) (fund|asset)|term deposits?')
CT=r_(r'ShortTermInvestments|MarketableSecurities|AvailableForSale|HeldToMaturity|DebtSecurities|LongTermInvestments|^Cash|RestrictedCash|TradingSecurities')
CX=r_(r'equity[- ]method|affiliate|unconsolidated|joint venture|equity (securities|investments?|interests?)|real estate|surrender|receivable|insurance|property|prepaid|deferred|\btax|\blease|investees?|non-?marketable|privately|collateral|subsidiar|partnership|hedg|intangible|goodwill|derivative|digital|inventor|land|held for sale|\badvances|decommissioning|nuclear')
IL=r_(r'interest (income|and (other|dividend|investment))|investment income|income from investments|interest earned|dividend income|(other|miscellaneous) (income|\(?expenses?\)?,? ?(/|and|or|-)? ?\(?income)|^other,? net|^other$|other non-?operating|gains?,?( \(loss(es)?\))? on|non-?operating income'); IX=r_(r'expense$|interest expense|total|tax|comprehensive|before|per share|operating income \(|from operations|extinguish|loss on')
II=r_(r'interest (income|and (other|dividend|investment))|investment income|income from investments|interest earned|dividend income')
P_=re.compile(r'\([^)]*\)')
def measure(q):
    """debt, liabilities no line explains, cash + securities, interest income, revenue of every filing of the quarter"""
    p=pd.read_parquet(f'{W}/ext/{q}_pre.parquet'); n=pd.read_parquet(f'{W}/ext/{q}_num.parquet'); p=p[p.inpth==0]
    n0=n[n.qtrs==0].drop_duplicates(['adsh','tag'])[['adsh','tag','value']]; b=p[p.stmt=='BS'].merge(n0,on=['adsh','tag']).sort_values(['adsh','report','line']); A=b[b.tag=='Assets'].drop_duplicates('adsh')[['adsh','report','line','value']].rename(columns={'line':'la','value':'assets'}); b=b.merge(A,on=['adsh','report']).drop_duplicates(['adsh','tag']); b['lab']=b.label.str.replace(P_,'',regex=True).str.strip(); tot=b.lab.str.contains(r'^\s*(?:total|sub-?total)',case=False,regex=True)
    li=b[b.line>b.la].copy(); eq=li.tag.str.contains(r'^(?:CommonStock|PreferredStock|StockholdersEquity|TemporaryEquity|RedeemableNoncontrolling|AdditionalPaid|MinorityInterest|RetainedEarnings|PartnersCapital|MembersEquity|CommitmentsAndContingencies|LiabilitiesAndStockholdersEquity)'); le=li[eq].groupby('adsh').line.min().rename('lq'); li=li.join(le,on='adsh'); li=li[(li.line<li.lq.fillna(1e9))|(li.tag=='Liabilities')]
    li['t']=tot.reindex(li.index)|li.tag.isin(['Liabilities','LiabilitiesCurrent','LiabilitiesNoncurrent','LiabilitiesOtherThanLongtermDebtNoncurrent']); isd=(li.lab.str.contains(DL)|li.tag.str.contains(DT))&~li.lab.str.replace(CUT,'',regex=True).str.contains(DX)&~li.tag.isin(['Liabilities','LiabilitiesCurrent','LiabilitiesNoncurrent']); v=li.value.clip(lower=0)
    o=A.set_index('adsh')[['assets']]; o['d_sum']=v[isd&~li.t].groupby(li.adsh).sum(); o['d_tot']=v[isd&li.t].groupby(li.adsh).max(); o['liab']=li[li.tag=='Liabilities'].groupby('adsh').value.max(); o['leaf']=v[~li.t].groupby(li.adsh).sum(); o['lcur']=li[li.tag=='LiabilitiesCurrent'].groupby('adsh').value.max()
    E=b[b.tag.isin(['StockholdersEquity','StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest'])].groupby('adsh').value.max(); lse=b[b.tag=='LiabilitiesAndStockholdersEquity'].groupby('adsh').value.max(); te=b[b.tag.str.contains('^(?:TemporaryEquity|RedeemableNoncontrolling)')].groupby('adsh').value.max(); o['liab2']=lse-E-te.reindex(lse.index).fillna(0)
    a=b[b.line<=b.la]; isc=(a.lab.str.contains(CL)|a.tag.str.contains(CT))&~a.lab.str.contains(CX)&~a.tag.str.contains('EquityMethod|EquitySecurities'); ta=tot.reindex(a.index)|a.tag.isin(['CashCashEquivalentsAndShortTermInvestments']); v=a.value.clip(lower=0); isc&=~a.tag.isin(['Assets','AssetsCurrent']); o['c_sum']=v[isc&~ta].groupby(a.adsh).sum(); o['c_tot']=v[isc&ta].groupby(a.adsh).max()
    f=n[n.qtrs>0]; i=p[p.stmt.isin(['IS','CI'])]; ig=i.drop_duplicates(['adsh','tag'])[['adsh','tag','label','line','stmt']]; f=f.merge(ig,on=['adsh','tag'],how='left'); f['lab']=f.label.fillna('').str.replace(P_,'',regex=True).str.strip(); fi=f.stmt=='IS'
    REV=f.tag.isin(['Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','RevenueFromContractWithCustomerIncludingAssessedTax','SalesRevenueNet','SalesRevenueGoodsNet','SalesRevenueServicesNet','RevenuesNetOfInterestExpense']); rv=f[REV].groupby(['adsh','qtrs']).value.max().rename('rev').reset_index()
    g=lambda m: f[m].groupby(['adsh','qtrs']).value
    t1=g(f.tag.isin(['InvestmentIncomeInterest','InterestIncomeOther','InvestmentIncomeInterestAndDividend','OtherInterestAndDividendIncome','InterestIncomeOperating','InterestAndDividendIncomeOperating'])).max().rename('ii_old'); t2=g(f.tag.str.contains(r'^(?:InterestIncome|InvestmentIncome)')&~f.tag.str.contains('ExpenseN|Affiliat|PurchasedFinancialAsset')).max().rename('ii_tag'); t3=g(fi&f.lab.str.contains(II)&~f.lab.str.contains(IX)).sum().rename('ii_lab'); t4=g(fi&f.lab.str.contains(IL)&~f.lab.str.contains(IX)&(f.value>0)).sum().rename('oi_lab')
    t5=g(f.tag.str.contains('^InterestExpense')|(fi&f.lab.str.contains('interest expense',case=False))).max().rename('ie'); t6=g(f.tag.isin(['InterestPaidNet','InterestPaid'])).max().rename('ip')
    x=rv.set_index(['adsh','qtrs']).join([t1,t2,t3,t4,t5,t6],how='outer').reset_index(); k=x.sort_values('qtrs').drop_duplicates('adsh',keep='last').set_index('adsh'); xr=x[x.rev.notna()].sort_values('qtrs').drop_duplicates('adsh',keep='last').set_index('adsh'); k=xr.combine_first(k); o=o.join(k,how='outer'); ce=f[f.tag.isin(['InterestPaidNet','InterestPaid'])].sort_values('qtrs').drop_duplicates('adsh',keep='last').set_index('adsh'); o['ip_a']=ce.value*4/ce.qtrs; fe=f[f.tag.str.contains('^InterestExpense')&(f.value>0)].sort_values('qtrs').groupby('adsh').last(); o['ie_a']=fe.value*4/fe.qtrs
    s=pd.read_parquet(f'{W}/ext/{q}_sub.parquet').drop_duplicates('adsh').set_index('adsh'); return s.join(o,how='left').assign(q=q)
KW=dict(fin=r'^(?!.*(?:Excluding|SalesChannel|Interruption|NonInterest)).*(?:Financial(?!Reporting|Position|Statement)|Financing|Insur|Annuit|Underwrit|\bBank|[a-z]Bank(?:ing|s|$|A-Z)|Banking|Lending|Loan|Mortgage|CreditCard|CreditServices|ConsumerCredit|(?:^|[a-z])Interest(?!ed|Entit)|Pawn|CapitalMarkets|WealthManagement|AssetManagement(?!Solution)|(?<!Customs)(?<!Truck)(?<!Freight)(?<!Wholesale)Brokerage|Fintech|FloatRevenue|Escrow|Fiduciary|InvestmentManagement|InvestmentServices|InvestmentBank|SalesTypeLease|DirectFinancing|Peo[A-Z]|PayLater)',
 vice=r'Alcohol|Beer|Wine|Spirits|Liquor|Brew|Tobacco|Cigar|Nicotine|Vapor(?!Rec|iz|Dep)|Cannabis|Hemp|Pork|Bacon|\bHam\b|Hog|Swine|Casino|Gambl|Lotter|Wager|Sportsbook|SlotM|Racing|Racetrack|GamingOper|GamingMach|GamingEquip|Bar[sA-Z]?And|Nightclub',
 media=r'^(?!.*(?:Contribution|Fund|Royalt|Franchis)).*(?:Advert|FilmedE|FeatureFilm|FilmProd|FilmE|Motion ?Picture|(?<!Connected)Television|Broadcast|Music|Entertainment|Theat(?!erS)|Concert|Streaming|Dating|Studio|CableNetwork|MediaNetwork|RadioS|Magazine|Newspaper|HomeVideo)',
 defn=r'Defen[sc]e|Military|Missile|Munition|Weapon|Firearm|Ammunition|Naval|NationalSecurity|Intelligence(?:And|Community)|Armament|Tactical|CombatS|Warfare|DepartmentOfDef|ArmoredV|Shipbuild|Lethal')
AXES={'BusinessSegments','ProductOrService','ProductsAndServices','MajorCustomers','ContractWithCustomerSalesChannel','IndustrySector','TypeOfCustomer'}; SKIP={'Geographical','ConsolidationItems','SegmentConsolidationItems'}
def lines_of(q):
    """share of revenue per segment / product / customer group"""
    g=pd.read_parquet(f'{W}/ext/{q}_seg.parquet'); g=g[g.tag.str.contains(r'^(?:Revenue|Sales|.*Revenue)')&~g.tag.str.contains('Cost|Expense|Deferred|IncomeTax|Percent|Unbilled|Remaining|Obligation|Interest')]
    u=g.seg.drop_duplicates(); P=[]
    for s in u:
        d=dict(x.split('=',1) for x in s.split(';') if '=' in x); a=[k for k in d if k in AXES]; o=[k for k in d if k not in AXES and k not in SKIP]; c=d.get('ConsolidationItems',d.get('SegmentConsolidationItems','OperatingSegments'))
        if len(a)!=1 or o or not c.startswith(('OperatingSegments','ReportableS')): continue
        P.append((s,a[0],d[a[0]],'Geographical' in d,'ExcludingInter' in c))
    P=pd.DataFrame(P,columns='seg ax mem geo ex'.split()); g=g.merge(P,on='seg'); g=g[g.value>0]
    g=g.sort_values('qtrs'); mq=g.groupby('adsh').qtrs.transform('max'); g=g[g.qtrs==mq]
    y=g.groupby(['adsh','ax','mem','geo','ex','tag']).value.sum().reset_index().sort_values(['geo','value'],ascending=[True,False]); y=y.sort_values(['geo','ex','value'],ascending=[True,True,False]).drop_duplicates(['adsh','ax','mem']); R=pd.read_parquet(f'{W}/ext/{q}_meas.parquet')[['rev','cik','accepted','form']]; y=y.join(R,on='adsh'); y=y[y.rev>0]; y['p']=(y.value/y.rev).clip(upper=1); y['q']=q; return y[['adsh','cik','accepted','form','ax','mem','p','q']]
def lines():
    y=pd.concat([lines_of(f.split('/')[-1][:6]) for f in sorted(glob.glob(f'{W}/ext/*_seg.parquet'))]); y['cik']=y.cik.astype(int)
    sic=pd.concat([pd.read_parquet(f,columns=['cik','sic']) for f in glob.glob(f'{W}/ext/*_meas.parquet')]).drop_duplicates('cik').set_index('cik').sic.pipe(pd.to_numeric,errors='coerce'); y['sic']=y.cik.map(sic)
    for k,r in KW.items(): y[k]=y.mem.str.contains(re.compile(r))
    y['fin']&=~y.mem.str.contains('PrivateInsurer|PrivatePayor|ThirdPartyInsur|HealthInsurers'); y['fin']&=~(y.mem.str.contains('Commercial|Insur|Medicare|Payor|Payer')&(y.sic.between(8000,8099)|y.sic.between(2830,2836)|y.sic.between(3840,3851)|y.sic.isin([8731,8734,7363,5122])))
    y.to_parquet(f'{W}/seg_all.parquet'); print(len(y),y.adsh.nunique(),y.cik.nunique(),{k:int(y[k].sum()) for k in KW})
def filings():
    x=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f'{W}/ext/*_meas.parquet'))]).reset_index(names='adsh'); x['cik']=x.cik.astype(int); x['accepted']=pd.to_datetime(x.accepted,errors='coerce').astype('datetime64[ns]'); x=x.dropna(subset=['accepted','assets']).drop_duplicates('adsh')
    fa=pd.read_parquet(f'{S}/panel/facts.parquet'); fa=fa[pd.to_datetime(fa.ddate)==pd.to_datetime(fa.period)]; w=fa[(fa.qtrs>0)&fa.tag.isin(['WeightedAverageNumberOfSharesOutstandingBasic','WeightedAverageNumberOfShareOutstandingBasicAndDiluted'])]; ba=w.groupby('adsh').value.max(); cs=fa[(fa.qtrs==0)&(fa.tag=='CommonStockSharesOutstanding')].groupby('adsh').value.max()
    v=fa[(fa.qtrs>0)&fa.tag.isin(['NetIncomeLoss','EarningsPerShareBasic','EarningsPerShareBasicAndDiluted'])].sort_values('tag').drop_duplicates(['adsh','qtrs','tag']).assign(k=lambda d:np.where(d.tag=='NetIncomeLoss','ni','eps')).drop_duplicates(['adsh','qtrs','k']).pivot(index=['adsh','qtrs'],columns='k',values='value'); v=(v.ni/v.eps).where(v.eps.abs()>=.05).groupby('adsh').last(); sh=pd.read_parquet(f'{S}/panel/fund.parquet').sort_values('accepted').drop_duplicates('adsh'); sh['shm']=sh.groupby('cik').sh.ffill(); sh=sh.set_index('adsh'); own=x.adsh.map(sh.sh); shm=x.adsh.map(sh.shm)
    r1=(x.adsh.map(ba)/shm).where(own.notna()).where(lambda s:(s>.3)&(s<=1.0001)); r2=(x.adsh.map(cs).where(lambda s:s>1e5).fillna(x.adsh.map(v).where(lambda s:s>1e5))/shm).where(own.isna()).where(lambda s:(s>.02)&(s<50)); x['rb']=r1.fillna(r2); x['stale']=own.isna()&x.rb.isna(); x['rb']=x.rb.where(~x.stale).fillna(1.)
    fu=pd.read_parquet(f'{S}/panel/fund.parquet').drop_duplicates('adsh').set_index('adsh'); x['o_debt']=x.adsh.map(fu.debt); x['o_cash']=x.adsh.map(fu.cash)
    L=x.liab.fillna(x.liab2); gap=(L-x.leaf).clip(lower=0); gap=gap.where(gap>.02*x.assets,0).fillna(0); lab=x[['d_sum','d_tot']].max(axis=1).fillna(0); lab=np.minimum(lab,L.fillna(np.inf)); x['debt2']=np.fmax(np.fmax(lab+gap,x.o_debt.fillna(0)),0); imp=np.fmax(x.ie_a.fillna(0),x.ip_a.fillna(0))/.06; x['debt2']=np.where(x.debt2<=0,imp,x.debt2)
    x['cash2']=np.fmax(x[['c_sum','c_tot']].max(axis=1).fillna(0),x.o_cash.fillna(0))
    irx=json.load(open(f'{S}/yh/irx.json'))['chart']['result'][0]; tb=pd.Series(irx['indicators']['quote'][0]['close'],pd.to_datetime(irx['timestamp'],unit='s').normalize()).dropna()/100; tb.index=tb.index.astype('datetime64[ns]'); x=x.sort_values('accepted').reset_index(drop=True); x['tb']=pd.merge_asof(x[['accepted']],tb.rename('tb').rename_axis('d').reset_index(),left_on='accepted',right_on='d').tb.values
    k=4/x.qtrs; ii=x[['ii_old','ii_tag','ii_lab']].max(axis=1).clip(lower=0)*k; x['ii_known']=ii.notna(); e=x.cash2*x.tb.clip(lower=0); ii=ii.fillna(e); x['ii2']=np.where(x.rev>0,ii/(x.rev*k+ii+1),np.where(x.assets.notna(),1.,np.nan)); return x
if __name__=='__main__':
    Q=sorted(pickle.load(open(f'{W}/index.pkl','rb')))
    if sys.argv[1] in ('all','extract'): [extract(q) for q in Q]
    if sys.argv[1] in ('all','measure'): [measure(q).to_parquet(f'{W}/ext/{q}_meas.parquet') for q in Q]
    if sys.argv[1] in ('all','lines'): lines()
    if sys.argv[1] in ('all','filings'): filings().drop(columns=['name']).to_parquet(f'{W}/filings.parquet')
