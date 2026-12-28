import sys,re,pandas as pd
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'; sys.path.insert(0,D)
from bodytext import text
import classify as K
T=pd.read_parquet(D+'titles.parquet')
ADD=re.compile(r'open trading|will add|adds? |new (?:spot |margin )?trading pairs?|will list',re.I)
REM=re.compile(r'remove|cease|delist|terminate',re.I)
PAIR=re.compile(r'(?<![A-Za-z0-9/])([A-Z0-9]{1,12}) ?/ ?([A-Z0-9]{2,6})(?![A-Za-z0-9/])')
out=[]
kinds=T.tickers_from_body.str.split(':').str[0]
print(kinds.value_counts().to_dict())
for r in T[T.tickers_from_body!=''].itertuples():
    b=text(r.code); k,s=r.tickers_from_body.split(':',1); s=set(s.split())
    st=None; add=set(); rem=set(); marg=set()
    stop=False; mg=False
    for line in re.split(r'\n|(?<=[a-z)])\. ',b):
        if re.match(r'\s*(Please note|Note|For more|Further|Details|Thanks)',line,re.I) : stop=True
        if stop: continue
        a=ADD.search(line); q=REM.search(line)
        if q: st='rem'
        elif a: st='add'
        if re.search(r'margin|perpetual|futures|contract',line,re.I): mg=True
        elif a or q or re.search('spot',line,re.I): mg=False
        for m in PAIR.finditer(line):
            p=K.norm(m.group(1))
            if p.isdigit(): continue
            (marg if mg else rem if st=='rem' else add).add(p)
    mine={'new_pair':add,'pair_removed':rem,'margin':marg}[k]
    if mine!=s: out.append((r.day.date(),k,r.code,r.title,sorted(s-mine),sorted(mine-s),(add&rem)))
print(len(out),'of',(T.tickers_from_body!='').sum())
for o in out: print(o[0],o[1],o[2][:8],o[3][:90],'| builder only',o[4],'| mine only',o[5])
