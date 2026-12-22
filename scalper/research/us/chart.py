import numpy as np, json, math, sys
sys.path[:0]=["lib"]
z=np.load("work/final/us_final.npz"); d=z["d"]; A=z["A"]; V=z["V"]; k=np.arange(len(d))>=20; full=(A*z["s0"]).mean(0)[k]; care=(A*z["s3"]).mean(0)[k]; bh=V.mean(0)[k]; d=d[k]
eq=lambda r:np.cumprod(1+r); E=[("النظام، حجم كامل",eq(full),"#257de0"),("النظام، الوضع الحذر",eq(care),"#00b894"),("شراء واحتفاظ TQQQ+SOXL",eq(bh),"#8a8f98")]
W,H=1080,560; L,R,T,B=70,215,20,40; x0,x1=d[0].astype(int),d[-1].astype(int); X=lambda t:L+(t-x0)/(x1-x0)*(W-L-R); lo,hi=math.log10(.35),math.log10(600); Y=lambda v:T+(hi-math.log10(v))/(hi-lo)*(H-T-B)
s=f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
a,b=X(np.datetime64("2025-01-01").astype(int)),X(x1); s+=f'<rect x="{a:.0f}" y="{T}" width="{b-a:.0f}" height="{H-T-B}" fill="#f1f3f6"/><text x="{(a+b)/2:.0f}" y="{H-B-10}" class="m" text-anchor="middle">فترة لم يُصمَّم عليها</text>'
for v in(1,10,100): s+=f'<line x1="{L}" x2="{W-R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#e3e6ea"/><text x="{L-10}" y="{Y(v)+5:.0f}" class="a" text-anchor="end" direction="ltr">×{v}</text>'
for y in range(2016,2027,2): t=X(max(x0,np.datetime64(f"{y}-01-01").astype(int))); s+=f'<text x="{t:.0f}" y="{H-14}" class="a" text-anchor="middle">{y}</text>'
for n,e,c in reversed(E):
    i=np.unique(np.r_[np.arange(0,len(e),3),len(e)-1]); s+=f'<polyline fill="none" stroke="{c}" stroke-width="2.2" stroke-linejoin="round" points="'+" ".join(f"{X(int(d[j].astype(int))):.1f},{Y(e[j]):.1f}" for j in i)+'"/>'
    s+=f'<circle cx="{X(x1):.0f}" cy="{Y(e[-1]):.0f}" r="4.5" fill="{c}" stroke="#fff" stroke-width="2"/><text x="{W-10}" y="{Y(e[-1])+(-4):.0f}" class="l" direction="rtl" text-anchor="start">{n}</text><text x="{W-10}" y="{Y(e[-1])+16:.0f}" class="a" direction="ltr" text-anchor="end">×{e[-1]:.0f}</text>'
s+='</svg>'
# same-window comparison
h=np.load("work/final/hold_real_out.npz"); mr=np.load("work/final/sealed_mr.npz"); q=(mr["d"]>=np.datetime64("2025-07-01"))&(mr["d"]<np.datetime64("2026-12-01")); m=json.load(open("locked/panel/1h/meta.json")); t=np.load("locked/panel/1h/t.npy"); c=np.load("locked/panel/1h/c.npy",mmap_mode="r"); sy=m["syms"] if "syms" in m else m["symbols"]; i0,i1=[int(np.searchsorted(t,np.datetime64(x,"ms").astype(int))) for x in("2025-07-01","2026-12-01")]
def hold(x): v=c[i0-1:i1,sy.index(x)]; v=v[np.isfinite(v)]; return v[-1]/v[0]-1
rows=[("السوق الأمريكي: النظام، حجم كامل",np.prod(1+full[(d>=np.datetime64("2025-07-01"))&(d<np.datetime64("2026-12-01"))])-1,"#257de0"),("كريبتو: شراء ذيول الهبوط",np.prod(1+(mr["s1"]+mr["s2"])[q])-1,"#8a8f98"),("كريبتو: سلة 4 أفكار",np.prod(1+h["B"])-1,"#8a8f98"),("بيتكوين: احتفاظ فقط",hold("BTCUSDT"),"#c9cdd3"),("ذهب PAXG: احتفاظ فقط",hold("PAXGUSDT"),"#c9cdd3")]
print([(n,round(100*v,1)) for n,v,_ in rows]); W2,rh=1080,44; mx=max(v for _,v,_ in rows); mn=min(0,min(v for _,v,_ in rows)); x=lambda v:90+(v-mn)/(mx-mn)*(W2-90-90-330); s2=f'<svg width="{W2}" height="{rh*len(rows)+6}">'
for i,(n,v,cc) in enumerate(rows):
    y=i*rh+6; a,b=sorted((x(0),x(v))); s2+=f'<rect x="{a:.0f}" y="{y}" width="{max(b-a,2):.0f}" height="24" rx="4" fill="{cc}"/><text x="{(b+8) if v>=0 else (a-8):.0f}" y="{y+18}" class="v" direction="ltr" text-anchor="{"start" if v>=0 else "end"}">{100*v:+.0f}%</text><text x="{W2-8}" y="{y+18}" class="l" direction="rtl" text-anchor="start">{n}</text>'
s2+=f'<line x1="{x(0):.0f}" x2="{x(0):.0f}" y1="0" y2="{rh*len(rows)}" stroke="#aab0b8"/></svg>'
open("work/final/chart.html","w").write(f'''<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><style>body{{margin:0;padding:34px 40px;width:1080px;background:#fff;font-family:"DejaVu Sans",sans-serif;color:#1b1f24}}h2{{font-size:23px;margin:0 0 4px}}p{{margin:0 0 14px;color:#5b626c;font-size:15px;line-height:1.7}}.a{{font-size:14px;fill:#5b626c}}.m{{font-size:13px;fill:#5b626c}}.l{{font-size:15px;fill:#1b1f24}}.v{{font-size:16px;fill:#1b1f24;font-weight:bold}}section+section{{margin-top:34px}}</style><section><h2>نمو كل دولار منذ 2016، بعد التكاليف</h2><p>مقياس لوغاريتمي. محاكاة على بيانات تاريخية، وليست حساباً حقيقياً.</p>{s}</section><section><h2>من ربح في الفترة نفسها؟ يوليو 2025 إلى نوفمبر 2026</h2><p>بيانات الكريبتو في هذه الفترة لم تُفتح إلا بعد تثبيت القواعد. الأفكار الرمادية الداكنة رسبت.</p>{s2}</section></html>''')
