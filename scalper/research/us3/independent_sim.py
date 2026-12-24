import numpy as np, sys, datetime as dt, importlib.util
H='/tmp/claude-0/s/079399616019/scratchpad/work/imp3/rev_ind/'; R='/tmp/claude-0/s/079399616019/scratchpad/locked/imp_all/'
D=np.load(H+'all_d.npy'); M=np.load(H+'all_M.npy'); T=['TQQQ','SQQQ','SOXL','SOXS','SPY','UPRO']; J={s:i for i,s in enumerate(T)}
N=len(D); PD=D.tolist()
spec=importlib.util.spec_from_file_location('ev','/home/user/My-owns/scalper/events.py'); ev=importlib.util.module_from_spec(spec); spec.loader.exec_module(ev); FOMC=ev.FOMC
# --- own calendar
def nthwd(y,m,wd,n):
    d=dt.date(y,m,1); return d+dt.timedelta((wd-d.weekday())%7+7*(n-1))
def goodfri(y):
    # Butcher
    a=y%19;b=y//100;c=y%100;d=b//4;e=b%4;f=(b+8)//25;g=(b-f+1)//3;h=(19*a+b-d-g+15)%30;i=c//4;k=c%4;l=(32+2*e+2*i-h-k)%7;m=(a+11*h+22*l)//451
    mo=(h+l-7*m+114)//31;da=(h+l-7*m+114)%31+1; return dt.date(y,mo,da)-dt.timedelta(2)
def hol(y):
    def o(d): return d-dt.timedelta(1) if d.weekday()==5 else d+dt.timedelta(1) if d.weekday()==6 else d
    h={nthwd(y,1,0,3),nthwd(y,2,0,3),goodfri(y),o(dt.date(y,7,4)),nthwd(y,9,0,1),nthwd(y,11,3,4),o(dt.date(y,12,25))}
    last=dt.date(y,5,31); 
    while last.weekday()!=0: last-=dt.timedelta(1)
    h.add(last)
    n=dt.date(y,1,1)
    if n.weekday()!=5: h.add(o(n))
    if y>=2022: h.add(o(dt.date(y,6,19)))
    return h
HOL=set().union(*[hol(y) for y in range(2009,2028)])
def ishol_eve(d):
    x=d+dt.timedelta(1)
    while x.weekday()>=5: x+=dt.timedelta(1)
    return x in HOL
EVE=np.array([ishol_eve(d) for d in PD]); FOM=np.array([d in FOMC for d in PD])
S1230=set(map(dt.date.fromisoformat,"2011-04-27 2011-06-22 2011-11-02 2012-01-25 2012-04-25 2012-06-20 2012-09-13 2012-12-12".split()))
def half(d):
    return (d==nthwd(d.year,11,3,4)+dt.timedelta(1)) or (d.month==12 and d.day==24) or (d.month==7 and d.day==3)
E=np.array([210 if half(d) else 390 for d in PD])
for t in range(N):
    if E[t]==210: M[t,:,210:]=np.nan
# --- daily
nT=len(T)
YC=np.full((N,nT),np.nan);YA=YC.copy();YV=YC.copy();YO=YC.copy()
FULL={}
for s,j in J.items():
    z=np.load(R+s+'.npz'); i=np.searchsorted(z['d'],D); ok=i<len(z['d']); ok[ok]&=z['d'][i[ok]]==D[ok]
    YC[ok,j]=z['close'][i[ok]];YA[ok,j]=z['adj'][i[ok]];YV[ok,j]=z['volume'][i[ok]];YO[ok,j]=z['open'][i[ok]]
fin=np.isfinite(M[:,:,:,3])
LC=np.full((N,nT),np.nan)
for t in range(N):
    for j in range(nT):
        k=np.flatnonzero(fin[t,j]); 
        if len(k): LC[t,j]=M[t,j,k[-1],3]
F=LC/YC; K=np.ones((N,nT)) # K[t]=raw units today / raw units yesterday (split factor), <1 for a forward split
SPL={}
for j in range(nT):
    ok=np.flatnonzero(np.isfinite(F[:,j]))
    for n in range(1,len(ok)):
        a,b=ok[n-1],ok[n]; r=F[b,j]/F[a,j]
        if abs(np.log(r))>0.35:
            pre=np.median(F[ok[max(0,n-6):n],j]); post=np.median(F[ok[n:n+6],j]); r=post/pre
            if abs(np.log(r))>0.35:
                p=round(r) if r>1 else 1/round(1/r); K[b,j]=p; SPL.setdefault(T[j],[]).append((str(D[b]),round(r,3),p))
SF=np.full((N,nT),np.nan)
for j in range(nT):
    br=[0]+list(np.flatnonzero(K[:,j]!=1))+[N]
    for a,b in zip(br[:-1],br[1:]): SF[a:b,j]=np.nanmedian(F[a:b,j])
RCL=YC*SF  # official close in raw units
DV=np.ones((N,nT)); x=YA/YC; DV[1:]=np.where(np.isfinite(x[1:]/x[:-1]),x[1:]/x[:-1],1); DV[abs(DV-1)<2e-4]=1
YR=np.full((N,nT),np.nan); YR[1:]=YA[1:]/YA[:-1]-1
# --- forward filled close, first open
FC=np.full((N,nT,391),np.nan) # FC[t,j,m]= last close of bars < m
for m in range(1,391): FC[:,:,m]=np.where(fin[:,:,m-1],M[:,:,m-1,3],FC[:,:,m-1])
HI=np.fmax.accumulate(M[:,:,:,1],2); LO=np.fmin.accumulate(M[:,:,:,2],2)
v=np.nan_to_num(M[:,:,:,4]); tp=np.nan_to_num((M[:,:,:,1]+M[:,:,:,2]+M[:,:,:,3])/3); VW=np.cumsum(v*tp,2)/np.maximum(np.cumsum(v,2),1e-9); VW[np.cumsum(v,2)==0]=np.nan
OP=np.full((N,nT),np.nan)
for t in range(N):
    for j in range(nT):
        k=np.flatnonzero(fin[t,j]); 
        if len(k): OP[t,j]=M[t,j,k[0],0]
def fill(t,j,m,mode='next'):
    """open of bar m; if there is no such bar: next print of the session; else the official close"""
    if mode=='last':
        return M[t,j,m,0] if fin[t,j,m] else FC[t,j,m]
    k=np.flatnonzero(fin[t,j,m:E[t]]); 
    if len(k) : return M[t,j,m+k[0],0]
    return RCL[t,j] if E[t]-m<=60 or not np.isfinite(FC[t,j,m]) else FC[t,j,m]
DVOL=np.full((N,nT),np.nan); a=YC*YV
for t in range(20,N): DVOL[t]=np.nanmedian(a[t-20:t],0)
BASE=dict(TQQQ=2e-4,SOXL=5e-4,SQQQ=5e-4,SOXS=5e-4,UPRO=5e-4)
DEF=dict(dip=True,size=True,stop=True,mom=True,events=True,upro='spy',opn='bar',pcl='bar',fillmode='next',stopslip=0.,vslip=0.,costmult=1.,thr=.30,target=.06,smooth_s='skip',div=True,lowvol_dbl=True,stopk=1.5,upro_night=1.5e-4,vwapsrc=0,sizepop=0,pos_lag=0,stop_total=True,halfcent=True)
def costf(o,t,s,p):
    j=J[s]; c=BASE[s]
    if o['halfcent']: c=max(c,.005/p)
    if o['lowvol_dbl'] and s in('SOXL','SQQQ','SOXS') and not DVOL[t,j]>=30e6: c*=2
    return c*o['costmult']
def precompute(o):
    # decision price, fills at the bell
    P=dict()
    P['dec']=np.array([[FC[t,j,E[t]-3] for j in range(nT)] for t in range(N)])
    P['bell']=np.array([[fill(t,j,E[t]-2,o['fillmode']) for j in range(nT)] for t in range(N)])
    hi=np.array([HI[t,:,E[t]-4] for t in range(N)]);lo=np.array([LO[t,:,E[t]-4] for t in range(N)])
    P['rp']=(P['dec']-lo)/(hi-lo)
    dr=np.full((N,nT),np.nan); 
    for t in range(1,N): dr[t]=P['dec'][t]/(P['dec'][t-1]*K[t])*(DV[t] if o['div'] else 1)-1
    P['dr']=dr
    P['s']=np.full((N,nT),np.nan)
    for t in range(20,N): P['s'][t]=np.std(dr[t-19:t+1],axis=0,ddof=o['sizepop'])
    P['q']=np.full((N,nT),np.nan)
    for t in range(21,N): P['q'][t]=np.std(YR[t-20:t],axis=0)
    ch=np.arange(30,361,30)
    A=np.full((N,nT,len(ch)),np.nan)
    op=OP if o['opn']=='bar' else np.where(np.isfinite(YO),YO*SF,OP)
    for t in range(N):
        for i,m in enumerate(ch):
            if m<=E[t]: A[t,:,i]=abs(FC[t,:,m]/op[t]-1)
    W=np.full_like(A,np.nan)
    for t in range(14,N): 
        w=A[t-14:t]; W[t]=np.where(np.isfinite(w).sum(0)>=10,np.nanmean(np.where(np.isfinite(w),w,np.nan),0),np.nan) if True else 0
    P['w']=W; P['op']=op
    pc=np.full((N,nT),np.nan); base=LC if o['pcl']=='bar' else np.where(np.isfinite(RCL),RCL,LC); pc[1:]=base[:-1]*K[1:]; P['pc']=pc
    return P
import warnings; warnings.filterwarnings('ignore')
PRE={}
def sim(sl,**kw):
    o={**DEF,**kw}; key=(o['opn'],o['pcl'],o['fillmode'],o['div'],o['sizepop'])
    if key not in PRE: PRE[key]=precompute(o)
    P=PRE[key]; etf,inv={'TQQQ':('TQQQ','SQQQ'),'SOXL':('SOXL','SOXS')}[sl]; j=J[etf];ji=J[inv];jp=J['SPY'];ju=J['UPRO']
    ret=np.zeros(N); log=[None]*N; bell=P['bell']
    w=0.; hold=None  # hold in None,'dip','upro'
    fp=np.nan; fupro=np.nan
    def ujr(t,m0price,p): return p/m0price-1
    for t in range(1,N):
        V=1.; L={'hold':hold,'w':w}; cur=None  # cur position into the bell: (ticker,weight)
        end=E[t]
        if hold=='dip':
            ref=fp*K[t,j]; stopped=False; r=bell[t,j]/ref*(DV[t,j])-1
            if o['stop'] and np.isfinite(P['q'][t,j]):
                lvl=ref*(1-o['stopk']*P['q'][t,j])
                for m in range(30,end-3-1,30):
                    if m>end-30: break
                    if FC[t,j,m]<lvl:
                        px=fill(t,j,m+1,o['fillmode'])*(1-o['stopslip']); r=px/ref*DV[t,j]-1; stopped=True; L['stop']=(m,px,lvl); break
            V=1+w*r; w2=w*(1+r)/V; L['r']=r
            if stopped: V*=1-w2*costf(o,t,etf,px); cur=(None,0.)
            else: cur=(etf,w2)
        else:
            up=hold=='upro'; upx=None; u0=fupro
            def usell(m,isbell=False):
                # total UPRO return from yesterday's bell to minute m (open of bar m)
                if o['upro']=='spy':
                    p1=bell[t,jp] if isbell else fill(t,jp,m,o['fillmode']); rr=3*(p1/(bell[t-1,jp]*K[t,jp])*DV[t,jp]-1)-o['upro_night']
                else:
                    p1=bell[t,ju] if isbell else fill(t,ju,m,o['fillmode']); rr=p1/(bell[t-1,ju]*K[t,ju])*DV[t,ju]-1
                return 1+rr
            fm=None
            if up and FOM[t]: fm=(12*60+25-570) if PD[t] in S1230 else (13*60+55-570)
            uval=1.
            pos=None; done=False
            if o['mom'] and np.isfinite(P['pc'][t,j]):
                op=P['op'][t,j];pc=P['pc'][t,j]
                for i,m in enumerate(range(30,361,30)):
                    if m>end-30: break
                    # fomc exit of UPRO happens before this check's fill?
                    if up and fm is not None and m+1>fm:
                        x=usell(fm); V*=x; V*=1-costf(o,t,'UPRO',fill(t,ju,fm,o['fillmode'])); up=False; L['upro']=(fm,x)
                    s=P['w'][t,j,i]; p=FC[t,j,m]; vw=VW[t,j,m-1]
                    if not(np.isfinite(s) and np.isfinite(p) and np.isfinite(vw)): continue
                    U=max(op,pc)*(1+s); B=min(op,pc)*(1-s)
                    if pos is None and not done:
                        side=1 if (op>pc and p>U and p>vw) else -1 if (op<pc and p<B and p<vw) else 0
                        if side:
                            if up: x=usell(m+1); V*=x; V*=1-costf(o,t,'UPRO',fill(t,ju,m+1,o['fillmode'])); up=False; L['upro']=(m+1,x)
                            jj=j if side==1 else ji; e=fill(t,jj,m+1,o['fillmode']); V*=1-costf(o,t,T[jj],e); pos=(side,jj,e); L['mom']=[(side,m,e)]
                    elif pos is not None:
                        side,jj,e=pos
                        if (side==1 and p<max(U,vw)) or (side==-1 and p>min(B,vw)):
                            x=fill(t,jj,m+1,o['fillmode']); V*=x/e; V*=1-costf(o,t,T[jj],x); pos=None; done=True; L['mom'].append((m,x))
            if up:
                if fm is not None: x=usell(fm); V*=x; V*=1-costf(o,t,'UPRO',fill(t,ju,fm,o['fillmode'])); L['upro']=(fm,x); cur=(None,0.)
                else: x=usell(0,True); V*=x; cur=('UPRO',1.); L['upro']=('bell',x)
            elif pos is not None:
                side,jj,e=pos; x=bell[t,jj]; V*=x/e; cur=(T[jj],1.); L['mom'].append(('bell',x))
            else: cur=(None,0.)
        # --- bell of t
        rp=P['rp'][t]; sg=o['dip'] and (rp[j]<o['thr'] or rp[jp]<o['thr']) and np.isfinite(P['s'][t,j]) and np.isfinite(bell[t,j])
        nh=None;nw=0.
        if sg: nh='dip'; nw=min(1.,o['target']/P['s'][t,j]) if o['size'] else 1.
        elif o['events'] and t+1<N and (EVE[t+1] or FOM[t+1]): nh='upro'; nw=1.
        tgt={'dip':etf,'upro':'UPRO',None:None}[nh]
        c=0.
        def cc(s): return costf(o,t,s,bell[t,J[s]] if s!='UPRO' or np.isfinite(bell[t,ju]) else 50.)
        if cur[0]==tgt: c=abs(nw-cur[1])*cc(tgt) if tgt else 0.
        else:
            if cur[0]: c+=cur[1]*cc(cur[0])
            if tgt: c+=nw*cc(tgt)
        V*=1-c
        L.update(sig=bool(sg),rp=rp[j],rps=rp[jp],nw=nw,V=V,s=P['s'][t,j],bellc=c); log[t]=L
        ret[t]=V-1; hold=nh; w=nw; fp=bell[t,j]
    return ret,log
def both(**kw):
    a,la=sim('TQQQ',**kw); b,lb=sim('SOXL',**kw); return (a+b)/2,a,b,la,lb
def stats(r,d=None):
    d=D if d is None else d; out={}
    for nm,a,b in(('2010-15','2010-04-09','2015-12-31'),('2016-24','2016-01-01','2024-12-31'),('2025-26','2025-01-01','2026-03-31'),('all','2010-04-09','2026-03-31')):
        x=r[(d>=np.datetime64(a))&(d<=np.datetime64(b))]; e=np.cumprod(1+x); dd=(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min()
        out[nm]=(round(100*x.mean(),4),round(x.mean()/x.std()*252**.5,2),round(100*dd,1),round(100*x.min(),2),len(x))
    return out
def pub():
    L=[l.split(',') for l in open('/home/user/My-owns/scalper/results/us_daily.csv').read().split()]; h=L[0]; L=L[1:]
    return np.array([l[0] for l in L],dtype='datetime64[D]'),{c:np.array([float(l[i]) for l in L]) for i,c in enumerate(h) if i}
if __name__=='__main__':
    print(SPL); 
    print('holiday sets equal',HOL-set().union(*[ev.holidays(y) for y in range(2009,2028)]),set().union(*[ev.holidays(y) for y in range(2009,2028)])-HOL)
    print('eves',EVE.sum(),'fomc',FOM.sum(),'fomc dates not sessions',[x for x in FOMC if x<=PD[-1] and x>=PD[0] and x not in set(PD)])
    print('1m holiday vs sessions: sessions on holiday',[d for d in PD if d in HOL],'weekdays without session not holiday',[str(PD[t]+dt.timedelta(k)) for t in range(N-1) for k in range(1,(PD[t+1]-PD[t]).days) if (PD[t]+dt.timedelta(k)).weekday()<5 and PD[t]+dt.timedelta(k) not in HOL])
