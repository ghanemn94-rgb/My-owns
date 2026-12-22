import grid; from grid import *
D = boot()
c = []
B = lambda tag, fn, run={}, **kw: c.append((tag, fn, kw, run))
# family A: concentrated momentum
B('mom_6-3m_K4', 'momentum'); B('mom_K6', 'momentum', K=6, M=18); B('mom_K2', 'momentum', K=2, M=8); B('mom_noreg', 'momentum', reg='none'); B('mom_12-1', 'momentum', lbs=((252, 21), (126, 0)))
B('mom_vadj', 'momentum', vadj=1.0); B('mom_1m3m', 'momentum', lbs=((63, 0), (21, 0))); B('mom_trail4', 'momentum', trail=4.0); B('mom_nh90', 'momentum', near_high=.9)
# family B: episodic pivots
B('ep_base', 'pivot'); B('ep_g5', 'pivot', gap=.05); B('ep_g12', 'pivot', gap=.12); B('ep_K10', 'pivot', K=10, gap=.05); B('ep_mom', 'pivot', rank_by='mom'); B('ep_ma20', 'pivot', ma=20, trail=0); B('ep_h20', 'pivot', hold=20); B('ep_reg', 'pivot', reg='spy200')
# family C: VCP / flags
B('brk_base', 'breakout'); B('brk_252', 'breakout', n=250); B('brk_rs95', 'breakout', rs=.95); B('brk_loose', 'breakout', tight=9, vx=1.0); B('brk_ma20', 'breakout', trail=0, ma=20); B('brk_K10', 'breakout', K=10)
# family D: pullback mean reversion
B('mr_base', 'pullback'); B('mr_r5', 'pullback', r2=5); B('mr_rs90', 'pullback', rs=.9); B('mr_K3', 'pullback', K=3, rs=.9); B('mr_K10', 'pullback', K=10); B('mr_noreg', 'pullback', reg='none')
W = [('RK', (n,)) for n in (126, 63, 21)] + [('RK', (252, 21)), ('REG', ('spy200',)), ('AV', (50,)), ('VOL', (63,)), ('HH', (252,)), ('HH', (50,)), ('HH', (10,)), ('LL', (10,)), ('HH', (60,)), ('LL', (60,)), ('SMA', (50,)), ('SMA', (200,)), ('SMA', (20,)), ('SMA', (5,))]
go(c, warm=W)
s = D['SPY'][D['dates'] >= '2015-01-01'].pct_change().dropna(); print('SPY TR CAGR %.1f DD %.1f' % (100 * ((1 + s).prod() ** (252 / len(s)) - 1), 100 * ((1 + s).cumprod() / (1 + s).cumprod().cummax() - 1).min()))
