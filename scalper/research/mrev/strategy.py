"""Mean-reversion wick bids (long only, resting maker bids, no hard stop, 4h time stop).
S2 'broad5m' : every 5m bar, for the point-in-time top-50 USDT perps by trailing 30d volume, rest a bid at close*(1-d), d=max(5%, 8*sigma5m) (sigma = 24h rms of 5m returns, d capped at 30%).
               no bid if coin outperformed the top-100 EW index by >5% over the last hour. TP = the close the bid was based on (maker), else market exit at the open 48 bars later. 5% of equity each, gross cap 50% (S2 leg).
S1 'major1m' : same with 1m bars on the names in um1m_dev (metals excluded), d=2%, refreshed each minute, TP=reference close, time stop 240 minutes, 5% each, gross cap 50% (S1 leg).
Fills need trade-through of 10 bps, never in the signal bar; no TP in the fill bar; maker 2 bps, taker 5 bps + slip_bps(volume); funding charged; when several bids fill in one bar only the worst ones are taken once the cap binds.
combo = S1+S2 (max gross 1.0; do NOT lever further: marked at bar lows the dev book was -44% on 2021-05-19 although the daily DD is only -11%). Needs um5m_dev, um1m_dev, funding_dev under root; first ~14 days are warm-up. Cache is written next to this file."""
import os,sys,json,glob,hashlib
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); sys.path.insert(0,HERE+"/../../lib")
from mr import *
from cache import build
from pf import mtm
P2=dict(d=.05,kf=8.,rank=50,mindv=2e7,minage=14,xr=.05,hold=48,tp=1.,thru=10e-4,w=.05,cap=.5,lag=1)
P1=dict(d=2.,hold=240,tp=1.,thru=10e-4,w=.05,cap=.5,lag=1,mindv=2e7)
def _cache(root):
    a=os.path.abspath(root); d=os.path.join(HERE,"cache_"+hashlib.md5((a+str(int(os.path.getmtime(a+"/um5m_dev")))).encode()).hexdigest()[:10])
    if not os.path.exists(d+"/_ok"): build(root,d); open(d+"/_ok","w").write("ok")
    return d
def _mkt(S):
    g0=min(S.meta[x]["t0"] for x in S.syms); g1=max(S.meta[x]["t0"]+S.meta[x]["n"]*STEP for x in S.syms); T=int((g1-g0)//STEP); num=np.zeros(T); den=np.zeros(T)
    for x in S.syms:
        t0,A=S.get(x); rk=S.perbar(x,S.rank); c=A[3].astype(float)
        with np.errstate(all="ignore"): r=np.r_[np.nan,np.log(c[1:]/c[:-1])]
        ok=np.isfinite(r)&(rk<=100)&(A[4]>0); a=(t0-g0)//STEP; num[a:a+len(r)]+=np.clip(np.where(ok,r,0),-.2,.2); den[a:a+len(r)]+=ok
    return g0,T,np.cumsum(num/np.maximum(den,1))
def leg_s2(root,p=None):
    p={**P2,**(p or {})}; S=Store(_cache(root)); g0,T,mi=_mkt(S); out=np.zeros((60000,12)); rows=[]
    for si,x in enumerate(S.syms):
        if not ((S.rank[:,si]<=p["rank"])&(S.dv[:,si]>=p["mindv"])).any(): continue
        t0,A=S.get(x); A=A.astype(np.float64); n=A.shape[1]; a=(t0-g0)//STEP; dv=S.perbar(x,S.dv).astype(float)
        with np.errstate(all="ignore"):
            r1=lagr(A[3],1); sig=np.sqrt(np.maximum(rmean(np.minimum(r1**2,.04),288),0)); dist=np.clip(np.maximum(p["d"],p["kf"]*sig),.01,.3); ab=np.arange(n)+a
            el=(dv>=p["mindv"])&(S.perbar(x,S.age)>=p["minage"])&(S.perbar(x,S.rank)<=p["rank"])&(lagr(A[3],12)-(mi[ab]-mi[np.maximum(ab-12,0)])<=p["xr"])
        m=wick_sim(A[0],A[1],A[2],A[3],A[4],A[3],dist,el,slip_bps(dv)/1e4,A[7],1,p["lag"],p["thru"],p["tp"],p["hold"],0.,0,.1,out)
        if m: o=out[:m].copy(); rows.append(np.c_[o,np.full(m,1.),np.full(m,si),o[:,0]+a,o[:,1]+a])
    if not rows: return np.array([],"datetime64[D]"),np.array([]),None
    R=np.concatenate(rows); R=R[np.lexsort((R[:,11],R[:,-2]))]; Q=R[accept(R[:,-2].astype(np.int64),R[:,-1].astype(np.int64),p["w"],p["cap"],1)]; pnl=np.zeros(T); gr=np.zeros(T); nx=np.zeros(T)
    for si in np.unique(Q[:,-3]).astype(int):
        x=S.syms[si]; b=Q[Q[:,-3]==si]; mtm(pnl,gr,nx,np.asarray(S.get(x,True)[1][3],dtype=np.float64),(S.meta[x]["t0"]-g0)//STEP,b[:,0].astype(np.int64),b[:,1].astype(np.int64),b[:,2],b[:,3],b[:,12],np.full(len(b),2e-4),b[:,5]-2e-4,b[:,6],p["w"])
    d=(g0+np.arange(T)*STEP)//86400000; u,s=np.unique(d,return_index=True); return u.astype("datetime64[D]"),np.add.reduceat(pnl,s),dict(Q=Q,gross=gr,g0=g0,syms=S.syms,pnl=pnl)
def leg_s1(root,p=None):
    from m1 import M1,B1
    p={**P1,**(p or {})}; E=M1(root); tr=E.run([{**B1,**{k:v for k,v in p.items() if k not in("w","cap")}}])[0]; R=E.pf(tr,p["w"],p["cap"]); return R["days"],R["r"],R
def daily_returns(root="data",start=None,end=None,leg="combo"):
    parts=[]
    if leg in("combo","S1"): parts.append(leg_s1(root)[:2])
    if leg in("combo","S2"): parts.append(leg_s2(root)[:2])
    a=min(d[0] for d,_ in parts); b=max(d[-1] for d,_ in parts); days=np.arange(a,b+np.timedelta64(1,"D")); r=np.zeros(len(days))
    for d,x in parts: r[(d-a).astype(int)]+=x
    k=np.ones(len(days),bool)
    if start: k&=days>=np.datetime64(start)
    if end: k&=days<=np.datetime64(end)
    return days[k],r[k]
if __name__=="__main__":
    from pf import rep
    d1,r1,R1=leg_s1("data"); d2,r2,R2=leg_s2("data"); rep("S1 1m majors",d1,r1); rep("S2 5m top50",d2,r2)
    d,r=daily_returns("data"); rep("combo gross<=1",d,r)
    a=np.zeros(len(d)); b=np.zeros(len(d)); a[(d1-d[0]).astype(int)]=r1; b[(d2-d[0]).astype(int)]=r2; print("corr S1,S2",np.corrcoef(a,b)[0,1],"mean",a.mean()*100,b.mean()*100)
    open(HERE+"/dev_daily.csv","w").write("day,ret\n"+"".join(f"{x},{y:.8f}\n" for x,y in zip(d,r))); np.savez(HERE+"/legs.npz",d=d,s1=a,s2=b)
