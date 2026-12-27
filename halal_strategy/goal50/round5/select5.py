"""choice of the primary track, as written in PREREG before any opening: neighbour median (20 draws) over 2019-01..2020-12 on v2/design"""
import sys,numpy as np,evaluate5 as e; from coins import stats,yearly
k=sys.argv[1]; m=e.load('tracks/'+k); a,b='2019-01-01','2020-12-31'; p=m.build(a,b); c=np.array([stats(m.build(a,b,draw=i))['cagr'] for i in range(1,21)])
print(f"{k}: 2019-20 primary {stats(p)['cagr']:.1f} neighbours median {np.median(c):.1f} (10th {np.percentile(c,10):.1f} 90th {np.percentile(c,90):.1f}) years {yearly(p)}")
