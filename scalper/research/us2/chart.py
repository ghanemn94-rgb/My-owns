import numpy as np, math
r=np.genfromtxt("/home/user/My-owns/scalper/results/us_daily.csv",delimiter=",",names=True,dtype=None,encoding=None); d=r["date"].astype("datetime64[D]"); y=d.astype("datetime64[Y]").astype(int)+1970
E=[("النسخة المحسّنة، حجم كامل",np.cumprod(1+r["full"]),"#257de0",-6),("شراء واحتفاظ",np.cumprod(1+r["buy_hold_50_50"]),"#8a8f98",-14),("النسخة السابقة، حجم كامل",np.cumprod(1+r["previous_version_full"]),"#f47230",14),("المحسّنة، الوضع الحذر",np.cumprod(1+r["careful"]),"#00b894",22)]
# 1) mean per day by year against the 0.3 line
Y=np.unique(y); m=[100*r["full"][y==q].mean() for q in Y]; o=[100*r["previous_version_full"][y==q].mean() for q in Y]; W,H=1080,400; L,T,B=70,24,44; bw=(W-L-10)/len(Y); mx=.75; mn=-.12; f=lambda v:T+(mx-v)/(mx-mn)*(H-T-B)
s=f'<svg width="{W}" height="{H}">'; a,b=L,L+bw*6; s+=f'<rect x="{a:.0f}" y="{T}" width="{b-a:.0f}" height="{H-T-B}" fill="#f4f5f7"/><text x="{(a+b)/2:.0f}" y="{T+22}" class="m" text-anchor="middle">سنوات لم تُستخدم في التصميم</text>'
a,b=L+bw*15,L+bw*17; s+=f'<rect x="{a:.0f}" y="{T}" width="{b-a:.0f}" height="{H-T-B}" fill="#f4f5f7"/>'
for v in(0,.2,.4,.6): s+=f'<line x1="{L}" x2="{W-10}" y1="{f(v):.1f}" y2="{f(v):.1f}" stroke="{"#aab0b8" if v==0 else "#e3e6ea"}"/><text x="{L-10}" y="{f(v)+5:.0f}" class="a" text-anchor="end" direction="ltr">{v:.1f}%</text>'
lab=''
for i,q in enumerate(Y):
    x=L+i*bw+bw*.17; w=bw*.34
    for v,c,dx in((m[i],"#257de0",0),(o[i],"#f47230",w+2)): p,q0=sorted((f(v),f(0))); s+=f'<rect x="{x+dx:.1f}" y="{p:.1f}" width="{w-1:.1f}" height="{max(q0-p,1.5):.1f}" rx="3" fill="{c}"/>'
    lab+=f'<text x="{x+w/2:.1f}" y="{min(f(m[i]),f(0))-6:.0f}" class="n" text-anchor="middle" direction="ltr">{m[i]:.2f}</text>'
    s+=f'<text x="{L+(i+.5)*bw:.0f}" y="{H-14}" class="a" text-anchor="middle">{q}</text>'
s+=f'<line x1="{L}" x2="{W-10}" y1="{f(.3):.1f}" y2="{f(.3):.1f}" stroke="#1b1f24" stroke-width="1.6" stroke-dasharray="6 5"/><text x="{L+8}" y="{f(.3)-8:.0f}" class="v" text-anchor="start" direction="ltr">0.3%</text>'+lab+'</svg>'
# 2) growth, log scale
W,H=1080,500; L,R,T,B=70,240,20,40; x0,x1=d[0].astype(int),d[-1].astype(int); X=lambda t:L+(t-x0)/(x1-x0)*(W-L-R); lo,hi=math.log10(.35),math.log10(7000); Yy=lambda v:T+(hi-math.log10(v))/(hi-lo)*(H-T-B); g=f'<svg width="{W}" height="{H}">'
for q,z in(("2010-03-11","2016-01-01"),("2025-01-01",str(d[-1]))): a,b=max(L,X(np.datetime64(q).astype(int))),X(np.datetime64(z).astype(int)); g+=f'<rect x="{a:.0f}" y="{T}" width="{b-a:.0f}" height="{H-T-B}" fill="#f4f5f7"/>'
g+=f'<text x="{(L+X(np.datetime64("2016-01-01").astype(int)))/2:.0f}" y="{T+22}" class="m" text-anchor="middle">لم تُستخدم في التصميم</text>'
for v in(1,10,100,1000): g+=f'<line x1="{L}" x2="{W-R}" y1="{Yy(v):.1f}" y2="{Yy(v):.1f}" stroke="#e3e6ea"/><text x="{L-10}" y="{Yy(v)+5:.0f}" class="a" text-anchor="end" direction="ltr">×{v}</text>'
for q in range(2010,2027,2): t=X(max(x0,np.datetime64(f"{q}-01-01").astype(int))); g+=f'<text x="{t:.0f}" y="{H-14}" class="a" text-anchor="middle">{q}</text>'
for n,e,c,dy in sorted(E,key=lambda z:z[2]!="#8a8f98"):
    i=np.unique(np.r_[np.arange(0,len(e),4),len(e)-1]); g+=f'<polyline fill="none" stroke="{c}" stroke-width="2.2" stroke-linejoin="round" points="'+" ".join(f"{X(int(d[j].astype(int))):.1f},{Yy(e[j]):.1f}" for j in i)+f'"/><circle cx="{X(x1):.0f}" cy="{Yy(e[-1]):.0f}" r="4.5" fill="{c}" stroke="#fff" stroke-width="2"/><rect x="{W-18}" y="{Yy(e[-1])+dy-9:.0f}" width="12" height="12" rx="3" fill="{c}"/><text x="{W-26}" y="{Yy(e[-1])+dy+2:.0f}" class="l" direction="rtl" text-anchor="start">{n}</text>'
g+='</svg>'
open("work/imp/final/chart.html","w").write(f'''<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><style>body{{margin:0;padding:34px 40px;width:1080px;background:#fff;font-family:"DejaVu Sans",sans-serif;color:#1b1f24}}h2{{font-size:23px;margin:0 0 4px}}p{{margin:0 0 14px;color:#5b626c;font-size:15px;line-height:1.7}}.k{{display:inline-block;width:12px;height:12px;border-radius:3px;margin:0 0 -1px 6px}}.a{{font-size:14px;fill:#5b626c}}.m{{font-size:13px;fill:#5b626c}}.n{{font-size:12.5px;fill:#1b1f24;stroke:#fff;stroke-width:4px;paint-order:stroke}}.l{{font-size:14.5px;fill:#1b1f24}}.v{{font-size:15px;fill:#1b1f24;font-weight:bold}}section+section{{margin-top:34px}}</style><section><h2>متوسط الربح اليومي في كل سنة، بالحجم الكامل</h2><p><span class="k" style="background:#257de0"></span>النسخة المحسّنة &nbsp;&nbsp; <span class="k" style="background:#f47230"></span>النسخة السابقة &nbsp;&nbsp; بعد التكاليف. الخط المتقطع هو هدف 0.3%.</p>{s}</section><section><h2>نمو كل دولار منذ مارس 2010</h2><p>مقياس لوغاريتمي. محاكاة على بيانات تاريخية، وليست حساباً حقيقياً.</p>{g}</section></html>''')
