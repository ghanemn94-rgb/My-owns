"""الدورة اليومية.

python -m desk.run_daily us|crypto|rotation     تشغيل فعلي
python -m desk.run_daily us --dry               بلا كتابة دائمة (سجل مؤقت)
python -m desk.run_daily us --asof 2026-12-22   إعادة ليوم ماضٍ في سجل مؤقت
"""
import argparse
import datetime as dt
import json
import pathlib
import shutil
import sys
import tempfile

from . import freeze, halal, orders, paper, readers, rules
from .arms import AI, CRYPTO, US, Ctx
from .arms import engine, rotation
from .arms.market import eligible, monthly_due
from .core import NY, PRIVATE, ROOT, UTC, DeskError, cfg, close_at, day, open_at, sessions_between, sha, shift
from .data import news
from .data.market import LiveMarket, View
from .ledger import Ledger, lock
from .portfolio import Book, plan


def home():
    """مجلد السجل. عند تحويل المستودع إلى خاص ينتقل السجل القديم معه، فلا تبدأ سلسلة ثانية بصمت."""
    old, new = PRIVATE / "ledger", ROOT / "ledger"
    if not cfg("rules")["privacy"]["repo_private"]:
        return old
    new.mkdir(parents=True, exist_ok=True)
    for f in sorted(old.iterdir()) if old.exists() else []:
        if (new / f.name).exists():
            raise DeskError(f"سجلان بنفس الاسم: {f} و{new / f.name}")
        shutil.move(f, new / f.name)
    return new


def last_targets(ledger, arm):
    return next((r["data"] for r in reversed(ledger.of("decision")) if r["data"]["arm"] == arm and "targets" in r["data"]), None)


def decided(ledger, arm, session):
    return any(r["data"]["arm"] == arm and r["data"]["session"] == str(session) for r in ledger.of("decision"))


def why(e):
    return f"{type(e).__name__}: {e}"[:300]


def build(d, ctx, market, arm, known):
    """يحوّل القرار إلى أوامر. d = None: لا تغيير على آخر أوزان. skip: احتفاظ بالمراكز فقط. البيع الإلزامي يعمل في كل الحالات."""
    book, view, table, session = ctx.book, ctx.view, ctx.table, ctx.session
    if market == "crypto":
        px = {"BTC": view.btc(1)[0][1]}
        if "orders" in (d or {}):
            return d["orders"], px
        rules.check_targets(d["targets"])
        return plan(book, d["targets"], px, session, False, False), px
    hold = d is not None and "skip" in d
    aim = {} if hold else (d or ctx.last)["targets"]
    rules.check_targets(aim)
    px = {s: view.last(s) or (known.get(s) or [None])[0] for s in {*book.pos, *aim}}
    nav = book.nav(px)
    now_w = {s: p["qty"] * px[s] / nav for s, p in book.pos.items()}
    aim = now_w if hold else aim
    want = {}
    for s, w in aim.items():
        blocked = halal.why_not(s, table, session) or not view.fresh(s)
        if s in book.pos and not halal.must_exit(s, table):
            want[s] = min(w, now_w[s]) if blocked else w          # لا زيادة على مركز لا يجوز شراؤه الآن
        elif not blocked:
            want[s] = w
    first = d or {}
    tail = d is None and ctx.last.get("rebalance") and sessions_between(day(ctx.last["session"]), session) <= 3
    return plan(book, want, px, session, first.get("rebalance", False), True, first.get("band"), topup=bool(tail)), px


def decide(ledger, view, arm, fn, market, session, clock, table, forecasts, limit=None):
    """قرار ذراع واحد، يُكتب دفعة واحدة. أي خطأ يوقف هذا الذراع فقط ويُسجَّل. يعيد False إن فات الوقت."""
    if decided(ledger, arm, session):
        return True
    try:
        book = paper.rebuild(ledger, arm, market)
        fresh = book is None
        if not paper.settled(ledger, arm, market, session, view.asof):
            ledger.add("alert", {"arm": arm, "session": str(session), "why": "أسعار أمس لم تكتمل، لا قرار حتى تُسوّى"}, clock())
            return True
        book = book or Book.new(market, session)
        history = {"earnings": [x for r in ledger.of("forecast") if r["data"]["kind"] == "earnings" for x in r["data"]["rows"]]}
        ctx = Ctx(view, book, session, table, last_targets(ledger, arm), forecasts, history)
        known, d, bad = (paper.last_mark(ledger, arm) or {}).get("px", {}), None, None
        try:
            d = fn(ctx)
            todo, px = build(d, ctx, market, arm, known)
            rules.check_orders(todo, book, px, session, table)
        except Exception as e:
            bad = e
            px = {s: view.last(s) or known[s][0] for s in book.pos} if market == "us" else {}
            todo = [{"side": "sell", "symbol": s, "qty": p["qty"]} for s, p in book.pos.items() if market == "us" and halal.must_exit(s, table)]
        rows, base = [], {"arm": arm, "session": str(session)}
        if bad:
            rows.append(("error", {**base, "why": why(bad)}))
            if todo:
                rows.append(("decision", {**base, "note": "خطأ، والخروج الإلزامي فقط"}))
        else:
            if fresh and "skip" not in (d or {}):
                rows.append(("start", {"arm": arm, "date": str(session)}))
            if d is None or "skip" in d:
                rows.append(("decision", {**base, "note": (d or {}).get("skip", "بلا تغيير")}))
            else:
                rows.append(("decision", {k: v for k, v in d.items() if k not in ("orders", "band")} | base))
        t = clock()
        if limit and t >= limit:
            return False
        extra = {}
        if market == "crypto":
            at = dt.datetime.combine(session, dt.time(cfg("arms")["C1"]["exec_hour_utc"]), UTC)
            while at <= t:
                at += dt.timedelta(hours=1)
            extra = {"at": at.isoformat()}
        rows += [("order", {**o, **base, "ref": px[o["symbol"]], **extra}) for o in todo]
        ledger.add_all(rows, t)
    except Exception as e:
        ledger.add("error", {"arm": arm, "session": str(session), "why": why(e)}, clock())
    return True


def gather(ledger, view, session, now, table, source, clock, call=None):
    """قراءة الأخبار وكتابة التوقعات. يعيد التوقعات حسب النوع، وNone لنوع فشلت أغلب قراءاته."""
    c, out, src = cfg("readers"), {}, source.__name__
    measured = sorted(table)                         # الحلال وغيره للقياس، والشراء للحلال فقط
    start, end = news.window(session)
    stop = min(end, now)
    done = [r["data"] for r in ledger.of("forecast")]
    # الإعلانات تُقرأ من حيث توقف آخر تشغيل ناجح، فلا يضيع يوم فائت ولا يُقرأ إعلان مرتين
    prev = next((dt.datetime.fromisoformat(d["until"]) for d in reversed(done) if d["kind"] == "earnings" and not d["void"] and d["session"] != str(session)), None)
    e0 = max(prev, news.window(shift(session, -5))[1]) if prev else news.window(shift(session, -1))[1]
    items = source(min(e0, start), stop, measured, True)
    late = lambda: clock() >= open_at(session) - dt.timedelta(minutes=c["call"]["stop_before_open"])

    def run(kind, packs):
        old = next((d for d in done if d["kind"] == kind and d["session"] == str(session)), None)
        if old:
            return None if old["void"] else old["rows"]
        tier = c["news" if kind == "blind" else kind]["main_tier"]
        good, bad = readers.read(kind, packs, tier, call, late) if packs else ([], [])
        for r in good:                               # الحالة الشرعية وقت التوقع، فلا يعيد جدول لاحق كتابة الماضي
            r["halal"] = not halal.why_not(r["symbol"], table, session)
        void = len(bad) * 2 > len(packs)
        rows = [("forecast", {"kind": kind, "tier": tier, "session": str(session), "source": src, "version": readers.version(kind, src), "until": stop.isoformat(), "void": void, "rows": good, "failed": bad})]
        if void:
            rows.append(("error", {"arm": f"قارئ {kind}", "session": str(session), "why": f"فشلت {len(bad)} من {len(packs)}: {bad[0]['failed']}"}))
        ledger.add_all(rows, clock())
        return None if void else good

    packs = news.packets(items, measured, start, stop, c["news"]["max_chars"])
    if len(packs) > c["news"]["max_packets"]:        # الاختيار بالختم لا بالحجم، فلا ينحاز
        packs = sorted(packs, key=lambda p: sha(f"{session}{p['symbol']}"))[: c["news"]["max_packets"]]
    out["news"] = run("news", packs)
    n = max(c["news"]["twin_min"], round(len(packs) * c["news"]["twin_share"]))
    run("blind", [{"symbol": p["symbol"], "text": f"Ticker: {p['symbol']}\nDate: {session}"} for p in sorted(packs, key=lambda p: sha(f"twin{session}{p['symbol']}"))[:n]])
    quarter = news.packets(items, measured, e0, stop, c["earnings"]["max_chars"], news.EARNINGS)
    out["earnings"] = run("earnings", quarter)

    best = lambda kind, low: sorted((r for r in out[kind] or [] if r["score"] > low and r["halal"]), key=lambda r: -r["score"])[: c["critic"]["top"]]
    ask, text = {}, {"news": {p["symbol"]: p["text"] for p in packs}, "earnings": {p["symbol"]: p["text"] for p in quarter}}
    for kind, low in (("news", 0), ("earnings", 0.99)):
        for r in best(kind, low):
            if r["symbol"] in text[kind]:
                ask.setdefault(r["symbol"], f"{text[kind][r['symbol']]}\n\nFirst analyst: direction {r['direction']}, {r['reason']}")
    out["critic"] = run("critic", [{"symbol": s, "text": t} for s, t in ask.items()])

    def monthly():
        ctx = Ctx(view, None, session, table, last_targets(ledger, "U2"))
        if not monthly_due(ctx):
            return None
        pool = [s for _, s in eligible(ctx)[: cfg("arms")["U2"]["pool"]]]
        a = now - dt.timedelta(c["monthly"]["days"])
        return run("monthly", news.packets(source(a, now, pool, False), pool, a, now, c["monthly"]["max_chars"]))

    def manager():
        ctx = Ctx(view, None, session, table, last_targets(ledger, "U5"))
        if ctx.last and day(ctx.last["session"]).isocalendar()[:2] == session.isocalendar()[:2]:
            return None
        lines = ["Symbol, return 12-1 months, today's headline"]
        heads = {p["symbol"]: p["text"].split("\n\n")[1].split("\n")[0][:160] for p in packs if "\n\n" in p["text"]}
        lines += [f"{s}, {m:+.0%}, {heads.get(s, '-')}" for m, s in eligible(ctx)[: c["manager"]["rows"]]]
        got = run("manager", [{"symbol": "PORTFOLIO", "text": "\n".join(lines)}])
        return got[0]["positions"] if got else None

    for kind, arm, fn in (("monthly", "U2", monthly), ("manager", "U5", manager)):     # عطل أحدهما لا يضيّع أخبار اليوم
        try:
            out[kind] = fn()
        except Exception as e:
            ledger.add("error", {"arm": arm, "session": str(session), "why": f"قراءة: {why(e)}"}, clock())

    who = lambda d: ({r["model"] for r in d["rows"]}, d["version"])
    two = [d for d in (r["data"] for r in ledger.of("forecast")) if d["kind"] == "news" and d["rows"]][-2:]
    if len(two) == 2 and two[1]["session"] == str(session) and who(two[0]) != who(two[1]):
        ledger.add("alert", {"arm": "readers", "session": str(session), "why": "تغيّر النموذج أو القالب أو المصدر، فيبدأ عدّاد مهارة جديد"}, clock())
    return out


def note_gaps(ledger, days, now):
    """يسجل كل يوم فات بلا تشغيل، فلا يختفي من حساب الانتظام."""
    seen = {r["data"]["session"] for r in ledger.of("decision", "missed", "alert")}
    if seen and (new := [str(d) for d in days if str(d) not in seen and str(d) > min(seen)]):
        ledger.add_all([("missed", {"session": d, "why": "لم يعمل التشغيل"}) for d in new], now)


def run_us(ledger, market, now, table, source=None, call=None, clock=None, preview=False):
    """يسوّي في أي وقت، ولا يقرر إلا في يوم تداول بين 3 ساعات و5 دقائق قبل الافتتاح. preview للتجربة فقط."""
    clock, view, five = clock or (lambda: now), View(market, now), dt.timedelta(minutes=5)
    paper.settle_us(ledger, view, US, now)
    session = shift(now.astimezone(NY).date(), 0)
    if preview and now >= open_at(session) - five:
        session = shift(session, 1)
    near = open_at(session) - now <= dt.timedelta(hours=3)
    if not preview and not (near and now < open_at(session) - five):
        return session
    note_gaps(ledger, [shift(session, -k) for k in range(20, 0, -1)], now)
    todo = [a for a in US if not decided(ledger, a, session) and (a not in AI or source or paper.started(ledger, a))]
    limit, forecasts = open_at(session) - dt.timedelta(minutes=2), {}

    def turn(arms):
        for arm in arms:
            if not decide(ledger, view, arm, US[arm], "us", session, clock, table, forecasts, limit):
                ledger.add("missed", {"session": str(session), "why": f"انتهى الوقت قبل قرار {arm}"}, clock())
                break

    turn([a for a in todo if a not in AI])              # من لا يحتاج القارئ لا ينتظره
    if source and table and near and any(a in AI for a in todo):
        try:
            forecasts = gather(ledger, view, session, now, table, source, clock, call)
        except Exception as e:
            ledger.add("error", {"arm": "readers", "session": str(session), "why": why(e)}, clock())
    turn([a for a in todo if a in AI])
    return session


def run_crypto(ledger, market, now, clock=None):
    clock, view, today = clock or (lambda: now), View(market, now), now.date()
    paper.settle_crypto(ledger, view, CRYPTO, now)
    if all(decided(ledger, a, today) for a in CRYPTO):
        return today
    note_gaps(ledger, [today - dt.timedelta(k) for k in range(30, 0, -1)], now)
    try:
        last = view.btc(1)
        if not last or last[0][0] != today - dt.timedelta(1):
            raise DeskError("إغلاق أمس غير متاح")
        gap, ok = view.btc_agrees()
        if not ok:
            raise DeskError(f"المصدران مختلفان ({gap if gap is None else format(gap, '.2%')})")
    except DeskError as e:
        ledger.add("alert", {"session": str(today), "why": f"{e}، الحالة كما هي"}, clock())
        return today
    for arm, fn in CRYPTO.items():
        decide(ledger, view, arm, fn, "crypto", today, clock, {}, {})
    return today


def run_rotation(ledger, market, now, table, clock=None):
    """قرار واحد لكل أسبوع مكتمل، والخروج الإلزامي في كل تشغيل."""
    clock, view = clock or (lambda: now), View(market, now)
    signal = rotation.last_signal(now.astimezone(NY))
    for s in rotation.skipped(ledger, signal):
        ledger.add("missed", {"arm": "R1", "session": s, "why": "أسبوع بلا تشغيل، بقي الوزن السابق"}, clock())
    try:
        if not any(r["data"]["session"] == str(signal) and "exit" not in r["data"] for r in ledger.of("decision")):
            gap, ok = view.btc_agrees()
            if not ok:
                raise DeskError(f"مصدرا البيتكوين مختلفان ({gap if gap is None else format(gap, '.2%')})")
            d = rotation.decide(view, signal, table)
            t = clock()
            if t >= close_at(day(d["effective"])):
                raise DeskError("فات وقت السريان")
            ledger.add("decision", d, t)
    except Exception as e:
        ledger.add("error", {"arm": "R1", "session": str(signal), "why": why(e)}, clock())
    t = clock()                                         # قراءة واحدة للوقت، فلا يُكتب خروج بعد وقت سريانه
    out = rotation.forced_exits(ledger, t.astimezone(NY), table)
    if out:
        ledger.add_all([("decision", d) for d in out], t)
    return signal


def run_engine(ledger, market, now, table, clock=None):
    """قرار واحد كل يوم UTC لكل نسخة من المحرّك، بإشارة إغلاق أمس."""
    clock, view, session = clock or (lambda: now), View(market, now), now.astimezone(UTC).date() - dt.timedelta(1)
    for s in engine.skipped(ledger, session):
        ledger.add("missed", {"arm": "M", "session": s, "why": "يوم بلا تشغيل، بقي الوزن السابق"}, clock())
    for arm in engine.ARMS:
        if engine.done(ledger, arm, session):
            continue
        d, odd = None, []
        try:
            d, odd = engine.decide(ledger, view, arm, session, table)
        except Exception as e:                       # بلا أسعار عملات: تبقى الأوزان بلا شراء، والخروج الإلزامي يعمل
            d, odd = engine.held(ledger, arm, session, table), [why(e)]
        t, rows = clock(), [("error", {"arm": arm, "session": str(session), "why": x}) for x in odd]
        if t.astimezone(UTC).date() != session + dt.timedelta(1):
            d, rows = None, rows + [("error", {"arm": arm, "session": str(session), "why": "انتهى اليوم قبل القرار"})]
        if d:
            rows.insert(0, ("decision", d | {"effective": engine.effective(t).isoformat()}))
        ledger.add_all(rows, t)
    return session


def main(argv=None):
    with lock(home()):
        return run(argv)


def run(argv):
    p = argparse.ArgumentParser()
    p.add_argument("desk", choices=["us", "crypto", "rotation", "engine"])
    p.add_argument("--dry", action="store_true")
    p.add_argument("--asof")
    p.add_argument("--no-readers", action="store_true")
    p.add_argument("--scheduled", action="store_true", help="من المهمة المجدولة: يرفض العمل بلا مستودع خاص أو بسجل فارغ")
    p.add_argument("--refreeze", help="سبب تعديل ملف مجمّد")
    a = p.parse_args(argv)
    now, temp = dt.datetime.now(UTC), a.dry or a.asof
    if a.asof:
        d = day(a.asof)
        now = dt.datetime.combine(d, dt.time(8, 5), NY).astimezone(UTC) if a.desk not in ("crypto", "engine") else dt.datetime.combine(d, dt.time(3, 30), UTC)
    folder = pathlib.Path(tempfile.mkdtemp(prefix="desk-")) if temp else home()
    ledger = Ledger(a.desk, folder).audit()
    if a.scheduled and not (cfg("rules")["privacy"]["repo_private"] and ledger.rows):
        raise DeskError("المهمة المجدولة تحتاج مستودعاً خاصاً وسجلاً بدأ فعلاً. توقفت بدل أن أبدأ سجلاً ثانياً")
    freeze.check(ledger, now, a.refreeze)
    age = (now.date() - day(ledger.rows[0]["ts"])).days if ledger.rows else 0          # التقييم يبدأ من أول سطر، فالأسعار تصل إليه
    market, begun = LiveMarket(days=max(560, age + 60)), len(ledger.rows)
    clock = (lambda: now) if a.asof else (lambda: dt.datetime.now(UTC))
    if a.desk == "crypto":
        session = run_crypto(ledger, market, now, clock)
    else:
        try:
            table = halal.load()
        except DeskError as e:                       # بلا جدول: تسوية وتقييم فقط، ولا شراء
            table = {}
            ledger.add("error", {"arm": "halal", "session": str(shift(now.astimezone(NY).date(), 0)), "why": str(e)}, now)
        solo = {"rotation": run_rotation, "engine": run_engine}.get(a.desk)
        name = None if solo or a.no_readers or a.asof else news.provider()
        session = solo(ledger, market, now, table, clock) if solo else run_us(ledger, market, now, table, news.PROVIDERS[name] if name else None, None, clock, preview=bool(a.dry))
    ledger.verify()
    stamp = None if temp else ledger.stamp()
    if not temp:
        ledger.folder.joinpath("stamps", f"{a.desk}.log").open("a", encoding="utf-8").write(json.dumps(stamp or {"failed": now.isoformat()}, ensure_ascii=False) + "\n")
    text = orders.engine_sheet(ledger, View(market, max(now, clock())), session, table, stamp, begun) if a.desk == "engine" else orders.sheet(ledger, a.desk, session, stamp, begun)
    out = folder / "sheets" if temp or not cfg("rules")["privacy"]["repo_private"] else ROOT / "reports"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{a.desk}-{session}.md").write_text(text, encoding="utf-8")
    print(text)
    print(f"\n[{'تجربة' if temp else 'سجل'}: {ledger.path}]")
    return 1 if any(r["seq"] >= begun if a.desk in ("rotation", "engine") else r["data"]["session"] == str(session) for r in ledger.of("error")) else 0


if __name__ == "__main__":
    sys.exit(main())
