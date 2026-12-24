import sys; sys.path[:0]=["work/imp3/lead"]
exec(open("work/imp3/lead/comb.py").read().split("for n,a in")[0].replace('row("base",B)',''))
A=v3(X,R); F=v3(X,R,T=.06,L=None); row("base",B); row("A  C2+ev",A); row("A + btc",btc(X,R,A)[0]); row("F  T6 noL+ev",F); row("F + btc",btc(X,R,F)[0]); print("years base",e3.years(d,B)); print("years A   ",e3.years(d,A)); print("years A+b ",e3.years(d,btc(X,R,A)[0])); print("years F   ",e3.years(d,F)); print("years F+b ",e3.years(d,btc(X,R,F)[0]))
print("2x cost base/A/F SR",[round(e3.stats(d,x,show=False)["sr"],2) for x in(e3.run(X,cm=2),v3(X,R,cm=2),v3(X,R,T=.06,L=None,cm=2))])
print("SR by decision minute, base / A / F, 2016-20 and 2021-24")
for k in(371,374,377,380,382,384,385,386,387): q=[e3.run(X,k=k),v3(X,R,k=k),v3(X,R,T=.06,L=None,k=k)]; print(k," ".join(f"{e3.stats(d[m],x[m],skip=0,show=False)['sr']:.2f}" for m in(H,~H) for x in q),"| DD"," ".join(f"{e3.stats(d,x,show=False)['dd']:.0f}" for x in q),flush=True)
