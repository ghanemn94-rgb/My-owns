import sys,re,pandas as pd,json
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'; sys.path.insert(0,D)
from bodytext import text
T=pd.read_parquet(D+'titles.parquet')
q=T[T.classes.str.contains('network_upg')&T.upg_date_body.notna()]
print(len(q),'with body date; announce class',(T.classes.str.contains('network_upg')&(T.phase=='announce')).sum(), 'title date',(T.classes.str.contains('network_upg')&T.title_date.notna()&(T.phase=='announce')).sum())
for r in q.sample(32,random_state=int(sys.argv[1])).itertuples():
    b=text(r.code); print('\n##',r.day.date(),r.title[:120],'=>',r.upg_date_body)
    n=0
    for l in re.split(r'\n',b):
        if re.search(r'20\d\d[-/]\d\d?[-/]\d|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d|\d(st|nd|rd|th)? (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)',l) and n<6: print('   -',l.strip()[:260]); n+=1
