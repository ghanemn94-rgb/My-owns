"""R1: التنقّل الأسبوعي بين البيتكوين وSPUS والذهب.

القرار أوزان تُختم في سجل مستقل قبل سريانها بخمس جلسات، لأن المال ينتقل بين منصتين. القيمة تُحسب من القرارات المختومة وحدها.
"""
import bisect
import datetime as dt

from .. import halal
from ..core import DeskError, cfg, close_at, day, shift

COIN = "BTC"


def last_signal(now):
    """آخر جلسة في آخر أسبوع اكتمل."""
    d = shift(now.date() + dt.timedelta(1), -1)
    while close_at(d) > now or shift(d, 1).isocalendar()[:2] == d.isocalendar()[:2]:
        d = shift(d, -1)
    return d


def skipped(ledger, signal):
    """أسابيع بعد أول قرار مرّت بلا قرار ولا خطأ مسجَّل."""
    seen = {r["data"]["session"] for r in ledger.of("decision", "error", "missed") if "exit" not in r["data"]}
    d, out = min((day(r["data"]["session"]) for r in ledger.of("decision") if "exit" not in r["data"]), default=signal), []
    while (d := shift(d, 1)) < signal:
        if shift(d, 1).isocalendar()[:2] != d.isocalendar()[:2] and str(d) not in seen:
            out.append(str(d))
    return out


def carry(closes):
    """سعر الجلسة. يوم إغلاق استثنائي ليس في التقويم يأخذ آخر سعر قبله، وسعر لم يُنشر بعد يبقى None."""
    days = sorted(closes)

    def at(d):
        i = bisect.bisect_right(days, d)
        return closes[days[i - 1]] if i and d <= days[-1] else None
    return at


def prices(view, signal, n, funds):
    """{رمز: آخر n إغلاق حتى signal}. البيتكوين بسعره وقت إغلاق السوق الأمريكي، لا إغلاق 00:00 UTC الذي يأتي بعده."""
    funds = {s: {d: c for d, c, *_ in view.closes(s)} for s in funds}
    days, d = [], signal
    for _ in range(n):
        days.append(d)
        d = shift(d, -1)
    days.reverse()
    coin = view.btc_at_close(days)
    out = {COIN: [coin.get(d) for d in days]}
    for s, c in funds.items():
        if not c or max(c) < signal:
            raise DeskError(f"إغلاق {signal} لم يُنشر بعد لـ {s}")
        c = carry(c)
        out[s] = [c(d) for d in days]
    short = [s for s, x in out.items() if None in x]
    if short:
        raise DeskError(f"تاريخ الأسعار ناقص لـ {short}")
    return out


def weights(px):
    """متوسط كل الصيغ: كل صيغة تعطي حصتها للأقوى فوق متوسطه وبعائد موجب، وإلا كاش."""
    a = cfg("arms")["R1"]
    forms = [(b, g) for b in a["lookbacks"] for g in a["gates"]]
    out = {}
    for b, g in forms:
        ok = [(c[-1] / c[-1 - b] - 1, s) for s, c in px.items() if c[-1] > sum(c[-g:]) / g and c[-1] > c[-1 - b]]
        if ok:
            s = max(ok)[1]
            out[s] = out.get(s, 0) + 1
    return {s: round(n / len(forms), 6) for s, n in sorted(out.items())}


def plan_of(ledger):
    """{تاريخ السريان: الأوزان}. السطر الأحدث لنفس التاريخ يغلب."""
    out = {}
    for r in ledger.of("decision"):
        if dt.datetime.fromisoformat(r["ts"]) >= close_at(day(r["data"]["effective"])):
            raise DeskError("قرار مكتوب بعد وقت سريانه")
        out[day(r["data"]["effective"])] = r["data"]["weights"]
    return dict(sorted(out.items()))


def decide(view, signal, table):
    a = cfg("arms")["R1"]
    banned = [s for s in a["funds"] if halal.must_exit(s, table)]
    for s in a["funds"]:
        if s not in banned and (no := halal.why_not(s, table, view.asof.date())):
            raise DeskError(f"{s}: {no}")                        # جدول قديم أو مفقود: لا قرار جديد
    if no := halal.why_not(COIN, table, signal, "crypto"):
        raise DeskError(f"{COIN}: {no}")
    px = prices(view, signal, max(*a["gates"], max(a["lookbacks"]) + 1), [s for s in a["funds"] if s not in banned])
    return {"arm": "R1", "session": str(signal), "effective": str(shift(signal, a["delay_sessions"])), "weights": weights(px)}


def forced_exits(ledger, now, table):
    """صندوق فقد تصنيفه يخرج من الوزن الحالي عند أول إغلاق قادم، ومن كل وزن ينتظر سريانه."""
    todo, soon = plan_of(ledger), shift(now.date() - dt.timedelta(1), 1)
    while close_at(soon) <= now:
        soon = shift(soon, 1)
    live = [d for d in todo if d < soon]
    todo = {soon: todo[live[-1]]} | {d: w for d, w in todo.items() if d >= soon} if live else todo
    out = []
    for d, w in todo.items():
        bad = [s for s in w if s != COIN and halal.must_exit(s, table)]
        if bad:
            out.append({"arm": "R1", "session": str(soon), "effective": str(d), "weights": {s: x for s, x in w.items() if s not in bad}, "exit": bad})
    return out


def nav_series(ledger, view):
    """[(None, 1)] ثم (جلسة، قيمة). التداول فقط عند تغيّر الأوزان المستهدفة، وبينها تتحرك الأوزان مع السعر."""
    todo = plan_of(ledger)
    if not todo:
        return []
    c, wh = cfg("arms")["R1"]["cost_per_side"], cfg("costs")["us"]["dividend_withholding"]
    d, end = next(iter(todo)), view.last_session()
    if d > end:
        return []
    funds = {s: carry({x[0]: x[3] for x in view.closes(s)}) for s in cfg("arms")["R1"]["funds"]}
    days, x = [], d
    while x <= end:
        days.append(x)
        x = shift(x, 1)
    coin = view.btc_at_close(days)
    cash, held, aim, prev, out = 1.0, {}, {}, {}, [(None, 1.0)]
    for d in days:
        now = {COIN: coin.get(d)} | {s: p(d) for s, p in funds.items()}
        need = {*held, *todo.get(d, {})}
        if any(now[s] is None for s in need):
            break                                                # سعر لم يُنشر: السلسلة تقف قبله
        for s in held:
            paid = 0.0 if s == COIN else sum(a for k, on, a in view.actions(s, prev["day"], d) if k == "dividend") * (1 - wh)
            held[s] *= (now[s] + paid) / prev[s]
        if d in todo and todo[d] != aim:
            aim = todo[d]
            nav = cash + sum(held.values())
            turn = sum(abs(aim.get(s, 0) * nav - held.get(s, 0)) for s in {*aim, *held})
            nav -= turn * c
            held = {s: w * nav for s, w in aim.items()}
            cash = nav - sum(held.values())
        prev = now | {"day": d}
        out.append((d, cash + sum(held.values())))
    return out
