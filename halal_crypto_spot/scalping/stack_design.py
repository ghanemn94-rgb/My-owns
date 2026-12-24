"""Stack on 2018-2020 only: capital sits in BTC while BTC > SMA50 (yesterday's close, else cash) and one slot (1/K) is sold to cash for each coin on
alert (5-min range above x at the previous close, kept for 15 min). Bids are placed one minute after the alert, from that cash. BTC switching pays full cost."""
import sys; sys.argv = sys.argv[:1]
from panic import *
from data1m import ROOT


def leg(a):
    q, coins, x, cost, delay, thru, d, tp, h, K, acct, brk, keep = a; nm, O, H, L, C, V, R, SG, SC, HI, tick = quarter_arrays(q, coins, 0); rg = SC["range5"]; T = len(O)
    hot = np.nan_to_num(rg) > x; al = pd.DataFrame(hot).rolling(keep, min_periods=1).max().to_numpy() > 0; need = np.minimum(al.sum(1), K).astype(float); sh = lambda z: np.vstack([np.full((delay, z.shape[1]), np.nan), z[:-delay]]) if delay else z
    S = sh(np.where(al, np.nan_to_num(rg), np.nan)); tr = np.zeros((60000, 7)); eq, m = sim(O, H, L, C, V, sh(R["mean15"]), SG, S, HI, tick, d, 0., tp, 0., h, K, cost, cost, thru, brk, acct, 0., tr); tr = tr[:m]
    busy = np.zeros(T + 1)                                                       # slots tied up in open positions
    for z in tr: busy[int(z[0])] += 1; busy[int(z[1])] -= 1
    use = np.minimum(np.maximum(np.r_[0, need[:-1]], np.cumsum(busy)[:T]), K); btc = pd.Series(load("BTC", q)[:, 3]).ffill().bfill().to_numpy(); e = np.r_[1., eq[1439::1440]]; e[-1] = eq[-1]
    return q, e[1:] / e[:-1] - 1, use, btc, len(tr)


def stack(parts, days, K, cost, on):
    """Adds the BTC leg: weight on[t] * (1 - use/K), minute returns, cost on every change of weight."""
    out = []
    for q, liq, use, btc, _ in parts:
        dix = pd.date_range(q, periods=len(use) // 1440); o = np.repeat(on.reindex(dix).fillna(0).to_numpy(), 1440); w = o * (1 - use / K); rb = np.r_[0, btc[1:] / btc[:-1] - 1]; g = np.r_[0, w[:-1]] * rb; c = np.abs(np.diff(np.r_[w[0], w])) * cost
        out.append(pd.Series((g - c).reshape(-1, 1440).sum(1) + liq, dix))
    return pd.concat(out)[days[0]:days[-1]]


def trend(): b = pd.read_parquet(ROOT / "data" / "panel_1d.parquet")["BTC|close"].dropna(); b.index = pd.to_datetime(b.index); return (b > b.rolling(50).mean()).astype(float).shift(1)


if __name__ == "__main__":
    U = json.load(open(HERE / "universe_liq.json")); QS = [q for q in U if q < "2021"]; days = pd.date_range("2018-04-01", "2020-12-31"); on = trend(); on = on[:"2020-12-31"]
    with ProcessPoolExecutor(4) as ex:
        for cost in (.002, .001, .0003):
            for x in (0., .02, .03, .04, .06):
                P = list(ex.map(leg, [(q, U[q], x, cost, 1 if x else 0, .0005, .05, .67, 240, 3, ACCT, .4, 15) for q in QS])); r = pd.concat([pd.Series(p[1], pd.date_range(p[0], periods=len(p[1]))) for p in P]); s = stack(P, days, 3, cost, on); tb = stack([(p[0], p[1] * 0, p[2] * 0, p[3], 0) for p in P], days, 3, cost, on)
                u = np.concatenate([p[2] for p in P]); f = lambda r: f"{geo(r):6.3f} ({geo(r['2018']):6.3f} {geo(r['2019']):6.3f} {geo(r['2020']):6.3f}) dd{dd(r):4.0f}"
                print(f"cost {cost:.2%} alert>{x:.0%} | liquidity {f(r)} | BTC trend {f(tb)} | STACK {f(s)} | cash {u.mean() / 3:.0%} switches/day {np.abs(np.diff(u)).sum() / len(r):.1f} fills/day {sum(p[4] for p in P) / len(r):.2f}")
