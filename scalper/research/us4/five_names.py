import sys; src=open("work/r4/att_practice/a1.py").read(); exec(src[:src.index('print("exact')])
for K,kind in((10,"lin"),(10,"eq"),(5,"lin"),(5,"eq")):
    for sch in("free","0.35c min 0.35","1.5c min 2"):
        print(K,kind,sch,"|",*[f"{A}: "+" ".join(f"{stats(part(p,A,K,sch,kind=kind))[0]:.3f}/{stats(part(p,A,K,sch,kind=kind))[1]:.1f}/{100*part(p,A,K,sch,kind=kind).min():.0f}" for p in PER)+" |" for A in(5000,10000,50000)])
