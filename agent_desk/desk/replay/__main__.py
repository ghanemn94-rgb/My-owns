import argparse
import datetime as dt
import json
import os
import sys

from .. import gates, halal, readers, score
from ..core import PRIVATE, UTC, DeskError, cfg, day, sha, shift
from ..data import news
from ..data.market import LiveMarket, View
from ..freeze import current
from ..ledger import Ledger, lock

START, END = dt.date(2026, 8, 3), dt.date(2026, 12, 24)
DIR = PRIVATE / "replay"
PACKS = DIR / "packets.jsonl"                                  # نصوص أخبار: لا تدخل git، ويُعاد بناؤها بـ archive
reads = lambda led: led.folder / "replay-reads.jsonl"          # درجات فقط: تبقى مع السجل
FILES = ("config/arms", "config/costs", "config/readers", "desk/readers/", "desk/score", "desk/gates", "desk/costs", "desk/core", "desk/data/", "desk/replay/")
rows_of = lambda f: [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []


def sessions():
    d, out = shift(START, 0), []
    while d <= END:
        out.append(d)
        d = shift(d, 1)
    return out


def archive(source, symbols, per_day):
    """يختار حتى per_day سهماً في كل جلسة بترتيب الـhash، فلا ينحاز الاختيار لأي نتيجة."""
    DIR.mkdir(parents=True, exist_ok=True)
    have = {r["session"] for r in rows_of(PACKS)}
    for d in sessions():
        if str(d) in have:
            continue
        a, b = news.window(d)
        packs = news.packets(source(a, b, symbols, True), symbols, a, b, cfg("readers")["news"]["max_chars"])
        packs = sorted(packs, key=lambda p: sha(f"replay{d}{p['symbol']}"))[:per_day]
        with PACKS.open("a", encoding="utf-8") as f:
            for p in packs:
                f.write(json.dumps({"session": str(d), "symbol": p["symbol"], "text": p["text"]}, ensure_ascii=False) + "\n")
        print(d, len(packs), flush=True)


digest = lambda f: sha(f.read_bytes()) if f.exists() else "empty"


def rules_now():
    """ما يؤثر في نتيجة هذا الاختبار فقط، فتعديل مسجَّل في التشغيل اليومي لا يبطله."""
    return {f: h for f, h in current().items() if f.startswith(FILES)} | {"start_usd": cfg("rules")["book"]["start_usd"]}


def markers(led):
    """علامة فتح لهذه الفترة الزمنية نفسها، فأرشيف مختلف أو سجل جديد لا يعيد الاختبار."""
    return [d / f"replay-opened-{START}-{END}" for d in (DIR, led.folder)]


def freeze(led, table, cutoff, source, call=None, per_day=50):
    """القارئ يُعلن بتاريخ تدريبه، ويُعرف ختمه من رد فعلي واحد."""
    if led.of("replay_freeze") or any(m.exists() for m in markers(led)):
        raise DeskError("مجمّد أو مفتوح من قبل")
    if not PACKS.exists():
        raise DeskError("لا أرشيف")
    if not call and not os.environ.get("DESK_TIER_A"):
        raise DeskError("حدّد القارئ صراحة في DESK_TIER_A. نموذج الجلسة قد يكون تدرّب على فترة الاختبار")
    if day(cutoff) >= START:
        raise DeskError(f"تاريخ تدريب القارئ {cutoff} ليس قبل {START}، فقد يعرف النتائج")
    good, bad = readers.read("blind", [{"symbol": "TEST", "text": "Ticker: TEST\nDate: 2026-01-02"}], "A", call)
    if bad:
        raise DeskError(f"القارئ لا يرد: {bad[0]['failed']}")
    halal_now = sorted(s for s, r in table.items() if r["status"] in cfg("rules")["halal"]["allowed"])
    led.add("replay_freeze", {"files": rules_now(), "packets": digest(PACKS), "n": len(rows_of(PACKS)), "tier": "A", "model": good[0]["model"], "cutoff": str(day(cutoff)),
                              "version": readers.version("news", source), "halal": halal_now, "symbols": sorted(table), "per_day": per_day})
    return led.stamp()


def check(led):
    f = led.of("replay_freeze")
    if not f:
        raise DeskError("يلزم التجميد أولاً")
    f = f[0]["data"]
    if not PACKS.exists():
        raise DeskError("الأرشيف غير موجود على هذا الجهاز. شغّل archive، ويُقبل فقط إن طابق المجمّد")
    if f["packets"] != digest(PACKS) or f["files"] != rules_now():
        raise DeskError("تغيّر شيء بعد التجميد، والنتيجة لا تُعتمد")
    last = (led.of("replay_batch") or [{"data": {"reads": "empty"}}])[-1]["data"]["reads"]
    if last != digest(reads(led)):
        raise DeskError("ملف القراءات لا يطابق آخر دفعة مسجلة")
    return f


def read(led, limit, call=None):
    f = check(led)
    if led.of("replay_seal"):
        raise DeskError("القراءة مختومة")
    done = {(r["kind"], r["session"], r["symbol"]) for r in rows_of(reads(led))}
    todo = [(k, p) for p in rows_of(PACKS) for k in ("news", "blind") if (k, p["session"], p["symbol"]) not in done]
    for i in range(0, min(len(todo), limit), 60):
        part, out, bad = todo[i:min(i + 60, limit)], [], []
        for kind in ("news", "blind"):
            packs = [{"symbol": f"{p['session']}|{p['symbol']}", "text": p["text"] if kind == "news" else f"Ticker: {p['symbol']}\nDate: {p['session']}"} for k, p in part if k == kind]
            good, fail = readers.read(kind, packs, "A", call) if packs else ([], [])
            if any(r["model"] != f["model"] for r in good):
                raise DeskError("النموذج الذي رد ليس القارئ المجمّد. توقفت ولم أحفظ هذه الدفعة")
            bad += fail
            for r in good + fail:
                s, sym = r["symbol"].split("|")
                out.append({**r, "kind": kind, "session": s, "symbol": sym})
        if len(bad) > max(3, len(part) * 0.2):          # عطل عام (حصة أو شبكة): لا يُحسب فشلاً نهائياً
            print("توقفت:", len(bad), "من", len(part), "فشلت.", bad[0]["failed"], flush=True)
            return
        with reads(led).open("a", encoding="utf-8") as h:
            h.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))
        led.add("replay_batch", {"reads": digest(reads(led)), "n": len(out), "failed": len(bad), "model": f["model"]})
        print(f"{min(i + 60, len(todo))}/{len(todo)}", flush=True)
    if len(todo) <= limit:
        rows = rows_of(reads(led))
        led.add("replay_seal", {"reads": digest(reads(led)), "n": len(rows), "failed": sum("failed" in r for r in rows), "model": f["model"]})
        print("خُتمت", led.stamp())


def judge(led, view):
    f, seal = check(led), led.of("replay_seal")
    if not seal:
        raise DeskError("التوقعات غير مختومة، لا تُفتح الأسعار")
    if led.of("replay_result") or (any(m.exists() for m in markers(led)) and not led.of("replay_open")):
        raise DeskError("فُتحت الأسعار من قبل. هذا الاختبار مرة واحدة")
    if not led.of("replay_open") and not led.stamped(seal[0]):
        if led.head == seal[0]["hash"]:
            led.stamp()
        if not led.stamped(seal[0]):
            raise DeskError("ختم التوقعات الخارجي غير موجود، فلا دليل أنها سبقت النتيجة. أعد المحاولة لاحقاً")
    by, halal_then = {"news": {}, "blind": {}}, set(f["halal"])
    for r in rows_of(reads(led)):
        if "failed" not in r:
            by[r["kind"]].setdefault(day(r["session"]), []).append({**r, "halal": r["symbol"] in halal_then})
    for sym in sorted({r["symbol"] for x in by.values() for rows in x.values() for r in rows}):
        view.closes(sym, 1)                             # كل الأسعار تُحمَّل أولاً، فعطل الشبكة لا يحرق الاختبار
    if not led.of("replay_open"):
        led.add("replay_open", {"seal": seal[0]["hash"]})
        for m in markers(led):
            m.parent.mkdir(parents=True, exist_ok=True)
            m.write_text(seal[0]["hash"])
    ret = lambda sym, s: score.held_return(view, sym, s, shift(s, 1))
    text, blind, pair = score.ic_days(by["news"], ret), score.ic_days(by["blind"], ret), score.paired(by["news"], by["blind"], ret)
    monthly = {}
    for s, v in text:
        monthly.setdefault(f"{s:%Y-%m}", []).append(v)
    ic, bl, book = score.summary(text), score.summary(blind), score.top_book(by["news"], ret)
    out = {"ic": ic, "blind": bl, "paired_t": pair["t"], "halal": score.summary(score.ic_days(by["news"], ret, True)), "book": book, "failed": seal[0]["data"]["failed"],
           "no_price": sum(ret(r["symbol"], s) is None for s, rows in by["news"].items() for r in rows), "by_month": {k: round(sum(v) / len(v), 4) for k, v in monthly.items()},
           "G0": gates.leak(bl, ic, pair["t"]), "G1": gates.replay_pass(ic, book), "daily": [[str(s), round(v, 6)] for s, v in text]}
    led.add("replay_result", out)
    print(json.dumps({k: v for k, v in out.items() if k != "daily"}, ensure_ascii=False, indent=1), led.stamp())
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["archive", "freeze", "read", "open"])
    p.add_argument("--per-day", type=int, default=50)
    p.add_argument("--limit", type=int, default=1200, help="أقصى عدد قراءات في هذه الدفعة")
    p.add_argument("--cutoff", help="تاريخ تدريب القارئ المعلن، مثل 2026-06-30")
    a = p.parse_args()
    from ..run_daily import home
    with lock(home()):
        run(a, Ledger("replay", home()).audit())


def run(a, led):
    if a.step in ("archive", "freeze"):
        name = news.provider()
        if name == "rss":
            sys.exit("الاختبار الاستعادي يحتاج مفتاح أخبار (Alpaca أو Polygon). انظر README")
        frozen = led.of("replay_freeze")
        if frozen and (a.step == "freeze" or PACKS.exists()):
            sys.exit("الأرشيف مجمّد")
        if a.step == "archive":
            f = frozen[0]["data"] if frozen else {}
            archive(news.PROVIDERS[name], f.get("symbols") or sorted(halal.load()), f.get("per_day") or a.per_day)
            if frozen:
                check(led)
                print("الأرشيف المعاد بناؤه يطابق المجمّد")
        else:
            if not a.cutoff:
                sys.exit("يلزم --cutoff: تاريخ تدريب القارئ المعلن")
            print(freeze(led, halal.load(), a.cutoff, name, per_day=a.per_day))
    elif a.step == "read":
        read(led, a.limit)
    else:
        judge(led, View(LiveMarket(), dt.datetime.now(UTC)))


if __name__ == "__main__":
    main()
