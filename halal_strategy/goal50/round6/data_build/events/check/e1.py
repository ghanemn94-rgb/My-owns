import pandas as pd,re,sys,os
D='/tmp/claude-0/s/003151423616/scratchpad/r6/raw/events/'; sys.path.insert(0,D)
from bodytext import text
T=pd.read_parquet(D+'titles.parquet').set_index('code')
KN=r'(?i)(?:updated|amended|edited|revised)(?: again)? (?:on|at) (20\d\d[-/]\d\d?[-/]\d\d?)'
# other ways of writing an edit
A=r'(?i)[^\n]{0,60}\b(?:updat|amend|edit|revis|correct|chang)\w*\b[^\n]{0,40}(?:20\d\d[-/]\d\d?[-/]\d\d?|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d)[^\n]{0,60}'
n=0
E=pd.read_parquet(D+'events_long.parquet'); used=set(E[E.role=='body'].code)|set(T[T.upg_date_body.notna()].index)
for f in os.listdir(D+'detail'):
    c=f[:-5]
    if c not in T.index: continue
    b=text(c) or ''
    for m in re.finditer(A,b):
        if not re.search(KN,m.group(0)) and re.search(r'(?i)announcement|article|notice|note:|\*|edit|this post',m.group(0)): print(int(c in used),T.day[c].date(),T.title[c][:60],'||',m.group(0)[:180])
