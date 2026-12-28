"""Best trades of the two designs, checked against the official file; dependence on single episodes; limits on what panic rebounds give."""
from common import *
import candidates_a as K, warnings; warnings.filterwarnings('ignore')
P = load_panel(); U = universe(P); pd.set_option('display.width', 200)
O = pd.read_pickle(ROOT + '/tadawul_official.pkl'); print(type(O), getattr(O, 'columns', None) if hasattr(O, 'columns') else list(O)[:5])
for k in K.CANDIDATES:
    R = K.run(P, k); t = R['trades'].copy(); t['name'] = [P.names[P.pos[c]] for c in t.code]; t['raw_in'] = [P.raw_close[a - 1, P.pos[c]] for a, c in zip(t.entry_row, t.code)]; t['raw_out'] = [P.raw_close[min(a, len(P.dates) - 1) - 1, P.pos[c]] for a, c in zip(t.exit_row, t.code)]; t['gain_pct_of_account'] = 100 * (t.got - t.paid) / R['equity'][np.maximum(t.entry_row - P.i0 - 1, 0)]
    print(k); print(t.sort_values('gain_pct_of_account').tail(14)[['code', 'name', 'entry', 'exit', 'ret', 'raw_in', 'raw_out', 'gain_pct_of_account', 'why']].round(2).to_string())
    e = pd.Series(R['equity'], index=pd.DatetimeIndex(R['dates'])); g = np.log(e).diff(); n = len(g) - 1; mo = g.resample('ME').sum().sort_values(ascending=False); print('per session without the best 3 / 6 / 12 months:', [round(100 * (np.exp((g.sum() - mo.iloc[:q].sum()) / (n - 21 * q)) - 1), 3) for q in (3, 6, 12)]); print(mo.head(8).round(3).to_dict()); q = g[(g.index < '2020-03-08') | (g.index > '2020-12-31')]; print('until 2020-03-07: ', round(100 * (np.exp(q.mean()) - 1), 4))
    y = [K.run(P, k, start=int(np.searchsorted(P.dates, np.datetime64(f'{a}-03-01' if a == 2010 else f'{a}-01-01'))), end=int(np.searchsorted(P.dates, np.datetime64(f'{a + 1}-01-01'))))['equity'] for a in range(2010, 2021)]; print('account reset to 187,500 SAR each year, % a session:', round(100 * (np.exp(sum(np.log(z[-1] / z[0]) for z in y) / sum(len(z) - 1 for z in y)) - 1), 4))
