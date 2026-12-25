import numpy as np, re, subprocess
R="/home/user/My-owns/scalper/results/"; L=open("work/r4/final/us_daily_round3.csv").read().split("\n"); z=np.load("work/r4/final/final_series.npz"); fund=z["fund"]; n=z["night"]; late=z["late"]; H=L[0].split(","); rows=[x.split(",") for x in L[1:] if x]; assert len(rows)==len(n) and rows[0][0]==str(z["day"][0])
with open(R+"us_daily.csv","w") as f:
    f.write(",".join(H+["with_stocks_full","with_stocks_careful","with_stocks_sold_0935_full"])+"\n")
    for r,a,b,c in zip(rows,fund,n,late): f.write(",".join(r+[f"{a+b:.6f}",f"{(a+b)/2:.6f}",f"{a+c:.6f}"])+"\n")
s=open("work/imp3/lead/chart4.py").read(); s=s.replace("work/imp3/lead/us_daily4.csv",R+"us_daily.csv").replace("work/imp3/lead/chart4.html","work/r4/final/chart5.html")
i=s.index("E=[("); j=s.index("\n",i); s=s[:i]+'E=[("الصندوقان فقط",np.cumprod(1+r["full"]),"#257de0",-14),("شراء الصندوقين والاحتفاظ",np.cumprod(1+r["buy_hold_50_50"]),"#8a8f98",12),("الصندوقان مع الأسهم",np.cumprod(1+r["with_stocks_full"]),"#f47230",0)]'+s[j:]
s=s.replace('r["previous_version_full"]','r["with_stocks_full"]').replace("mx=.75","mx=.82").replace("(0,.2,.4,.6)","(0,.2,.4,.6,.8)").replace("math.log10(9000)","math.log10(150000)").replace("(1,10,100,1000)","(1,10,100,1000,10000)").replace("×{v}","×{v:,}")
s=s.replace("    lab+=f'<text x=\"{x+w/2:.1f}\" y=\"{min(f(m[i]),f(0))-6:.0f}\" class=\"n\" text-anchor=\"middle\" direction=\"ltr\">{m[i]:.2f}</text>'","    lab+=f'<text x=\"{x+w*1.5+2:.1f}\" y=\"{min(f(o[i]),f(0))-6:.0f}\" class=\"n\" text-anchor=\"middle\" direction=\"ltr\">{o[i]:.2f}</text>'")
s=s.replace("النسخة الجديدة &nbsp;","الصندوقان فقط &nbsp;").replace("النسخة السابقة &nbsp;","مع الأسهم &nbsp;").replace("بعد التكاليف. الخط المتقطع هو هدف 0.3%.","الخط المتقطع هو هدف 0.3%.").replace("مقياس لوغاريتمي. محاكاة على بيانات تاريخية، وليست حساباً حقيقياً.","مقياس لوغاريتمي. محاكاة وليست حساباً حقيقياً، وتفترض عمولة شبه مجانية وبيع الأسهم بسعر الافتتاح.")
s=s.replace('<text x="{L+8}" y="{f(.3)-8:.0f}" class="v" text-anchor="start" direction="ltr">0.3%</text>','<text x="{L-10}" y="{f(.3)+5:.0f}" class="v" text-anchor="end" direction="ltr">0.3%</text>')
i=s.index("# 2) growth"); j=s.index("g+='</svg>'"); s=s[:i]+"""# 2) growth of one dollar since January 2025
W,H=1080,430; L,R,T,B=70,240,20,40; q=d>=np.datetime64("2025-01-01"); dd=d[q]; lo,hi=.2,6.4; X=lambda i:L+i/(len(dd)-1)*(W-L-R); Yy=lambda v:T+(hi-v)/(hi-lo)*(H-T-B); g=f'<svg width="{W}" height="{H}">'
for v in(1,2,3,4,5,6): g+=f'<line x1="{L}" x2="{W-R}" y1="{Yy(v):.1f}" y2="{Yy(v):.1f}" stroke="{"#aab0b8" if v==1 else "#e3e6ea"}"/><text x="{L-10}" y="{Yy(v)+5:.0f}" class="a" text-anchor="end" direction="ltr">{v}$</text>'
for m,n in(("2025-01-01","يناير 2025"),("2025-07-01","يوليو 2025"),("2026-01-01","يناير 2026"),("2026-07-01","يوليو 2026"),("2026-12-01","ديسمبر")): g+=f'<text x="{X(np.searchsorted(dd,np.datetime64(m))):.0f}" y="{H-14}" class="a" text-anchor="{"end" if m=="2025-01-01" else "middle"}">{n}</text>'
for n,_,c,dy in E[::1]:
    k={"#257de0":"full","#8a8f98":"buy_hold_50_50","#f47230":"with_stocks_full"}[c]; e=np.cumprod(1+r[k][q]); dy=4; g+=f'<polyline fill="none" stroke="{c}" stroke-width="2.2" stroke-linejoin="round" points="'+" ".join(f"{X(i):.1f},{Yy(x):.1f}" for i,x in enumerate(e))+f'"/><circle cx="{X(len(dd)-1):.0f}" cy="{Yy(e[-1]):.0f}" r="4.5" fill="{c}" stroke="#fff" stroke-width="2"/><rect x="{W-18}" y="{Yy(e[-1])+dy-9:.0f}" width="12" height="12" rx="3" fill="{c}"/><text x="{W-26}" y="{Yy(e[-1])+dy+2:.0f}" class="l" direction="rtl" text-anchor="start">{n}: {e[-1]:.1f}$</text>'; print(n,e.max().round(2),e.min().round(2),e[-1].round(2))
"""+s[j:]
s=s.replace("نمو كل دولار منذ أبريل 2010","نمو كل دولار منذ يناير 2025").replace("مقياس لوغاريتمي. محاكاة وليست","محاكاة وليست")
open("work/r4/final/chart5.py","w").write(s); exec(compile(s,"chart5","exec"))
open("work/r4/final/shot.js","w").write('const{chromium}=require("playwright");(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1160,height:900},deviceScaleFactor:2});await p.goto("file:///tmp/claude-0/s/079399616019/scratchpad/work/r4/final/chart5.html");await p.screenshot({path:"/home/user/My-owns/scalper/results/chart_ar.png",fullPage:true});await b.close()})()')
print(subprocess.run(["node","work/r4/final/shot.js"],capture_output=True,text=True))
