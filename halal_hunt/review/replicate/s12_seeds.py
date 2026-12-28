"""Made after the result was seen. How much of the b2 figure is the luck of the random draw inside the trees? Same facts, labels and rules, other seeds of LightGBM; refits 2021 to 2026 only (the earlier ones do not touch the sealed account).
Also (last line): the model without the two facts that rest on the as-traded price level (price, tick), which is wrong for about 28 shares in 2021-2025 and there knows later capital changes. usage: s12_seeds.py seed [seed ...] | noprice"""
from s2_accounts import *
import time
U = univ(D); Y = np.load(TMP + '/table.npy', mmap_mode='r'); t, c = np.nonzero(U); order = own['order']; st = own['state']; OUT = {h: np.where(U, outcome(D, h), np.nan) for h in (1, 3, 5, 10)}
def go(nm, X, seed):
    f = f'{TMP}/seed_{nm}.npy'; z = time.time()
    if not os.path.exists(f): np.save(f, learn(D, U, t, c, X, seed=seed, start=D.i1, Y=OUT))
    s = np.load(f); r = [nm]
    for rule in ('b2', 'b1'):
        q, x = rule_b(D, s, **(dict(state=st) if rule == 'b2' else {})); R = account(D, q, x, 5, start=a, end=b); i = int(np.argmax(D.dates[a:b] >= np.datetime64('2022-01-01'))); r += [rule, '%.4f' % rt(R.eq), 'double cost %.4f' % rt(account(D, q, x, 5, start=a, end=b, cost=.004).eq), 'no best ten %.4f' % nob(R), 'from 2022 %.4f' % (100 * ((R.eq[-1] / R.eq[i - 1]) ** (1 / (N - i)) - 1)), 'dd %.1f' % ddn(R.eq), {k: float(v) for k, v in yrs(R.eq).items()}]
    print(*r, round(time.time() - z), 's', flush=True)
for w in sys.argv[1:]:
    if w == 'noprice': k = [i for i, n in enumerate(order) if n not in ('price', 'tick')]; go('noprice', np.asarray(Y)[:, k], 11)
    else: go('s' + w, np.asarray(Y), int(w))
