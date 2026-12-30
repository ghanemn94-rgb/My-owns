"""بطاقة الشهر.  python -m desk.run_month [--until 2027-01-31]"""
import argparse
import datetime as dt

from . import freeze, gates, halal, paper, score
from .arms import CRYPTO, US, engine, rotation
from .core import ROOT, UTC, cfg, day, open_at, shift
from .data.market import LiveMarket, View
from .ledger import Ledger, lock
from .orders import NAMES
from .run_daily import home

p1 = lambda x: "—" if x is None else f"{x:+.1%}"
SCORED = ("news", "earnings", "monthly", "manager")        # كل ما جُرّب يدخل في تصحيح تعدد التجارب


def reader_stats(us, view, until=None, ret=None):
    """مهارة كل نسخة من قارئ الأخبار وحدها، من توقعات حتى until. نموذج أو قالب أو مصدر جديد = عدّاد جديد."""
    by, trials, ret = {}, set(), ret or returns(view)
    for r in us.of("forecast"):
        d, s = r["data"], day(r["data"]["session"])
        if until and s > until:
            continue
        for x in d["rows"]:
            key = (d["kind"], d["tier"], x["model"], d["version"])
            if d["kind"] in SCORED:
                trials.add(key)
            known = view.asof > open_at(shift(s, 1)) + dt.timedelta(minutes=30)
            if d["kind"] in ("news", "blind") and known and dt.datetime.fromisoformat(r["ts"]) < open_at(s):
                by.setdefault(key, {}).setdefault(s, []).append(x)
    out = {}
    for k, sessions in sorted(by.items()):
        x = out[k] = {"n": sum(map(len, sessions.values())), "no_price": sum(ret(r["symbol"], s) is None for s, rows in sessions.items() for r in rows), "daily": score.ic_days(sessions, ret)}
        x["all"] = score.summary(x["daily"])
        if k[0] == "news":
            blind = {}
            for b, days in by.items():
                if b[0] == "blind" and b[1:3] == k[1:3]:
                    for s, rows in days.items():
                        blind.setdefault(s, []).extend(rows)
            x |= {"halal": score.summary(score.ic_days(sessions, ret, True)), "book": score.top_book(sessions, ret), "last60": score.summary(x["daily"][-60:])["t"],
                  "below": score.months_below_random(sessions, ret), "vs_blind": score.paired(sessions, blind, ret)}
    return out, trials


def returns(view):
    memo = {}

    def ret(sym, s):
        if (sym, s) not in memo:
            memo[sym, s] = score.held_return(view, sym, s, shift(s, 1))
        return memo[sym, s]
    return ret


def pooled(replay, key, daily):
    """يجمع الاستعادي مع الأمامي فقط إذا اجتاز بوابتيه وكان نفس النموذج ونفس النسخة."""
    r, f = replay.of("replay_result"), replay.of("replay_freeze")
    if not r or not (r[0]["data"]["G0"] == "مقبولة" and r[0]["data"]["G1"]) or (f[0]["data"]["model"], f[0]["data"]["version"]) != (key[2], key[3]):
        return None
    return score.summary([(day(s), v) for s, v in r[0]["data"]["daily"]] + daily)


def uptime(us, until):
    """(أيام عملت، أيام تداول) في شهر until منذ البداية."""
    ran = {r["data"]["session"] for r in us.of("decision")}
    first = min(map(day, ran), default=until)
    due, d = [], shift(max(first, until.replace(day=1)), 0)
    while d <= until:
        due.append(str(d))
        d = shift(d, 1)
    return sum(s in ran for s in due), len(due)


def ladder(us, replay, view, until):
    """يعيد مستوى كل نسخة شهراً بعد شهر من البداية، فالهبوط يتراكم ولا يُنسى."""
    ret, lv, dates = returns(view), {}, sorted(day(r["data"]["session"]) for r in us.of("forecast"))
    ends, d = [], until
    while dates and d >= dates[0].replace(day=1):
        ends.append(d)
        d = d.replace(day=1) - dt.timedelta(1)
    stats, why = {}, {}
    for end in reversed(ends):
        stats, trials = reader_stats(us, view, end, ret)
        tests = {k: 0.0 for k in trials} | {k: x["all"]["t"] for k, x in stats.items() if k[0] == "news"}
        if r := replay.of("replay_result"):
            tests["replay"] = r[0]["data"]["ic"]["t"]
        good, (ran, due) = gates.holm(tests), uptime(us, end)
        for k, x in stats.items():
            if k[0] == "news":
                earned, why[k] = gates.level(x["all"], x["halal"], x["book"], k in good, pooled(replay, k, x["daily"]))
                falling, steady = gates.demote(x["last60"], x["below"]), not due or ran / due >= 0.95
                was = lv.get(k, 0)
                lv[k] = gates.step(was, earned, falling, steady)
                if was and falling:
                    why[k] = f"تنزيل: t آخر 60 يوماً {x['last60']}، وشهور متتالية تحت الصدفة {x['below']}"
                elif earned > lv[k]:
                    why[k] = "الأدلة تكفي لأعلى، لكن الصعود درجة واحدة في الشهر وبتشغيل 95٪ من الأيام وبلا هبوط حديث"
    return stats, lv, why


def verdicts(us, replay, view, until):
    stats, levels, whys = ladder(us, replay, view, until)
    out = ["", "## مهارة القراءة", ""]
    if not stats:
        return out + ["لا توقعات مكتملة بعد."]
    out += ["| القارئ | النسخة | توقعات | بلا سعر | أيام | IC | t | t على الحلال فقط | t مقابل بلا نص | t آخر 60 يوماً |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k, x in stats.items():
        news = k[0] == "news"
        out.append(f"| {'أخبار' if news else 'بلا نص'} ({k[1]}) | {k[2][:4]}/{k[3][:4]} | {x['n']} | {x['no_price']} | {x['all']['days']} | {x['all']['ic']} | {x['all']['t']} | "
                   + (f"{x['halal']['t']} | {x['vs_blind']['t']} ({x['vs_blind']['days']} يوماً) | {x['last60']} |" if news else "— | — | — |"))
    if len(levels) > 1:
        out += ["", "تغيّرت نسخة القارئ خلال السجل، وكل نسخة تُحاسب وحدها."]
    for k, lv in levels.items():
        out += ["", f"القارئ {k[1]} ({k[2][:4]}/{k[3][:4]}): مهارته تثبت المستوى {lv}. {whys[k]}."]
        if lv:
            out.append(f"المال الحقيقي فيه يحتاج موافقتك ومحفظة أسهم لا تقل عن {gates.stock_needed(lv, cfg('arms')['U3']['n']):,.0f} دولار، وإلا أكلت العمولة الحافة.")
    return out


def last_day(desk, until):
    return shift(until + dt.timedelta(1), -1) if desk == "us" else until


def card(us, crypto, view, until, table, replay=None, turn=None, dual=None):
    w, w0 = cfg("arms")["mix"], f"{until:%Y-%m}"
    cut = lambda s: s[:1] + [x for x in s[1:] if x[0] <= until]
    series = {a: cut(score.nav_series(us, a)) for a in US} | {a: cut(score.nav_series(crypto, a)) for a in CRYPTO}
    r1 = cut(rotation.nav_series(turn, view)) if turn and turn.rows else []
    if len(r1) > 1:
        series["R1"] = r1
    if dual and dual.rows:
        series |= {a: s for a in engine.ARMS if len(s := cut(engine.nav_series(dual, view, a))) > 1}
    rows = {f"{a} {NAMES[a]}": s for a, s in series.items() if len(s) > 1}
    if len(series["C1"]) > 1 and len(series["S"]) > 1:
        share = w["crypto_share"]
        rows = {f"**الخليط {share:.0%} بيتكوين**": score.mix(series["C1"], series["S"], share), f"الخليط مع قفل +{w['lock_at']:.0%}": score.mix(series["C1"], series["S"], share, w["lock_at"])} | rows
    out = [f"# بطاقة شهر {w0}", "", "كل الأرقام ورقية وبعد التكاليف. الهدف الذي طلبته: 5٪ كل شهر.", ""]
    short = [a for desk, led, arms in (("us", us, US), ("crypto", crypto, CRYPTO)) for a in arms
             if (st := paper.started(led, a)) and st <= last_day(desk, until) and (len(series[a]) < 2 or series[a][-1][0] < last_day(desk, until))]
    begins = min((day(r["data"]["effective"]) for r in turn.of("decision")), default=None) if turn else None
    if begins and begins <= last_day("us", until) and (len(r1) < 2 or r1[-1][0] < last_day("us", until)):
        short.append("R1")
    for a in engine.ARMS if dual else ():
        due = min(engine.plan_of(dual, a), default=None)
        if due and due <= until and (a not in series or series[a][-1][0] < until):
            short.append(a)
    if short:
        out += [f"**البطاقة غير نهائية:** آخر يوم في الشهر لم يُسعَّر بعد لـ {'، '.join(short)}. أعد تشغيلها بعد أول تشغيل ناجح.", ""]
    out += ["| | هذا الشهر | وصل 5٪؟ | شهور وصلت | متوسط الشهر | أسوأ شهر | منذ البداية |", "|---|---|---|---|---|---|---|"]
    for name, s in rows.items():
        m = score.months(s)
        if (until.year, until.month) not in m:
            continue
        d0 = s[1][0]
        q, now = score.month_stats(m, d0 > (d0.replace(day=1) if name[0] in "CM" else shift(d0.replace(day=1), 0))), m[until.year, until.month]
        out.append(f"| {name} | {p1(now)} | {'نعم' if now >= 0.05 else 'لا'} | {q['ge5']} من {q['n']} | {p1(q['mean'])} | {p1(q['worst'])} | {p1(q['total'])} |")
    out += ["", "الشهور الكاملة فقط تدخل في العدد والمتوسط والأسوأ. شهر البداية الناقص يدخل في «منذ البداية»."]
    if "M1" in series:
        limit = cfg("arms")["engine"]["stop_drawdown"]
        out += ["", "**المحرّك المزدوج:** " + "، ".join(f"{a} أعمق هبوط {engine.drawdown(series[a])[1]:.0%}" for a in engine.ARMS if a in series) + f". يُوقف عند −{limit:.0%}، أو إن كان بعد 12 شهراً أقل من R1."]
    dec = [r["data"] for r in us.of("decision") if r["data"]["arm"] == "U1" and day(r["data"]["session"]) <= until]
    if any(d.get("pool") for d in dec):
        n = score.leaders_vs_random(dec, view, last_day("us", until))
        out += ["", f"**القادة مقابل 1000 سلة عشوائية (قبل التكلفة):** {p1(n['mine'])} مقابل وسيط {p1(n['median'])}، أفضل من {n['pct']:.0%} منها."]
    dirty = {}
    for r in us.of("event"):
        d = r["data"]
        if d["kind"] == "dividend" and d["date"].startswith(w0):
            dirty[d["arm"]] = dirty.get(d["arm"], 0) + d["amount"] * float((table.get(d["symbol"]) or {}).get("impure") or 0) / 100
    if any(dirty.values()):
        out += ["", "**تطهير تقديري من توزيعات الشهر (نسبة من قيمة الذراع):** " + "، ".join(f"{a} {x / series[a][-1][1]:.3%}" for a, x in dirty.items() if x) + ". تطهير SPUS ينشره الصندوق نفسه."]
    out += verdicts(us, replay or Ledger("none", us.folder), view, until)
    ran, due = uptime(us, until)
    bad = [e["data"] for e in us.of("error", "missed", "alert") + crypto.of("error", "missed", "alert") + (turn.of("error", "missed") if turn else []) + (dual.of("error", "missed") if dual else []) if e["data"]["session"].startswith(w0)]
    out += ["", "## التشغيل", "", f"أيام التداول التي عملت: {ran} من {due}. أخطاء وتنبيهات: {len(bad)}. ختم الأسهم `{us.head[:16]}`، ختم البيتكوين `{crypto.head[:16]}`."]
    out += [f"- {b['session']} {b.get('arm', '')}: {b['why']}" for b in bad[:12]]
    oldest = min((day(x["checked"]) for x in table.values()), default=None)
    if not oldest or view.asof.date() - oldest > dt.timedelta(20):
        out.append(f"\n**مطلوب منك:** تصنيف الحلال {f'من {oldest}' if oldest else 'غير موجود'}. افتح جلسة لتحديثه قبل أن يتجاوز 35 يوماً، وإلا توقف الشراء.")
    return "\n".join(out)


def main():
    with lock(home()):
        run()


def run():
    p = argparse.ArgumentParser()
    p.add_argument("--until")
    a = p.parse_args()
    now = dt.datetime.now(UTC)
    until = day(a.until) if a.until else now.date().replace(day=1) - dt.timedelta(1)
    us, crypto, replay = (Ledger(x, home()).audit() for x in ("us", "crypto", "replay"))
    turn, dual = Ledger("rotation", home()).audit(), Ledger("engine", home()).audit()
    first = min((r["ts"] for led in (us, crypto, turn, dual) for r in led.rows[:1]), default=now.isoformat())
    view = View(LiveMarket(days=max(560, (now.date() - day(first)).days + 40)), now)
    for led, fn, arms in ((us, paper.settle_us, US), (crypto, paper.settle_crypto, CRYPTO)):       # آخر يوم في الشهر يُسعَّر قبل البطاقة
        if led.rows:
            freeze.check(led, now)
            fn(led, view, arms, now)
            led.stamp()
    for led in (turn, dual):
        if led.rows:
            freeze.check(led, now)
    try:
        table = halal.load()
    except Exception:
        table = {}
    text = card(us, crypto, view, until, table, replay, turn, dual)
    out = ROOT / "reports" if cfg("rules")["privacy"]["repo_private"] else home() / "sheets"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"month-{until:%Y-%m}.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
