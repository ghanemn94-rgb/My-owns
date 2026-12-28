# independent check of the new body columns, straight from the raw JSON (own text extraction, own rules)
import json,re,glob,os,html,pandas as pd,numpy as np
D='/tmp/claude-0/s/003151423616/scratchpad/r6/'
X=pd.read_parquet(D+'sealed/events.parquet'); L=pd.read_csv(D+'raw/events/lives.csv',keep_default_na=False,parse_dates=['start','end'])
rel={}
for f in glob.glob(D+'raw/events/lists/*.json'):
    def walk(o):
        if isinstance(o,dict):
            if 'code' in o and 'releaseDate' in o: rel[o['code']]=(o['releaseDate'],o['title'])
            for v in o.values(): walk(v)
        elif isinstance(o,list):
            for v in o: walk(v)
    walk(json.load(open(f)))
print('articles in raw lists',len(rel))
def leafs(n,o):
    if isinstance(n,dict):
        if isinstance(n.get('text'),str): o.append(n['text'])
        if n.get('tag') in('p','li','br','tr','div','h2','h3'): o.append('\n')
        for v in n.get('child') or []: leafs(v,o)
        if n.get('tag') in('p','li','tr'): o.append('\n')
    elif isinstance(n,list):
        for v in n: leafs(v,o)
def txt(c):
    p=D+f'raw/events/detail/{c}.json'
    if not os.path.exists(p): return None
    b=(json.load(open(p)) or {}).get('body') or ''
    try: o=[]; leafs(json.loads(b),o); t=''.join(o)
    except ValueError: t=re.sub('<[^>]+>','\n',b)
    return html.unescape(t).replace('\xa0',' ')
def psym(s,d):
    s=re.sub(r'^(1000000|1000|1M)(?=[A-Z])','',s) if s not in set(L.sym) else s
    if s=='BCH' and d<pd.Timestamp('2019-11-27'): s='BCHABC' if d>=pd.Timestamp('2018-11-16') else 'BCC'
    return s
def ent(s,d):
    s=psym(s,d); g=L[(L.sym==s)&(L.end>=d)].sort_values('start')
    if not len(g): return None
    r=g.iloc[0]
    return r.ent if r.start-pd.Timedelta(days=120)<=d else None
Z=np.load(D+'sealed/coins.npz',allow_pickle=True); cal=pd.to_datetime(Z['cal']); U=pd.DataFrame(Z['usdt'],index=cal,columns=[str(x) for x in Z['ent']]); C=pd.DataFrame(Z['c'],index=cal,columns=U.columns)
def mq(e,d):
    c=C[e].loc[:d].dropna(); return None if not len(c) else 'USDT' if U.at[c.index[-1],e] else 'BTC'
want={'usdt':set(),'deriv':set(),'mpair':set()}; miss=0
for c,(ms,t) in rel.items():
    d=pd.to_datetime(ms,unit='ms').floor('D'); tl=t.lower()
    spot=re.match(r'(?i)notice (of|on)( the)? (removal|addition & removal|delisting)',t) or re.match(r'(?i)removal of|binance will remove|binance removes|notice of',t)
    fut=re.search(r'(?i)futures will delist .*(multiple|perpetual contracts( \(|$))',t); mar=re.search(r'(?i)(removal of|token delist|delisting of binance loans).*',t) and re.search(r'(?i)margin|loans',t)
    if not (spot or fut or mar) or 'Dual' in t: continue
    b=txt(c)
    if b is None: continue
    cut=re.split(r'(?i)\n\s*(please note|notes?\s*:)',b)[0]
    ed=[pd.Timestamp(x) for x in re.findall(r'(?i)(?:updated|amended|edited|revised)(?: again)? (?:on|at) (20\d\d-\d\d-\d\d)',b)]; k=max([d]+ed)
    if (k-d).days>5: continue
    if fut:
        if d<pd.Timestamp('2023-09-01'): continue
        for s in re.findall(r'\b([A-Z0-9]+?)USDT?\b',cut): want['deriv'].add((k,ent(s,k)))
    elif mar:
        for s,q in re.findall(r'\b([A-Z0-9]+)/([A-Z0-9]+)\b',cut): want['mpair'].add((k,ent(s,k)))
        if re.search('(?i)token',t) or 'Loans' in t:
            for s in re.findall(r'\(([A-Z0-9]{2,8})\)',cut)+re.findall(r'\n\s*([A-Z0-9]{2,8}) \(',cut)+re.findall(r'the ([A-Z0-9]{2,8}) token',cut): want['deriv'].add((k,ent(s,k)))
    else:
        for line in cut.split('\n'):
            z=re.split(r'(?i)trading bots',line)[0]
            if re.search(r'open trading',line): continue
            for s,q in re.findall(r'\b([A-Z0-9]+)/(USDT|BTC)\b',z):
                e=ent(s,k)
                if e and q==mq(e,k): want['usdt'].add((k,e))
for k,col in [('usdt','evb_main_pair_removed'),('deriv','evb_margin_futures_loan_delist'),('mpair','evb_margin_pair_removed')]:
    w={(d,e) for d,e in want[k] if e}; h=set(map(tuple,X.loc[X[col]==1,['date','ent']].values)); 
    print(col,'file',len(h),'mine',len(w),'both',len(h&w)); print('  file only',sorted((str(a.date()),e) for a,e in h-w)[:25]); print('  mine only',sorted((str(a.date()),e) for a,e in w-h)[:25])
