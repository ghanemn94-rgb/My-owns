"""ورقة الأوامر بالعربي، وتسجيل ما نفذه المالك فعلاً.

python -m desk.orders --confirm us:57 --done yes --gap 0.12     (فرق السعر بالنسبة المئوية فقط)
"""
import argparse

from .core import RIYADH, cfg, day, open_at
from .ledger import Ledger

import datetime as dt

NAMES = {"S": "صندوق SPUS", "U1": "القادة", "U2": "القادة + القارئ", "U3": "أخبار الليل", "U4": "نصوص الأرباح", "U5": "المدير الحر",
         "G1": "الذهب", "C1": "اتجاه البيتكوين", "C2": "رهان الدورة", "R1": "التنقّل"}
SIDE = {"buy": "شراء", "sell": "بيع"}


def rotation_sheet(ledger, signal, stamp=None, begun=0):
    say = lambda w: "، ".join(f"{s} {x:.0%}" for s, x in w.items()) or "كاش 100%"
    dec = sorted({r["data"]["effective"]: r["data"] for r in ledger.of("decision")}.values(), key=lambda d: d["effective"])     # الأحدث لنفس التاريخ يغلب
    lines = [f"# التنقّل: إشارة {signal}", "", "ورقي ما لم تقرر غير ذلك.", ""]
    lines += [f"- **{say(d['weights'])}** يسري عند إغلاق {d['effective']}" + (f" (خروج إلزامي: {'، '.join(d['exit'])})" if d.get("exit") else "") for d in dec[-3:]]
    lines += [f"- تنبيه: {r['data']['why']}" for r in ledger.of("error", "missed") if r["seq"] >= begun]
    return "\n".join(lines + ["", f"ختم السجل: `{ledger.head[:16]}` " + (f"({stamp['time']})" if stamp else "(بلا ختم خارجي)")])


def sheet(ledger, desk, session, stamp=None, begun=0):
    if desk == "rotation":
        return rotation_sheet(ledger, session, stamp, begun)
    s, start = str(session), cfg("rules")["book"]["start_usd"]
    lines = [f"# {'الأسهم' if desk == 'us' else 'البيتكوين'}: {s}", "", "كل ما هنا ورقي ما لم تقرر غير ذلك.", ""]
    dec = {r["data"]["arm"]: r["data"] for r in ledger.of("decision") if r["data"]["session"] == s}
    if desk == "crypto" and "C1" in dec and "sma" in dec["C1"]:
        d = dec["C1"]
        lines += [f"**البيتكوين {'فوق' if d['targets'] else 'تحت'} المتوسط:** الإغلاق {d['close']:,.0f}، المتوسط {d['sma']:,.0f}. تنقلب الإشارة عند إغلاق {'تحت' if d['targets'] else 'فوق'} {d['flip']:,.0f}.", ""]
    if desk == "us":
        lines += [f"الافتتاح {open_at(day(session)).astimezone(RIYADH):%H:%M} بتوقيت الرياض، وآخر وقت لأمر الافتتاح قبله بخمس دقائق.", ""]
    lines += ["| الذراع | الأمر | الوزن من الذراع | السبب |", "|---|---|---|---|"]
    for arm, d in dec.items():
        todo = [{**r["data"], "seq": r["seq"]} for r in ledger.of("order") if r["data"]["arm"] == arm and r["data"]["session"] == s]
        nav = next((r["data"]["nav"] for r in reversed(ledger.of("mark")) if r["data"]["arm"] == arm), start)
        what = "، ".join(f"{SIDE[o['side']]} {o['symbol']} `{desk}:{o['seq']}`" for o in todo) or "لا أمر"
        w = "، ".join(f"{o['qty'] * o['ref'] / nav:.0%}" for o in todo) or "—"
        lines.append(f"| {arm} {NAMES[arm]} | {what} | {w} | {d.get('note', '')} |")
    if not dec:
        lines.append("| — | لا قرار في هذا التشغيل | — | خارج وقت القرار أو بلا بيانات |")
    prev = max((r["seq"] for r in ledger.of("decision") if r["data"]["session"] < s), default=len(ledger.rows))
    lines += [""] + [f"- أُلغي أمر سابق: {r['data']['arm']} {r['data']['symbol']} ({r['data']['why']})" for r in ledger.of("cancel") if r["seq"] > prev]
    bad = [r["data"] for r in ledger.of("error", "alert", "missed") if r["data"]["session"] == s]
    lines += [f"- تنبيه: {b.get('arm', '')} {b['why']}" for b in bad]
    lines += ["", f"ختم السجل: `{ledger.head[:16]}` " + (f"({stamp['time']})" if stamp else "(بلا ختم خارجي)")]
    return "\n".join(lines)


def main():
    from .run_daily import home
    p = argparse.ArgumentParser()
    p.add_argument("--confirm", required=True)
    p.add_argument("--done", choices=["yes", "no"], required=True)
    p.add_argument("--gap", type=float, default=0.0)
    a = p.parse_args()
    desk, seq = a.confirm.split(":")
    order = Ledger(desk, home()).rows[int(seq)]
    if order["type"] != "order":
        raise SystemExit("هذا الرقم ليس أمراً")
    Ledger("real", home()).add("confirm", {"order": a.confirm, "hash": order["hash"], "done": a.done == "yes", "gap_pct": a.gap}, dt.datetime.now(dt.UTC))
    print("سُجّل")


if __name__ == "__main__":
    main()
