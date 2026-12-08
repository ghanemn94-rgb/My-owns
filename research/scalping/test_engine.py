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
    """risk_profile.crypto_book against a bar-by-bar state machine written without the simulator:
    at full size and without a limit it must equal engine.daily_mtm; with risk-based size and a
    limit it must hold the units bought, sell at the open after the first breaching close, stay
    out until the next day and then follow the rule again."""
    import types
    import risk_profile as rp
    from engine import daily_mtm, simulate
    rng = np.random.default_rng(11)
    events = 0
    for trial in range(trials):
        n_days = int(rng.integers(6, 15))
        n = n_days * 1440
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.0015, n)))
        o = np.concatenate([[100.0], c[:-1]]) * (1 + rng.normal(0, 0.0003, n))
        h, l = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.0004, n))), np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.0004, n)))
        ts = 1_700_000_000 // 86400 * 86400 + 60 * np.arange(n)
        m = types.SimpleNamespace(o=o, h=h, l=l, c=c, ts=ts, day=np.arange(n) // 1440, day_close=c.reshape(n_days, 1440)[:, -1], n_days=n_days)
        entry = rng.random(n) < 1 / 400
        has_stop = trial % 3 != 2
        stop = c * (1 - rng.uniform(0.002, 0.03, n)) if has_stop else None
        hold = int(rng.choice([30, 600, 2500]))
        fee, unit0 = float(rng.uniform(0, 0.002)), float(rng.uniform(0.005, 0.03))
        cfg = dict(fee=fee, slip=lambda t: np.zeros(len(t)))
        sp = dict(stop=stop, target=None, max_hold=hold, exit=None, last_bar=None, next_ok=None)
        tr = simulate(o, h, l, c, entry, stop, None, hold)
        free, info = rp.crypto_book(m, sp, entry, cfg)
        assert np.allclose(free, daily_mtm(tr, fee, fee, m.day_close, m.day, n_days), atol=1e-12) and len(info["reached_days"]) == 0
        risk, lim = float(rng.choice([0.0025, 0.005, 0.02])), float(rng.choice([0.002, 0.004, 0.01]))
        got, info = rp.crypto_book(m, sp, entry, cfg, risk, unit0, lim)
        # reference: one bar at a time
        E, cash, units = 1.0, 0.0, 0.0
        in_pos = forced = False
        pause, free_from, pending = -1, 0, None        # pause: last bar whose signal may not be taken
        eq, cut, reached = np.empty(n_days), [], set()
        day0 = 1.0
        for t in range(n):
            d = t // 1440
            if t % 1440 == 0 and d:
                day0 = eq[d - 1]
            if pending is not None:                    # the entry decided on the previous close is filled at this open
                f, level, last = pending
                cash, units, in_pos, pending = E * (1 - f), E * f / (o[t] * (1 + fee)), True, None
            if in_pos and forced:                      # limit breached on the previous close: sold at this open
                E, in_pos, forced, free_from = cash + units * o[t] * (1 - fee), False, False, t
                reached.add(dcut); cut.append(dcut); pause = max(pause, (dcut + 1) * 1440 - 2)
            if in_pos:
                px = min(level, o[t]) if level == level and l[t] <= level else (c[t] if t == last else None)
                if px is not None:                     # ordinary exit inside this bar
                    E, in_pos, free_from = cash + units * px * (1 - fee), False, t
                    if E / day0 - 1 <= -lim:
                        reached.add(d); pause = max(pause, (d + 1) * 1440 - 2)
                elif (cash + units * c[t]) / day0 - 1 <= -lim:
                    forced, dcut = True, d
            if t % 1440 == 1439:
                eq[d] = cash + units * c[t] if in_pos else E
            if not in_pos and t < n - 1 and entry[t] and t > pause and t >= free_from:
                ep, lb = o[t + 1], min(t + hold, n - 1)
                lvl = stop[t] if stop is not None else np.nan
                if lb >= t + 1 and not lvl >= ep:
                    unit = max(1 - lvl / c[t], 0.0) if stop is not None else unit0
                    pending = (min(1.0, risk / (unit + 2 * fee)), lvl, lb)
        assert np.allclose(got, eq / np.concatenate([[1.0], eq[:-1]]) - 1, atol=1e-12), trial
        assert sorted(cut) == list(info["cut_days"]) and sorted(reached) == list(info["reached_days"]), trial
        events += len(reached)
    assert events > 20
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
