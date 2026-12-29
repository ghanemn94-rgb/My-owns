"""الفيبورا من مكتبة التطبيق إلى نفس شكل kb.json، عشان تحليل المقطع يستعملها. ما نكتب معلومة جديدة إلا (وش أثره).

python tools/library_export.py && python tools/knowledge_vibora.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
L = json.loads((ROOT / "docs/data/library.json").read_text(encoding="utf-8"))
ITEM = {x["id"]: x for x in L["items"]}
SRC = {x["id"]: x for x in L["sources"]}
near = lambda i, rel: [ITEM[x["dst"]] for x in L["links"] if x["src"] == i and x["rel"] == rel and x["dst"] in ITEM]
# وش نقدر نشوفه من الجسم لكل غلط. الباقي للمحلل الذكي
SEE = {"chest_open": ["chest_open", "not_side_on"], "contact_wrong": ["above_head"], "wrong_ball": ["moving_back"]}
EFFECT = {
    "chest_open": ("Your body has already used its turn, so only the arm is left and the side spin goes.", "جسمك خلص لفته قبل الضربة، فتبقى ذراعك لحالها ويروح اللف الجانبي."),
    "arm_speed": ("Your shoulder and elbow carry the load, and you do not get back to the net.", "الحمل كله على كتفك وكوعك، وما ترجع للشبكة."),
    "contact_wrong": ("The ball goes down flat, without the low side bounce.", "الكورة تنزل عادية بدون النطة الجانبية الواطية."),
    "fast_bandeja": ("It comes off the glass at a comfortable height for them.", "ترجع من الزجاج بارتفاع مريح لهم."),
    "middle": ("They get an easy ball in the middle.", "توصلهم كورة سهلة في النص."),
    "wrong_ball": ("You take a big risk from far back, and you leave the net.", "مغامرة كبيرة من ورا، وتترك الشبكة."),
}

def common(x: dict) -> dict:
    return dict(id=x["id"], category="vibora", name=x["name"], sources=[s for s in x["sources"]], evidence=x["evidence"], origin=x["origin"], review=dict(status="not_reviewed", reviewer=None, date=None), open_coach_question=False)


out: dict = dict(techniques=[], mistakes=[], drills=[], scenarios=[])
t = ITEM["gkb.t.vibora"]
b = t["body"]
out["techniques"].append(common(t) | dict(level=t["level"], description=b["desc"], objective=b["goal"], use_when=b["use"], avoid_when=b["avoid"],
                                          phases=dict(preparation=b["prep"], feet=b["feet"], body=b["body"], racket=b["racket"], contact=b["contact"], follow_through=b["follow"], recovery=b["recover"])))
want: dict = {}
for k, e in EFFECT.items():
    m = ITEM[f"gkb.m.vibora.{k}"]
    c, = near(m["id"], "fixed_by")
    D = [d for d in near(c["id"], "practised_by") if d["kind"] == "drill" and d["level"] and not d["id"].startswith("gkb.d.match.")]
    want |= {d["id"]: d for d in D}
    out["mistakes"].append(common(m) | dict(techniques=[t["id"]], phase=m["body"]["phase"], indicator=m["body"]["indicator"], indicators=SEE.get(k, []), likely_causes=[x["name"] for x in near(m["id"], "caused_by")],
                                            effect=dict(en=e[0], ar=e[1]), correction=c["body"]["fix"], cue=c["body"]["cue"], alternative_decision=c["body"].get("alternative"), drills=[d["id"] for d in D], metric=(near(m["id"], "measured_by") or [dict(id=None)])[0]["id"]))
want |= {i: x for i, x in ITEM.items() if x["kind"] == "drill" and x["category"] == "vibora" and x["level"] and not i.startswith("gkb.d.match.")}
for i, d in sorted(want.items()):
    q = d["body"]
    out["drills"].append(common(d) | dict(level=d["level"], hurts=q.get("hurts") or [], load=q.get("load", 2), **{k: q.get(k) for k in ("objective", "steps", "duration_min", "dosage", "players", "common_mistakes", "success_criteria", "equipment")}, metric=None))
for x in ITEM.values():
    if x["kind"] == "scenario" and x["category"] == "vibora":
        out["scenarios"].append(common(x) | dict(situation=x["name"], options=x["body"]["options"], related_mistakes=[]))
used = {s for v in out.values() for x in v for s in x["sources"]}
out["sources"] = [dict(id=i, title=SRC[i]["title"], url=SRC[i]["url"], publisher=SRC[i]["publisher"], kind=SRC[i]["kind"], licence=SRC[i]["licence"]) for i in sorted(used)]
(ROOT / "padel/knowledge/vibora.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print({k: len(v) for k, v in out.items()})
