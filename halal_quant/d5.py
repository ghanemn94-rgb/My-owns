"""Design pass 5 (2015-2020 only): volatility / liquidity tilts and a joint random plateau around the finalists."""
import sys, grid; from grid import *
which = sys.argv[1]; D = boot(min_adv=dict(lo=5e6, hi=1e8).get(which, 20e6)); c = []
B = lambda tag, fn, run={}, **kw: c.append((tag, fn, kw, run))
ep = lambda **k: ('pivot', {**dict(hold=20), **k}, {'reg': 0}); mo = lambda **k: ('momentum', {**dict(near_high=.875, trail=5), **k}, {}); br = lambda **k: ('breakout', {**dict(n=120, vx=3.0), **k}, {})
if which in ('lo', 'hi'):
    B(f'{which}_mo', 'momentum', near_high=.875, trail=5); B(f'{which}_ep', 'pivot', hold=20); B(f'{which}_br', 'breakout', n=120, vx=3.0); B(f'{which}_epmo4', 'multi', sleeves=[ep(), mo()], K=4); B(f'{which}_epmo6', 'multi', sleeves=[ep(), mo()], K=6)
elif which == 'vol':
    for a in (.02, .03, .04, .05): B(f'v_mo{a}', 'momentum', near_high=.875, trail=5, minatr=a); B(f'v_epmo{a}', 'multi', sleeves=[ep(), mo(minatr=a)], K=4)
    B('v_epmo.03K3', 'multi', sleeves=[ep(), mo(minatr=.03)], K=3); B('v_epmo.03K2', 'multi', sleeves=[ep(), mo(minatr=.03)], K=2); B('v_epmoK2', 'multi', sleeves=[ep(), mo()], K=2)
elif which == 'rnd':
    r = np.random.default_rng(7); ch = lambda *a: a[r.integers(len(a))]
    for i in range(48): p = dict(hold=ch(15, 20, 25, 30), gap=ch(.06, .08, .10), rv=ch(2.0, 3.0, 4.0)); q = dict(near_high=ch(.85, .875, .90), trail=ch(4, 5, 6), M=ch(10, 12, 15), lbs=ch(((126, 0), (63, 0)), ((126, 0),), ((126, 21), (63, 0)))); B(f'r_epmo{i}', 'multi', sleeves=[ep(**p), mo(**q)], K=ch(4, 5, 6), reg=ch('spy200', 'b200'))
elif which == 'rnb':
    r = np.random.default_rng(8); ch = lambda *a: a[r.integers(len(a))]
    for i in range(48): B(f'r_br{i}', 'breakout', n=ch(50, 85, 120, 180, 250), vx=ch(2.5, 3.0, 3.5), rs=ch(.8, .85, .9), tight=ch(.5, .6, .7), trail=ch(3, 3.5, 4), stop=ch(1.5, 2.0, 2.5), K=ch(4, 5, 6), lb=ch(126, 63))
R = go(c, show=which not in ('rnd', 'rnb'))
if which in ('rnd', 'rnb'): print(R[['net_day_geo', 'CAGR', 'maxDD', 'sharpe', 'PF', 'x20', 'xt5', 'c2x']].describe(percentiles=[.1, .25, .5, .75, .9]).round(3).to_string())
