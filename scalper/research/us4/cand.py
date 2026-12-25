import sys; sys.path[:0]=["lib","work/r4/tug"]; import numpy as np
from xs4 import load
P=load("locked/xsN",etf="ext_dl/nasdaqtraded.txt"); rk=P.rk[-60:].min(0); a=[str(t) for t in P.tk[rk<=700]]; known=set(map(str,np.load("locked/xsN/tk.npy"))); new=[]
for l in open("ext_dl/nasdaqtraded.txt"):
    p=l.split("|")
    if len(p)>10 and p[0]=="Y" and p[5]=="N" and p[7]=="N" and p[1] not in known and not any(w in p[2].lower() for w in("warrant","right","unit","preferred","notes","depositary shares each","acquisition")) and p[1].isalpha() and len(p[1])<=4: new.append(p[1])
print(len(a),"liquid at the end of March 2026;",len(new),"listed and not in the panel",new[:40]); open("work/r4/final/cand.txt","w").write("\n".join(sorted(set(a)|set(new))))
