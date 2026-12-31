"""واجهة المحرك (JSON): بحث، ضربة على مراحلها، قوانين، قرار، وملخص الدليل. لصاحب الحساب بس، وبدون أي نداء ذكاء."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from padel import dna
from padel.library import KINDS, STATE, coach, engine
from padel.library.decide import KEYS, Rules, decide, from_clip
from padel.library.store import STATES, Store, state

# المقترح في صفحة المقطع ← نفس الضربة في المكتبة
SAME = {"bandeja": "bandeja", "slow": "bandeja", "safe": "bandeja", "behind": "bandeja", "smash": "smash_flat", "placed": "smash_flat", "glass": "leave_glass", "pass": "leave_glass", "leave": "leave_glass", "gancho": "gancho", "bounce": "leave_glass", "high_fh": "volley_deep", "high_bh": "volley_deep", "low_fh": "volley_deep", "low_bh": "volley_deep", "block": "volley_block"}
HIDE = ("plan", "dataset")


class Ask(BaseModel):
    situation: dict[str, str] = Field(default_factory=dict, max_length=30)
    q: str = Field("", max_length=300)
    player: str = Field("", max_length=64)


def small(x: dict) -> dict:
    return dict(id=x["id"], kind=x["kind"], name=x["name"], category=x["category"], level=x["level"], state=state(x), support=coach.label(x))


def clip_plays(rules: Rules, r: dict) -> list[dict]:
    """لكل ضربة قريناها: الخيارات اللي تسندها المكتبة في نفس الموقف. ما نضيف مقترح ثاني يناقض الصفحة: نعلّم المقترح فوق، والباقي خيارات مقبولة."""
    out = []
    for s in r["shots"]:
        got = from_clip(s)
        if not got:
            continue
        d = decide(rules, got[0], allow=got[1])
        A = [a for a in [d["best"], *d["also"]] if a and a["because"]]
        c, o = s.get("choice") or {}, (s.get("read") or {}).get("options") or {}
        top = SAME.get(o.get("best") or (c.get("best") or {}).get("key") or "", "")
        if d["v"] == "ok" and A:
            out.append(dict(s=s, top="gkb.a." + top, options=A, missing=[KEYS[k] for k in d["missing"] if k != "opp" or not (s.get("place") or {}).get("rivals")][:5]))      # الخصمين بنص ملعبهم: مكانهم معروف، بس ما فيه قاعدة له
    return out


# الضربة اللي عرفناها ← درسها في المكتبة. الجهة تفرق في الفولي والأرضية، ولو ما بانت ما نخمّن
LESSON = {"smash": "flat_smash", "bandeja": "bandeja", "vibora": "vibora", "serve": "serve", ("volley", "forehand_side"): "forehand_volley", ("volley", "backhand_side"): "backhand_volley",
          ("ground", "forehand_side"): "forehand", ("ground", "backhand_side"): "backhand"}
STEPS = (("prep", "preparation"), ("feet", "feet"), ("contact", "contact"), ("recover", "recovery"))
# كم ثانية قبل الضربة يوصل المضرب لمستوى الراس. قريناها بالعين من دروس مدربين، لقطة لقطة: (من، إلى، عدد المدربين)
EARLY = {"bandeja": (0.95, 1.35, 3), "vibora": (0.85, 0.9, 2)}


def clip_lessons(lib: Store, r: dict) -> list[dict]:
    """درس قصير لكل نوع ضربته، من المكتبة. كلام عام عن الضربة، مو شيء شفناه عليك. ومعه توقيت يدك جنب توقيت المدربين إذا عرفنا لحظة الضربة."""
    out: dict[str, dict] = {}
    for s in r["shots"]:
        kind = s.get("kind") or r["shot"]
        side = next((e["key"] for e in (s.get("who") or {}).get("signs") or [] if e["key"] in ("forehand_side", "backhand_side")), "")
        tech = LESSON.get(kind) or LESSON.get((kind, side))
        x = lib.get("gkb.t." + tech) if tech else None
        if not x:
            continue
        b = x["body"]
        F = {**b, **(b.get("phases") or {})}
        g = out.setdefault(x["id"], dict(id=x["id"], name=x["name"], steps=[v for ks in STEPS if (v := next((F[k] for k in ks if isinstance(F.get(k), dict)), None))], early=EARLY.get(kind), times=[]))
        up = (s.get("values") or {}).get("hand_up_s")
        if g["early"] and up is not None and s.get("sure") and s.get("how") in ("ball", "you", "sound"):
            g["times"].append(dict(id=s["id"], t=s["t"], up=round(up, 1), late=up < g["early"][0] - 0.15))        # الفرق الصغير من تقريب الوقت، ما نعلّق عليه
    return [g for g in out.values() if g["steps"]]


def add(app: FastAPI, lib: Store, rules: Rules, person, clips_of, weak_of) -> None:
    ok = lambda x: JSONResponse(x, headers={"Cache-Control": "private, no-store"})

    def who(pid: str) -> tuple[dict, list[str]]:
        """لاعبه هو بس. لاعب غيره يرجع 404 من person."""
        return (person(pid)["profile"], weak_of(dna.build(clips_of(pid)))) if pid else ({}, [])

    def known(s: dict[str, str]) -> dict[str, str]:
        if bad := [k for k, v in s.items() if k not in STATE or v not in STATE[k]]:
            raise HTTPException(422, "وصف الموقف فيه كلمة ما نعرفها: " + ", ".join(bad)[:120])
        return s

    @app.get("/api/library/options")
    def options() -> Any:
        return ok(dict(situation={k: dict(name=KEYS[k], values=v) for k, v in STATE.items()}, kinds=[k for k in KINDS if k not in HIDE], states=STATES))

    @app.get("/api/library/search")
    def search(q: str, kind: str = "", limit: int = 10) -> Any:
        if kind and (kind not in KINDS or kind in HIDE):
            raise HTTPException(422, "نوع غير معروف")
        return ok([dict(small(x), match=x["match"]) for x in lib.search(q[:200], (kind,) if kind else tuple(k for k in KINDS if k not in HIDE), max(1, min(limit, 30)))])

    @app.get("/api/library/rules")
    def official(group: str = "") -> Any:
        return ok([dict(small(x), text=x["body"]["text"], ref=x["body"]["ref"], scope=x["body"]["scope"], edition=x["body"]["edition"], url=x["body"]["url"], group=x["body"]["group"], exceptions=[e["id"] for e in lib.near(x["id"], "exception_to", True)]) for x in lib.all("rule") if not group or x["body"]["group"] == group])

    @app.get("/api/library/technique/{iid}")
    def technique(iid: str) -> Any:
        p = engine.profile(lib, iid)
        if not p:
            raise HTTPException(404, "الضربة غير موجودة")
        chain = lambda c: dict(id=c["mistake"]["id"], name=c["mistake"]["name"], symptom=c["symptom"], effect=c["effect"], causes=[small(x) for x in c["causes"]], fix=c["fix"] and dict(small(c["fix"]), text=c["fix"]["body"]["fix"]), drills=[small(x) for x in c["drills"]])
        return ok(dict(small(p["technique"]), phases=[dict(id=q["phase"]["id"], name=q["phase"]["name"], general=q["phase"]["body"]["goal"], cue=q["phase"]["body"]["cue"], here=q["do"], known=q["own"], measured=q["phase"]["body"]["method"], signs=[small(x) for x in q["signs"]], movements=[small(x) for x in q["moves"]], mistakes=[chain(c) for c in q["mistakes"]]) for q in p["phases"]],
                       signs=[small(x) for x in p["signs"]], other_mistakes=[chain(c) for c in p["other"]], no_source_for=p["empty"]))

    @app.get("/api/library/item/{iid}")
    def item(iid: str) -> Any:
        x = lib.get(iid)
        if not x or x["kind"] in HIDE:
            raise HTTPException(404, "العنصر غير موجود")
        return ok(dict(small(x), version=x["version"], body=x["body"], reviewer=x["reviewer"], sources=[{k: s[k] for k in ("id", "title", "publisher", "url", "licence", "access")} for s in x["sources"]], links=[dict(rel=l["rel"], id=l["dst"] if l["out"] else l["src"], out=bool(l["out"])) for l in lib.links_of(iid) if l["status"] not in ("draft", "rejected", "deprecated")]))

    @app.post("/api/library/decide")
    def choose(a: Ask) -> Any:
        p, weak = who(a.player)
        return ok(decide(rules, known(a.situation), p, weak))

    @app.post("/api/library/brief")
    def evidence(a: Ask) -> Any:
        if not a.q.strip() and not a.situation:
            raise HTTPException(422, "اكتب سؤالك أو الموقف")
        p, weak = who(a.player)
        return ok(engine.brief(lib, rules, a.q, known(a.situation) or None, p, weak))
