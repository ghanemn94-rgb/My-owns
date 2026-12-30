"""من القياس إلى نصيحة: وش أهم شيء، ووش صار قبله، ووش تمرينه. كل كلام مربوط بضربة شفناها."""

from __future__ import annotations

from .. import knowledge as K
from . import measure
from .measure import INDICATORS

ORDER = {"prep": 0, "contact": 1, "finish": 2}
STAGE = {"preparation": "prep", "feet": "prep", "position": "prep", "decision": "prep", "grip": "prep", "racket": "prep", "body": "contact", "swing": "contact", "contact": "contact", "outcome": "finish", "recovery": "finish", "follow_through": "finish"}

# كم يأثر على الضربة، من واقع شرح المرجع لكل غلط (رأينا، مو دراسة). نستعمله للترتيب بس وما نعرضه رقم
IMPACT = {"missed_ball": 3, "late_racket": 3, "moving_back": 3, "above_head": 3, "wide_contact": 2, "low_contact": 2, "not_side_on": 2, "chest_open": 2, "off_balance": 2, "low_elbow": 2, "hand_low_ready": 2, "high_backswing": 2}
MOVING = 0.25           # ثانية قبل الضربة. إذا وسط جسمك للحين يتحرك وقتها فما ثبت
AREAS = {"technique": ("not_side_on", "chest_open", "no_free_hand", "late_racket", "low_elbow", "low_contact", "wide_contact", "above_head", "missed_ball", "hand_low_ready", "high_backswing"),
         "position": ("moving_back", "off_balance", "one_leg", "no_recovery")}


def _before(s: dict, key: str) -> list[str]:
    """وش شفنا في نفس الضربة قبل هالغلط وممكن جرّه. قياس، مو استنتاج."""
    at = ORDER[INDICATORS[key]["phase"]]
    out = [k for k, c in s["checks"].items() if c["v"] == "issue" and ORDER[INDICATORS[k]["phase"]] < at]
    m = (s.get("phases") or {}).get("move")
    if m and s["t"] - m[1] < MOVING and key not in ("moving_back", "no_recovery"):
        out.append("still_moving")
    return out


def areas(A: dict) -> dict[str, dict]:
    """ثلاث أحكام منفصلة: التنفيذ، والمكان والرجوع، والقرار. كلام مو أرقام، ومعه كم نقطة قدرنا نشوفها من كم."""
    out = {}
    for a, keys in AREAS.items():
        C = [c["v"] for s in A["shots"] for k, c in s["checks"].items() if k in keys]
        out[a] = dict(v="unknown" if not any(v != "unknown" for v in C) else "issue" if "issue" in C else "clean", seen=sum(v != "unknown" for v in C), of=len(C))
    C = [s["choice"]["v"] for s in A["shots"] if s.get("choice")]
    known = [v for v in C if v != "unknown"]
    return out | dict(decision=dict(v="unknown" if not known else "risky" if "risky" in known else "depends" if set(known) & {"depends", "other"} else "fits", seen=len(known), of=len(C)))


def _sure(seen: int, conf: float, mixed: float) -> str:
    """ضربة وحدة ما تكفي لحكم، مهما كانت واضحة."""
    if mixed > 0.3 or seen < 2:
        return "low"
    return "high" if seen >= 3 and conf >= 0.55 else "medium"


def _lead(A: dict, C: dict) -> dict | None:
    """السبب اللي نبدأ فيه: الأكثر تكرار بين ضربات المقطع، والأبدر إذا تساووا."""
    if not C:
        return None
    n = {k: [r for r, c in C.items() if c["first"] == k] for k in {c["first"] for c in C.values()}}
    k = max(n, key=lambda k: (len(n[k]), -list(C).index(n[k][0])))
    known = sum((s.get("read") or {}).get("cause", {}).get("v", "unknown") != "unknown" for s in A["shots"])
    return dict(cause=k, shot=n[k][0], refs=n[k], n=len(n[k]), seen=known, cue=C[n[k][0]]["cue"], drill=C[n[k][0]]["drill"])


def advise(A: dict, profile: dict, review: dict | None, past: list[dict]) -> dict:
    shot, S = A["shot"], {s["id"]: s for s in A["shots"]}
    conf = sum(s["conf"] for s in A["shots"]) / max(len(A["shots"]), 1)
    issues, strong, unknown = [], [], []
    G = measure.groups(A)
    for kind, k, c in [(kind, k, c) for kind, g in G.items() for k, c in measure.summary(g).items()]:
        m = K.mistake_for(kind, k)
        guess = not all(s.get("sure", True) for s in G[kind] if s["id"] in c["refs"])       # حكمنا بقواعد نوع خمنّاه
        if c["v"] in ("issue", "some") and m:
            if any(i["mistake"] == m["id"] for i in issues):
                continue            # مؤشرين لنفس الغلط، نقوله مرة وحدة
            issues.append(dict(mistake=m["id"], shot=kind, key=k, n=c["issue"], seen=c["seen"], refs=c["refs"], phase=c["phase"], sure="low" if c["v"] == "some" or guess else _sure(c["seen"], conf, A["mixed"]), src="code",
                               t={r: S[r]["checks"][k]["t"] for r in c["refs"]}, chain=sorted({x for r in c["refs"] for x in _before(S[r], k)}), goal=4, before=sum(any(p["mistake"] == m["id"] for p in q["priorities"]) for q in past), clips=sum(kind in (q.get("kinds") or [q.get("shot", kind)]) for q in past)))
        elif c["v"] == "ok":        # حقيقة وحدة بانت سليمة. مو مدح للضربة
            strong.append(dict(key=k, shot=kind, n=c["ok"], seen=c["seen"], refs=c["good"]))
        else:
            unknown.append(dict(key=k, shot=kind, why=c["why"]))
    ok = {k for k, c in A["summary"].items() if c["v"] == "ok"}
    for f in (review or {}).get("findings", []):
        m = K.index().get(f["mistake"])
        # القياس الواضح يغلب المحلل، واللي قسناه ما نكرره
        if not m or m["category"] != shot or set(m["indicators"]) & (ok | {i["key"] for i in issues if i["key"]}) or any(i["mistake"] == m["id"] for i in issues):
            continue
        issues.append(dict(mistake=m["id"], shot=shot, key=None, n=len(f["shots"]), seen=len(A["shots"]), refs=f["shots"], phase=STAGE.get(m["phase"], "contact"), sure="low" if f["sure"] == "low" else _sure(len(A["shots"]), conf, A["mixed"]),
                           src="ai", note=f["seen"], cause=f.get("cause", ""), t={r: S[r]["t"] for r in f["shots"]}, before=sum(any(p["mistake"] == m["id"] for p in q["priorities"]) for q in past), clips=len(past)))
    # الأولوية: اللي تكرر أكثر، وإذا تساووا فاللي يصير أول في الحركة لأنه ممكن يجر اللي بعده
    rank = {"high": 0, "medium": 1, "low": 2}
    # اللعبة قبل التنفيذ: إذا السبب في حركتك أو اختيارك، فملاحظات الجسم في نفس الضربة تجي بعده
    C = {s["id"]: s["read"]["cause"] for s in A["shots"] if (s.get("read") or {}).get("cause", {}).get("v") == "found"}
    for i in issues:
        i["after"] = bool(i["refs"]) and all(r in C and i["key"] in C[r]["after"] for r in i["refs"])
    issues.sort(key=lambda i: (i["after"], rank[i["sure"]], -round(i["n"] / max(i["seen"], 1) * IMPACT.get(i["key"], 1), 1), ORDER[i["phase"]]))
    top = issues[:3]
    told: set = set()               # نفس الشيء ما نعيده تحت كل ملاحظة
    for i in top:
        i["chain"] = [x for x in i.get("chain") or [] if x not in told]
        told |= set(i["chain"])
    chain = sorted(top, key=lambda i: ORDER[i["phase"]])
    root = dict(first=chain[0]["mistake"], then=[i["mistake"] for i in chain[1:] if ORDER[i["phase"]] > ORDER[chain[0]["phase"]]]) if chain else None
    allowed = K.drills(shot, profile)
    drills = list(dict.fromkeys(d for i in top for d in K.get(i["mistake"])["drills"] if d in K.drills(i["shot"], profile)))
    drills = list(dict.fromkeys([d for d in dict.fromkeys(c["drill"] for c in C.values()) if d and d in K.drills("volley", profile)] + drills))
    if not drills:
        drills = [d for d in allowed][:1]
    hit = {i["mistake"] for i in top}
    scen = sorted(K.scenarios(shot), key=lambda s: -len(hit & set(s["related_mistakes"])))
    return dict(kb=K.version(), lead=_lead(A, C), priorities=top, more=issues[3:], areas=areas(A), strengths=strong, unknown=unknown, root=root, drills=drills[:4], scenarios=[s["id"] for s in scen],
                alternative=(review or {}).get("alternative"), opinion=(review or {}).get("type"), story=(review or {}).get("story", ""), lang=(review or {}).get("lang"), hurt=bool(set(profile.get("injuries") or []) & (K.ARM | {"back"})))
