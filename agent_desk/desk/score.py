"""القياس: مهارة التوقع (IC)، أذرع الصدفة، وعوائد الشهور."""
import bisect
import math
import random
import statistics as st

from .core import cfg, day
from .costs import round_trip_bps


def ranks(x):
    s = sorted(x)
    return [(bisect.bisect_left(s, v) + bisect.bisect_right(s, v) - 1) / 2 for v in x]


def spearman(a, b):
    a, b = ranks(a), ranks(b)
    ma, mb = st.fmean(a), st.fmean(b)
    va, vb = sum((x - ma) ** 2 for x in a), sum((x - mb) ** 2 for x in b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb) if va and vb else None


def nw_t(x, lag=3):
    """t للمتوسط مع تصحيح الارتباط الذاتي (Newey-West)."""
    n = len(x)
    if n < 5:
        return 0.0
    m = st.fmean(x)
    e = [v - m for v in x]
    s = sum(v * v for v in e) / n
    for k in range(1, min(lag, n - 1) + 1):
        s += 2 * (1 - k / (lag + 1)) * sum(e[i] * e[i - k] for i in range(k, n)) / n
    return m / math.sqrt(s / n) if s > 0 else 0.0


def held_return(view, sym, a, b):
    """العائد من افتتاح a إلى افتتاح b مع التوزيعات والتجزئة. None إن لم يكتمل."""
    p, q = view.open(sym, a), view.open(sym, b)
    if not p or not q:
        return None
    # أسعار المصدر معدّلة أصلاً لكل تجزئة سبقت asof، والتوزيعات مثلها
    div = sum(x for k, _, x in view.actions(sym, a, b) if k == "dividend")
    return (q + div) / p - 1


def ic_days(sessions, ret, halal_only=False, min_names=None):
    """sessions: {جلسة: [توقعات]}. ret(symbol, session). الحلال بحالته وقت التوقع، لا اليوم. يعيد [(جلسة، IC)]."""
    n0, out = min_names or cfg("arms")["U3"]["min_names_for_ic"], []
    for s, rows in sorted(sessions.items()):
        if halal_only:
            rows = [r for r in rows if r["halal"]]
        pair = [(r["score"], x) for r in rows if (x := ret(r["symbol"], s)) is not None]
        if len(pair) >= n0:
            ic = spearman(*zip(*pair))
            if ic is not None:
                out.append((s, ic))
    return out


def summary(pairs):
    x = [v for _, v in pairs]
    return {"days": len(x), "ic": round(st.fmean(x), 4) if x else None, "t": round(nw_t(x), 2)}


def top_book(sessions, ret, n=None, ticket=None, books=None):
    """متوسط أفضل n حلال كل يوم بعد التكلفة، مقابل اختيارات عشوائية من نفس اليوم."""
    n, books = n or cfg("arms")["U3"]["n"], books or cfg("arms")["null"]["books"]
    ticket = ticket or cfg("rules")["book"]["start_usd"] / n
    cost, days, null = round_trip_bps(ticket, 100.0) / 1e4, [], [[] for _ in range(books)]
    for s, rows in sorted(sessions.items()):
        ok = [(r["score"], x) for r in rows if r["halal"] and (x := ret(r["symbol"], s)) is not None]
        pick = [x for v, x in sorted(ok, reverse=True, key=lambda z: z[0]) if v > 0][:n]
        if not pick:
            continue
        days.append(st.fmean(pick) - cost)
        rnd = random.Random(f"{cfg('arms')['seed']}|{s}")
        for b in null:
            b.append(st.fmean(rnd.sample([x for _, x in ok], len(pick))) - cost)
    if not days:
        return {"days": 0}
    total, sims = sum(days), sorted(sum(b) for b in null)
    best = sorted(days)[:-5] if len(days) > 5 else []
    return {"days": len(days), "mean_bps": round(st.fmean(days) * 1e4, 1), "t": round(nw_t(days), 2), "pct_vs_random": round(bisect.bisect_left(sims, total) / len(sims), 3),
            "without_best5_bps": round(st.fmean(best) * 1e4, 1) if best else None, "cost_bps": round(cost * 1e4, 1)}


def paired(text, blind, ret):
    """فرق IC اليومي بين القارئ وقارئ بلا نص على نفس الأسهم."""
    same = {s: [r for r in rows if r["symbol"] in {b["symbol"] for b in blind.get(s, [])}] for s, rows in text.items()}
    a, b = dict(ic_days(same, ret)), dict(ic_days(blind, ret))
    return summary([(s, a[s] - b[s]) for s in sorted(a.keys() & b.keys())])


def months_below_random(sessions, ret):
    """عدد الشهور المتتالية حتى آخر شهر التي كان فيها الذراع تحت وسيط الصدفة."""
    by, n = {}, 0
    for s, rows in sessions.items():
        by.setdefault((s.year, s.month), {})[s] = rows
    for k in sorted(by, reverse=True):
        if len(by[k]) < 10:                             # شهر ناقص لا يُحكم عليه
            continue
        x = top_book(by[k], ret, books=200)
        if not x["days"] or x["pct_vs_random"] >= 0.5:
            break
        n += 1
    return n


def leaders_vs_random(decisions, view, until):
    """U1 مقابل 1000 سلة عشوائية بنفس العدد من نفس المؤهلين. العوائد قبل التكلفة للطرفين."""
    runs = [d for d in decisions if "targets" in d and d.get("pool")]
    mine, null = 1.0, [1.0] * cfg("arms")["null"]["books"]
    for i, d in enumerate(runs):
        a, b = day(d["session"]), day(runs[i + 1]["session"]) if i + 1 < len(runs) else until
        if a >= b:
            continue
        r = {s: x for s in d["pool"] if (x := held_return(view, s, a, b)) is not None}
        got = [r[s] for s in d["targets"] if s in r]
        if not got:
            continue
        mine *= 1 + st.fmean(got)
        rnd = random.Random(f"{cfg('arms')['seed']}|U1|{a}")
        names = sorted(r)
        for k in range(len(null)):
            null[k] *= 1 + st.fmean(r[s] for s in rnd.sample(names, len(got)))
    s = sorted(null)
    return {"mine": round(mine - 1, 4), "median": round(st.median(s) - 1, 4), "pct": round(bisect.bisect_left(s, mine) / len(s), 3)}


# ---- الشهور
def nav_series(ledger, arm):
    start = next((day(r["data"]["date"]) for r in ledger.of("start") if r["data"]["arm"] == arm), None)
    marks = [(day(r["data"]["date"]), r["data"]["nav"]) for r in ledger.of("mark") if r["data"]["arm"] == arm]
    return ([(None, float(cfg("rules")["book"]["start_usd"]))] + marks) if start and marks else []


def months(series):
    """{(سنة، شهر): عائد} من سلسلة قيم."""
    out, base, prev = {}, series[0][1] if series else None, None
    for d, v in series[1:]:
        if prev and (d.year, d.month) != (prev[0].year, prev[0].month):
            base = prev[1]
        out[d.year, d.month] = v / base - 1
        prev = (d, v)
    return out


def mix(crypto, us, w, lock=None, cost=0.0012):
    """خليط يُعاد وزنه أول كل شهر. lock: خروج كامل عند بلوغ العائد هذا الحد حتى نهاية الشهر."""
    if not crypto or not us:
        return []
    days = sorted({d for d, _ in crypto[1:]} | {d for d, _ in us[1:]})
    days = [d for d in days if d >= max(crypto[1][0], us[1][0])]
    a, b = dict(crypto[1:]), dict(us[1:])
    before = lambda s: next((v for d, v in reversed(s[1:]) if d < days[0]), s[0][1])
    ca, cb = before(crypto), before(us)
    out, nav, month, base = [(None, 1.0)], 1.0, None, None
    for d in days:
        if (d.year, d.month) != month:
            month, base, off = (d.year, d.month), (nav, ca, cb), False
        ca, cb = a.get(d, ca), b.get(d, cb)
        if not off:
            r = w * (ca / base[1] - 1) + (1 - w) * (cb / base[2] - 1)
            if lock and r >= lock:
                r, off = r - cost, True
            nav = base[0] * (1 + r)
        out.append((d, nav))
    return out


def month_stats(m, partial=False):
    """partial: أول شهر بدأ من منتصفه، فيدخل في الإجمالي فقط."""
    x = list(m.values())
    full = x[1:] if partial else x
    return {"n": len(full), "ge5": sum(v >= 0.05 for v in full), "mean": st.fmean(full) if full else None, "worst": min(full, default=None), "total": math.prod(1 + v for v in x) - 1}
