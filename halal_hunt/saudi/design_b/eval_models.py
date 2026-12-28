"""Rank correlation by year and accounts for every saved prediction. usage: eval_models.py preddir out.csv [names...]"""
from acct import *
from ic import daily_ic
import glob
D, out = sys.argv[1], sys.argv[2]; P = load_panel(); U = universe(P, 3e6); yr = pd.DatetimeIndex(P.dates).year.values; rows = []; icr = []
names = sys.argv[3:] or sorted(os.path.basename(f)[:-4] for f in glob.glob(D + '/*.npy'))
for nm in names:
    p = np.load(f'{D}/{nm}.npy').astype(float); h = int(nm.split('_')[2]); y = target(P, h); ic = daily_ic(p, y, U); q = np.isfinite(ic) & (np.arange(len(yr)) >= P.i0)
    icr.append(dict(m=nm, **{str(z): ic[q & (yr == z)].mean() for z in range(2010, 2021)}, A=ic[q & (yr < 2017)].mean(), B=ic[q & (yr >= 2017)].mean(), t=ic[q].mean() / ic[q].std() * np.sqrt(q.sum() / h)))
    for k in (1, 3, 5, 10):
        for hold in sorted({h, 2 * h}):
            rows.append(dict(m=nm, k=k, hold=hold, **line(P, p, k, hold)))
    pd.DataFrame(rows).to_csv(out, index=False); pd.DataFrame(icr).to_csv(out.replace('.csv', '_ic.csv'), index=False)
pd.set_option('display.width', 220); pd.set_option('display.max_rows', 500); print(pd.DataFrame(icr).round(3).to_string(index=False)); R = pd.DataFrame(rows); print(R.sort_values('all', ascending=False).round(3).head(30).to_string(index=False)); print('best at zero cost'); print(R.sort_values('all0', ascending=False).round(3).head(10).to_string(index=False))
