import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import itertools, numpy as np, mysim as S
E = S.events(); R = []
A = {x: S.rule_n1(E, x) for x in (10, 30, 60)}; L = {p: S.rule_leg2(E, *p) for p in itertools.product((.12, .15, .18), (.25, .30, .40), (30, 60, 120), (.10, .15))}
for x in A:
    for p in L: R.append(S.score(*S.run(A[x] + L[p]))[0]["day"])
print("AUDIT neighbours of N2:", len(R), "median", np.median(R), "min", min(R), "max", max(R))
