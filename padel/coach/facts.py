"""كل رقم ممكن يظهر في نص التقرير يطلع من هنا. المحلل يكتب {{المفتاح}} والكود يعبّيه."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from ..metrics import METRICS, PHRASES
from ..quality import SURE_ME
from .schema import BETTERS, CAUSES

GROUPS = {
    "ground": ("الضربات الأرضية", ("forehand", "backhand", "return")), "glass": ("الدفاع من الزجاج", ("glass_defense", "bajada")),
    "volley": ("الفولي", ("forehand_volley", "backhand_volley")), "overhead": ("الضربات فوق الراس", ("bandeja", "vibora", "smash")),
    "lob": ("اللوب", ("lob",)), "serve": ("الإرسال", ("serve",)),
}
SAME = {"net_pct": "net", "mid_pct": "net", "net_contact_pct": "net", "move_to_net": "net", "unsync_pct": "pair", "partner_gap": "pair", "stiff_knees": "knee", "ground_knee_deg": "knee"}
TOKEN = re.compile(r"\{\{\s*([A-Za-z0-9_.]+)\s*\}\}")
_DIGIT = re.compile(r"[0-9٠-٩]")
_WORDY = re.compile(r"(بالمية|بالمئة|بالمائة|في المية|في المئة|٪|%|نص الوقت|ثلث الوقت|ربع الوقت)")


def fmt(v: float, unit: str) -> str:
    if unit == "%":
        return f"{v:.0f}%"
    if unit == "°":
        return f"{v:.0f}°"
    x = f"{v:.0f}" if abs(v) >= 20 else f"{v:.2f}" if "طولك" in unit else f"{v:.1f}"
    return f"{x} {unit}".strip()


def apply_corrections(reviews: dict, corrections: list[dict]) -> dict:
    """تصحيحاتك تغلب المحلل. event_id يا ضربة (s...) أو نقطة (r...)."""
    for c in corrections:
        for rid, rv in reviews.items():
            if c["event_id"] == rid and c["field"] in ("winner", "ended_by", "how"):
                rv[c["field"]] = c["new"]
                rv["outcome_sure"] = "high"
                rv["fixed"] = True
            for s in rv["shots"]:
                if s["id"] == c["event_id"] and c["field"] in ("kind", "cause", "better"):
                    s[c["field"]] = c["new"]
                    s["sure"] = "high"
                    s["fixed"] = True
    return reviews


def tally(analysis: dict, reviews: dict) -> dict:
    """نعدّ كل شيء من مراجعات النقاط."""
    S = [dict(s, rally=rid) for rid, r in reviews.items() for s in r["shots"] if s["kind"] != "not_a_shot"]
    sure = [s for s in S if s["sure"] != "low"]
    kinds, causes, better = Counter(s["kind"] for s in S), defaultdict(list), defaultdict(list)
    for s in sure:
        if s["cause"] not in ("none", "unclear"):
            causes[s["cause"]].append(s["id"])
        if s["better"] != "none":
            better[s["better"]].append(s["id"])
    O = {rid: r for rid, r in reviews.items() if r["outcome_sure"] != "low"}
    mine = {rid: r for rid, r in O.items() if r["ended_by"] == "me"}
    groups = {}
    for g, (name, ks) in GROUPS.items():
        q = [s for s in sure if s["kind"] in ks]
        if q:
            groups[g] = dict(name=name, n=len(q), quality=round(sum(s["quality"] for s in q) / len(q), 2),
                             good=[s["id"] for s in q if s["quality"] >= 4], weak=[s["id"] for s in q if s["quality"] <= 2])
    pick = lambda d, h: [k for k, r in d.items() if r["how"] == h]
    return dict(
        shots=len(S), sure=len(sure), rallies=len(reviews), known=len(O), kinds=dict(kinds.most_common()), causes=dict(causes), better=dict(better), groups=groups,
        won=[k for k, r in O.items() if r["winner"] == "us"], lost=[k for k, r in O.items() if r["winner"] == "them"],
        my_winners=pick(mine, "winner"), my_unforced=pick(mine, "unforced_error"), my_forced=pick(mine, "forced_error"),
        all_shots=S,
    )


def build(analysis: dict, T: dict | None) -> dict[str, str]:
    f: dict[str, str] = {}
    for r in analysis["compare"]:
        if r.get("approx") or r["better"] != "info" and r["status"] == "info":
            continue            # رقم تقريبي أو ما نقدر نحكم عليه: ينعرض في الجدول بس، والنص ما يقدر يذكره
        f[f"me.{r['key']}"] = fmt(r["value"], r["unit"])
        f[f"desc.{r['key']}"] = r["desc"]
        if r["pro"] is not None:
            f[f"pro.{r['key']}"] = fmt(r["pro"], r["unit"])
        if r["target"] is not None:
            f[f"goal.{r['key']}"] = fmt(r["target"], r["unit"])
    for k, v in analysis["fatigue"].items():
        f[f"first.{k}"], f[f"last.{k}"] = str(v["first"]), str(v["last"])
    f["n.rallies"], f["n.my_shots"] = str(len(analysis["rallies"])), str(analysis["my_shots"])
    if T:
        f["n.reviewed"], f["n.reviewed_shots"] = str(T["rallies"]), str(T["shots"])
        for k in ("won", "lost", "my_winners", "my_unforced", "my_forced"):
            f[f"n.{k}"] = str(len(T[k]))
        for k, v in T["kinds"].items():
            f[f"kind.{k}"] = str(v)
        for k, v in T["causes"].items():
            f[f"cause.{k}"] = str(len(v))
        for k, v in T["better"].items():
            f[f"better.{k}"] = str(len(v))
        for g, v in T["groups"].items():
            f[f"quality.{g}"] = f"{v['quality']:.1f} من 5"
    return f


def fill(text: str, facts: dict[str, str]) -> str:
    return TOKEN.sub(lambda m: facts.get(m.group(1), ""), text)


def check_text(text: str, facts: dict[str, str]) -> list[str]:
    """أخطاء النص: رمز غير موجود، أو رقم مكتوب مباشرة."""
    bad = [f"الرمز {{{{{k}}}}} غير موجود" for k in TOKEN.findall(text) if k not in facts]
    rest = TOKEN.sub(" ", text)
    if _DIGIT.search(rest) or _WORDY.search(rest):
        bad.append(f"فيه رقم أو نسبة مكتوبة مباشرة بدون رمز: «{text[:80]}»")
    return bad


def evidence_for(analysis: dict, key: str, worst: bool, n: int = 3) -> list[str]:
    """أوضح لقطات تبين الرقم: الأسوأ للأولويات، والأفضل لنقاط القوة."""
    R = [r for r in analysis["rallies"] if r.get("me") is not None and r["me_conf"] >= SURE_ME]
    ref = next((r["pro"] for r in analysis["compare"] if r["key"] == key), None)
    up = METRICS[key][2] == "up"
    if key in ("net_pct", "mid_pct", "unsync_pct", "partner_gap"):
        q = [(abs(r["pos"][key] - ref) if key == "partner_gap" else -r["pos"][key] if up else r["pos"][key], r["id"]) for r in R if key in r.get("pos", {})]
    else:
        S = [s for r in R for s in r["shots"] if s["player"] == r["me"] and s["kind"] != "serve"]
        field = {"net_contact_pct": "net_dist", "overhead_contact_h": "contact_h", "ground_knee_deg": "knee_deg"}.get(key)
        if field is None:
            return []
        if key != "net_contact_pct":
            S = [s for s in S if (s["kind"] == "overhead") == key.startswith("overhead")]
        q = [(-s[field] if key == "overhead_contact_h" else s[field], s["id"]) for s in S if s.get(field) is not None]
    return [i for _, i in sorted(q, reverse=worst)[:n]]


def candidates(analysis: dict, T: dict | None) -> list[dict]:
    """نقاط الضعف مرتبة بالكود: أسباب متكررة، قرارات متكررة، وفجوات عن المحترف. مع أدلتها."""
    from ..benchmark import gap_size

    out = []
    if T and T["shots"]:
        n = max(T["sure"], 1)
        unf = {s["id"] for s in T["all_shots"] if s["rally"] in T["my_unforced"]}
        for k, ids in T["causes"].items():
            if len(ids) >= 3:
                out.append(dict(tag=k, kind="cause", title=CAUSES[k], score=3 * len(ids) / n + 0.05 * len(unf & set(ids)), evidence=ids[:5], fact=f"cause.{k}"))
        for k, ids in T["better"].items():
            if len(ids) >= 3:
                out.append(dict(tag=k, kind="better", title=f"كان الأفضل {BETTERS[k]}", score=2.5 * len(ids) / n, evidence=ids[:5], fact=f"better.{k}"))
        for g, v in T["groups"].items():
            if v["n"] >= 5 and v["quality"] < 2.8:
                out.append(dict(tag=f"{g}_quality", kind="quality", title=f"{v['name']} تحتاج شغل", score=(3 - v["quality"]) * 0.5, evidence=v["weak"][:5], fact=f"quality.{g}"))
    for r in analysis["compare"]:
        ev = evidence_for(analysis, r["key"], worst=True)
        if r["status"] == "gap" and ev:
            title = PHRASES[r["key"]][1 if r["value"] < r["pro"] else 2] or r["name"]
            out.append(dict(tag=r["key"], kind="gap", title=title, score=min(0.6, 0.35 * gap_size(r)), evidence=ev, fact=f"me.{r['key']}"))
    # أرقام تحكي نفس الشي ما تاخذ أكثر من أولوية وحدة
    seen, uniq = set(), []
    for c in sorted(out, key=lambda x: -x["score"]):
        fam = SAME.get(c["tag"], c["tag"])
        if fam not in seen:
            seen.add(fam)
            uniq.append(c)
    return uniq
