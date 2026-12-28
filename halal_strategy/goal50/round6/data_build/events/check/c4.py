import json,glob,re,sys,os
import pandas as pd
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'; sys.path.insert(0,D)
from bodytext import text
T=pd.read_parquet(D+'titles.parquet').set_index('code')
r=[]
for f in glob.glob(D+'detail/*.json'):
    c=os.path.basename(f)[:-5]; j=json.load(open(f)); 
    if not j: print('empty',c); continue
    b=text(c) or ''
    m=re.findall(r'Binance Team\s*\n?\s*(20\d\d[-/]\d\d?[-/]\d\d?)',b)
    alld=re.findall(r'(20\d\d[-/]\d\d?[-/]\d\d?)',b[-60:])
    ed=re.findall(r'(?i)[^\n]*(?:updated|amended|edited|revised|correct(?:ed|ion)|rescheduled|postponed)[^\n]*20\d\d[-/]\d\d?[-/]\d\d?[^\n]*',b)
    r.append((c,T.release_time_utc[c],pd.to_datetime(j['publishDate'],unit='ms'),j.get('lastUpdateTime'),j.get('version'),m,ed[:2],T.classes[c],T.title[c],j['title']==T.title[c],len(b)))
r=pd.DataFrame(r,columns='code rel pub upd ver sign ed cls title same n'.split()); r.to_pickle('det.pkl')
print(len(r),'pub-list s',((r['pub']-r.rel).dt.total_seconds().abs()).describe(),'title same',r.same.mean())
print(r.upd.notna().sum(),r.ver.value_counts().head(10))
def sd(l,rel):
    if not l: return None
    try: return (pd.Timestamp(l[-1])-rel.floor('D')).days
    except: return None
r['sd']=[sd(a,b) for a,b in zip(r.sign,r.rel)]; print(r.sd.value_counts(dropna=False).head(20))
print(r[(r.sd.notna())&(r.sd!=0)][['rel','sd','cls','title']].to_string())
print(r.n.describe(), (r.n<50).sum())
