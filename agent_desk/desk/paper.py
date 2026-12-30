"""تسوية الأوامر الورقية بعد أن يصير سعرها معروفاً. لا أمر يُنفَّذ بسعر سابق لوقت كتابته."""
import datetime as dt
import math

from .core import NY, UTC, DeskError, cfg, close_at, day, open_at, sessions_between, shift
from .costs import fill
from .portfolio import Book


def rebuild(ledger, arm, market):
    """يعيد بناء الدفتر من السجل وحده."""
    start = next((r["data"]["date"] for r in ledger.of("start") if r["data"]["arm"] == arm), None)
    if start is None:
        return None
    b = Book.new(market, start)
    for r in ledger.of("event"):
        if r["data"]["arm"] == arm:
            b.apply(r["data"])
    return b


def execute(book, o, ref, date):
    """ينفذ أمراً واحداً بسعر مرجعي. الشراء يُقص إلى النقد المسوّى."""
    q = o["qty"]
    if o["side"] == "sell":
        q = min(q, book.pos.get(o["symbol"], {"qty": 0})["qty"])
    px, fee = fill(book.market, o["side"], q, ref) if q > 0 else (ref, 0)
    cash = book.settled(date)
    if o["side"] == "buy" and q * px + fee > cash:
        q = (cash - fee) / px * (0.999 if book.market != "us" else 1)
        q = math.floor(q) if book.market == "us" else q
        px, fee = fill(book.market, "buy", q, ref) if q > 0 else (px, 0)
    return {"kind": "fill", "side": o["side"], "symbol": o["symbol"], "qty": q, "price": px, "fee": fee, "date": str(date)} if q > 0 else None


def open_orders(ledger):
    done = {r["data"]["order"] for r in ledger.of("event", "cancel") if "order" in r["data"]}
    return [{**r["data"], "seq": r["seq"], "ts": r["ts"]} for r in ledger.of("order") if r["seq"] not in done]


def per_arm(ledger, arms, now, fn):
    """عطل ذراع لا يوقف غيره."""
    for arm in arms:
        try:
            fn(arm)
        except Exception as e:
            ledger.add("error", {"arm": arm, "session": str(now.astimezone(NY).date()), "why": f"تسوية: {type(e).__name__}: {e}"[:300]}, now)


def last_mark(ledger, arm):
    return next((r["data"] for r in reversed(ledger.of("mark")) if r["data"]["arm"] == arm), None)


def started(ledger, arm):
    return next((day(r["data"]["date"]) for r in ledger.of("start") if r["data"]["arm"] == arm), None)


def settled(ledger, arm, market, session, asof):
    """هل دفتر الذراع محدّث حتى أمس؟ القرار فوق دفتر ناقص يكرر الأوامر."""
    start, m = started(ledger, arm), last_mark(ledger, arm)
    if start is None or start >= session:
        return True
    if market == "crypto" and any(o["arm"] == arm and dt.datetime.fromisoformat(o["at"]) <= asof for o in open_orders(ledger)):
        return False
    return bool(m) and day(m["date"]) >= (shift(session, -1) if market == "us" else session - dt.timedelta(1))


def settle_us(ledger, view, arms, now):
    per_arm(ledger, arms, now, lambda arm: settle_arm(ledger, view, arm, now))


GONE = 5          # جلسات بلا سعر قبل إغلاق المركز بآخر سعر معروف


def settle_arm(ledger, view, arm, now):
    """يعالج كل جلسة مكتملة منذ آخر تقييم: توزيعات وتجزئة، ثم تنفيذ عند الافتتاح، ثم تقييم عند الإغلاق.

    كل جلسة تُكتب دفعة واحدة بعد توفر كل أسعارها، فإعادة التشغيل لا تكرر توزيعاً ولا تجزئة.
    """
    book = rebuild(ledger, arm, "us")
    if book is None:
        return
    m = last_mark(ledger, arm)
    known = dict((m or {}).get("px", {}))
    d = shift(day(m["date"]), 1) if m else started(ledger, arm)
    while close_at(d) <= now:
        latest, before, batch = close_at(shift(d, 1)) > now, shift(d, -1), []
        late = lambda sym: latest and (view.closes(sym, 1) or [[None]])[-1][0] == before     # السعر لم يُنشر بعد غالباً

        def add(ev):
            ev = {"arm": arm, **ev}
            book.apply(ev)
            batch.append(("event", ev))

        for s in list(book.pos):
            for kind, on, x in view.actions(s, before, d):
                if kind == "split":
                    add({"kind": kind, "symbol": s, "date": str(on), "ratio": x})
                    if s in known:
                        known[s] = [known[s][0] / x, known[s][1]]
                else:
                    x *= splits(view, s, on, view.asof.date())
                    add({"kind": kind, "symbol": s, "date": str(on), "amount": book.pos[s]["qty"] * x * (1 - cfg("costs")["us"]["dividend_withholding"])})
        todo = [o for o in open_orders(ledger) if o["arm"] == arm and day(o["session"]) == d]
        for o in sorted(todo, key=lambda o: o["side"] == "buy"):
            if dt.datetime.fromisoformat(o["ts"]) >= open_at(d):
                raise DeskError("أمر مكتوب بعد الافتتاح الذي ينفذ عليه")
            ref = view.open(o["symbol"], d)
            if not ref and late(o["symbol"]):
                return
            if ref:
                ref *= splits(view, o["symbol"], d, view.asof.date())
                o["qty"] *= splits(view, o["symbol"], before, d)
            ev = execute(book, o, ref, d) if ref else None
            if ev:
                add({**ev, "order": o["seq"]})
            else:
                batch.append(("cancel", {"arm": arm, "order": o["seq"], "symbol": o["symbol"], "why": "لا سعر افتتاح" if not ref else "لا نقد كافٍ"}))
        for s in list(book.pos):
            px = price_on(view, s, d) or known.get(s)
            if not px:
                raise DeskError(f"لا سعر لـ {s}")
            if day(px[1]) < d and late(s):
                return
            known[s] = [px[0], str(px[1])]
            if sessions_between(day(px[1]), d) >= GONE:
                add({"kind": "fill", "side": "sell", "symbol": s, "qty": book.pos[s]["qty"], "price": px[0], "fee": 0.0, "date": str(d), "gone": True})
                batch.append(("alert", {"arm": arm, "session": str(d), "why": f"{s} بلا سعر منذ {px[1]}، أُغلق بآخر سعر. راجعه"}))
        known = {s: known[s] for s in book.pos}
        batch.append(("mark", {"arm": arm, "date": str(d), "nav": round(book.nav({s: x[0] for s, x in known.items()}), 6), "cash": round(book.total_cash, 6), "px": known}))
        ledger.add_all(batch, now)
        d = shift(d, 1)


def price_on(view, sym, d):
    """(إغلاق الجلسة d بمستوى سعر ذلك اليوم، تاريخه الفعلي) أو None."""
    rows = [x for x in view.closes(sym) if x[0] <= d]
    return (rows[-1][3] * splits(view, sym, d, view.asof.date()), str(rows[-1][0])) if rows else None


def splits(view, sym, after, until):
    out = 1.0
    for kind, _, x in view.actions(sym, after, until):
        if kind == "split":
            out *= x
    return out


def settle_crypto(ledger, view, arms, now):
    per_arm(ledger, arms, now, lambda arm: settle_coin(ledger, view, arm, now))


def settle_coin(ledger, view, arm, now):
    book = rebuild(ledger, arm, "crypto")
    if book is None:
        return
    m, closes = last_mark(ledger, arm), dict(view.btc())
    d = day(m["date"]) + dt.timedelta(1) if m else started(ledger, arm)

    def run_orders(until):
        """ينفذ ما حان وقته. False إن بقي أمر حان وقته ولم يُعرف سعره."""
        for o in open_orders(ledger):
            at = dt.datetime.fromisoformat(o["at"]) if o["arm"] == arm else None
            if at is None or at > until or at > now:
                continue
            if dt.datetime.fromisoformat(o["ts"]) > at:
                raise DeskError("أمر مكتوب بعد وقت تنفيذه")
            ref = view.btc_hour_open(at)
            if not ref and now - at <= dt.timedelta(days=1):
                return False
            ev = execute(book, o, ref, at.date()) if ref else None
            if ev:
                ev |= {"arm": arm, "order": o["seq"]}
                book.apply(ev)
                ledger.add("event", ev, now)
            else:
                ledger.add("cancel", {"arm": arm, "order": o["seq"], "symbol": o["symbol"], "why": "لا سعر" if not ref else "لا نقد كافٍ"}, now)
        return True

    while (end := dt.datetime.combine(d + dt.timedelta(1), dt.time(), UTC)) <= now and d in closes:
        if not run_orders(end):
            return
        ledger.add("mark", {"arm": arm, "date": str(d), "nav": round(book.nav({"BTC": closes[d]}), 6), "cash": round(book.total_cash, 6)}, now)
        d += dt.timedelta(1)
    run_orders(now)
