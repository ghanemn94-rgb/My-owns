"""M1 المحرّك المزدوج: البيتكوين والإيثريوم وقت صعودهما، وإلا الأقوى بين SPUS والذهب والبيتكوين بقاعدة R1. M0 نفسه بالبيتكوين وحده.

القرار وزن مستهدف يُختم قبل ساعة تنفيذه. القيمة تُحسب من القرارات المختومة وحدها، على منصتين بينهما تحويل يأخذ أياماً.
"""
import datetime as dt

from .. import halal
from ..core import NY, UTC, DeskError, cfg, day, is_session, open_at
from . import rotation

ARMS = ("M1", "M0")
DAY, HOUR = dt.timedelta(1), dt.timedelta(hours=1)
midnight = lambda d: dt.datetime.combine(d, dt.time(), UTC)


def channel(closes, n):
    """[مستوى الوقف أو None] لكل يوم. دخول عند أعلى إغلاق في n يوماً، والوقف منتصف القناة ولا ينزل، والخروج بإغلاق تحته."""
    out, stop = [None] * min(n - 1, len(closes)), None
    for i in range(n - 1, len(closes)):
        w = closes[i - n + 1:i + 1]
        top, mid = max(w), (max(w) + min(w)) / 2
        if stop is None:
            stop = mid if closes[i] >= top else None
        else:
            stop = max(stop, mid)
            stop = None if closes[i] < stop else stop
        out.append(stop)
    return out


def scores(closes):
    """عدد القنوات المفتوحة لكل يوم."""
    return [sum(s is not None for s in row) for row in zip(*(channel(closes, n) for n in cfg("arms")["engine"]["windows"]))]


def share(open_):
    """{عملة: قنواتها} -> أوزان مجموعها 1، أو {} إن لم تُفتح أي قناة."""
    total = sum(open_.values())
    return {c: round(n / total, 6) for c, n in open_.items() if n} if total else {}


def last_of(ledger, arm):
    return next((r["data"] for r in reversed(ledger.of("decision")) if r["data"]["arm"] == arm), None)


def done(ledger, arm, session):
    """هل خُتم قرار كامل لهذا اليوم؟ القرار الناقص يُعاد في تشغيل لاحق من نفس اليوم."""
    return any(r["data"]["arm"] == arm and r["data"]["session"] == str(session) and not r["data"].get("hold") for r in ledger.of("decision"))


def held(ledger, arm, session, table):
    """آخر أوزان بلا أي شراء، ومعها الخروج الإلزامي من صندوق فقد تصنيفه."""
    was = last_of(ledger, arm)
    if was:
        keep = {s: w for s, w in was["weights"].items() if s not in cfg("arms")["R1"]["funds"] or not halal.must_exit(s, table)}
        return {"arm": arm, "session": str(session), "open": was["open"], "leg": was["leg"], "weights": keep, "hold": True}


def decide(ledger, view, arm, session, table):
    """(القرار، التنبيهات). لا خلاف بين مصدرين ولا خلل في الصناديق يمنع الخروج من العملات، لكنه يمنع الشراء الجديد."""
    e, was, open_, closes, odd = cfg("arms")["engine"], last_of(ledger, arm) or {}, {}, {}, []
    if was.get("leg") == "stopped" or drawdown(nav_or_empty(ledger, view, arm))[1] <= -e["stop_drawdown"]:
        return {"arm": arm, "session": str(session), "open": {}, "leg": "stopped", "weights": {}}, [f"شرط الإيقاف تحقق: هبط {e['stop_drawdown']:.0%} من قمته، والذراع كاش نهائياً"]
    for c in cfg("arms")[arm]["coins"]:
        if no := halal.why_not(c, table, session, "crypto_paper"):
            raise DeskError(f"{c}: {no}")
        rows = view.coin(c)
        if len(rows) < max(e["windows"]) or rows[-1][0] != session:
            raise DeskError(f"إغلاق {session} غير متاح لـ {c}")
        open_[c], closes[c] = scores([p for _, p in rows])[-1], rows[-1][1]
        try:
            gap, ok = view.coin_agrees(c)
            text = "بلا سعر" if gap is None else format(gap, ".2%")
        except DeskError as x:
            ok, text = False, str(x)
        if not ok:
            odd.append(f"مصدرا {c} لا يتطابقان ({text})، فلا زيادة فيه اليوم")
            open_[c] = min(open_[c], was.get("open", {}).get(c, 0) if was.get("leg") == "coins" else 0)
    out = {"arm": arm, "session": str(session), "open": open_, "close": closes, "leg": "coins", "weights": share(open_)}
    if odd:
        out["hold"] = True
    if not out["weights"]:
        out["leg"] = "funds"
        try:
            if odd:
                raise DeskError("سعر البيتكوين غير مؤكد")
            r = rotation.decide(view, rotation.last_signal(view.asof.astimezone(NY)), table)
            out |= {"signal": r["session"], "weights": r["weights"]}
        except Exception as x:                                   # تبقى الصناديق السابقة بلا شراء إن كنا فيها، وإلا كاش
            odd.append(f"طرف الصناديق: {type(x).__name__}: {x}"[:300])
            out |= {"hold": True, "weights": held(ledger, arm, session, table)["weights"] if was.get("leg") == "funds" else {}}
    return out, odd


def effective(t):
    """أول ساعة كاملة بعد الختم."""
    return t.astimezone(UTC).replace(minute=0, second=0, microsecond=0) + HOUR


def skipped(ledger, session):
    """أيام بعد أول قرار مرّت بلا أي تشغيل."""
    seen = {r["data"]["session"] for r in ledger.of("decision", "error", "missed") if r["data"].get("arm") in (*ARMS, "M")}
    d, out = min((day(r["data"]["session"]) for r in ledger.of("decision")), default=session), []
    while (d := d + DAY) < session:
        if str(d) not in seen:
            out.append(str(d))
    return out


def plan_of(ledger, arm):
    """{يوم التنفيذ: [(وقت الختم، ساعة التنفيذ، الأوزان، بلا شراء)]}"""
    out = {}
    for r in ledger.of("decision"):
        if r["data"]["arm"] == arm:
            ts, at = dt.datetime.fromisoformat(r["ts"]), dt.datetime.fromisoformat(r["data"]["effective"])
            if ts >= at:
                raise DeskError("قرار مكتوب بعد وقت سريانه")
            out.setdefault(at.date(), []).append((ts, at, r["data"]["weights"], r["data"].get("hold", False)))
    return out


class Wallet:
    """عملات على منصة، وصناديق عند وسيط، ونقد لكل طرف، ومال في الطريق بينهما لا يعمل حتى يصل."""

    def __init__(self, coins):
        self.coins, self.qty, self.cash, self.way = set(coins), {}, {"C": 1.0, "S": 0.0}, []
        self.e = cfg("arms")["engine"]

    def side(self, s):
        return "C" if s in self.coins else "S"

    def value(self, px, side=None):
        return sum(q * px[s] for s, q in self.qty.items() if side in (None, self.side(s)))

    def nav(self, px):
        return self.value(px) + sum(self.cash.values()) + sum(x for _, x, _ in self.way)

    def arrive(self, d):
        for w in [w for w in self.way if w[0] <= d]:
            self.way.remove(w)
            self.cash[w[2]] += w[1]

    def trade(self, side, aim, px, d, hold=False):
        """بيع ثم شراء في طرف واحد بأسعار px، ثم إرسال الفائض إلى الطرف الذي ينقصه مال. hold: بيع فقط."""
        nav, band, c = self.nav(px), self.e["band"], self.e["cost_per_side"]
        mine = {s: w for s, w in aim.items() if self.side(s) == side}
        for s in [s for s in self.qty if self.side(s) == side]:
            extra = self.qty[s] * px[s] - mine.get(s, 0) * nav
            if s not in mine or extra > band * nav:
                self.qty[s] -= extra / px[s]
                self.cash[side] += extra * (1 - c)
                if s not in mine:
                    del self.qty[s]
        if hold:
            return
        need = {s: max(0.0, w * nav - self.qty.get(s, 0) * px[s]) for s, w in mine.items()}
        total = sum(need.values())
        if total > band * nav and self.cash[side] > 0.001 * nav:
            part = min(1.0, self.cash[side] / total)
            for s, x in need.items():
                if x:
                    self.qty[s] = self.qty.get(s, 0) + x * part * (1 - c) / px[s]
            self.cash[side] -= total * part
        other = "S" if side == "C" else "C"
        lack = sum(w for s, w in aim.items() if self.side(s) == other) * nav - self.value(px, other) - self.cash[other] - sum(x for _, x, to in self.way if to == other)
        spare = self.cash[side] - max(0.0, sum(mine.values()) * nav - self.value(px, side))
        if lack > band * nav and spare > 0:
            x = min(lack, spare)
            self.cash[side] -= x
            self.way.append((d + DAY * (self.e["transfer_days"] + (self.e["settle_days"] if side == "S" else 0)), x, other))


def run_wallet(ledger, view, arm):
    """([(None, 1)] ثم (يوم UTC، قيمة)، المحفظة، آخر أسعار). لا تُنفَّذ صفقة إلا بقرار خُتم خلال 24 ساعة قبلها."""
    todo, coins, funds = plan_of(ledger, arm), cfg("arms")[arm]["coins"], cfg("arms")["R1"]["funds"]
    end = view.asof.date() - DAY
    if not todo or min(todo) > end:
        return [], None, {}
    d, wh = min(todo), cfg("costs")["us"]["dividend_withholding"]
    mark = {c: dict(view.coin(c)) for c in coins}
    hours = {c: view.coin_hours(c, midnight(d) - DAY) for c in coins}
    close = {s: {x[0]: x[3] for x in view.closes(s)} for s in funds}
    bag, out = Wallet(coins), [(None, 1.0)]
    if any(not x or min(x) > d for x in (*mark.values(), *close.values())):
        raise DeskError("تاريخ الأسعار لا يصل إلى أول قرار")
    px = {s: c[max(k)] for s, c in close.items() if (k := [x for x in c if x < d])}
    while d <= end:
        bag.arrive(d)
        plans = todo.get(d, [])
        for _, at, aim, hold in plans:
            slot = next((t for k in range(24) if (t := at + k * HOUR).date() == d and all(t in hours[c] for c in coins)), None)
            if slot:                                             # توقف المنصة: أول ساعة بعدها في نفس اليوم
                px |= {c: hours[c][slot] for c in coins}
                bag.trade("C", aim, px, d, hold)
        if is_session(d):
            for s in list(bag.qty):
                if s in funds:
                    bag.cash["S"] += sum(a for k, _, a in view.actions(s, d - DAY, d) if k == "dividend") * (1 - wh) * bag.qty[s]
            ready = [x for x in todo.get(d - DAY, []) + plans if open_at(d) - DAY < x[0] < open_at(d)]
            touch = {*bag.qty, *(ready[-1][2] if ready else {})}
            if any(s in touch and max(close[s]) < d for s in funds):
                break                                            # سعر لم يُنشر: السلسلة تقف قبله. يوم إغلاق استثنائي يأخذ آخر سعر
            first = {s: view.open(s, d) for s in funds} if ready else {}
            if ready and None not in first.values():
                t = open_at(d).astimezone(UTC).replace(minute=0)
                px |= first | {c: hours[c].get(t, px.get(c, mark[c].get(d - DAY))) for c in coins}
                if None not in px.values():
                    bag.trade("S", ready[-1][2], px, d, ready[-1][3])
            px |= {s: close[s][d] for s in funds if d in close[s]}
        if any(d not in mark[c] for c in coins):
            break
        px |= {c: mark[c][d] for c in coins}
        out.append((d, bag.nav(px)))
        d += DAY
    return out, bag, px


def nav_series(ledger, view, arm):
    return run_wallet(ledger, view, arm)[0]


def nav_or_empty(ledger, view, arm):
    """القيمة لفحص شرط الإيقاف. تعذر حسابها اليوم لا يوقف القرار."""
    try:
        return nav_series(ledger, view, arm)
    except Exception:
        return []


def drawdown(series):
    """(الهبوط الحالي من القمة، أعمق هبوط)."""
    top, now, worst = 0.0, 0.0, 0.0
    for _, v in series:
        top = max(top, v)
        now = v / top - 1
        worst = min(worst, now)
    return now, worst
