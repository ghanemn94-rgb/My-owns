"""Forward test of the far sell order for PAXG on Kraken, on trades that did not exist when the rule was fixed (2026-12-28). No orders, no account, no money.

    python3 -m scalper.paxg.kraken                                      # everything since 2026-12-29
    python3 -m scalper.paxg.kraken --from 2026-12-01 --to 2026-12-10    # old days, only to see that it works

Reads Kraken's public trades (PAXG/ETH, PAXG/USD, and ETH/USD around the moments that matter) and Binance's public ETH minutes, which only tell where to look.
Kraken allows about one request a second: count about a minute for every day of the test, once (a month takes about half an hour); what was read is kept. Rule: ../research/freeze/rule11.py, verdict: ../research/freeze/FREEZE12.md.
Do not change them. The result is always counted from the first day, so it does not matter when it is run."""
import argparse, datetime as dt, os, warnings
import numpy as np
from . import forward as fw
from ..research.freeze import rule11 as rule

START, JUDGE, LAST = "2026-12-29", 182, 365
LINES = (("careful", "volume", "حذر، عمولة حسب حجمك"), ("careful", "flat", "حذر، أغلى عمولة"), ("central", "volume", "عادي، عمولة حسب حجمك"))
D1 = dt.timedelta(1)


def sec(d): return dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp()


def keep(path, get):
    """reads a saved array, or gets it and saves it in one step (an interrupted run leaves no half file)"""
    if not os.path.exists(path):
        z = get()
        with open(path + ".part", "wb") as f: np.save(f, z)
        os.replace(path + ".part", path)
    return np.load(path)


def prints(a, b, folder):
    """all Kraken trades of whole days a..b: PAXG/ETH, PAXG/USD complete, ETH/USD in the windows in which an order could have been hit"""
    P = {p: np.concatenate([keep(os.path.join(folder, f"{p}_{a + k * D1}.npy"), lambda k=k: rule.fetch(p, sec(a + k * D1), sec(a + (k + 1) * D1) - 1e-6, 1.1)) for k in range((b - a).days + 1)]) for p in ("PAXGETH", "PAXGUSD")}
    m, last = fw.load(("spot", "ETHUSDT"), a, b, folder)
    if last < b: raise SystemExit(f"ملف Binance ليوم {last + D1} لم يُنشر بعد. شغّله لاحقًا، أو استخدم ‎--to {last}")
    W = rule.windows(P["PAXGETH"], P["PAXGUSD"], np.c_[m[:, 0] / 1e3, m[:, 2], m[:, 4]]); E = [keep(os.path.join(folder, f"ETHUSD_{p:.0f}_{q:.0f}.npy"), lambda p=p, q=q: rule.fetch("ETHUSD", p, q, 1.1)) for p, q in W]
    P["ETHUSD"] = np.concatenate(E) if E else np.empty((0, 6)); return P


def test(P, a, b, account): return {(c, f): rule.run(P, sec(a), sec(b + D1), account, c, f) for c, f, _ in LINES}


def first(r, n):
    """the same result cut to its first n days"""
    return dict(r, days=r["days"][:n], extra_usd=r["extra_usd"][:n], extra_pct=r["extra_pct"][:n], fills=[f for f in r["fills"] if np.datetime64(int(f["time"]), "s") < r["days"][0] + n])


def one(r):
    s = rule.summary(r)
    if s["missing"]: return "incomplete"
    if s["pct_day"] <= 0 or s["worst_day"] <= -5: return "fail"
    return "pass" if s["t_week"] >= 2 and s["without_best3"] > 0 else "open"


def verdict(R):
    """R = test(...) for 1,000 USD. Judged after 182 days; if that is not clear, once more after 365 days, never later"""
    v = [R["careful", f] for f in ("volume", "flat")]; n = len(v[0]["days"])
    if n < JUDGE: return f"مبكر على الحكم، باقي {JUDGE - n} يوم"
    z = [one(first(r, JUDGE)) for r in v]
    if "open" in z and "fail" not in z and "incomplete" not in z:
        if n < LAST: return f"غير واضحة بعد {JUDGE} يومًا، الحكم النهائي بعد {LAST - n} يوم"
        z = [one(first(r, LAST)) for r in v]
    return "البيانات ناقصة، لا يوجد حكم" if "incomplete" in z else "نجحت" if z == ["pass"] * 2 else "لم تنجح"


def main():
    p = argparse.ArgumentParser(description="PAXG far sell order on Kraken, forward test on public trades. No orders."); day = dt.date.fromisoformat
    p.add_argument("--from", dest="a", type=day, default=day(START)); p.add_argument("--to", dest="b", type=day); p.add_argument("--account", type=float, default=1000.); p.add_argument("--data", default=os.path.join(os.path.expanduser("~"), ".cache", "paxg_kraken"))
    o = p.parse_args(); os.makedirs(o.data, exist_ok=True); y = dt.datetime.now(dt.timezone.utc).date() - D1; b = min(o.b or y, y)
    if b < o.a: return print(f"الاختبار يبدأ {o.a}. لا يوجد يوم مكتمل بعد، شغّله لاحقًا.")
    warnings.simplefilter("ignore", RuntimeWarning)        # with less than two weeks there is no t by week
    R = test(prints(o.a, b, o.data), o.a, b, o.account); real = o.a == day(START)
    print(f"PAXG على Kraken | {o.a} -> {b} | حساب {o.account:,.0f} دولار | زيادة فوق المسك" + ("" if real else "   (تجربة تشغيل على أيام أخرى، وليست الاختبار الرسمي)"))
    for c, f, name in LINES:
        r = R[c, f]; s = rule.summary(r); print(f"{name:24s}| {s['pct_day']:+.3f} %/day | {s['usd_day']:+.2f} USD/day | t {s['t_week']:+.1f} | أسوأ يوم {s['worst_day']:+.2f} % | صفقات {s['fills']} في {int((r['extra_pct'] != 0).sum())} يوم" + (f" | ناقص {s['missing']}" if s["missing"] else ""))
    if real and o.account == 1000: print("الحكم:", verdict(R))


if __name__ == "__main__": main()
