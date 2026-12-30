"""هل يختار القارئ الأفضل بين البيتكوين وSPUS والذهب والكاش؟ اختبار مرة واحدة، والترتيب مفروض بالسجل:

python -m desk.replay.weekly archive     1) يبني حزم الأسابيع مما كان معروفاً وقتها
python -m desk.replay.weekly pilot       2) أسبوع واحد قبل الفترة، لقياس الاستهلاك ومعرفة القارئ
python -m desk.replay.weekly freeze      3) يختم القالب والحزم وطريقة الحكم
python -m desk.replay.weekly read        4) يقرأ ويختم التوقعات
python -m desk.replay.weekly open        5) يحسب النتيجة مرة واحدة
"""
import argparse
import datetime as dt
import functools
import json
import math
import os
import statistics as st

from .. import readers
from ..arms import rotation
from ..core import PRIVATE, UTC, DeskError, canonical, cfg, close_at, day, shift
from ..data.macro import Sources, packet, week_after
from ..data.market import LiveMarket, View
from ..freeze import current
from ..ledger import Ledger, lock
from .__main__ import digest, rows_of

START, END, PILOT = dt.date(2026, 7, 24), dt.date(2026, 12, 11), dt.date(2026, 7, 10)      # جلسات الإشارة. أول سريان 31 يوليو وآخر إغلاق 28 ديسمبر
NEED_HITS, MAX_USD = 11, 20.0
DIR = PRIVATE / "weekly"
FILES = ("config/arms", "config/costs", "config/readers", "desk/readers/__init__", "desk/readers/prompts/allocator", "desk/core", "desk/ledger", "desk/arms/rotation", "desk/data/market", "desk/data/macro", "desk/data/net", "desk/replay/")
packs = lambda: DIR / "packets.jsonl"
reads = lambda led: led.folder / "weekly-reads.jsonl"
rules_now = lambda: {f: h for f, h in current().items() if f.startswith(FILES)}
marks = lambda led: [d / f"weekly-opened-{START}-{END}" for d in (DIR, led.folder)]


def signals():
    d, out = START, []
    while d <= END:
        if shift(d, 1).isocalendar()[:2] != d.isocalendar()[:2]:
            out.append(d)
        d = shift(d, 1)
    return out


def periods():
    """[(إشارة، دخول، خروج)]. الخروج هو دخول الأسبوع التالي."""
    lag, s = cfg("arms")["R1"]["delay_sessions"], signals()
    go = [shift(d, lag) for d in s + [week_after(END)]]
    return list(zip(s, go, go[1:]))


def archive(led, market, src, events=True):
    """يُكتب الملف مرة واحدة كاملاً، فلا يبقى أرشيف نصفه بأحداث ونصفه بلا أحداث."""
    if led.of("weekly_freeze"):
        raise DeskError("الأرشيف مجمّد")
    out = []
    for d in [PILOT] + signals():
        out.append({"session": str(d), "events": events, "text": packet(View(market, close_at(d)), src, d, events)})
        print(d, len(out[-1]["text"]), flush=True)
    DIR.mkdir(parents=True, exist_ok=True)
    packs().write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")


def ask(rows, call=None):
    """يعيد (الناجح، الفاشل، التكلفة بأسعار القائمة)."""
    spent = []
    call = call or functools.partial(readers.call_model, effort=cfg("readers")["allocator"]["effort"], spent=spent)
    good, bad = readers.read("allocator", rows, "A", call)
    return good, bad, round(sum(spent), 4)


def named(call):
    if not call and not os.environ.get("DESK_TIER_A"):
        raise DeskError("حدّد القارئ صراحة في DESK_TIER_A. نموذج الجلسة قد يكون تدرّب على فترة الاختبار")


def pilot(led, call=None):
    named(call)
    if led.of("weekly_freeze"):
        raise DeskError("مجمّد من قبل")
    row = next((r for r in rows_of(packs()) if r["session"] == str(PILOT)), None)
    if not row:
        raise DeskError("لا أرشيف")
    n = cfg("readers")["allocator"]["reads_per_week"]
    good, bad, usd = ask([{"symbol": f"{PILOT}|{k}", "text": row["text"]} for k in range(n)], call)
    if len(good) < n or len({r["model"] for r in good}) != 1:
        raise DeskError(f"التجربة لم تكتمل: {bad[:1]}")
    whole = round(usd / n * n * len(signals()), 2)
    led.add("weekly_pilot", {"model": good[0]["model"], "usd": usd, "estimate_usd": whole, "p": [r["p"] for r in good]})
    return whole


def freeze(led, cutoff):
    if led.of("weekly_freeze") or any(m.exists() for m in marks(led)):
        raise DeskError("مجمّد أو مفتوح من قبل")
    if not led.of("weekly_pilot"):
        raise DeskError("يلزم pilot أولاً")
    p, rows = led.of("weekly_pilot")[-1]["data"], rows_of(packs())
    if [r["session"] for r in rows] != [str(d) for d in [PILOT] + signals()] or len({r["events"] for r in rows}) != 1:
        raise DeskError("الأرشيف ناقص")
    if day(cutoff) >= PILOT:
        raise DeskError(f"تاريخ تدريب القارئ {cutoff} ليس قبل {PILOT}، فقد يعرف النتائج")
    if p["estimate_usd"] > MAX_USD:
        raise DeskError(f"التقدير {p['estimate_usd']} دولار فوق {MAX_USD}. يلزم سؤال المالك")
    led.add("weekly_freeze", {"files": rules_now(), "packets": digest(packs()), "model": p["model"], "cutoff": str(day(cutoff)), "events": rows[0]["events"],
                              "weeks": [[str(x) for x in w] for w in periods()], "need_hits": NEED_HITS, "beat": "R1"})
    return led.stamp()


def store(led, text, type_, data):
    """الملف الجديد يُكتب جانباً، ثم سطر السجل، ثم يحل محل القديم. توقف في أي لحظة يُكمله settle."""
    new = reads(led).with_suffix(".new")
    new.write_text(text, encoding="utf-8")
    led.add(type_, data | {"reads": digest(new)})
    new.replace(reads(led))


def settle(led):
    new = reads(led).with_suffix(".new")
    if new.exists():
        last = led.of("weekly_batch")
        if last and last[-1]["data"]["reads"] == digest(new):
            new.replace(reads(led))
        else:
            new.unlink()                                # دفعة لم تصل السجل: تُعاد من جديد


def check(led):
    settle(led)
    f = led.of("weekly_freeze")
    if not f:
        raise DeskError("يلزم التجميد أولاً")
    f = f[0]["data"]
    if f["packets"] != digest(packs()) or f["files"] != rules_now():
        raise DeskError("تغيّر شيء بعد التجميد، والنتيجة لا تُعتمد")
    last = (led.of("weekly_batch") or [{"data": {"reads": "empty"}}])[-1]["data"]["reads"]
    if last != digest(reads(led)):
        raise DeskError("ملف القراءات لا يطابق آخر دفعة مسجلة")
    return f


def sealed_out(led, row, what):
    """الختم الخارجي شرط للخطوة التالية، فلا يُدّعى ترتيب بلا دليل."""
    if not led.stamped(row):
        if led.head == row["hash"]:
            led.stamp()
        if not led.stamped(row):
            raise DeskError(f"ختم {what} الخارجي غير موجود. أعد المحاولة لاحقاً")


def read(led, call=None):
    f = check(led)
    named(call)
    if led.of("weekly_seal"):
        raise DeskError("القراءة مختومة")
    if not led.of("weekly_batch"):
        sealed_out(led, led.of("weekly_freeze")[0], "التجميد")
    done = {(r["session"], r["k"]) for r in rows_of(reads(led))}
    weeks = [r for r in rows_of(packs()) if r["session"] != str(PILOT)]
    for k in range(cfg("readers")["allocator"]["reads_per_week"]):
        todo = [{"symbol": f"{r['session']}|{k}", "text": r["text"]} for r in weeks if (r["session"], k) not in done]
        if not todo:
            continue
        paid = sum(b["data"]["usd"] for b in led.of("weekly_pilot", "weekly_batch", "weekly_abort"))
        if paid >= MAX_USD:
            raise DeskError(f"وصل الاستهلاك {paid:.2f} دولار. يلزم سؤال المالك")
        good, bad, usd = ask(todo, call)
        no = "النموذج الذي رد ليس القارئ المجمّد" if any(r["model"] != f["model"] for r in good) else f"{len(bad)} من {len(todo)} فشلت: {bad[0]['failed']}" if len(bad) > max(3, len(todo) * 0.2) else ""
        if no:                                          # عطل عام: لا يُحفظ من الدفعة شيء، ويبقى أثرها واستهلاكها في السجل
            led.add("weekly_abort", {"k": k, "usd": usd, "why": no})
            raise DeskError(f"{no}. توقفت ولم أحفظ هذه الدفعة")
        text = reads(led).read_text(encoding="utf-8") if reads(led).exists() else ""
        for r in good + bad:
            s, n = r.pop("symbol").split("|")
            text += json.dumps({**r, "session": s, "k": int(n)}, ensure_ascii=False) + "\n"
        store(led, text, "weekly_batch", {"k": k, "n": len(todo), "failed": len(bad), "usd": usd, "model": f["model"]})
        print(f"قراءة {k + 1}: {len(good)} نجحت، {len(bad)} فشلت", flush=True)
    led.add("weekly_seal", {"reads": digest(reads(led)), "model": f["model"]})
    return led.stamp()


def choices(rows):
    """{إشارة: (الاختيار، الاحتمالات)}. التعادل للأقل مخاطرة، وأقل من min_reads قراءات يعني كاش يُحسب خطأ."""
    out = {}
    for d in signals():
        p = [r["p"] for r in rows if r["session"] == str(d) and "failed" not in r]
        if len(p) < cfg("readers")["allocator"]["min_reads"]:
            out[d] = (None, None)
            continue
        mean = {c: st.fmean(x[c] for x in p) for c in readers.CHOICES}
        out[d] = (max(("CASH", "GLD", "SPUS", "BTC"), key=lambda c: round(mean[c], 9)), mean)
    return out


class Plan:
    """خطة أوزان بشكل السجل، حتى يحسبها nav_series نفسه الذي يحسب R1."""

    def __init__(self, todo):
        self.rows = [{"ts": close_at(s).isoformat(), "data": {"effective": str(e), "weights": w}} for s, e, w in todo]

    def of(self, *types):
        return self.rows


def outcome(view, todo):
    """يحسب عوائد الخيارات الأربعة لكل أسبوع، قبل التكاليف."""
    days = sorted({d for _, a, b in todo for d in (a, b)})
    coin = view.btc_at_close(days)
    at = {s: rotation.carry({d: c for d, c, *_ in view.closes(s)}) for s in cfg("arms")["R1"]["funds"]} | {"BTC": coin.get}
    if gone := [(s, str(d)) for s in at for d in days if at[s](d) is None]:
        raise DeskError(f"أسعار ناقصة: {gone[:3]}")
    return {s: {k: f(b) / f(a) - 1 for k, f in at.items()} | {"CASH": 0.0} for s, a, b in todo}


def judge(led, market, now=None):
    check(led)
    seal, todo = led.of("weekly_seal"), periods()
    end = close_at(todo[-1][2])
    if not seal:
        raise DeskError("التوقعات غير مختومة، لا تُحسب النتيجة")
    if led.of("weekly_result") or (any(m.exists() for m in marks(led)) and not led.of("weekly_open")):
        raise DeskError("فُتحت النتيجة من قبل. هذا الاختبار مرة واحدة")
    if (now or dt.datetime.now(UTC)) < end + dt.timedelta(hours=1):
        raise DeskError("آخر أسبوع لم ينته بعد")
    if not led.of("weekly_open"):
        sealed_out(led, seal[0], "التوقعات")
    view = View(market, end)
    won = outcome(view, todo)
    base = [(s, a, rotation.weights(rotation.prices(View(market, close_at(s)), s, 200, cfg("arms")["R1"]["funds"]))) for s, a, _ in todo]
    picks = choices(rows_of(reads(led)))
    mine = [(s, a, {picks[s][0]: 1.0} if picks[s][0] in ("BTC", "SPUS", "GLD") else {}) for s, a, _ in todo]
    nav = {k: [v for _, v in rotation.nav_series(Plan(x), view)] for k, x in (("agent", mine), ("R1", base))}
    if len({len(v) for v in nav.values()}) != 1:
        raise DeskError("سلسلتا القيمة غير متساويتين")
    if not led.of("weekly_open"):                       # كل ما قد يتعطل حُسب، فالعطل لا يحرق الاختبار
        led.add("weekly_open", {"seal": seal[0]["hash"]})
        for m in marks(led):
            m.parent.mkdir(parents=True, exist_ok=True)
            m.write_text(seal[0]["hash"])
    best = {s: max(r, key=r.get) for s, r in won.items()}
    hits, months = sum(picks[s][0] == best[s] for s in best), (todo[-1][2] - todo[0][1]).days / 30.4375
    scored = [sum((p[c] - (c == best[s])) ** 2 for c in p) for s, (_, p) in picks.items() if p]
    total = {k: v[-1] - 1 for k, v in nav.items()}
    down = {k: min(x / max(v[:i + 1]) - 1 for i, x in enumerate(v)) for k, v in nav.items()}
    out = {"weeks": len(todo), "hits": hits, "need": NEED_HITS, "chance": round(sum(math.comb(len(todo), i) * .25**i * .75**(len(todo) - i) for i in range(hits, len(todo) + 1)), 4),
           "total": {k: round(v, 4) for k, v in total.items()}, "monthly": {k: round((1 + v) ** (1 / months) - 1, 4) for k, v in total.items()}, "drawdown": {k: round(v, 4) for k, v in down.items()},
           "brier": round(st.fmean(scored), 4) if scored else None, "brier_even_odds": 0.75, "picked": {c: sum(p == c for p, _ in picks.values()) for c in readers.CHOICES}, "no_answer": sum(p is None for p, _ in picks.values()),
           "best": {c: sum(b == c for b in best.values()) for c in readers.CHOICES}, "hold": {c: round(math.prod(1 + r[c] for r in won.values()) - 1, 4) for c in readers.CHOICES},
           "usd": round(sum(b["data"]["usd"] for b in led.of("weekly_pilot", "weekly_batch", "weekly_abort")), 2), "pass": hits >= NEED_HITS and total["agent"] > total["R1"],
           "detail": [[str(s), picks[s][0], best[s], {k: round(v, 4) for k, v in won[s].items()}] for s in best]}
    led.add("weekly_result", json.loads(canonical(out)))
    led.stamp()
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["archive", "pilot", "freeze", "read", "open"])
    p.add_argument("--no-events", action="store_true", help="بلا أحداث ويكيبيديا، لو بقي الموقع يرفض")
    p.add_argument("--cutoff", help="تاريخ تدريب القارئ المعلن")
    a = p.parse_args()
    from ..run_daily import home
    with lock(home()):
        led = Ledger("weekly", home()).audit()
        if a.step == "archive":
            archive(led, LiveMarket(days=700), Cached(), not a.no_events)
        elif a.step == "pilot":
            print("تقدير الاختبار كاملاً بأسعار القائمة:", pilot(led), "دولار")
        elif a.step == "freeze":
            if not a.cutoff:
                raise SystemExit("يلزم --cutoff")
            print(freeze(led, a.cutoff))
        elif a.step == "read":
            print(read(led))
        else:
            print(json.dumps(judge(led, LiveMarket(days=700)), ensure_ascii=False, indent=1))


class Cached(Sources):
    """يجلب كل سلسلة مرة واحدة، ويحفظ صفحات الأحداث حتى يكمل الجلب بعد أي توقف."""

    series, mvrv, fed = (functools.lru_cache(None)(f) for f in (Sources.series, Sources.mvrv, Sources.fed))

    def events(self, d, asof):
        f = DIR / "events" / f"{d}-{asof.astimezone(UTC):%Y%m%dT%H%M}.json"
        if not f.exists():
            r = super().events(d, asof)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(r and [r[0].isoformat(), r[1]], ensure_ascii=False), encoding="utf-8")
        r = json.loads(f.read_text(encoding="utf-8"))
        return r and (dt.datetime.fromisoformat(r[0]), r[1])


if __name__ == "__main__":
    main()
