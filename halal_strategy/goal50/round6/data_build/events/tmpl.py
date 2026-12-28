from load import *
import re,sys
d=load()
def T(s):
    s=re.sub(r'\b20\d\d[-/.]\d\d?[-/.]\d\d?\b','<D>',s)
    s=re.sub(r'\([^()]*[A-Z0-9]{2,}[^()]*\)','(X)',s)
    s=re.sub(r'\b[A-Z0-9]{1,}[A-Z0-9]+(/[A-Z0-9]{2,})?\b','X',s)
    s=re.sub(r'[\$]?\d[\d,.]*[%xKkM]?','#',s)
    s=re.sub(r'X((, | & | and |,|/)+X)+','X+',s)
    return s.strip()
d['tm']=d.title.map(T)
if __name__=='__main__':
    c=int(sys.argv[1]);a,b=int(sys.argv[2]),int(sys.argv[3])
    x=d[(d.catalog==c)&(d.t.dt.year>=a)&(d.t.dt.year<=b)]
    g=x.groupby('tm').agg(n=('code','size'),y=('t',lambda v:f'{v.min():%y%m}-{v.max():%y%m}'),e=('title','first')).sort_values('n',ascending=False)
    print(len(x),len(g))
    for r in g.itertuples(): print(r.n,r.y,(r.e if r.n==1 else r.Index)[:150])
