import numpy as np
HERE='/tmp/claude-0/s/079399616019/scratchpad/work/imp/rev_reimpl/'
T=['TQQQ','SQQQ','SOXL','SOXS','SPY','QQQ']; J={s:i for i,s in enumerate(T)}
D=np.load(HERE+'days.npy'); M=np.load(HERE+'M.npy')
HALF=set(np.array("2010-11-26 2011-11-25 2012-07-03 2012-11-23 2012-12-24 2013-07-03 2013-11-29 2013-12-24 2014-07-03 2014-11-28 2014-12-24 2015-11-27 2015-12-24 2016-11-25 2017-07-03 2017-11-24 2018-07-03 2018-11-23 2018-12-24 2019-07-03 2019-11-29 2019-12-24 2020-11-27 2020-12-24 2021-11-26 2022-11-25 2023-07-03 2023-11-24 2024-07-03 2024-11-29 2024-12-24 2025-07-03 2025-11-28 2025-12-24".split(),dtype='datetime64[D]').tolist())
E=np.array([210 if x in HALF else 390 for x in D.tolist()])
R='/tmp/claude-0/s/079399616019/scratchpad/locked/imp_all/'
SPL=np.ones((len(D),6)); ADJ=np.full((len(D),6),np.nan); YC=np.full((len(D),6),np.nan); YO=YC.copy(); YH=YC.copy(); YL=YC.copy()
for s,j in J.items():
    z=np.load(R+s+'.npz'); i=np.searchsorted(z['d'],D); ok=(i<len(z['d'])); ok[ok]&=z['d'][i[ok]]==D[ok]
    YC[ok,j]=z['close'][i[ok]]; ADJ[ok,j]=z['adj'][i[ok]]; YO[ok,j]=z['open'][i[ok]]; YH[ok,j]=z['high'][i[ok]]; YL[ok,j]=z['low'][i[ok]]
# split factor: raw/yahoo; piecewise constant -> round to nearest rational by local median
def lastc(j,t,e=None):
    c=M[t,j,:E[t] if e is None else e,3]; k=np.where(np.isfinite(c))[0]; return c[k[-1]] if len(k) else np.nan
RC=np.array([[lastc(j,t) for j in range(6)] for t in range(len(D))])
F=RC/YC
SF=np.full_like(F,np.nan)
for j in range(6):
    f=F[:,j]; cur=np.nan; 
    ok=np.where(np.isfinite(f))[0]; 
    # breakpoints where persistent jump > 20%
    seg=[ok[0]]; 
    for n in range(1,len(ok)):
        a=np.median(f[ok[max(0,n-5):n]]); b=np.median(f[ok[n:n+5]])
        if abs(np.log(b/a))>0.3 and abs(np.log(f[ok[n]]/f[ok[n-1]]))>0.3: seg.append(ok[n])
    seg.append(len(D))
    for a,b in zip(seg[:-1],seg[1:]): SF[a:b,j]=np.nanmedian(f[a:b])
    if __name__=='__main__': print(T[j],[(str(D[a]),round(1/SF[a,j],3) if SF[a,j]<1 else round(SF[a,j],3)) for a in seg[:-1]])
DIV=ADJ/YC  # dividend adjustment factor (total return)
if __name__=='__main__':
    e=F/SF-1
    for j in range(6):
        k=np.where(np.abs(e[:,j])>0.012)[0]; print(T[j],'raw last bar vs yahoo close >1.2%:',len(k),[(str(D[i]),round(100*e[i,j],1)) for i in k[:12]])
