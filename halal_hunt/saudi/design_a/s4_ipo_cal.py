"""New listings by age, calendar (Ramadan, Eid, month end, weekday), low-priced and small companies, sector waves."""
from feats import *
import warnings; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); S = Study(P, U); T, C = U.shape; r = cc(P); c = P.close_ff
print('=== new listings (halal, equities), age in sessions, first trade inside the design period')
new = np.array([(P.age[:, j] == 1).any() and P.i0 <= np.flatnonzero(P.traded[:, j])[0] for j in range(C)]) & P.halal & ~P.fund
print('new listings', new.sum(), 'by year', pd.Series([P.dates[np.flatnonzero(P.traded[:, j])[0]].astype(str)[:4] for j in np.flatnonzero(new)]).value_counts().sort_index().to_dict())
S.U = P.tradable & new[None, :]; S.head()
G = tr_open(P)
for a in (1, 2, 3, 4, 5, 8, 10, 15, 20, 30, 40, 60, 90, 120, 250): S.row(P.age == a, f'close of session {a}')
S.row((P.age <= 5), 'age 1-5'); S.row((P.age <= 20), 'age 1-20'); S.row((P.age > 20) & (P.age <= 60), 'age 21-60'); S.row((P.age > 60) & (P.age <= 120), 'age 61-120'); S.row((P.age > 120) & (P.age <= 250), 'age 121-250')
first = np.full(C, np.nan)
for j in np.flatnonzero(new): t0 = np.flatnonzero(P.traded[:, j])[0]; first[j] = P.close[t0, j]
rel = c / first[None, :] - 1; hi = pd.DataFrame(P.high).cummax().values; dd = c / hi - 1
for a in ((3, 20), (20, 60), (60, 250)):
    A = (P.age > a[0]) & (P.age <= a[1]); 
    S.row(A & (c >= lag(pd.DataFrame(c).cummax().values)), f'age {a}: new high since listing'); S.row(A & (c <= lag(pd.DataFrame(c).cummin().values)), f'age {a}: new low since listing')
    S.row(A & (dd < -.3), f'age {a}: 30%+ below peak')
S.U = U
print('=== calendar'); d = pd.DatetimeIndex(P.dates); M = {h: np.nanmean(np.where(U, S.F[h], np.nan), 1) for h in (1,)}[1]     # EW return open t+1 -> open t+2: belongs to session t+1
q = np.full(T, np.nan); q[1:] = M[:-1]                                                                                       # q[s] = return of holding from the open of session s to the next open
ram = {2009: ('2009-08-22', '2009-09-19'), 2010: ('2010-08-11', '2010-09-09'), 2011: ('2011-08-01', '2011-08-29'), 2012: ('2012-07-20', '2012-08-18'), 2013: ('2013-07-10', '2013-08-07'), 2014: ('2014-06-28', '2014-07-27'), 2015: ('2015-06-18', '2015-07-16'),
       2016: ('2016-06-06', '2016-07-05'), 2017: ('2017-05-27', '2017-06-24'), 2018: ('2018-05-16', '2018-06-14'), 2019: ('2019-05-06', '2019-06-03'), 2020: ('2020-04-24', '2020-05-23')}
def say(m, n):
    o = [f'{n:34s}']
    for a, b in S.per:
        x = q[a:b][m[a:b]]; x = x[np.isfinite(x)]; o.append(f'n={len(x):4d} {100 * x.mean():6.3f}% a session (t {x.mean() / x.std() * np.sqrt(len(x)):4.1f})')
    print('  '.join(o))
R = np.zeros(T, bool); pre = np.zeros(T, bool); post = np.zeros(T, bool); early = np.zeros(T, bool); late = np.zeros(T, bool)
for y, (a, b) in ram.items():
    i, j = np.searchsorted(P.dates, np.datetime64(a)), np.searchsorted(P.dates, np.datetime64(b), 'right'); R[i:j] = 1; pre[max(0, i - 10):i] = 1; post[j:j + 10] = 1; early[i:i + 10] = 1; late[j - 7:j] = 1
    if y >= 2010: print(y, 'Ramadan', round(100 * (np.nanprod(1 + q[i:j]) - 1), 1), ' 10 before', round(100 * (np.nanprod(1 + q[max(0, i - 10):i]) - 1), 1), ' 10 after', round(100 * (np.nanprod(1 + q[j:j + 10]) - 1), 1), end=' ; ')
print(); say(R, 'Ramadan'); say(~R, 'not Ramadan'); say(pre, '10 sessions before Ramadan'); say(early, 'first 10 of Ramadan'); say(late, 'last 7 of Ramadan'); say(post, '10 sessions after Eid al-Fitr')
gap = np.r_[(P.dates[1:] - P.dates[:-1]).astype(int), 0]; hol = gap >= 6
for k in range(-5, 6): m = np.zeros(T, bool); z = np.flatnonzero(hol) + (k if k < 1 else k); z = z[(z >= 0) & (z < T)]; m[z] = 1; say(m, f'long closure (6+ days), session {k:+d}' )
mo = d.month.values; tdm = np.zeros(T, int); 
for i in range(1, T): tdm[i] = tdm[i - 1] + 1 if mo[i] == mo[i - 1] else 1
rem = np.zeros(T, int)
for i in range(T - 2, -1, -1): rem[i] = rem[i + 1] + 1 if mo[i] == mo[i + 1] else 1
for k in (1, 2, 3, 4, 5): say(tdm == k, f'session {k} of the month')
for k in (5, 4, 3, 2, 1): say(rem == k, f'session {k} from month end')
say((tdm <= 4) | (rem <= 1), 'last 1 + first 4'); 
for w in range(7): 
    if (d.weekday == w).any(): say(d.weekday.values == w, 'weekday ' + 'Mon Tue Wed Thu Fri Sat Sun'.split()[w])
for k in range(1, 13): say(mo == k, f'month {k}')
