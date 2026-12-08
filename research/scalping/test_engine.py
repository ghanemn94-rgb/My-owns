"""Checks for engine.simulate: hand-made cases plus a randomized comparison against a
slow bar-by-bar reference implementation.   python test_engine.py"""
import numpy as np

from engine import net_returns, simulate


def reference(o, h, l, c, entry, stop, target, max_hold, exit_sig, last_bar, next_ok):
    """Straightforward bar-by-bar simulator with the same conventions."""
    n, out, i, cursor = len(c), [], 0, 0
    while i < n - 1:
        if not entry[i] or i < cursor:
            i += 1
            continue
        e = i + 1
        lb = min(e + max_hold - 1, n - 1)
        if last_bar is not None:
            lb = min(lb, last_bar[e])
        ep, sp, tp = o[e], stop[i], target[i]
        if lb < e or sp >= ep or tp <= ep:
            i += 1
            continue
        res = None
        for b in range(e, lb + 1):
            if b > e and exit_sig[b - 1]:      # signal on the previous bar -> sell at this open
                res = (b, o[b], 2); break
            if l[b] <= sp:                     # stop first inside a bar
                res = (b, min(sp, o[b]), 0); break
            if h[b] >= tp:
                res = (b, max(tp, o[b]), 1); break
        if res is None:
            res = (lb, c[lb], 3)
        out.append((i, e, res[0], ep, res[1], res[2]))
        cursor = res[0] if next_ok is None else max(res[0], next_ok[e])
        i += 1
    return out


def hand_made():
    o = np.full(8, 10.0); h = o + 0.5; l = o - 0.5; c = o.copy()
    e = np.zeros(8, bool); e[1] = True
    st = np.full(8, np.nan); st[1] = 9.6
    tg = np.full(8, np.nan); tg[1] = 10.4
    t = simulate(o, h, l, c, e, max_hold=3); assert (t["ent"][0], t["ext"][0], t["reason"][0]) == (2, 4, 3)
    t = simulate(o, h, l, c, e, stop=st, max_hold=3); assert (t["ext"][0], t["xpx"][0], t["reason"][0]) == (2, 9.6, 0)
    t = simulate(o, h, l, c, e, stop=st, target=tg, max_hold=3); assert t["reason"][0] == 0  # stop wins a tie
    t = simulate(o, h, l, c, e, target=tg, max_hold=3); assert (t["xpx"][0], t["reason"][0]) == (10.4, 1)
    x = np.zeros(8, bool); x[2] = True
    t = simulate(o, h, l, c, e, exit_sig=x, max_hold=5); assert (t["ext"][0], t["reason"][0]) == (3, 2)
    o2 = o.copy(); o2[3] = 9.0; l2 = l.copy(); l2[2] = 9.9; l2[3] = 8.8
    s2 = np.full(8, np.nan); s2[1] = 9.4
    t = simulate(o2, h, l2, c, e, stop=s2, max_hold=5); assert (t["ext"][0], t["xpx"][0]) == (3, 9.0)  # gap fills at open
    e3 = np.zeros(8, bool); e3[7] = True
    assert len(simulate(o, h, l, c, e3)["ent"]) == 0  # nothing to fill after the last bar
    t = simulate(o, h, l, c, e, target=tg, max_hold=3)
    assert abs(net_returns(t, 0.001)[0] - (10.4 * 0.999 / (10 * 1.001) - 1)) < 1e-12


def randomized(trials=300, seed=7):
    rng = np.random.default_rng(seed)
    for k in range(trials):
        n = int(rng.integers(50, 700))
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.002, n)))
        o = np.concatenate([[c[0]], c[:-1]]) * np.exp(rng.normal(0, 0.0005, n))
        h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.001, n)))
        l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.001, n)))
        entry = rng.random(n) < rng.choice([0.02, 0.1, 0.4])
        stop = np.where(rng.random(n) < 0.7, c * (1 - rng.uniform(0.0005, 0.01, n)), np.nan)
        target = np.where(rng.random(n) < 0.7, c * (1 + rng.uniform(0.0005, 0.01, n)), np.nan)
        exit_sig = rng.random(n) < rng.choice([0.0, 0.05, 0.3])
        max_hold = int(rng.choice([1, 3, 20, 300, 1000]))
        sess = int(rng.choice([0, 30, 97]))
        last_bar = next_ok = None
        if sess:
            start = np.arange(n) // sess * sess
            last_bar = np.minimum(start + sess - 2, n - 1)
            next_ok = start + sess if rng.random() < 0.5 else None
        a = simulate(o, h, l, c, entry, stop, target, max_hold, exit_sig, last_bar, next_ok, chunk=int(rng.choice([4, 64, 256])))
        b = reference(o, h, l, c, entry, stop, target, max_hold, exit_sig, last_bar, next_ok)
        got = list(zip(a["sig"], a["ent"], a["ext"], a["epx"], a["xpx"], a["reason"]))
        assert len(got) == len(b), (k, len(got), len(b))
        for x, y in zip(got, b):
            assert x[:3] == y[:3] and x[5] == y[5] and abs(x[3] - y[3]) < 1e-9 and abs(x[4] - y[4]) < 1e-9, (k, x, y)
    return trials


def mark_to_market(trials=200, seed=11):
    """daily_mtm against a plain loop: per-trade daily factors multiply back to the net trade
    return, days with no position are zero, and a hand-made three-day trade gives known numbers."""
    from engine import daily_mtm
    # hand-made: 3 days of 4 bars, buy at 100 on day 0, closes 110 / 99, sell at 121 on day 2
    bar_day = np.repeat(np.arange(3), 4)
    close = np.array([110.0, 99.0, 121.0])
    tr = dict(ent=np.array([1]), ext=np.array([10]), epx=np.array([100.0]), xpx=np.array([121.0]))
    d = daily_mtm(tr, 0.0, 0.0, close, bar_day, 3)
    assert np.allclose(d, [0.10, -0.10, 121.0 / 99.0 - 1.0]), d
    d = daily_mtm(tr, 0.01, 0.02, close, bar_day, 3)
    assert np.allclose(d, [110 / 101.0 - 1, -0.10, 121 * 0.98 / 99.0 - 1]), d
    assert abs(np.prod(1 + daily_mtm(tr, 0.01, 0.02, close, bar_day, 3)) - 121 * 0.98 / 101.0) < 1e-12
    rng = np.random.default_rng(seed)
    for k in range(trials):
        n_days, per = int(rng.integers(3, 40)), 24
        n = n_days * per
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
        bar_day = np.arange(n) // per
        close = c.reshape(n_days, per)[:, -1]
        cuts = np.sort(rng.choice(np.arange(1, n - 1), size=int(rng.integers(2, 12)) * 2, replace=False))
        ent, ext = cuts[0::2], cuts[1::2]
        tr = dict(ent=ent, ext=ext, epx=c[ent - 1], xpx=c[ext - 1] * np.exp(rng.normal(0, 0.002, len(ext))))
        ci, co = rng.uniform(0, 0.002, len(ent)), rng.uniform(0, 0.002, len(ent))
        got = daily_mtm(tr, ci, co, close, bar_day, n_days)
        want = np.ones(n_days)
        for j in range(len(ent)):
            basis, value = tr["epx"][j] * (1 + ci[j]), tr["epx"][j] * (1 + ci[j])
            for day in range(bar_day[ent[j]], bar_day[ext[j]] + 1):
                end = tr["xpx"][j] * (1 - co[j]) if day == bar_day[ext[j]] else close[day]
                want[day] *= end / value
                value = end
            assert abs(value / basis - (tr["xpx"][j] * (1 - co[j]) / basis)) < 1e-12
        assert np.allclose(got, want - 1.0, atol=1e-12), k
        net = tr["xpx"] * (1 - co) / (tr["epx"] * (1 + ci))
        assert abs(np.prod(1 + got) - np.prod(net)) < 1e-9, k
    return trials


def indicators():
    """RSI is neutral on a dead-flat tape; the day VWAP restarts each day and equals the typical
    price when a day's first bars print at one price."""
    from engine import Market, rsi
    c = np.concatenate([100 + np.cumsum(np.r_[1.0, -1.0, 2.0, -3.0, 1.0]), np.full(400, 100.0)])
    r = rsi(c, 2)
    assert abs(r[-1] - 50.0) < 1e-9 and 0.0 <= r.min() and r.max() <= 100.0, (r[-1], r.min(), r.max())
    up = rsi(np.arange(1.0, 60.0), 14)
    assert up[-1] > 99.0
    m = Market.__new__(Market)
    n_days = 3
    rng = np.random.default_rng(3)
    m.n, m.n_days = n_days * 1440, n_days
    m.c = 2000 + np.round(np.cumsum(rng.normal(0, 0.3, m.n)))
    m.c[1440:1450] = 1983.0
    m.o, m.h, m.l = m.c.copy(), m.c + 1.0, m.c - 1.0
    m.h[1440:1450] = m.l[1440:1450] = 1983.0
    m.v, m.tb = rng.uniform(0, 5, m.n) * 1e6, np.zeros(m.n)
    m.day, m.mod, m.dow = np.arange(m.n) // 1440, np.arange(m.n) % 1440, np.zeros(m.n, int)
    m._bars, m._memo = {}, {}
    vw = m.day_vwap(1)
    assert np.all(vw[1440:1450] == 1983.0), vw[1440:1450]
    tp = (m.h + m.l + m.c) / 3.0
    for day in range(n_days):
        s = slice(day * 1440, (day + 1) * 1440)
        assert np.allclose(vw[s], np.cumsum(tp[s] * m.v[s]) / np.cumsum(m.v[s]), rtol=1e-12)
    v5 = m.day_vwap(5)
    b = m.bars(5)
    tp5 = (b["h"] + b["l"] + b["c"]) / 3.0
    assert np.allclose(v5[288:576], np.cumsum(tp5[288:576] * b["v"][288:576]) / np.cumsum(b["v"][288:576]), rtol=1e-12)


def stock_sessions():
    """A session left out of the simulation (an early close) is still "yesterday" for the next
    one, and a signal whose stop is not defined yet is not a signal."""
    import strategies_stocks as ss
    rng = np.random.default_rng(5)
    D = 24
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.001, (D, ss.M)), axis=1) + np.cumsum(rng.normal(0, 0.01, D))[:, None])
    o = np.concatenate([c[:, :1] * (1 + rng.normal(0, 0.002, (D, 1))), c[:, :-1]], axis=1)
    d = dict(days=np.arange(D).astype(str), o=o, h=np.maximum(o, c) * 1.0005, l=np.minimum(o, c) * 0.9995, c=c,
             v=rng.uniform(1e3, 1e4, (D, ss.M)))
    keep = np.ones(D, bool)
    keep[[9, 17]] = False
    s = ss.Sym("X", d, keep, np.ones(D, bool))
    kept = np.flatnonzero(keep)
    dclose, dhigh, dlow = c[:, -1], d["h"].max(1), d["l"].min(1)
    assert s.D == D - 2 and np.array_equal(s.dclose, dclose[kept])
    assert np.allclose(s.pclose[1:], dclose[kept[1:] - 1]) and np.isnan(s.pclose[0])  # previous real session, kept or not
    assert np.allclose(s.gap[1:], o[kept[1:], 0] / dclose[kept[1:] - 1] - 1.0)
    assert np.allclose(s.phigh[1:], dhigh[kept[1:] - 1]) and np.allclose(s.plow[1:], dlow[kept[1:] - 1])
    tr = np.maximum(dhigh - dlow, np.maximum(np.abs(dhigh[1:] - dclose[:-1]), np.abs(dlow[1:] - dclose[:-1]))[np.r_[0, 0:D - 1]])
    for k in kept:
        want = tr[k - 14:k].mean() if k >= 15 else np.nan
        got = s.atr_d[np.searchsorted(kept, k)]
        assert (np.isnan(want) and np.isnan(got)) or abs(got - want) < 1e-12, (k, got, want)
    f5 = d["v"][:, :5].sum(1)
    assert np.allclose(s.rvol5[kept >= 14], (f5 / np.r_[np.full(14, np.nan), [f5[k - 14:k].mean() for k in range(14, D)]])[kept[kept >= 14]])
    assert np.allclose(s.prev_ret[kept >= 2], (dclose[1:-1] / dclose[:-2] - 1.0)[kept[kept >= 2] - 2])
    # a rule whose stop needs the daily ATR has no signal while the ATR is undefined
    cond = np.ones(s.D, bool)
    sp = s.spec(s.col(0, cond), stop5=(s.C5[:, 0] - 0.1 * s.atr_d)[:, None])
    days_with_signal = sp["entry"].reshape(s.D, ss.M).any(axis=1)
    assert np.array_equal(days_with_signal, ~np.isnan(s.atr_d)) and days_with_signal.any() and not days_with_signal.all()
    assert not np.isnan(sp["stop"][sp["entry"]]).any()


def daily_limit(trials=40):
    """risk_profile.crypto_limited against a minute-by-minute reference: with no limit it must
    equal engine.daily_mtm, with a limit it must sell at the open after the first breaching close,
    stay flat for the rest of that day, and leave every other trade untouched."""
    import types
    import risk_profile as rp
    from engine import daily_mtm
    rng = np.random.default_rng(11)
    for trial in range(trials):
        n_days = int(rng.integers(6, 15))
        n = n_days * 1440
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0015, n)))
        o = np.concatenate([[100.0], c[:-1]]) * (1 + rng.normal(0, 0.0003, n))
        m = types.SimpleNamespace(o=o, c=c, day=np.arange(n) // 1440, day_close=c.reshape(n_days, 1440)[:, -1], n_days=n_days)
        ent, ext, t = [], [], int(rng.integers(1, 200))
        while t < n - 3000:
            hold = int(rng.choice([0, 1, 30, 600, 2500]))
            ent.append(t); ext.append(t + hold)
            t += hold + int(rng.integers(1, 900))
        ent, ext = np.array(ent), np.array(ext)
        tr = dict(ent=ent, ext=ext, epx=o[ent], xpx=np.where(ext > ent, c[ext] * (1 + rng.normal(0, 0.001, len(ext))), c[ext]))
        cost, frac = rng.uniform(0, 0.002, len(ent)), rng.uniform(0.2, 1.0, len(ent))
        free, info = rp.crypto_limited(m, tr, cost, frac, limit=1e9)
        assert np.allclose(free, daily_mtm(tr, cost, cost, m.day_close, m.day, n_days, frac), atol=1e-13) and info["trades_cut_by_limit"] == 0
        lim = float(rng.choice([0.003, 0.01]))
        got, info = rp.crypto_limited(m, tr, cost, frac, limit=lim)
        fac, flat, cut, skip = np.ones(n_days), np.zeros(n_days, bool), 0, 0
        for k in range(len(ent)):
            e, x, f, ck = int(ent[k]), int(ext[k]), frac[k], cost[k]
            if flat[m.day[e]]:
                skip += 1
                continue
            ref, d, t = tr["epx"][k] * (1 + ck), int(m.day[e]), e
            base = fac[d]
            while True:
                if t == x:  # natural exit inside bar x
                    if m.day[x] != d:
                        d = int(m.day[x]); base = fac[d]
                    fac[d] = base * (1 + f * (tr["xpx"][k] * (1 - ck) / ref - 1))
                    flat[d] |= fac[d] - 1 <= -lim
                    break
                val = base * (1 + f * (c[t] / ref - 1))
                if val - 1 <= -lim:  # sold at the next open
                    px = o[t + 1] * (1 - ck)
                    if m.day[t + 1] == d:
                        fac[d] = base * (1 + f * (px / ref - 1))
                    else:
                        fac[d] = val
                        fac[d + 1] *= 1 + f * (px / c[t] - 1)
                    flat[d] = True
                    cut += 1
                    break
                if m.day[t + 1] != d:  # the day ends with the position open
                    fac[d] = val; ref = c[t]; d += 1; base = fac[d]
                t += 1
        assert np.allclose(got, fac - 1, atol=1e-13), trial
        assert (info["trades_cut_by_limit"], info["trades_skipped_by_limit"]) == (cut, skip), trial
    return trials


if __name__ == "__main__":
    hand_made()
    print("hand-made cases passed;", randomized(), "randomized comparisons against the reference simulator passed")
    print(mark_to_market(), "mark-to-market comparisons passed")
    indicators()
    print("indicator checks passed")
    stock_sessions()
    print("stock session checks passed")
    print(daily_limit(), "daily-loss-limit comparisons against a minute-by-minute reference passed")
