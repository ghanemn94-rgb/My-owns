"""محرك المعرفة: ملف التكنيك لكل ضربة، والاسترجاع بخطواته، وفحص إن كل كلام وراه دليل.

ما ننادي ذكاء هنا. النماذج تشرح بعدين من نتيجة brief، ومعرفات المكتبة فيها.
"""

from __future__ import annotations

import time

from . import coach
from .decide import KEYS, Rules, decide
from .search import shots, words
from .store import Store, state

# من وين يجي غلط كل مرحلة. أغلاط المكان والقرار والشريك مو من التنفيذ، فتجي قبله
PHASE_OF = {"position": "start", "feet": "adjust", "preparation": "preparation", "body": "loading", "racket": "acceleration", "contact": "contact", "follow": "follow", "follow_through": "follow", "recover": "recovery", "recovery": "recovery"}
FIRST = {"decision": 0, "partner": 1, "position": 1, "feet": 2, "preparation": 3, "body": 4, "racket": 5, "contact": 5, "follow": 6, "follow_through": 6, "recover": 6, "recovery": 6}


def profile(store: Store, tech: str) -> dict | None:
    """الضربة على 14 مرحلة: وش الهدف، وش تسوي، وش يبان، وكيف ينقاس، والأغلاط وسببها وتصحيحها وتمرينها. اللي ما له مصدر نقول ما له مصدر."""
    x = store.get(tech)
    if not x or x["kind"] != "technique":
        return None
    b = x["body"]
    F = {**b, **(b.get("phases") or {})}
    wrong: dict[str, list] = {}
    for m in store.near(tech, "affects", True, 200):
        wrong.setdefault(PHASE_OF.get(m["body"].get("phase"), "other"), []).append(m)
    signs: dict[str, list] = {}
    for i in store.near(tech, "shows", True, 60):
        signs.setdefault(i["body"].get("phase") or "", []).append(i)
    out = []
    for p in sorted(store.all("phase"), key=lambda p: int(p["body"]["order"])):
        do = [F[k] for k in p["body"]["field"] if isinstance(F.get(k), dict)] if p["body"].get("field") else []
        key = p["id"].removeprefix("gkb.o.")
        out.append(dict(phase=p, do=do, own=bool(do), signs=signs.get(key, []), moves=store.near(p["id"], "covered_by"), mistakes=[_chain(store, m) for m in wrong.get(key, [])]))
    return dict(technique=x, phases=out, signs=signs.get("", []), other=[_chain(store, m) for m in wrong.get("other", [])], empty=[q["phase"]["id"] for q in out if not q["own"]])


def _chain(store: Store, m: dict) -> dict:
    """غلط ← كيف يبان ← أسبابه الممكنة ← أثره ← تصحيحه ← تمرينه ← كيف تعرف إنك صلحته."""
    fix = store.near(m["id"], "fixed_by")
    drills = [d for f in fix for d in store.near(f["id"], "practised_by")]
    return dict(mistake=m, symptom=(m["body"].get("indicator") or {}).get("text"), causes=store.near(m["id"], "caused_by"), effect=m["body"].get("effect"), fix=fix[0] if fix else None, drills=drills, success=[d["body"].get("success_criteria") for d in drills])


def order(store: Store, mistakes: list[str], most: int = 2) -> dict:
    """بأي غلط نبدأ؟ القرار والمكان أول، ثم الرجول، ثم التجهيز، والتنفيذ آخر شي. وما نقول تصحيحين يتعارضون."""
    M = [m for m in (store.get(i) for i in dict.fromkeys(mistakes)) if m and m["kind"] == "mistake"]
    M.sort(key=lambda m: FIRST.get(m["body"].get("phase"), 5))
    with store.db._conn() as c:
        bad = {frozenset(r) for r in c.execute("SELECT src,dst FROM kb_link WHERE rel='contradicts'")}
    out, held, used = [], [], []
    for m in M:
        fix = [f["id"] for f in store.near(m["id"], "fixed_by")]
        if len(out) >= most or any(frozenset((f, u)) in bad for f in fix for u in used):
            held.append(m["id"])
            continue
        used += fix
        out.append(_chain(store, m))
    return dict(now=out, later=held)


def brief(store: Store, rules: Rules, q: str = "", situation: dict | None = None, player: dict | None = None, weak: list[str] = (), seen: list[dict] = (), allow: set[str] | None = None, limit: int = 6) -> dict:
    """كل اللي يحتاجه الجواب، من غير نموذج.

    الموقف ← الضربة ← القوانين ← التكنيك ← التكتيك ← اللاعب ← سجله ← الممكن ← الترتيب ← ملاحظات الفيديو ← الناقص ← فحص الدليل
    seen: ملاحظات من المقطع [{id, text}]. الكلام الشخصي ما ينقبل إلا معها.
    """
    t0, p = time.perf_counter(), player or {}
    ids: dict[str, dict] = {}

    def use(x: dict | None, role: str) -> None:
        if x and x["id"] not in ids:
            ids[x["id"]] = dict(id=x["id"], kind=x["kind"], role=role, name=x["name"], state=x["state"] if "state" in x else state(x))

    tech = [i for i in shots(words(q)) if store.get(i)] if q else []
    law = store.search(q, ("rule",), 3) if q else []
    for x in law:
        if x["match"] >= 2:
            use(x, "rule")
    choice = decide(rules, situation, p, weak, allow) if situation else None
    if choice:
        use(choice.get("law"), "rule")
        for n, a in enumerate(x for x in [choice["best"], *choice["also"]] if x):
            use(a, "recommended" if not n else "alternative")
            for r in a["because"]:
                use(r, "reason")
            for r in a["techniques"][:2]:
                use(r, "technique")
        tech = tech or [r["id"] for r in (choice["best"] or {}).get("techniques", [])]
    for i in tech[:2]:
        use(store.get(i), "technique")
    if q:
        for x in store.search(q, ("mistake", "scenario", "movement", "term", "drill"), limit):
            if tech or x["match"] >= 2:
                use(x, x["kind"])
    first = order(store, list(weak), 1)["now"] if weak else []
    for c in first:
        use(c["mistake"], "own_mistake")
        use(c["fix"], "fix")
        for d in [d for d in c["drills"] if coach.safe(d, p) and coach.fits(d, p)][:2]:
            use(d, "drill")
    missing = [dict(key=k, name=KEYS[k]) for k in (choice or {}).get("missing", [])]
    v = "insufficient" if not ids or choice and choice["v"] == "insufficient" and not q else "ok"
    return dict(v=v, sure=(choice or {}).get("sure") or ("supported" if any(x["state"] != "ai_unverified" for x in ids.values()) else "insufficient"), used=list(ids.values()), decision=choice, first=first, missing=missing, seen=[x["id"] for x in seen], ms=round((time.perf_counter() - t0) * 1000, 1))


def validate(store: Store, claims: list[dict], seen: list[dict] = ()) -> list[dict]:
    """claims: [{text, knowledge: [ids], seen: [ids], about: player|general}] ← نفسها ومعها ok والسبب.

    - لازم مرجع حي في المكتبة. المرفوض والمسودة والموقف ما ينفع.
    - الكلام عن اللاعب نفسه لازم له ملاحظة من مقطعه.
    - اللي مصدره من عندنا ينعرض كاقتراح، مو حقيقة.
    """
    have = {x["id"] for x in seen}
    out = []
    for c in claims:
        K = [store.get(i) for i in c.get("knowledge") or []]
        why = "no_knowledge" if not K else "dead_knowledge" if None in K else "no_observation" if c.get("about", "player") == "player" and not (c.get("seen") and set(c["seen"]) <= have) else ""
        out.append(c | dict(ok=not why, why=why, tone="suggestion" if not why and all(state(x) == "ai_unverified" for x in K) else "fact" if not why else None))
    return out
