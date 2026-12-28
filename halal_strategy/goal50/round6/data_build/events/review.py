from load import *
from classify import *
d=load(); d['ct']=d.title.map(clean)
I=[classify(t,c) for t,c in zip(d.ct,d.catalog)]
d['classes']=[';'.join(i['classes']) for i in I]; d['sub']=[i['sub'] for i in I]; d['phase']=[i['phase'] for i in I]
d['tk']=[tickers(t,i,c) for t,i,c in zip(d.ct,I,d.catalog)]
d['tks']=d.tk.map(lambda v:' '.join(f"{a}:{b[0:2]}:{c[0]}" for a,b,c in v))
d.to_pickle('rev.pkl')
if __name__=='__main__':
    print(d.classes.str.split(';').explode().value_counts())
    print(d.classes.value_counts().head(40)); print(d['sub'].value_counts())
