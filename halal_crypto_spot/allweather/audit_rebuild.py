"""SECOND ENGINE. An independent rebuild of phases, plays, table, learner and account, written by an auditor from the rule texts before opening any project code. It imports nothing from the project's rules.
`python3 audit_rebuild.py` runs it on the unlocked years and compares it with the exam's own weights and daily returns."""
import numpy as np, pandas as pd, numba as nb
B4=48; DAY=288
PH=['warmup','hot_up','calm_up','recovery','wild_range','calm_range','down','crash']
PI={n:i for i,n in enumerate(PH)}
W,HOT,CALM,REC,WILD,CR,DOWN,CRASH=range(8)

class M: pass
def market(b5):
    m=M(); m.idx=b5.index; m.o=b5.o.to_numpy(float); m.h=b5.h.to_numpy(float); m.l=b5.l.to_numpy(float); m.c=b5.c.to_numpy(float)
    assert (np.diff(m.idx.values)==np.timedelta64(5,'m')).all()
    n4=len(m.c)//B4; m.n4=n4; m.c4=m.c[:n4*B4].reshape(n4,B4)[:,-1]; m.t4=m.idx[:n4*B4:B4]
    return m
def roll(x,n,f,mp=1): return getattr(pd.Series(x).rolling(n,min_periods=mp),f)().to_numpy()

@nb.njit
def _crash(c,below,ndays):
    n=len(c); out=np.zeros(n,nb.boolean); on=False; low=0.; j=0
    for i in range(n):
        if on:
            if c[i]<low: low=c[i]; j=i
            elif i-j>=ndays: on=False
        if not on and below[i]: on=True; low=c[i]; j=i
        out[i]=on
    return out
@nb.njit
def _trend(c,hi,lo,hi2,lo2):
    n=len(c); s=np.zeros(n,nb.int8); x=0
    for i in range(n):
        if x==1 and c[i]<=lo2[i]: x=0
        if x==-1 and c[i]>=hi2[i]: x=0
        if x!=1 and c[i]>=hi[i]: x=1
        elif x!=-1 and c[i]<=lo[i]: x=-1
        s[i]=x
    return s
@nb.njit
def _hyst(x,on,off):
    n=len(x); o=np.zeros(n,nb.boolean); s=False
    for i in range(n):
        if s and x[i]<off[i]: s=False
        if (not s) and x[i]>=on[i]: s=True
        o[i]=s
    return o
@nb.njit
def _stable(raw,mn,crash):
    n=len(raw); out=raw.copy(); cur=raw[0]; age=10**9
    for i in range(n):
        if raw[i]!=cur and (age>=mn or raw[i]==crash): cur=raw[i]; age=0
        age+=1; out[i]=cur
    return out

def phases(m,log=True,trend=(120,60),crashN=6,mn=12,warm='2012-05-09'):
    c=m.c4; r=np.diff(np.log(c),prepend=np.nan)
    N=roll(r,540,'std',2)*np.sqrt(6); m.N=N
    d=(lambda a,b: np.log(a/b)) if log else (lambda a,b: a/b-1)
    crash=_crash(c, d(c,roll(c,42,'max'))<=-crashN*N, 30)
    tr=_trend(c,roll(c,trend[0],'max'),roll(c,trend[0],'min'),roll(c,trend[1],'max'),roll(c,trend[1],'min'))
    m.sma=roll(c,300,'mean'); dist=d(c,m.sma)/N
    hot=_hyst(np.nan_to_num(dist),np.full(len(c),8.),np.full(len(c),4.))
    dd=d(c,roll(c,2190,'max'))/N
    v=roll(r,60,'std',2); med=roll(v,2190,'median'); wild=_hyst(np.nan_to_num(v/med),np.full(len(c),1.),np.full(len(c),.8))
    raw=np.where(crash,CRASH,np.where((tr==1)&hot,HOT,np.where((tr==1)&(dd<=-10),REC,np.where(tr==1,CALM,np.where(tr==-1,DOWN,np.where(wild,WILD,CR))))))
    k=int(np.searchsorted(m.t4.values,np.datetime64(warm)));
    lab=np.r_[np.zeros(k,np.int64),_stable(raw[k:].astype(np.int64),mn,CRASH)]
    m.raw=raw; m.tr=tr; m.crash=crash; m.hot=hot; m.dist=dist; m.ddN=dd; m.volr=v/med; m.P4=lab
    m.P5=to5(m,lab,0).astype(np.int64); m.N5=to5(m,N,np.nan)
    return lab
def to5(m,x4,fill):
    """a 4h value appears at the last 5m bar of its 4h bar and stays"""
    out=np.full(len(m.c),fill,dtype=float); x=np.repeat(np.asarray(x4,float),B4); out[B4-1:]=x[:len(m.c)-B4+1]; return out

# ---------------- plays on the 4h clock
@nb.njit
def _snow(c,N,P,hi3,lo5,starts,last_fill,entryN):
    n=len(c); w=np.zeros(n); x=0.; last=0.; n0=0.
    for i in range(n):
        p=P[i]; up=(p==1 or p==2 or p==3)
        if x>0 and (not up or c[i]<=lo5[i]): x=0.
        elif x>0:
            if x<1 and p==1 and c[i]>last: x=1.; last=c[i]
            elif x<1 and p==2 and np.log(c[i]/last)>=1.0*(n0 if entryN else N[i]): x=1.; last=c[i]
        elif up and starts[p] and c[i]>=hi3[i]:
            x=1. if p==1 else .5; last=c[i]; n0=N[i]
        w[i]=x
    return w
@nb.njit
def _confirm(c,P,H,lo5):
    n=len(c); w=np.zeros(n); x=0.; last=0.; got=np.zeros(5,nb.boolean)
    for i in range(n):
        p=P[i]; up=(p==1 or p==2 or p==3)
        if x>0 and (not up or c[i]<=lo5[i]): x=0.; got[:]=False
        elif up and c[i]>=H[0,i] and (x==0 or c[i]>last):
            new=False
            for k in range(5):
                if c[i]>=H[k,i] and not got[k]: got[k]=True; new=True
            t=.2*got.sum()
            if p==1: t=1.
            if p==3: t=min(t,.5)
            if t>x+1e-12: x=t; last=c[i]
        w[i]=x
    return w
def snow(m,starts=(HOT,CALM,REC),entryN=False):
    s=np.zeros(8,bool); s[list(starts)]=True
    return _snow(m.c4,m.N,m.P4,roll(m.c4,18,'max'),roll(m.c4,30,'min'),s,False,entryN)
@nb.njit
def _crashhalf(c,P,avg,maxb,size):
    n=len(c); w=np.zeros(n); x=False; j=0
    for i in range(1,n):
        if x and (c[i]>=avg[i] or i-j>=maxb): x=False
        elif not x and P[i]==7 and P[i-1]!=7: x=True; j=i
        w[i]=size if x else 0.
    return w
@nb.njit
def _turn(c,P,sma):
    n=len(c); w=np.zeros(n); x=False
    for i in range(n):
        if P[i]!=4: x=False
        elif c[i]<sma[i]: x=True
        w[i]=1. if x else 0.
    return w
# ---------------- plays on the 5m clock
@nb.njit
def _panic(c,N,P,ok,win,k,floor,hold,restart,log,logfloor=False):
    n=len(c); w=np.zeros(n); until=-1
    for i in range(win,n):
        f=np.log(c[i]/c[i-win]) if log else c[i]/c[i-win]-1
        pct=np.log(c[i]/c[i-win]) if logfloor else c[i]/c[i-win]-1
        if ok[P[i]] and f<=-k*N[i] and pct<=-floor and (restart or i>=until): until=i+hold
        w[i]=1. if i<until else 0.
    return w
@nb.njit
def _brk(o,h,l,c,P,ncl,K,H,guard,firstcross,off=0):
    """per clock boolean long; K[p], H[p] by phase (H=0: may not open)"""
    n=len(c); L=np.zeros((ncl,n),nb.int8); step=288//ncl
    for q in range(ncl):
        until=-1; done=True; op=0.; rng=0.
        for i in range(n):
            if i>=288 and (i+off-q*step)%288==0:
                op=o[i]; hi=-1e18; lo=1e18
                for j in range(i-288,i):
                    hi=max(hi,h[j]); lo=min(lo,l[j])
                rng=hi-lo; done=False
            if not done and (rng>0 or not guard):
                p=P[i]
                if c[i]>op+K[p]*rng:
                    if H[p]>0: until=i+H[p]; done=True
                    elif firstcross: done=True
            L[q,i]=1 if i<until else 0
    return L
@nb.njit
def _downburst(o,h,l,c,P,firstcross,off=0):
    n=len(c); w=np.zeros(n)
    for q in range(4):
        done=True; long=False; op=0.; rng=0.
        for i in range(n):
            if i>=288 and (i+off-q*72)%288==0:
                op=o[i]; hi=-1e18; lo=1e18
                for j in range(i-288,i):
                    hi=max(hi,h[j]); lo=min(lo,l[j])
                rng=hi-lo; done=False; long=False
            if (not done) and c[i]>op+rng:
                if P[i]==6: long=True; done=True
                elif firstcross: done=True
            if (i+1+off-q*72)%288==0: long=False      # sell when the day ends: decided at its last close
            if long: w[i]+=.125
    return w
@nb.njit
def _ride(c,P,hi,hold,ext):
    n=len(c); w=np.zeros(n); until=-1
    for i in range(1,n):
        if c[i]>hi[i-1] and (P[i]==1 or (ext and i<until)): until=i+hold
        w[i]=1. if i<until else 0.
    return w
def all_plays(m,firstcross=True,kother=1.0,ride_ext=False,entryN=False,log=True,guard=False,logfloor=False,dbfirst=False,off=0):
    c4=m.c4; f=lambda x: to5(m,x,0.)
    pl={}
    s=snow(m,entryN=entryN); pl['up_snow']=f(s); pl['up_full']=f((s>0)*1.)
    H=np.stack([roll(c4,k*6,'max') for k in (10,20,30,60,90)])
    pl['up_confirm']=f(_confirm(c4,m.P4,H,roll(c4,30,'min')))
    pl['hot_ride']=f(snow(m,(HOT,),entryN)); pl['calm_snow']=f(snow(m,(CALM,),entryN)); pl['rec_half']=f(snow(m,(REC,),entryN))
    K=np.full(8,kother); K[[HOT,CALM]]=.5; K[[REC,DOWN]]=1.
    Hh=np.zeros(8,np.int64); Hh[[HOT,CALM]]=288; Hh[[REC,DOWN]]=216
    L=_brk(m.o,m.h,m.l,m.c,m.P5,8,K,Hh,guard,firstcross,off); m.L=L
    pl['brk']=L.mean(0); pl['vote']=(L.sum(0)>=4)*1.
    Hd=np.zeros(8,np.int64); Hd[DOWN]=216
    pl['brk_down']=_brk(m.o,m.h,m.l,m.c,m.P5,8,K,Hd,guard,firstcross,off).mean(0)
    ok=np.zeros(8,bool); ok[[CRASH,WILD]]=True
    pl['flush']=sum(_panic(m.c,m.N5,m.P5,ok,wh*12,k*np.sqrt(wh/24),0.,48,False,log) for wh,k in ((1,4.),(2,3.),(4,2.5)))/3
    pl['ride']=_ride(m.c,m.P5,roll(m.c,288,'max'),192,ride_ext)
    pl['down_burst']=_downburst(m.o,m.h,m.l,m.c,m.P5,dbfirst,off)
    ok=np.zeros(8,bool); ok[[HOT,CALM,WILD]]=True; pl['scalp']=_panic(m.c,m.N5,m.P5,ok,24,1.5,.05,24,True,log,logfloor)
    ok=np.zeros(8,bool); ok[WILD]=True; sw=_panic(m.c,m.N5,m.P5,ok,24,1.5,.05,24,True,log,logfloor)
    pl['turn']=f(_turn(c4,m.P4,m.sma)); pl['wild']=np.maximum(pl['turn'],sw)
    pl['crash_half']=f(_crashhalf(c4,m.P4,roll(c4,20,'mean'),18,.5))
    return pl
# ---------------- account: units and cash
@nb.njit
def _acct(o,c,w,cost,band,skipsame):
    """w[t] decided at close t, traded at open t+1. Trades only when the target changes (band==0) ; returns equity at each close, holding fraction, traded value/equity"""
    n=len(c); eq=np.zeros(n); tr=np.zeros(n); cash=1.; u=0.; tgt=0.
    for i in range(n):
        if i>0 and w[i-1]!=tgt:
            E=cash+u*o[i]; pos=u*o[i]; x=w[i-1]
            if x*E>pos: new=x*(E+cost*pos)/(1+x*cost); d=new-pos
            else: new=x*(E-cost*pos)/(1-x*cost); d=pos-new
            cash=cash+pos-new-cost*d; u=new/o[i]; tgt=x; tr[i]=d/E
            if x==0: u=0.
        eq[i]=cash+u*c[i]
    return eq,tr
@nb.njit
def band(t,b):
    """trade only when b or more away from the held weight, or when the target is 0 or 1"""
    n=len(t); out=np.zeros(n); x=0.
    for i in range(n):
        if t[i]!=x and (abs(t[i]-x)>=b-1e-9 or t[i]<=1e-12 or t[i]>=1-1e-12): x=t[i]
        out[i]=x
    return out
def daily(m,w,cost=.002):
    eq,tr=_acct(m.o,m.c,np.asarray(w,float),cost,0.,False)
    e=pd.Series(eq,m.idx).resample('1D').last(); r=(e/e.shift(1).fillna(1.)-1)
    r.turn=pd.Series(tr,m.idx).resample('1D').sum(); return r
def geo(r): return (np.exp(np.log1p(r).mean())-1)*100
def dd(r): e=np.r_[1.,(1+r).cumprod().to_numpy()]; return (e/np.maximum.accumulate(e)-1).min()*100
def sh(r): return r.mean()/r.std()*np.sqrt(365.25)
def row(r,extra=''):
    P=[('2014','2017'),('2018','2019'),('2020','2020'),('2014','2020')]
    return ' / '.join('%.4f'%geo(r[a:b]) for a,b in P)+' | dd %.1f sh %.2f'%(dd(r['2014':'2020']),sh(r['2014':'2020']))+extra
def table(m,pl,capmode='cap'):
    d=np.minimum(pl['brk_down'],.5) if capmode=='cap' else pl['brk_down']*.5
    t=np.maximum.reduce([pl['up_snow'],pl['wild'],pl['crash_half'],d]); return band(t,.25)
# ---------------- learner
GROUPS={'trend':['up_snow','up_confirm','up_full','hot_ride','calm_snow','rec_half'],'burst':['brk','vote','ride','down_burst'],'dip':['flush','scalp'],'turn':['turn'],'crash':['crash_half']}
def trades(m,w,cost=.002,logres=False):
    """spells of a play: start decision bar, end decision bar (weight back to 0), net return of its own paper account, phase and N at the start"""
    eq,_=_acct(m.o,m.c,w,cost,0.,False); on=w>0; s=np.flatnonzero(on&~np.r_[False,on[:-1]]); e=np.flatnonzero(~on&np.r_[False,on[:-1]])
    closed=len(e); ret=eq[np.minimum(e+1,len(eq)-1)]/eq[s[:closed]]-1
    if logres: ret=np.log1p(ret)
    return pd.DataFrame(dict(s=s[:closed],e=e,ph=m.P5[s[:closed]],x=ret/m.N5[s[:closed]],ret=ret)), s
def learn(m,pl,half=4.,pull=10.,scale='std',logres=False,share_raw=False,cost=.002):
    mon=pd.date_range('2012-02-01',m.idx[-1],freq='MS'); mb=np.searchsorted(m.idx.values,mon.values)
    T={}; S={}
    for g in GROUPS.values():
        for p in g:
            tr,st=trades(m,pl[p],cost,logres); S[p]=st; A=np.zeros((len(mon),8))
            for k,b in enumerate(mb):
                q=tr[tr.e+1<b]          # sold and known before the month starts
                if len(q)==0: continue
                a=.5**((b-q.e)/(DAY*365*half)).to_numpy(); x=q.x.to_numpy(); nn=a.sum(); ov=(a*x).sum()/(nn+pull); mu=(a*x).sum()/nn
                for ph in range(1,8):
                    z=(q.ph==ph).to_numpy()
                    if not z.any(): continue
                    est=((a*x)[z].sum()+pull*ov)/(a[z].sum()+pull)
                    if scale=='rms': typ=np.sqrt((a*x*x).sum()/nn)
                    elif scale=='abs': typ=(a*abs(x)).sum()/nn
                    else: typ=np.sqrt((a*(x-mu)**2).sum()/nn)
                    if not typ>0: typ=np.sqrt((a*x*x).sum()/nn)
                    A[k,ph]=np.clip(est/(typ/np.sqrt(a[z].sum()+pull)),0,99 if share_raw else 1)
            T[p]=A
    return mon,mb,T,S
def learner(m,pl,watch=True,bandw=.2,share='sum',cost=.002,**kw):
    mon,mb,T,S=learn(m,pl,share_raw=share=='prod',cost=cost,**kw); n=len(m.c); k5=np.searchsorted(mb,np.arange(n),side='right')-1
    def build(h):
        G=[]
        for g,ps in GROUPS.items():
            tot=np.sum([T[p] for p in ps],0); mx=np.max([T[p] for p in ps],0); G_=np.zeros(n)
            for p in ps:
                sz=T[p]/np.maximum(1,tot) if share=='sum' else np.minimum(T[p],1)*np.divide(T[p],tot,out=np.zeros_like(tot),where=tot>0) if share=='prod' else np.divide(T[p]*mx,tot,out=np.zeros_like(tot),where=tot>0)
                z=np.zeros(n); st=S[p]; v=np.where(k5[st]>=0,sz[np.maximum(k5[st],0),m.P5[st]]*h[np.maximum(k5[st],0)],0.)
                on=pl[p]>0; q=np.zeros(n); q[st]=1; q=np.cumsum(q).astype(int)-1; z[on]=v[q[on]]; G_+=z*pl[p]
            G.append(G_)
        return band(np.minimum(np.maximum.reduce(G),1.),bandw)
    h=np.ones(len(mon)); w=build(h)
    if watch:
        eq,_=_acct(m.o,m.c,w,.002,0.,False)
        for k,b in enumerate(mb):
            b0=np.searchsorted(m.idx.values,(mon[k]-pd.DateOffset(years=1)).to_datetime64()) if k>=12 else None
            if b0 is not None and eq[b-1]<=eq[max(b0-1,0)]: h[k]=.5
        w=build(h)
    return w,h,(mon,T)


if __name__=='__main__':
    import lib
    b=lib.Data('full').bars('5min'); full=market(b); KW=dict(guard=True,logfloor=True,dbfirst=True); W=np.zeros(len(b)); one=None
    for k in range(4):                                              # the four clocks: drop the first k hours, so that every 4-hour bar, day and week starts k hours later
        m=market(b.iloc[12*k:]); m.idx=m.idx-pd.Timedelta(hours=k); phases(m); w=table(m,all_plays(m,**KW)); W[12*k:]+=w/4; one=w if k==0 else one
        print('clock +%dh  '%k,{q:round(geo(daily(m,w)[q:]),4) for q in ('2022','2024')})
    R=pd.read_csv(lib.HERE/'results'/'daily.csv',index_col=0,parse_dates=True); Q=pd.read_parquet(lib.RAW/'_locked'/'aw_weights.parquet')
    for n,w in (('allweather',W),('table',one)):
        r=daily(full,w); d=np.abs(w-Q[n].to_numpy())[full.idx.year>=2021]; print(n,'rebuild',{q:round(geo(r[q:]),4) for q in ('2021','2022','2024')},'| project',{q:round(geo(R[n][q:]),4) for q in ('2021','2022','2024')},'| worst fall 2022-26 %.1f / %.1f'%(dd(r['2022':]),dd(R[n]['2022':])),'| bars with another weight since 2021: %.3f%%, largest daily gap %.2e'%((d>1e-6).mean()*100,(r-R[n]).abs()['2021':].max()))
