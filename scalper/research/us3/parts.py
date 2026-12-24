"""every added part on its own, on all sets, normal and double cost (AFTER the opening: information, not a test)"""
import sys; sys.path[:0]=["work/imp3/lead"]
from v3 import *; import pickle; R="locked/imp_all"
for f in sys.argv[1].split(","):
    X=pickle.load(open(f"work/imp3/lead/{f}.pkl","rb")); o=dict(d=X["day"])
    for cm in(1.,2.):
        s="" if cm==1 else "2"; o["base"+s]=e3.run(X,cm=cm); o["size"+s]=v3(X,R,T=.06,L=None,D=None,events=False,cm=cm); o["both"+s]=v3(X,R,T=.06,L=None,events=False,cm=cm); o["hol"+s]=CA.strat(X,R,cm=cm,fomc=False)[1]["extra"]; o["fed"+s]=CA.strat(X,R,cm=cm,prehol=False)[1]["extra"]
    np.savez(f"work/imp3/lead/PARTS_{f}.npz",**o); del X
