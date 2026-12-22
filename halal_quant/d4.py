"""Design pass 4 (2015-2020 only): regimes, sector leadership, trend quality, daily refill, and multi-sleeve engines."""
import sys, grid; from grid import *
D = boot(); which = sys.argv[1]; c = []
B = lambda tag, fn, run={}, **kw: c.append((tag, fn, kw, run))
if which == 'a':
    m = dict(near_high=.875, trail=5)
    B('n_base', 'momentum', **m); B('n_daily', 'momentum', refill='D', **m); B('n_thrust', 'momentum', reg='thrust', **m); B('n_thrust_d', 'momentum', reg='thrust', refill='D', **m); B('n_b200', 'momentum', reg='b200', **m)
    for q in (.5, .7, .8): B(f'n_sec{q}', 'momentum', sector=q, **m)
    for q in (.25, .5, 1.0): B(f'n_q{q}', 'momentum', quality=q, **m)
    B('n_q.5sec.5', 'momentum', quality=.5, sector=.5, **m); B('n_q.5K6', 'momentum', quality=.5, K=6, M=18, **m); B('n_thr_K6', 'momentum', reg='thrust', K=6, M=18, **m)
    for t in ('thrust', 'spy200', 'none'): B(f'b_{t}', 'breakout', n=250, vx=2.0, reg=t); B(f'e_{t}', 'pivot', hold=20, gap=.08, rv=3, reg=t)
    B('b_vx3K4', 'breakout', n=250, vx=3.0, K=4); B('b_vx3n120', 'breakout', n=120, vx=3.0); B('b_vx3n50', 'breakout', n=50, vx=3.0); B('b_vx2.5', 'breakout', n=250, vx=2.5); B('b_vx4', 'breakout', n=250, vx=4.0); B('b_vx3rs8', 'breakout', n=250, vx=3.0, rs=.8); B('b_vx3t9', 'breakout', n=250, vx=3.0, tight=9)
else:
    ep = ('pivot', dict(hold=20), {'reg': 0}); epr = ('pivot', dict(hold=20), {'reg': 1}); mo = ('momentum', dict(near_high=.875, trail=5), {}); mod = ('momentum', dict(near_high=.875, trail=5, refill='D'), {}); br = ('breakout', dict(n=250, vx=2.0), {}); br3 = ('breakout', dict(n=250, vx=3.0), {})
    for K in (3, 4, 5, 6, 8): B(f'x_ep+mo_K{K}', 'multi', sleeves=[ep, mo], K=K)
    for K in (4, 6): B(f'x_mo+ep_K{K}', 'multi', sleeves=[mo, ep], K=K); B(f'x_ep+mod_K{K}', 'multi', sleeves=[ep, mod], K=K); B(f'x_ep+br_K{K}', 'multi', sleeves=[ep, br], K=K); B(f'x_ep+br3_K{K}', 'multi', sleeves=[ep, br3], K=K); B(f'x_br+ep_K{K}', 'multi', sleeves=[br, ep], K=K); B(f'x_ep+br+mo_K{K}', 'multi', sleeves=[ep, br, mo], K=K); B(f'x_ep+br3+mod_K{K}', 'multi', sleeves=[ep, br3, mod], K=K); B(f'x_thr_K{K}', 'multi', sleeves=[ep, br3, mod], K=K, reg='thrust'); B(f'x_epr+mo_K{K}', 'multi', sleeves=[epr, mo], K=K); B(f'x_ep+mo_b200_K{K}', 'multi', sleeves=[ep, mo], K=K, reg='b200')
W = [('RK', (n,)) for n in (126, 63)] + [('AV', (50,)), ('HH', (252,)), ('HH', (250,)), ('HH', (120,)), ('HH', (50,)), ('HH', (10,)), ('LL', (10,)), ('HH', (60,)), ('LL', (60,)), ('SMA', (50,)), ('SMA', (200,))] + [('REG', (r,)) for r in ('spy200', 'none', 'thrust', 'b200')] + ([('SEC_RK', ())] if which == 'a' else [])
go(c, warm=W)
