"""Cost by year, fills at the day's average price, a check of the dead-share rule. Made after the result was seen."""
from s2_accounts import *
q, x = rule_b(D, G['score'], state=G['state']); q1, x1, on, m = rules_a.signals(D, 'a1')
for nm, s, k in (('b2', (q, x), 5), ('a1', (q1, x1), 12)):
    for t, kw in (('0.20%', {}), ('0.30%', dict(cost=.003)), ('0.40%', dict(cost=.004)), ('average price of the day, 0.20%', dict(buypx=D.vwap, sellpx=D.vwap)), ('buy at average price, sell at open', dict(buypx=D.vwap)), ('buy at open, sell at average price', dict(sellpx=D.vwap))): R = account(D, *s, k, start=a, end=b, **kw); print(nm, t, '%.4f' % rt(R.eq), 'simple %.4f' % simple(R.eq), 'dd %.1f' % ddn(R.eq), yrs(R.eq))
    R = account(D, *s, k, start=a, end=b); d = R.tr[R.tr.how == 'dead']; print('  positions ended by a merger or a stop of trading:', [(int(D.codes[c]), str(D.dates[o]), round(g, 4)) for c, o, g in zip(d.c, d.out, d.gain)])
