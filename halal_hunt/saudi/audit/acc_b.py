"""Accounts of b1/b2 on (1) the frozen file's own scores, (2) the audit's own scores; label bug; other seeds."""
from feats_b import *
import pickle
D = load(); U = univ(D); own = pickle.load(open(TMP + '/own_b.pkl', 'rb'))
sys.path[:0] = ['/home/user/My-owns/halal_hunt/saudi']
import lib, candidates_b as cb, model
P = lib.load_panel(); f = TMP + '/frozen_b.pkl'
if not os.path.exists(f): G = cb.forecast(P); pickle.dump(dict(score=G.score, state=G.state), open(f, 'wb'))
G = pickle.load(open(f, 'rb')); Q = pickle.load(open(TMP.replace('auditS', 'design_b') + '/F.pkl', 'rb')); print('frozen file rerun against the designer\'s saved scores: largest difference', np.nanmax(np.abs(G['score'] - Q.score)), 'state equal', np.array_equal(G['state'], Q.state), ' own state against theirs', np.nanmax(np.abs(own['state'] - G['state'])[D.i0:]))
y = model.target(P, 5); y0 = outcome(D, 5); m = U & np.isfinite(y) & (np.abs(y - y0) > 1e-9); late = ~np.isfinite(D.last[0]); print('label bug: rows with a wrong outcome (h=5)', int(m.sum()), 'of', int((U & np.isfinite(y)).sum()), 'mean missing %.4f' % (y0 - y)[m].mean(), 'codes hit', len(set(np.nonzero(m)[1])), 'all of them absent on the first panel day:', bool(late[np.nonzero(m)[1]].all()), 'universe rows of such codes %.2f' % (U[:, late].sum() / U.sum()))
o = np.isfinite(G['score']) & np.isfinite(own['score']); print('correlation own/frozen score %.4f' % np.corrcoef(G['score'][o], own['score'][o])[0, 1])
def show(nm, s, st):
    for r, kw in (('b1', {}), ('b2', dict(state=st))):
        q, x = rule_b(D, s, **kw); R = account(D, q, x, 5); print(nm, r, 'all/2010-16/2017-20 (joined)', np.round(split(D, R), 4), 'fresh money each part %.4f %.4f' % (rate(account(D, q, x, 5, end=D.i17).eq), rate(account(D, q, x, 5, start=D.i17).eq)), 'avg %.4f dd %.1f trades %d double %.4f no best 10 %.4f worst fill %.4f' % (avg(R.eq), dd(R.eq), len(R.tr), rate(account(D, q, x, 5, cost=.004).eq), nobest(R), rate(account(D, q, x, 5, buypx=np.fmax(D.open, D.vwap), sellpx=np.fmin(D.open, D.vwap)).eq)), years(R), flush=True)
if __name__ == '__main__':
    show('frozen scores, own account', G['score'], G['state']); show('own scores, own account', own['score'], own['state'])
    for r in ('b1_ml_buffer', 'b2_ml_buffer_market'): S = cb.CANDIDATES[r].signal(P, NS(**G)); q, x = rule_b(D, G['score'], **({} if r[1] == '1' else dict(state=G['state']))); print(r, 'signals of the frozen file equal the audit version: score', np.array_equal(np.nan_to_num(S[0][D.i0:], nan=-9), np.nan_to_num(q[D.i0:], nan=-9)), 'exit', int((S[1] != x)[D.i0:].sum()), 'rows differ')
