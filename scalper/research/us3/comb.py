import sys; sys.path[:0]=["work/imp3/lead"]
from v3 import *; import pickle; X=pickle.load(open("work/imp3/dev.pkl","rb")); d=X["day"]; R="work/imp/dev"; H=d<np.datetime64("2021-01-01")
def row(n,r):
    o=""
    for m,s in((np.ones(len(d),bool),1),(H,1),(~H,0)):
        q=e3.stats(d[m],r[m],skip=s,show=False); b=e3.stats(d[m],B[m]*r[m][s:].std()/B[m][s:].std(),skip=s,show=False); o+=f" | {q['mean']:.3f} g{q['geo']:.3f} SR{q['sr']:.2f} DD{q['dd']:.0f}({b['dd']:.0f}) w{q['worst']:.1f}({b['worst']:.1f}) cv{q['cvar']:.1f}({b['cvar']:.1f})"
    print(f"{n:26s}"+o,flush=True)
B=e3.run(X); print("columns: all | 2016-20 | 2021-24 ; brackets = base shrunk to the same volatility"); row("base",B)
for n,a in(("events only",dict(T=None,D=None,L=None)),("C2",dict(events=False)),("C2+ev",{}),("C1+ev",dict(L=None)),("stop+ev",dict(T=None,L=None)),("T6 L.8 +ev",dict(T=.06,L=.8)),("T6 noL +ev",dict(T=.06,L=None)),("smooth",dict(smooth=True,T=None,D=None,L=None,events=False)),("smooth+C2+ev",dict(smooth=True)),("smooth+C1+ev",dict(smooth=True,L=None)),("smooth+stop+ev",dict(smooth=True,T=None,L=None)),("smooth+T6 noL+ev",dict(smooth=True,T=.06,L=None))): row(n,v3(X,R,**a))
