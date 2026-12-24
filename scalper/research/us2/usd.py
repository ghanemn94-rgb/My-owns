"""helpers for the improvement round. Everything reads from `root` (dev = work/imp/dev). Daily npz: d, open, high, low, close (split-adjusted), adj (dividends too), volume."""
import numpy as np, os
def load(sym,root="work/imp/dev"): z=np.load(f"{root}/{sym.replace('^','').replace('-','')}.npz"); return {k:z[k] for k in z.files}
def align(syms,root="work/imp/dev"):
    """-> days, dict of (D,N) arrays o,h,l,c,r (close-to-close total return), on (overnight close->open), id (open->close); NaN before inception"""
    L={s:load(s,root) for s in syms}; d=np.unique(np.concatenate([x["d"] for x in L.values()])); O={k:np.full((len(d),len(syms)),np.nan) for k in("o","h","l","c","r","on","id","v")}
    for j,s in enumerate(syms):
        x=L[s]; i=np.searchsorted(d,x["d"]); r=np.r_[np.nan,x["adj"][1:]/x["adj"][:-1]-1]; idr=x["close"]/x["open"]-1
        for k,v in(("o",x["open"]),("h",x["high"]),("l",x["low"]),("c",x["close"]),("r",r),("id",idr),("on",(1+r)/(1+idr)-1),("v",x["volume"])): O[k][i,j]=v
    return d,O
def st(r,ann=252):
    r=np.asarray(r); r=r[np.isfinite(r)]; e=np.cumprod(1+r); pk=np.maximum.accumulate(np.r_[1,e])[1:]; y=np.sort(r)[::-1]; k=max(1,len(r)//100)
    return dict(n=len(r),mean=round(100*r.mean(),3),geo=round(100*(e[-1]**(1/len(r))-1),3),sr=round(r.mean()/max(r.std(),1e-12)*ann**.5,2),t=round(r.mean()/max(r.std(),1e-12)*len(r)**.5,2),dd=round(100*(e/pk-1).min(),1),worst=round(100*r.min(),1),no1pct=round(100*y[k:].sum()/len(r),3))
def years(d,r): y=d.astype("datetime64[Y]").astype(int)+1970; return " ".join(f"{q}:{100*np.nanmean(r[y==q]):.2f}/{100*(np.prod(1+np.nan_to_num(r[y==q]))-1):.0f}%" for q in np.unique(y))
