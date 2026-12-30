"""وش نعطي الكوتش من المكتبة عشان يجاوب سؤال واحد: قصير، من مصادره، ومناسب لهاللاعب.

الخطوات: نفهم السؤال ← الضربة ← مستواه ← إصابته ← أغلاطه المسجلة ← بحث ← السبب والتصحيح ← تمارين آمنة وممكنة ← موقف ← دراسة ← فيديو ← نقص الحجم ونكتب درجة كل معلومة.
"""

from __future__ import annotations

from .. import knowledge as K
from ..training import LEVEL, level
from .search import LAW, shots, words
from .store import EVIDENCE, Store

MOST = 5200      # حرف. تقريباً 1300 وحدة، عشان السؤال ما يغلى
TAG = {
    "research_and_coach": "research and coaches", "multi_source": "two or more coaches agree", "single_source": "one coach only", "conflicting": "sources disagree", "adapted": "adapted by the app",
    "app_design": "app suggestion, no source", "ai_linked": "possible cause, not confirmed", "study_full": "study", "study_data": "counted by the app from open data", "study_abstract": "study, abstract only", "admin": "added by the app owner", "title_match": "not verified", "captions_read": "captions read, not watched in full", "official_full": "official FIP rules of 2026, read in full", "official_excerpt": "official FIP rules, read in excerpts", "official_older": "older edition of the official rules, may have changed", "summary_match": "written summary read, not watched",
}
HOME = ("home", "glass")


def safe(d: dict, profile: dict) -> bool:
    """تمرين يناسب إصابته. الأحوط دايم: لو فيه ألم الحين، بس الخفيف اللي ما يلمس الإصابة."""
    if d["id"] in K.index():
        return K.safe_drill(K.get(d["id"]), profile)
    inj, b = set(profile.get("injuries") or []), d["body"]
    if inj & set(b.get("hurts") or []):
        return False
    return not profile.get("pain_now") or b.get("load", 2) == 1 and not set(b.get("hurts") or []) & (K.ARM | {"back"})


def fits(d: dict, profile: dict) -> bool:
    b = d["body"]
    if b["players"] > int(profile.get("people") or 1):
        return False
    return profile.get("court") is not False or b.get("place") in HOME


def drills_for(store: Store, mistake: str, profile: dict) -> list[dict]:
    """من الغلط لتصحيحه لتمارينه، والأنسب لمستواه أول."""
    out = [d for c in store.near(mistake, "fixed_by") for d in store.near(c["id"], "practised_by")]
    mine = level(profile)
    return sorted((d for d in out if safe(d, profile) and fits(d, profile)), key=lambda d: abs(LEVEL.get(d["level"] or "beginner", 0) - mine))


def packet(store: Store, q: str, profile: dict, weak: list[str] = (), back: list[str] = ()) -> tuple[str, dict[str, str], str]:
    """(النص، {k1: رقم العنصر}، وش فهمنا). weak: أغلاط ظهرت في مقاطعه. back: أسئلته السابقة، لو سؤاله الحين ناقص مثل "وكيف أصلحه؟"."""
    e = lambda x: x["en"]
    ws = words(q)
    if len(ws) <= 2 and not shots(ws) and back:
        q = back[-1] + " " + q
        ws = words(q)
    tech = [i for i in shots(ws) if store.get(i)]
    hits = store.search(q, ("mistake", "technique", "scenario", "drill", "study"), 14)
    if not tech:      # بدون اسم ضربة: كلمة وحدة متشابهة ما تكفي، وممكن السؤال مو عن البادل أصلاً
        hits = [x for x in hits if x["match"] >= 2 or x["match"] == len(ws)]
    take = lambda k, n: [x for x in hits if x["kind"] == k][:n]
    mine = [m for m in (store.get(i) for i in weak) if m]
    if tech:
        cats = {store.get(i)["category"] for i in tech}
        mine = [m for m in mine if m["category"] in cats]
    # اللي ظهر في مقاطعه يتقدم على نتيجة البحث
    errs = list({m["id"]: m for m in [*mine[:2], *take("mistake", 3)]}.values())[:3]
    T = list({x["id"]: x for x in [*(store.get(i) for i in tech[:1]), *take("technique", 1)]}.values())[:2]
    ids: dict[str, str] = {}
    L: list[str] = []

    def say(x: dict, text: str) -> None:
        k = f"k{len(ids) + 1}"
        if x["id"] in ids.values() or sum(map(len, L)) + len(text) > MOST:
            return
        ids[k] = x["id"]
        status = "approved by " + x["reviewer"] if x["status"] == "approved" and x.get("reviewer") else TAG.get(x["evidence"], x["evidence"])
        L.append(f"[{k}] ({status}) {text}")

    seen = {m["id"] for m in mine}
    for m in errs:
        b = m["body"]
        cause = [f"{e(c['name'])} (check: {e(c['body']['check'])})" for c in store.near(m["id"], "caused_by")[:3]]
        fix = store.near(m["id"], "fixed_by")
        f = fix[0]["body"] if fix else {}
        own = "SEEN IN THEIR CLIPS. " if m["id"] in seen else "general, not checked in their clips. "
        say(m, f"mistake '{e(m['name'])}': {own}How it looks: {e(b['indicator']['text'])} May come from: {'; '.join(cause)}. " + (f"Fix: {e(f['fix'])} Cue: {e(f['cue'])} " + (f"Other choice: {e(f['alternative'])}" if f.get("alternative") else "") if f else ""))
    for x in T:
        b = x["body"]
        P = b.get("phases") or {k: b[k] for k in ("prep", "feet", "contact", "follow", "recover") if k in b}
        use = b.get("use_when") or b.get("use") or []
        goal = b.get("objective") or b.get("goal") or b.get("desc")
        say(x, f"shot '{e(x['name'])}' / '{x['name']['ar']}' ({x['level']}): {e(goal)} Use when: {' '.join(map(e, use[:2]))} Steps: {' '.join(e(v) for v in P.values() if isinstance(v, dict) and 'en' in v)}")
    D = list({d["id"]: d for d in [*(d for m in errs[:2] for d in drills_for(store, m["id"], profile)[:2]), *(d for d in take("drill", 2) if safe(d, profile) and fits(d, profile))]}.values())[:3]
    for d in D:
        b = d["body"]
        say(d, f"drill '{e(d['name'])}' / '{d['name']['ar']}', {b['players']} player(s), {b['duration_min']} min: {' '.join(map(e, b['steps']))} Dose: {e(b['dosage'])}. Done right when: {e(b['success_criteria'])}")
    for s in take("scenario", 1):
        say(s, f"situation '{e(s['name'])}': " + " ".join(f"{'SUGGESTED' if o['recommended'] else 'Option'}: {e(o['name']).rstrip('.')}. {e(o['why'])} Cost: {e(o['trade_off'])}" for o in s["body"]["options"]))
    for s in [] if tech else take("study", 2):      # سؤال عن إصابة أو تعب ذهني: الجواب دراسة، مو ضربة
        if s["body"].get("found"):
            say(s, f"study '{e(s['name'])}', {s['body']['who']} players: {e(s['body']['found'])} Limits: {e(s['body']['limits'])}")
    for i in [x["id"] for x in T] or tech:
        for s in store.near(i, "informs", back=True, limit=6):
            if s["body"].get("found") and "k9" not in ids:
                say(s, f"study, {s['body']['who']} players: {e(s['body']['found'])} Limits: {e(s['body']['limits'])}")
                break
    for i in tech[:1] or [x["id"] for x in T[:1]]:
        for v in store.near(i, "shown_in", limit=2):
            say(v, f"video to watch, by {v['body']['creator']}, matched by {'its title' if v['body'].get('matched_by') == 'title' else 'a written summary'} and not watched by us in full: {v['name']['en']}")
    if LAW & set(ws):      # سؤال عن القانون: النص الرسمي أول، ومنفصل عن نصيحة اللعب
        for x in [x for x in store.search(q, ("rule",), 4) if x["match"] >= 2][:2]:
            b = x["body"]
            say(x, f"official rule '{e(x['name'])}' ({b['scope']}, {b['edition']}; article: {b['ref']}): {e(b['text'])}")
    if not LAW & set(ws):
        for x in [x for x in store.search(q, ("choice", "movement"), 6) if x["match"] >= 2 and x["match"] >= len(ws) / 2][:2]:
            b = x["body"]
            say(x, f"shot choice rule '{e(x['name'])}': {e(b['why'])} Unless: {e(b['unless'])}" if x["kind"] == "choice" else f"movement '{e(x['name'])}': {e(b['goal'])} {' '.join(map(e, b['seq']))} Cue: {e(b['cue'])}")
    if not L:
        return "", {}, "general"
    kind = "mistake" if errs and (seen or not T) else "shot"
    head = "Coaching library entries found for this question. No certified coach has reviewed them."
    clean = "\n".join(" ".join(x.replace("<", " ").replace(">", " ").split()) for x in [head, *L])
    return f"<library>\n{clean}\n</library>", ids, kind


def label(x: dict) -> dict:
    return EVIDENCE.get(x["evidence"], dict(en=x["evidence"], ar=x["evidence"]))
