"""NYSE calendar by rule (known in advance) and published calendar effects as day flags. flag[d]=True: be long over the period close(d-1) -> close(d)."""
import numpy as np, datetime as dt
from functools import lru_cache
D=dt.date; day1=dt.timedelta(1)
def nth(y,m,wd,n):
    d=D(y,m,1); d+=dt.timedelta((wd-d.weekday())%7+7*(n-1)); return d
def lastwd(y,m,wd):
    d=(D(y+m//12,m%12+1,1)-day1); return d-dt.timedelta((d.weekday()-wd)%7)
def easter(y):
    a=y%19;b,c=divmod(y,100);d,e=divmod(b,4);f=(b+8)//25;g=(b-f+1)//3;h=(19*a+b-d-g+15)%30;i,k=divmod(c,4);l=(32+2*e+2*i-h-k)%7;m=(a+11*h+22*l)//451;mo,da=divmod(h+l-7*m+114,31); return D(y,mo,da+1)
@lru_cache(None)
def holidays(y):
    """NYSE full-day holidays of year y by the published rule (no unscheduled closures)"""
    def obs(d): return d-day1 if d.weekday()==5 else d+day1 if d.weekday()==6 else d
    H={nth(y,2,0,3),easter(y)-2*day1,lastwd(y,5,0),obs(D(y,7,4)),nth(y,9,0,1),nth(y,11,3,4),obs(D(y,12,25))}
    if D(y,1,1).weekday()!=5: H.add(obs(D(y,1,1)))          # New Year on a Saturday is not observed
    if y>=1998: H.add(nth(y,1,0,3))
    if y>=2022: H.add(obs(D(y,6,19)))
    return frozenset(H)
def nyse(a,b):
    """scheduled trading days from date a to date b"""
    H=set().union(*[holidays(y) for y in range(a.year,b.year+1)]); o=[]; d=a
    while d<=b:
        if d.weekday()<5 and d not in H: o.append(d)
        d+=day1
    return o
# scheduled FOMC statement days, typed from memory (the 18 March 2020 meeting was cancelled on 15 March, before any trade)
FOMC="""2016-01-27 2016-03-16 2016-04-27 2016-06-15 2016-07-27 2016-09-21 2016-11-02 2016-12-14 2017-02-01 2017-03-15 2017-05-03 2017-06-14 2017-07-26 2017-09-20 2017-11-01 2017-12-13
2018-01-31 2018-03-21 2018-05-02 2018-06-13 2018-08-01 2018-09-26 2018-11-08 2018-12-19 2019-01-30 2019-03-20 2019-05-01 2019-06-19 2019-07-31 2019-09-18 2019-10-30 2019-12-11
2020-01-29 2020-04-29 2020-06-10 2020-07-29 2020-09-16 2020-11-05 2020-12-16 2021-01-27 2021-03-17 2021-04-28 2021-06-16 2021-07-28 2021-09-22 2021-11-03 2021-12-15
2022-01-26 2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02 2022-12-14 2023-02-01 2023-03-22 2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13
2024-01-31 2024-03-20 2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18""".split()
def nfp(y,m):
    """employment report of month m: third Friday after the week with the 12th of the month before"""
    py,pm=(y,m-1) if m>1 else (y-1,12); x=D(py,pm,12); sat=x+dt.timedelta((5-x.weekday())%7); d=sat+20*day1
    if d.month==1 and d.day<=3: d+=7*day1
    return d
def flags(day,fomc=FOMC):
    """day: datetime64[D] array -> dict of boolean arrays"""
    dd=[x for x in day.astype(object)]; a,b=dd[0]-40*day1,dd[-1]+40*day1; T=nyse(a,b); ix={x:i for i,x in enumerate(T)}; N=len(T); ym=np.array([x.year*12+x.month for x in T])
    fwd=np.zeros(N,int); bwd=np.zeros(N,int)          # fwd: 1 = first trading day of the month; bwd: 1 = last trading day
    for i in range(N): fwd[i]=1 if i==0 or ym[i]!=ym[i-1] else fwd[i-1]+1
    for i in range(N-1,-1,-1): bwd[i]=1 if i==N-1 or ym[i]!=ym[i+1] else bwd[i+1]+1
    F={dt.date.fromisoformat(x) for x in fomc}; fi=np.array(sorted(ix[x] for x in F if x in ix)); wd=np.array([x.weekday() for x in T]); mo=np.array([x.month for x in T])
    G={}
    G["TOM -1..+3"]=(bwd==1)|(fwd<=3)
    G["Dash-for-cash -3..+3"]=(bwd<=4)|(fwd<=3)                # T-3..T+3 with T = last trading day
    G["Month-end sell T-8..T-4 (short/avoid)"]=(bwd>=5)&(bwd<=9)
    G["Ariel first half -1..+8"]=(bwd==1)|(fwd<=8)
    qe=np.isin(mo,(3,6,9,12)); qs=np.isin(mo,(1,4,7,10))
    G["Quarter-end TOM"]=((bwd==1)&qe)|((fwd<=3)&qs)
    G["Quarter-end last day"]=(bwd==1)&qe
    G["FOMC day"]=np.array([x in F for x in T])
    even=np.zeros(N,bool)
    for q,f in enumerate(fi):
        e=fi[q+1] if q+1<len(fi) else N
        for w in(0,2,4,6):
            for k in range(-1+5*w,4+5*w):
                if 0<=f+k<N and (k<=3 or f+k<e-1): even[f+k]=True
    G["FOMC even weeks"]=even
    op=np.zeros(N,bool)
    for x,i in ix.items():
        t=nth(x.year,x.month,4,3); m=t-4*day1; op[i]=m<=x<=t
    G["Opex week"]=op
    G["Pre-holiday"]=np.array([any((x+k*day1).weekday()<5 and (x+k*day1) not in ix for k in range(1,(T[i+1]-x).days)) if i+1<N else False for i,x in enumerate(T)])
    for k,nme in enumerate(("Mon","Tue","Wed","Thu","Fri")): G[nme]=wd==k
    G["NFP day"]=np.array([x==nfp(x.year,x.month) or (nfp(x.year,x.month) not in ix and x==nfp(x.year,x.month)-day1 and (x.month,x.day)!=(0,0) and nfp(x.year,x.month).month==7) for x in T])
    G["Halloween Nov-Apr"]=np.isin(mo,(11,12,1,2,3,4))
    j=np.array([ix.get(x,-1) for x in dd]); return {k:np.where(j>=0,v[np.maximum(j,0)],False) for k,v in G.items()}
