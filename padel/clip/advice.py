"""من القياس إلى نصيحة: وش أهم شيء، ووش صار قبله، ووش تمرينه. كل كلام مربوط بضربة شفناها."""

from __future__ import annotations

from .. import knowledge as K
from . import measure

ORDER = {"prep": 0, "contact": 1, "finish": 2}
STAGE = {"preparation": "prep", "feet": "prep", "position": "prep", "decision": "prep", "grip": "prep", "racket": "prep", "body": "contact", "swing": "contact", "contact": "contact", "outcome": "finish", "recovery": "finish", "follow_through": "finish"}


def _sure(seen: int, conf: float, mixed: float) -> str:
    """ضربة وحدة ما تكفي لحكم، مهما كانت واضحة."""
    if mixed > 0.3 or seen < 2:
        return "low"
    return "high" if seen >= 3 and conf >= 0.55 else "medium"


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
                               t={r: S[r]["checks"][k]["t"] for r in c["refs"]}, before=sum(any(p["mistake"] == m["id"] for p in q["priorities"]) for q in past), clips=sum(kind in (q.get("kinds") or [q.get("shot", kind)]) for q in past)))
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
                           src="ai", note=f["seen"], t={r: S[r]["t"] for r in f["shots"]}, before=sum(any(p["mistake"] == m["id"] for p in q["priorities"]) for q in past), clips=len(past)))
    # الأولوية: اللي تكرر أكثر، وإذا تساووا فاللي يصير أول في الحركة لأنه ممكن يجر اللي بعده
    rank = {"high": 0, "medium": 1, "low": 2}
    issues.sort(key=lambda i: (rank[i["sure"]], -round(i["n"] / max(i["seen"], 1), 1), ORDER[i["phase"]]))
    top = issues[:3]
    chain = sorted(top, key=lambda i: ORDER[i["phase"]])
    root = dict(first=chain[0]["mistake"], then=[i["mistake"] for i in chain[1:] if ORDER[i["phase"]] > ORDER[chain[0]["phase"]]]) if chain else None
    allowed = K.drills(shot, profile)
    drills = list(dict.fromkeys(d for i in top for d in K.get(i["mistake"])["drills"] if d in K.drills(i["shot"], profile)))
    if not drills:
        drills = [d for d in allowed][:1]
    hit = {i["mistake"] for i in top}
    scen = sorted(K.scenarios(shot), key=lambda s: -len(hit & set(s["related_mistakes"])))
    return dict(kb=K.version(), priorities=top, more=issues[3:], strengths=strong, unknown=unknown, root=root, drills=drills[:4], scenarios=[s["id"] for s in scen],
                alternative=(review or {}).get("alternative"), story=(review or {}).get("story", ""), lang=(review or {}).get("lang"), hurt=bool(set(profile.get("injuries") or []) & (K.ARM | {"back"})))
