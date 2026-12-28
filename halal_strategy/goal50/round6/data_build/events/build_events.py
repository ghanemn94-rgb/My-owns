#!/usr/bin/env python3
"""Binance announcements -> per-coin and market-wide event features. Rerun: python3 build_events.py
inputs : lists/*.json (fetch_lists.py), detail/*.json (fetch_detail.py codes2.txt ... codes5.txt), classify.py, manual.py, ../../sealed/coins.npz
outputs: titles.parquet, ../../sealed/events.parquet, ../../sealed/events_mkt.parquet, coverage.json
Row t = everything released during UTC day t (exact release time of the article), so it is public by 24:00 UTC of day t. No lag needed."""
import os,re,json,glob
import numpy as np, pandas as pd
import classify as K, manual as M
from load import load
from bodytext import text
B=os.path.dirname(os.path.abspath(__file__)); S=os.path.abspath(B+'/../../sealed')
CATS=['listing_spot','new_pair','margin_or_futures_added','delisting_spot','monitoring_or_seed_tag_added','tag_removed',
 'network_upgrade_or_fork_support','airdrop_support','token_swap_or_rename','launchpool_or_launchpad','staking_or_earn_product',
 'trading_competition_or_promo','wallet_maintenance','other']
DAY=pd.Timedelta(days=1)
# ---------------------------------------------------------------- 1 titles -> classes, tickers
d=load()
CUT=os.environ.get('EV_CUT')            # test only: drop every article released on or after this date
OUT=os.environ.get('EV_OUT')            # test only: write everything to this folder
if CUT: d=d[d.t<pd.Timestamp(CUT)].reset_index(drop=True)
S2,B2=(OUT,OUT) if OUT else (S,B)
d['ct']=d.title.map(K.clean); d['day']=d.t.dt.floor('D')
rec=[]
for r in d.itertuples():
    i=K.classify(r.ct,r.catalog)
    if r.code in M.RECLASS: i['classes']=M.RECLASS[r.code]; i['sub']=''
    tk=[(a,b,c) for a,b,c in K.tickers(r.ct,i,r.catalog) if a not in M.DROP.get(r.code,[])]
    tk=[(a,M.ROLE.get(r.code,{}).get(a,b_),c) for a,b_,c in tk]
    have={a for a,_,_ in tk}
    for x in M.ADD.get(r.code,[])+[s for p,s in M.ADD_RX if re.search(p,r.ct)]:
        if x not in have: tk.append((x,'main','manual'))
    rec.append((i['classes'],i['sub'],i['phase'],tk))
d['classes'],d['sub'],d['phase'],d['tk']=zip(*rec)
MON={m:i+1 for i,m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split())}
def dates(s,day=None):
    o=[]
    for y,m,q in re.findall(r'(?<!\d)(20\d\d)[-/](\d{1,2})[-/](\d{1,2})(?!\d)',s):
        try: o.append(pd.Timestamp(int(y),int(m),int(q)))
        except ValueError: pass
    if day is not None and not o:
        for a,m,b in re.findall(r'(?:(\d{1,2})(?:st|nd|rd|th)? )?(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.?(?: (\d{1,2})(?:st|nd|rd|th)?)?(?![A-Za-z\d])',s):
            q=a or b
            if not q: continue
            try:
                x=pd.Timestamp(day.year,MON[m[:3].lower()],int(q))
                if x<day-pd.Timedelta(days=60): x=pd.Timestamp(day.year+1,x.month,x.day)
                o.append(x)
            except ValueError: pass
    return o
def tdate(r):
    c=dates(r.ct, r.day if 'network_upgrade_or_fork_support' in r.classes or 'delisting_spot' in r.classes else None)
    c=[x for x in c if r.day-DAY<=x<=r.day+pd.Timedelta(days=200)]
    return min(c) if c else pd.NaT
d['title_date']=[tdate(r) for r in d.itertuples()]
# ---------------------------------------------------------------- 2 article bodies (only for titles that name no pair / no date)
END=r'\n\s*(Thanks? (you )?for your support|Binance Team)'
def body(code):
    b=text(code)
    if b is None: return None
    m=re.search(END,b); return b[:m.start()] if m else b
def known_day(code,day):
    """first day on which the text we hold was public: Binance edits bodies after release (about 3%) and keeps only the last version.
    = latest of release day, 'updated/amended on <date>' notes, the date signed at the end and the edit time of the page; None if > 5 days later (left out)"""
    b=text(code) or ''; c=[day]
    for m in re.finditer(r'(?i)(?:updated|amended|edited|revised)(?: again)? (?:on|at) (20\d\d[-/]\d\d?[-/]\d\d?)',b): c+=dates(m.group(1))
    for m in re.finditer(r'Binance Team\s*\n?\s*(20\d\d[-/]\d\d?[-/]\d\d?)',b): c+=dates(m.group(1))
    u=json.load(open(f'{B}/detail/{code}.json')).get('lastUpdateTime')
    if u: c.append(pd.to_datetime(u,unit='ms').floor('D'))
    k=max(c); return k if k<=day+pd.Timedelta(days=5) else None
late={}
UPW=r'upgrade|hard ?fork|\bfork\b|merge|block height|epoch|take place|occur|scheduled|estimated|migrat'
def upg_date(b,syms,day):
    """date of the upgrade per ticker from the body; dates must lie between release day - 1 and + 120 days"""
    ok=lambda x: day-DAY<=x<=day+pd.Timedelta(days=120)
    lines=[x for x in re.split(r'\n|(?<=[a-z\)])\. |(?<=\(UTC\))[.;] ?',b) if x.strip()]
    res={}
    for s in syms:
        c=[]
        if len(syms)>1:   # several coins: dates in the line that names this coin, or in the lines below it up to the next coin
            on=False
            for x in lines:
                nm=[q for q in syms if re.search(r'(?<![A-Za-z0-9])'+re.escape(q)+r'(?![A-Za-z0-9])',x)]
                if nm: on=(nm==[s])
                if on: c+=[(x,z) for z in dates(x,day) if ok(z)]
        if not c: c=[(x,z) for x in lines for z in dates(x,day) if ok(z)]
        if len(syms)>1 and len({z for _,z in c})>1 and not on and not any(re.search(re.escape(s),x) for x,_ in c): continue
        p=[z for x,z in c if re.search(UPW,x,re.I) and not re.search(r'^[^.]*suspend[^.]*$',x,re.I)] or [z for x,z in c if re.search(UPW,x,re.I)] or [z for _,z in c]
        if p: res[s]=min(p)
    return res
PAIR=r'(?<![A-Za-z0-9/])([A-Z0-9]{1,12})/([A-Z0-9]{1,6})(?![A-Za-z0-9/])'
def spot_new(b):
    i=re.search(r'(open trading|adds? the following|will add|will list)',b)
    if not i: return set()
    x=re.split(r'In addition|\n[^\n]*Trading Bots services for|Start Trading|\n\s*Margin\b|Binance Margin|Notes?:|Please note|remove and cease|Risk warning|Zero.Fee|(?i:for more information)',b[i.start():])[0]
    return {K.norm(p) for p,_ in re.findall(PAIR,x)}
def spot_removed(b,quote=None):
    i=re.search(r'(remove|cease|delist)[^\n]*',b)
    if not i: return set()
    x=re.split(r'\n\s*(Please note|Notes?:|In addition|Users (may|can))|Trading Bots services',b[i.start():])[0]
    return {K.norm(p) for p,q in re.findall(PAIR,x) if quote in(None,q)}
def head(b): return re.split(r'\n\s*(?:Please note|Notes?:|Further Information|For more)',b,flags=re.I)[0]
def perp_removed(b):
    """base coins of the perpetual contracts that a "Binance Futures Will Delist Multiple ..." notice closes"""
    return {q for q in (K.norm(p) for p,_ in re.findall(r'(?<![A-Za-z0-9/])([A-Z0-9]{1,14}?)(USDT|USDC|BUSD|USD)(?:_PERP)?(?![A-Za-z0-9/])',head(b))) if not q.isdigit()}-K.FIAT_STABLE
def margin_removed(b):
    """base coins of the margin pairs closed"""
    return {q for q in (K.norm(p) for p,_ in re.findall(PAIR,head(b))) if not q.isdigit()}-K.FIAT_STABLE
def token_removed(b):
    """whole coins taken off margin or loans: "SYM (Name)" lines, "Name (SYM)" lists, "will delist the SYM token" """
    x=head(b); o=re.findall(r'(?m)^\s*([A-Z0-9]{2,12}) \([A-Z][^)\n]*\)\s*$',x)+re.findall(r'[A-Za-z0-9.] \(([A-Z0-9]{2,12})\)(?=\s*(?:,|and\b|$|\n))',x)
    for m in re.finditer(r'delist the ((?:[A-Z0-9]{2,12}(?:, and |, | and )?)+) tokens?\b',x): o+=re.findall('[A-Z0-9]+',m.group(1))
    return {K.norm(q) for q in o}-K.FIAT_STABLE-{'UTC'}
def margin_or_perp(b):
    x=re.split(r'\n\s*(?:Please note|Notes?:|Further Information|For more)',b)[0].replace('24/7',' ').replace('BNBUSD','BNB/USD')
    o={K.norm(p) for p,_ in re.findall(PAIR,x)}
    o|={K.norm(p) for p,_ in re.findall(r'(?<![A-Za-z0-9/])([A-Z0-9]{2,12}?)(USDT|USDC|BUSD|USD)(?![A-Za-z0-9/])',x)}
    for m in re.finditer(r'New (?:Cross|Isolated)? ?Margin (?:Assets?|Pairs?)[^:\n]*:([^\n]*)',x): o|={K.norm(q) for q in re.findall(r'(?<![A-Za-z0-9/])([A-Z0-9]{2,12})(?![A-Za-z0-9/])',m.group(1))}
    return {q for q in o if not q.isdigit()}-K.FIAT_STABLE
bd=[];up_body={}
for r in d.itertuples():
    b=None; k=''
    if r.catalog not in(48,49,161,157): bd.append(None); continue
    main=[a for a,x,_ in r.tk if x=='main']
    if 'network_upgrade_or_fork_support' in r.classes and r.phase=='announce' and pd.isna(r.title_date) and main:
        b=body(r.code)
        if b:
            k=known_day(r.code,r.day); late[r.code]=k
            if k is not None: up_body[r.code]=upg_date(b,main,r.day)
        bd.append(None); continue
    if main or r.catalog==93: bd.append(None); continue
    if 'new_pair' in r.classes or re.search('^Notice on New Trading Pairs',r.ct): k='new_pair'
    elif 'margin_or_futures_added' in r.classes: k='margin'
    elif r.sub=='pair_removed' and not re.search('Margin|Convert|Futures|P2P|Grid|Bots|Dual Investment',r.ct): k='pair_removed'
    elif r.sub=='deriv_margin_loan_delist' and r.phase!='update': k='deriv_delist' if re.search('Futures|Contract',r.ct) else 'margin_pair_removed'
    if not k or re.search('Copy Trading|Quarterly|Options|Vote to Delist',r.ct): bd.append(None); continue
    b=body(r.code)
    if b is None: bd.append(None); continue
    late[r.code]=known_day(r.code,r.day)
    if late[r.code] is None: bd.append(None); continue
    s=[(k,sorted({'new_pair':spot_new,'margin':margin_or_perp,'pair_removed':spot_removed,'deriv_delist':perp_removed,'margin_pair_removed':margin_removed}[k](b)))]
    if k=='new_pair' and re.search('Addition & Removal',r.ct):   # one notice, two lists
        k='pair_removed'; b=b[b.index('remove and cease'):]; s.append((k,sorted(spot_removed(b))))
    if k=='pair_removed': s+=[('usdt_pair_removed',sorted(spot_removed(b,'USDT'))),('btc_pair_removed',sorted(spot_removed(b,'BTC')))]
    if k=='margin_pair_removed': s.append(('deriv_delist',sorted(token_removed(b))))
    bd.append(s)
d['body_tickers']=bd
d['upg_date_body']=[json.dumps({k:str(v.date()) for k,v in up_body[c].items()}) if c in up_body else None for c in d.code]
# ---------------------------------------------------------------- 3 long event table: one line per (article, ticker)
t_=text('b0f241491d0e4d75aa2f8752b7bf8af5') or ''
RISK1=[K.norm(x) for x in re.findall(r'\(([A-Z0-9]{2,8})\)',t_[t_.find('introduce the Monitoring Tag'):].split('Notes')[0])]
print('first monitoring batch',RISK1)
BF={'new_pair':'b_new_pair','margin':'b_margin_or_futures_added','pair_removed':'b_pair_removed','usdt_pair_removed':'q_USDT','btc_pair_removed':'q_BTC','deriv_delist':'b_margin_futures_loan_delist','margin_pair_removed':'b_margin_pair_removed'}
rows=[]
for r in d.itertuples():
    for a,role,how in r.tk:
        cl=M.CLS.get(r.code,{}).get(a,r.classes); f=set()
        if role=='main': f={'ev_'+c for c in cl if not(c=='tag_removed' and 'monitoring_or_seed_tag_added' in cl)}
        elif role=='tag_removed': f={'ev_tag_removed'}
        elif role=='airdropped': f={'x_airdropped_token'}
        elif role=='staked': f={'x_launchpool_staked'}
        elif role=='deriv_delisted': f={'x_product_delisted'}
        if role=='main':
            if r.sub=='deriv_margin_loan_delist' and 'margin_or_futures_added' not in cl and r.phase!='update': f.add('x_product_delisted')   # 'update' = delisting postponed or cancelled
            if r.sub=='pair_removed' and r.phase!='update': f.add('x_pair_removed')
            if r.sub=='network_integration': f.add('x_network_integration')
            if 'token_swap_or_rename' in cl and r.phase=='complete': f.add('x_swap_completed')
            if 'monitoring_or_seed_tag_added' in cl and re.search('Monitoring Tag',r.ct): f|={'x_monitoring_tag_added','x_risk_label'}
            if re.search('Will Move .* into the Innovation Zone',r.ct,re.I): f.add('x_risk_label')
        u=ub=ed=pd.NaT; kd=late.get(r.code) or r.day
        if r.code in M.TITLE_DATE_KNOWN: kd=pd.Timestamp(M.TITLE_DATE_KNOWN[r.code])
        if 'ev_network_upgrade_or_fork_support' in f and r.phase=='announce':
            u=r.title_date; ub=up_body.get(r.code,{}).get(a,pd.NaT)
        if 'ev_delisting_spot' in f:
            ed=r.title_date
            if r.code in M.DELIST_DATE and known_day(r.code,r.day)==r.day: ed=pd.Timestamp(M.DELIST_DATE[r.code])
        rows.append((r.code,r.day,a,role,how,frozenset(f),u,ub,ed,how!='inferred',r.catalog,kd))
    if r.code in M.BODY_RISK:
        s=M.BODY_RISK[r.code] or RISK1
        first_batch=M.BODY_RISK[r.code] is None; q=known_day(r.code,r.day)
        f=frozenset({'x_risk_label','x_monitoring_tag_added','ev_monitoring_or_seed_tag_added'} if first_batch else {'x_risk_label'})
        for a in s if q is not None else []: rows.append((r.code,q,a,'main' if first_batch else 'body','body',f,pd.NaT,pd.NaT,pd.NaT,False,r.catalog,q))
    if r.code in M.BODY_SWAP:
        q=late[r.code]=known_day(r.code,r.day); t=text(r.code) or ''
        for a in M.BODY_SWAP[r.code] if q is not None else []:
            if not re.search(r'(?<![A-Za-z0-9])'+a+r'(?![A-Za-z0-9])',t): raise SystemExit(f'{a} not in the body of {r.code}')
            rows.append((r.code,q,a,'body','body',frozenset({'ev_token_swap_or_rename'}|({'x_swap_completed'} if r.phase=='complete' else set())),pd.NaT,pd.NaT,pd.NaT,False,r.catalog,q))
    for k,s in r.body_tickers or []:
        for a in s: rows.append((r.code,late[r.code],a,'body','body',frozenset({BF[k]}),pd.NaT,pd.NaT,pd.NaT,False,r.catalog,late[r.code]))
E=pd.DataFrame(rows,columns='code day sym role how f upg upg_body delist_eff named catalog known'.split())
# ---------------------------------------------------------------- 4 ticker -> panel ticker and life
L=pd.read_csv(B+'/lives.csv',parse_dates=['start','end'],keep_default_na=False)
def panel_sym(s,day):
    if s=='BCH' and day<pd.Timestamp('2018-11-16'): return 'BCC'
    if s=='BCH' and day<pd.Timestamp('2019-11-27'): return 'BCHABC'
    return s
E['psym']=[panel_sym(s,q) for s,q in zip(E.sym,E.day)]
# the pair the panel follows on a day: USDT, or BTC while the coin has no USDT pair (array usdt of coins.npz, last trading day up to the event)
Z=np.load(S+'/coins.npz',allow_pickle=True); zc=pd.to_datetime(Z['cal']).normalize(); zs=np.array([str(x).split('#')[0] for x in Z['ent']]); zon=np.isfinite(Z['c']); zu=Z['usdt']
def main_quote(sym,day):
    j=np.where(zs==sym)[0]; i=zc.searchsorted(day,'right'); k=np.argwhere(zon[:i][:,j])
    if not len(k): return None
    a,b=k[k[:,0].argmax()]; return 'q_USDT' if zu[a,j[b]] else 'q_BTC'
qm=[next(iter(f)) if len(f)==1 and next(iter(f)) in('q_USDT','q_BTC') else '' for f in E.f]
E['f']=[frozenset({'b_main_pair_removed'}) if q and q==main_quote(s,x) else frozenset() if q else f for q,s,x,f in zip(qm,E.psym,E.day,E.f)]
E=E[[bool(f) or not q for f,q in zip(E.f,qm)]].reset_index(drop=True)
PRE=120
ent_ev={}; used=[]
for sym,g in L.sort_values('start').groupby('sym'):
    e=E[E.psym==sym]
    prev=None
    for x in g.itertuples():
        pre=3000 if sym in M.SAME else PRE; lo=x.start-pd.Timedelta(days=pre)
        if sym=='LUNA': # two different coins: no shared history
            q=e[e.day<=pd.Timestamp('2022-05-20')] if x.life==0 else e[e.day>pd.Timestamp('2022-05-20')]
            lo=max(lo,pd.Timestamp('2022-05-21')) if x.life==1 else lo
        else: q=e
        if prev is not None: lo=max(lo,prev+DAY)
        # events before (first life start - 120 d) belong to something else with the same letters: dropped
        q=q[(q.day>=(lo if prev is None or sym=='LUNA' else g.start.min()-pd.Timedelta(days=pre)))&(q.day<=x.end)]
        ent_ev[x.ent]=(q,lo,x.start,x.end); prev=x.end
        used+= [(i,x.ent) for i in q.index if q.day[i]>=lo]
um=pd.DataFrame(used,columns=['i','ent']).drop_duplicates('i').set_index('i').ent
E['ent']=um.reindex(E.index)
# ---------------------------------------------------------------- 5 per-coin daily features
XC=['x_monitoring_tag_added','x_risk_label','x_product_delisted','x_pair_removed','x_airdropped_token','x_launchpool_staked','x_network_integration','x_swap_completed','b_new_pair','b_margin_or_futures_added','b_pair_removed','b_main_pair_removed','b_margin_futures_loan_delist','b_margin_pair_removed']
EV=['ev_'+c for c in CATS]
out=[]
for ent,(q,lo,st,en) in ent_ev.items():
    own=q[q.day>=lo]
    first=max(min(st,own.day.min()),st-pd.Timedelta(days=PRE)) if len(own) else st   # rows start at the first notice, at most 120 days before the first panel day
    h0=min(first,q.day.min()) if len(q) else first; idx=pd.date_range(h0,en,freq='D'); n=len(idx)
    F={}
    pos=((q.day-h0)//DAY).values if len(q) else np.array([],int)
    for c in EV+XC:
        v=np.zeros(n); k=[p for p,f in zip(pos,q.f) if c in f]
        v[k]=1; F[c]=v
    a=np.zeros(n)
    nm=q[q.named.astype(bool)].drop_duplicates('code')
    if len(nm): np.add.at(a,((nm.day-h0)//DAY).values,1)
    cs=np.r_[0,np.cumsum(a)]
    F['ann_1d']=a
    for w in(7,30): F[f'ann_{w}d']=cs[np.arange(1,n+1)]-cs[np.maximum(np.arange(1,n+1)-w,0)]
    for c in EV+XC:
        k=np.where(F[c]>0,np.arange(n),-1); k=np.maximum.accumulate(k)
        F['days_since_'+c]=np.where(k>=0,np.arange(n)-k,np.nan)
    def countdown(ev,back):
        """ev=[(announce pos, target pos)]: distance to the next announced target; after it, minus days passed down to -back"""
        v=np.full(n,np.nan)
        for t in range(n):
            f=[b-t for p,b in ev if p<=t]; u=[x for x in f if x>=0]; w=[x for x in f if -back<=x<0]
            if u: v[t]=min(u)
            elif w: v[t]=max(w)
        return v
    P=lambda col:[(int(p),int((x-h0)//DAY)) for p,x in zip(pos,col) if pd.notna(x)]
    both=q.upg.fillna(q.upg_body); pk=((q.known-h0)//DAY).values if len(q) else []
    ev=[(int(p),int((x-h0)//DAY)) for p,x in zip(pk,q.upg) if pd.notna(x)]
    F['days_to_upgrade_title']=countdown(ev,10) if ev else np.full(n,np.nan)
    ev=[(int(p),int((x-h0)//DAY)) for p,x in zip(pk,both) if pd.notna(x)]
    F['days_to_upgrade']=countdown(ev,10) if ev else np.full(n,np.nan)
    F['days_to_delisting']=countdown(P(q.delist_eff),0) if q.delist_eff.notna().any() else np.full(n,np.nan)
    z=pd.DataFrame(F,index=idx); z=z[z.index>=first]; z.insert(0,'ent',ent); z.index.name='date'; out.append(z.reset_index())
X=pd.concat(out,ignore_index=True)
ren={'x_risk_label':'ev_risk_label_added','x_monitoring_tag_added':'ev_monitoring_tag_added','x_product_delisted':'ev_margin_futures_loan_delist','x_pair_removed':'ev_pair_removed','x_airdropped_token':'ev_airdropped_token','x_launchpool_staked':'ev_launchpool_staked','x_network_integration':'ev_network_integration','x_swap_completed':'ev_swap_completed','b_new_pair':'evb_new_pair','b_margin_or_futures_added':'evb_margin_or_futures_added','b_pair_removed':'evb_pair_removed','b_main_pair_removed':'evb_main_pair_removed','b_margin_futures_loan_delist':'evb_margin_futures_loan_delist','b_margin_pair_removed':'evb_margin_pair_removed'}
X=X.rename(columns={**ren,**{'days_since_'+k:'days_since_'+v for k,v in ren.items()}})
X['date']=X.date.astype('datetime64[ns]')
num=[c for c in X.columns if c not in('date','ent')]
X[num]=X[num].astype('float32')
X=X[X.date>=pd.Timestamp('2017-08-17')].sort_values(['date','ent']).reset_index(drop=True)   # panel calendar only; earlier notices stay in the counters
X.to_parquet(S2+'/events.parquet',index=False)
# ---------------------------------------------------------------- 6 market-wide counts, from ALL tickers in the titles (panel or not)
cal=zc
full=pd.date_range('2017-07-01',cal.max(),freq='D')
SC=K.FIAT_STABLE|{'USDS','BIDR','BKRW','IDRT','XUSD','BFUSD','RWUSD','KGST','GYEN','U','RLUSD','EURI','AEUR','FDUSD','USD1','USDE','BNSOL','WBETH','WBTC','BETH','XAUT','PAXG'}
def first_named(flag):
    q=E[E.f.map(lambda f:flag in f)&(E.role=='main')&~E.sym.isin(SC|{'BNB'})].sort_values('day')
    return q.drop_duplicates('sym').day.value_counts().reindex(full,fill_value=0).sort_index()
def cnt(flag):
    q=E[E.f.map(lambda f:flag in f)&(E.role=='main')&~E.sym.isin(SC)].drop_duplicates(['sym','day'])
    # the same coin again within 30 days (reminder) is not a new event
    q=q.sort_values(['sym','day']); g=q.groupby('sym').day.diff(); q=q[~(g<=pd.Timedelta(days=30))]
    return q.day.value_counts().reindex(full,fill_value=0).sort_index()
m=pd.DataFrame(index=full)
base={'mkt_new_listings':first_named('ev_listing_spot'),'mkt_delistings':cnt('ev_delisting_spot'),'mkt_launchpools':first_named('ev_launchpool_or_launchpad'),'mkt_monitoring_tags':cnt('x_monitoring_tag_added')}
base['mkt_articles']=d.day.value_counts().reindex(full,fill_value=0).sort_index()
for k,s in base.items():
    m[k+'_1d']=s.astype(float)
    for w in(7,30,90): m[f'{k}_{w}d']=s.rolling(w,min_periods=1).sum()
m=m[m.index.isin(cal)].astype('float32'); m.index.name='date'; m=m.reset_index(); m['date']=m.date.astype('datetime64[ns]')
m.to_parquet(S2+'/events_mkt.parquet',index=False)
# ---------------------------------------------------------------- 7 titles table
T=d.copy()
T['classes']=T.classes.map(';'.join)
T['tickers']=T.tk.map(lambda v:' '.join(f'{a}:{b}:{c}' for a,b,c in v))
T['tickers_from_body']=T.body_tickers.map(lambda v:' | '.join(k+': '+' '.join(s) for k,s in v or []))
T['ents']=T.code.map(E[E.ent.notna()].groupby('code').ent.agg(lambda s:' '.join(dict.fromkeys(s)))).fillna('')
T=T[['catalog','id','code','title','t','day','classes','sub','phase','tickers','tickers_from_body','ents','title_date','upg_date_body']].rename(columns={'t':'release_time_utc','sub':'subclass'})
T.to_parquet(B2+'/titles.parquet',index=False)
E.assign(f=E.f.map(lambda s:' '.join(sorted(s)))).to_parquet(B2+'/events_long.parquet',index=False)
L_=pd.Series(late); print('bodies used',len(L_),'edited later, moved to the edit day',int(sum(v is not None and v>q for v,q in zip(L_,L_.index.map(d.set_index('code').day)))),'left out (edited > 5 days later)',int(L_.isna().sum()),list(L_[L_.isna()].index))
print('articles',len(T),'event lines',len(E),'mapped',E.ent.notna().sum(),'| rows',len(X),'ents',X.ent.nunique(),'cols',X.shape[1],'| mkt',m.shape)
