import json,os,pandas as pd,sys,re
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'; sys.path.insert(0,D)
from bodytext import text
T=pd.read_parquet(D+'titles.parquet').set_index('code')
n=0;rows=[]
for c in open(D+'check/random65.txt').read().split():
    f=D+f'detail/{c}.json'
    if not os.path.exists(f): continue
    j=json.load(open(f)); b=text(c) or ''; n+=1
    dl=(pd.to_datetime(j['publishDate'],unit='ms')-T.release_time_utc[c]).total_seconds()
    m=re.findall(r'(20\d\d)\s?[-/.]\s?(\d\d?)\s?[-/.]\s?(\d\d?)\s*(?:$|\n|Trade|Find|Risk)',b)
    sd=None
    k=re.search(r'Binance Team\s*\n?\s*(20\d\d)[-/.](\d\d?)[-/.](\d\d?)',b)
    if k: sd=(pd.Timestamp(*map(int,k.groups()))-T.release_time_utc[c].floor('D')).days
    ed=re.findall(r'(?i)[^\n]{0,40}(?:updated|amended|edited|revised) (?:on|at) [^\n]{0,30}',b)
    rows.append((T.release_time_utc[c],dl,sd,ed[:1],T.title[c][:90]))
r=pd.DataFrame(rows,columns='rel dl sign ed title'.split())
print(n,'publish-list seconds: max abs',r.dl.abs().max(),'signed-release days',r.sign.value_counts(dropna=False).to_dict())
print(r[(r.dl.abs()>60)|((r.sign.notna())&(r.sign!=0))|(r.ed.map(len)>0)].to_string())
