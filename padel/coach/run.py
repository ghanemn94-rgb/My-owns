"""من القياسات إلى تقرير كامل محفوظ في report.json."""

from __future__ import annotations

from datetime import date
from typing import Callable

from .. import benchmark, clips
from ..profile import FREQ, GOALS, INJURIES, OTHER_SPORT
from ..shots import LABELS
from ..storage import MatchFiles
from . import facts as F
from . import level, plan, review, write
from .claude import Budget, Claude, CoachError, OverBudget, available

SIDE = {"right": "اليمين", "left": "اليسار"}


def who_text(profile: dict, analysis: dict) -> str:
    bits = [f"اللاعب تحت التحليل يلعب جهة {SIDE[analysis['side']]} ويده {'اليمنى' if analysis['hand'] == 'right' else 'اليسرى'}."]
    if profile.get("other_sport") not in (None, "none"):
        bits.append(f"خلفيته: {OTHER_SPORT[profile['other_sport']]}.")
    return " ".join(bits)


ENGLISH = "Language: this player reads English. Write every text field in short, plain English and ignore any instruction to write in Arabic. Exception: the talk fields stay in spoken Saudi Arabic, because the coach voice is Arabic."


def missing(analysis: dict, T: dict | None, sk: list[dict]) -> list[str]:
    out = []
    if analysis["grade_info"]["missing"]:
        out.append(analysis["grade_info"]["missing"])
    out += (analysis.get("quality") or {}).get("why", [])
    if T is None:
        out.append("المحلل الذكي مو مشغّل: ما حكمنا على جودة الضربات ولا من كسب كل نقطة.")
    else:
        if T["known"] < T["rallies"]:
            out.append(f"{T['rallies'] - T['known']} من {T['rallies']} نقطة ما قدرنا نتأكد كيف انتهت.")
        out += [f"{a['name']}: ما شفنا ضربات كافية." for a in sk if not a["ok"]]
    out.append("دوران الكرة وسرعتها ونقطة ارتدادها: ما نقيسها من كاميرا وحدة.")
    if analysis["mix"]:
        out.append("نوع الضربة وتوقيتها تقديرية لين نقيس دقتها على مباراة معلّمة يدويًا.")
    return list(dict.fromkeys(out))


def coach(files: MatchFiles, profile: dict, context: dict, corrections: list[dict] | None = None, client: Claude | None = None,
          tick: Callable[[str, float], None] = lambda s, p: None, use_claude: bool | None = None) -> dict:
    A = files.read_json("analysis.json")
    on = (client is not None or available()) if use_claude is None else use_claude
    english = context.get("lang") == "en"
    notes: list[str] = []
    R: dict = {}
    T = None
    if on:
        client = client or Claude(Budget())
        tick("المحلل يراجع نقاطك", 0.02)
        try:
            R, notes = review.review_all(files, A, who_text(profile, A) + ("\n" + ENGLISH if english else ""), client, lambda p: tick("المحلل يراجع نقاطك", 0.02 + 0.68 * p))
        except CoachError as e:     # مشكلة في المفتاح أو الرصيد ما تضيع عليك باقي التقرير
            on, notes = False, [f"المحلل الذكي ما اشتغل: {e} هذا تقرير من القياسات فقط. صلّح المشكلة وحدّث التقرير."]
    if on:
        R = {k: v for k, v in R.items() if any(r["id"] == k for r in A["rallies"])}
        for r in R.values():  # أي نص فيه رقم مخترع ينشال
            r["comment"] = "" if F.check_text(r["comment"], {}) else r["comment"]
            for s in r["shots"]:
                s["note"] = "" if F.check_text(s["note"], {}) else s["note"]
        F.apply_corrections(R, corrections or [])
        T = F.tally(A, R)
    lv, sk = level.official(profile), level.skills(T)
    facts = F.build(A, T)
    cands = F.candidates(A, T)
    tick("نكتب التقرير", 0.72)
    rt = None
    if on and T and T["shots"]:
        try:
            rt, more = write.compose(client, A, R, T, facts, cands, profile, context, ENGLISH if english else "")
            notes += more
        except (CoachError, OverBudget) as e:
            notes.append(f"النص الكامل ما انكتب: {e} طلعنا لك تقرير من القياسات.")
    rt_ai = bool(rt and rt.priorities)
    if not rt_ai:
        rt = write.offline(A, T, facts, cands, profile)
    ids = write.evidence_ids(A, R)
    ok = set(plan.allowed(profile))
    rt = write.clean(rt, facts, ids, ok)
    d = rt.model_dump()
    d = _fill(d, facts)
    for p in d["priorities"]:
        p["watch"] = plan.lesson(p, A)
    tick("نجهز المقاطع", 0.88)
    C = clips.choose(A, R, T, d["priorities"])
    clips.make(files, C)
    out = dict(
        made=date.today().isoformat(), lang="en" if english and rt_ai else "ar", name=profile["name"], side=A["side"], side_name=SIDE[A["side"]], text=d, level=lv, skills=sk, grade=A["grade"], grade_info=A["grade_info"],
        compare=A["compare"], heatmap=A["heatmap"], pro_heatmap=A["pro_heatmap"], fatigue=A["fatigue"], play_s=A["play_s"], duration=A["duration"],
        rallies=len(A["rallies"]), my_shots=A["my_shots"], ai=bool(on and T), clips=C, goal=GOALS.get(profile.get("goal") or ""),
        tally=T and {k: (len(v) if isinstance(v, list) else v) for k, v in T.items() if k in ("won", "lost", "my_winners", "my_unforced", "my_forced", "kinds", "rallies", "known", "shots")},
        groups=T and T["groups"], causes=T and {F.CAUSES[k]: len(v) for k, v in sorted(T["causes"].items(), key=lambda x: -len(x[1]))},
        plan=plan.build(d["priorities"], profile, A["fatigue"]), missing=missing(A, T, sk), notes=notes, ask=A["ask"],
        studies=[dict(text=s["text"], doi=s["doi"]) for s in benchmark.studies() if s.get("side") in (None, A["side"])],
        spans={e: clips.span(A, e) for it in d["strengths"] + d["priorities"] + d["strokes"] + d["tactics"] for e in it["evidence"]},
        points=[dict(id=x["id"], t0=x["t0"], t1=x["t1"], n=len(x["shots"]), won=None if not T else True if x["id"] in T["won"] else False if x["id"] in T["lost"] else None,
                     note=R.get(x["id"], {}).get("comment", "")) for x in A["rallies"]],
        labels=LABELS, injuries=[INJURIES[i] for i in profile.get("injuries") or []], pain_now=bool(profile.get("pain_now")), cost=round(client.budget.spent, 3) if client else 0.0, sensor=A.get("sensor"),
        source=benchmark.pro()["source"], pro_clips=benchmark.CLIPS,
    )
    files.write_json("report.json", out)
    if T:
        files.write_json("reviews_final.json", R)
    tick("تقريرك جاهز", 1.0)
    return out


def _fill(x, facts):
    if isinstance(x, str):
        return F.fill(x, facts)
    if isinstance(x, list):
        return [_fill(v, facts) for v in x]
    if isinstance(x, dict):
        return {k: _fill(v, facts) for k, v in x.items()}
    return x
