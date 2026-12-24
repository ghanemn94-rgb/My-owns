"""checks the typed FOMC days with SPY VOLUME only (no price, no return is read or printed): burst = volume in the 10 minutes from the statement / the average 10 minutes of 13:00-13:55"""
import sys; sys.path[:0]=["work/imp3/lead","work/imp3/calendar"]
import numpy as np,pickle,fomc as FO,datetime as dt; F=[np.datetime64(x) for x in FO.D]; E=set(FO.EARLY)
for f in("T2","REAL"):
    X=pickle.load(open(f"work/imp3/lead/{f}.pkl","rb")); d=X["day"]; v=X["SPY"]["v"]; del X; b=v[:,210:265].mean(1)+1; at=lambda m:v[:,m:m+10].mean(1)/b; e,m1,m2=at(180),at(270),at(285); lp=v[:,180:190].mean(1)/(v[:,130:175].mean(1)+1); m=np.maximum(m1,m2); q=np.quantile(m[np.isfinite(m)],[.5,.9])
    print(f,"all days median, 90%:",q.round(2)); miss=[]
    for x in F:
        i=np.searchsorted(d,x)
        if x<d[0] or x>d[-1]: continue
        if d[i]!=x: print("not a trading day",x); continue
        z=lp[i] if str(x) in E else m[i]
        if z<1.5: miss.append((str(x),round(float(z),2),[(str(d[k]),round(float(m[k]),2)) for k in(i-2,i-1,i+1,i+2) if k<len(d) and m[k]>2]))
    print(" weak burst on typed days:",miss)
