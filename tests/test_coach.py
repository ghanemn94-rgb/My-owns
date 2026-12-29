import threading
from types import SimpleNamespace as NS

import numpy as np
import pytest

from padel import benchmark, clips
from padel.coach import facts as F
from padel.coach import level, plan, progress, review, write
from padel.coach.claude import Budget, Claude, CoachError, OverBudget
from padel.coach.schema import Item, Priority, RallyReview, ReportText, Stroke, Talk
from padel.metrics import METRICS
from padel.storage import MatchFiles

PROFILE = dict(name="س", side="left", hand="right", train_days=3, injuries=[])


def analysis(grade="A"):
    M = {k: dict(value=v, n=500) for k, v in dict(net_pct=18.0, mid_pct=60.0, partner_gap=6.2, unsync_pct=20.0, overhead_pct=27.0, ground_knee_deg=150.0).items()}
    R = [dict(id=f"r{i:03d}", t0=i * 20.0, t1=i * 20.0 + 12, conf=0.8, me=0, mate=1, me_conf=0.9, end="near", pos=dict(net_pct=10.0 + i, mid_pct=60.0 - i, unsync_pct=20.0, partner_gap=6.0),
              shots=[dict(id=f"s{i}{j}", t=i * 20 + 2.0 + j * 1.5, player=j % 4, team=int(j % 4 > 1), kind="forehand", net_dist=8.0, knee_deg=150.0 + i, contact_h=0.5) for j in range(5)]) for i in range(20)]
    return dict(grade=grade, grade_info=dict(name="", gives="", missing=""), side="left", hand="right", compare=benchmark.compare(M, "left"), metrics=M, rallies=R, my_shots=40,
                fatigue={}, mix={}, heatmap=[], pro_heatmap=[], play_s=200.0, duration=400.0, ask=[], size=[1920, 1080])


def reviews(q=3, cause="late_preparation", n=20):
    ks = ["forehand", "glass_defense", "forehand_volley", "bandeja", "lob"]
    return {f"r{i:03d}": dict(shots=[dict(n=1, id=f"s{i}{j}", kind=ks[(i + j) % 5], quality=q, cause=cause, better="lob" if i % 5 == 0 else "none", note="تجهيزك تأخر", sure="high") for j in (0, 4)],
                              winner="us" if i % 2 else "them", ended_by="me" if i % 4 == 0 else "opponent", how="unforced_error", outcome_sure="high", highlight="none", highlight_id=None, comment="ok")
            for i in range(n)}


def report(**kw):
    base = dict(headline="شغلك على الشبكة", summary="وقتك عند الشبكة {{me.net_pct}} وهدفك {{goal.net_pct}}.", partner="", fitness="",
                strengths=[Item(title="ثبات", text="زين", evidence=["r001"])], strokes=[], tactics=[],
                priorities=[Priority(title="تجهيز", why="تكرر {{cause.late_preparation}} مرات", fix="جهز بدري", cue="بدري", drills=["shadow_prep"], evidence=["s00"])])
    return ReportText(**(base | kw))


def ctx():
    A, R = analysis(), reviews()
    T = F.tally(A, R)
    return A, R, T, F.build(A, T), F.candidates(A, T)


def test_numbers_only_come_from_code():
    A, R, T, facts, _ = ctx()
    ids, ok = write.evidence_ids(A, R), set(plan.allowed(PROFILE))
    assert write._errors(report(), facts, ids, ok) == []
    for bad in ("وقتك 40 مرة", "وقتك ٤٠", "أربعين بالمية", "نص الوقت", "{{me.invented}}"):
        assert write._errors(report(summary=bad), facts, ids, ok), bad
    assert F.fill("{{me.net_pct}}", facts) == "18%"


def test_no_observation_without_real_evidence():
    A, R, T, facts, _ = ctx()
    ids, ok = write.evidence_ids(A, R), set(plan.allowed(PROFILE))
    rt = report(strengths=[Item(title="أ", text="ب", evidence=[]), Item(title="ج", text="د", evidence=["s999"]), Item(title="هـ", text="و", evidence=["r002"])])
    assert len(write._errors(rt, facts, ids, ok)) == 2
    assert [s.title for s in write.clean(rt, facts, ids, ok).strengths] == ["هـ"]
    # ضربة لاعب ثاني ما تصلح دليل
    assert "s01" not in ids and "s00" in ids


def test_what_the_coach_says_follows_the_same_rules():
    A, R, T, facts, _ = ctx()
    ids, ok = write.evidence_ids(A, R), set(plan.allowed(PROFILE))
    good = dict(good="وشغلك عند الشبكة حلو.", problem="بس تتأخر في التجهيز.", why="صارت معك {{cause.late_preparation}} مرات.", fix="لف كتفك على طول.")
    assert write._errors(report(talk=Talk(**good)), facts, ids, ok) == []
    bad = report(talk=Talk(**good | dict(why="صارت معك 12 مرة.", fix="لف كتفك " * 20)))
    assert [e.split(":")[0] for e in write._errors(bad, facts, ids, ok)] == ["talk.why", "talk.fix"]
    assert write.clean(bad, facts, ids, ok).talk.model_dump() == good | dict(why="", fix="")
    lost = report(talk=Talk(**good), priorities=[Priority(title="أ", why="ب", fix="ج", cue="د", drills=["shadow_prep"], evidence=[]), *report().priorities])
    assert write.clean(lost, facts, ids, ok).talk.model_dump() == dict(good=good["good"], problem="", why="", fix="")
    assert write.clean(report(talk=Talk(**good), strengths=[Item(title="أ", text="ب", evidence=["s999"])]), facts, ids, ok).talk.model_dump() == good | dict(good="")
    assert write.clean(report(), facts, ids, ok).talk is None


class FakeAsk:
    def __init__(self, *answers):
        self.answers, self.calls, self.budget = list(answers), 0, Budget(6)

    def ask(self, *a, **k):
        self.calls += 1
        r = self.answers.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def test_compose_retries_then_drops_unproven():
    A, R, T, facts, c = ctx()
    f = FakeAsk(report(summary="زدت 50"), report())
    rt, notes = write.compose(f, A, R, T, facts, c, PROFILE, {})
    assert f.calls == 2 and notes == [] and "me.net_pct" in rt.summary
    f = FakeAsk(report(summary="زدت 50"), report(summary="زدت 50"))
    rt, notes = write.compose(f, A, R, T, facts, c, PROFILE, {})
    assert rt.summary == "" and notes


def test_offline_report_passes_same_checks():
    A = analysis()
    for T in (None, F.tally(A, reviews())):
        facts, c = F.build(A, T), F.candidates(A, T)
        rt = write.offline(A, T, facts, c, PROFILE)
        assert len(rt.priorities) == 3 and len({p.title for p in rt.priorities}) == 3
        assert [x.title for x in rt.strengths] == ["تتحركون سوا أنت وشريكك"]
        assert write._errors(rt, facts, write.evidence_ids(A, {}), set(plan.allowed(PROFILE))) == []


def test_level_is_only_the_players_own_playtomic_number():
    name = lambda v: (level.official(dict(app_level=v))["name"] or {}).get("en")
    assert [name(v) for v in (0, 0.99, 1, 1.49, 1.5, 2.45, 2.5, 3.5, 4.5, 5.4, 5.6, 5.8, 6, 7)] == ["Initiation", "Initiation", "Beginner", "Beginner", "Initiation Intermediate", "Initiation Intermediate", "Intermediate",
        "Intermediate High", "Intermediate Advanced", "Competition", "Competition", None, "Professional", "Professional"]
    assert [level.text(level.official(dict(app_level=v))) for v in (3, 3.5, 3.27)] == ["3.0", "3.5", "3.27"]
    assert not level.official({})["ok"] and level.official(dict(app_level=0))["ok"]
    assert not level.shown(dict(ok=True, low=3.0, high=4.0, confidence=70))["ok"]      # تقدير من تقرير قديم ما ينعرض
    assert {s["key"]: s["ok"] for s in level.skills(F.tally(analysis(), reviews(n=3)))}["lob"] in (True, False) and level.skills(None) == []


def test_before_after_compares_the_same_problem():
    A, ra = analysis(), reviews()
    P = [dict(title="جهّز بدري", evidence=["s00", "s14"]), dict(title="نفس المشكلة بعنوان ثاني", evidence=["s24"]), dict(title="ارجع للشبكة", evidence=F.evidence_for(A, "net_pct", True)[:2])]
    good = reviews(5, "none")
    for i in range(3):
        good[f"r{i:03d}"]["shots"][0]["cause"] = "late_preparation"
    B = analysis()
    B["compare"] = benchmark.compare(B["metrics"] | {"net_pct": dict(value=30.0, n=500)}, "left")
    x, y = progress.before_after(A, ra, P, B, good, "left")            # المشكلة المكررة ما تنحسب مرتين
    assert x["better"] and x["fixed_shot"] and (x["was"], x["now"]) == ("تكررت 40 من 40 ضربة", "3 من 40")
    assert x["before"] == clips.span(A, "s00") and x["after"]
    assert y["better"] and "18%" in y["was"] and y["now"] == "30%" and y["before"] and y["after"]

    x, y = progress.before_after(A, ra, P, A, ra, "left")               # ما تغير شيء: ما نقول تحسن
    assert not x["better"] and not x["fixed_shot"] and x["after"] and not y["better"]
    only = progress.before_after(A, None, P, B, None, "left")           # بدون المحلل: الأرقام فقط
    assert [z["title"] for z in only] == ["ارجع للشبكة"]
    lob = [dict(title="اختر اللوب", drills=["lob_pressure"], evidence=["s00", "s04"])]      # نفس الضربات فيها تجهيز متأخر، بس التمرين للوب
    assert progress.before_after(A, ra, lob, A, ra, "left")[0]["was"] == "تكررت 8 من 40 ضربة"
    assert progress.before_after(A, ra, [dict(title="؟", evidence=["s99"])], B, good, "left") == []


def test_corrections_override_reviews():
    A, R = analysis(), reviews()
    n = F.tally(A, R)["kinds"].get("smash", 0)
    F.apply_corrections(R, [dict(event_id="s00", field="kind", new="smash"), dict(event_id="r000", field="winner", new="us")])
    T = F.tally(A, R)
    assert T["kinds"]["smash"] == n + 1 and "r000" in T["won"]


@pytest.mark.parametrize("inj", ["elbow", "shoulder", "wrist", "back", "knee", "ankle", "calf_achilles"])
def test_plan_respects_injuries_days_and_pain(inj):
    pr = [dict(title="أ", cue="ب", drills=["ladder_feet", "bandeja_slow", "low_split"]), dict(title="ج", cue="د", drills=["rally_20"])]
    for pain in (False, True):
        p = PROFILE | dict(injuries=[inj], pain_now=pain, train_days=4)
        pl = plan.build(pr, p, {})
        assert len(pl["weeks"]) == 4 and all(len(w["sessions"]) == 4 for w in pl["weeks"])
        D = [d for w in pl["weeks"] for s in w["sessions"] for d in s["drills"]]
        assert D and all(inj not in d["avoid"] for d in D) and max(d["load"] for d in D) <= (1 if pain else 2)
        ids = {d["id"] for d in D}
        if inj in plan.CARE:        # تقوية المكان المصاب بدون ألم بس. ومع الألم هذا شغل المختص
            assert (plan.CARE[inj] in ids) == (not pain)
        if pain and inj in plan.ARM:
            assert not any(d.get("hit") for d in D)
        assert all(s["drills"] for w in pl["weeks"] for s in w["sessions"]) and any("مختص" in n for n in pl["notes"])


def test_running_and_hitting_drills_respect_the_joint_they_load():
    D = plan.drills()
    for k in ("net_advance", "side_shuffle", "ladder_feet", "intervals", "no_mans_land"):
        assert {"knee", "ankle", "calf_achilles"} <= set(D[k]["avoid"]), k
    for k in ("rally_20", "half_power", "return_low", "serve_target", "bandeja_slow", "smash_choice", "volley_deep"):
        assert {"elbow", "wrist"} <= set(D[k]["avoid"]) and D[k]["hit"], k
    assert METRICS["overhead_contact_h"][2] == "info"      # ما نقول لأحد كتفه تعبان ارفع أعلى


def test_plan_keeps_the_priority_but_varies_the_rest():
    pl = plan.build([dict(title="أ", cue="ب", drills=["shadow_prep"]), dict(title="ج", cue="د", drills=["lob_pressure"])], PROFILE, {})
    S = [[d["id"] for d in s["drills"]] for w in pl["weeks"] for s in w["sessions"]]
    assert all("shadow_prep" in x for x in S[0::3]) and len({x for s in S for x in s}) >= 7
    assert all(a != b for a, b in zip(S, S[1:])) and all(3 <= len(s) == len(set(s)) for s in S)


def test_every_weakness_has_a_drill():
    from padel.coach.schema import BETTERS, CAUSES
    tags = {t for d in plan.drills().values() for t in d["targets"]}
    need = set(CAUSES) - {"unclear"} | set(BETTERS) | {k for k, v in METRICS.items() if v[2] != "info"} | {f"{g}_quality" for g in F.GROUPS}
    assert not need - tags


def _api(stop="end_turn", parsed=True, model="claude-opus-5-6", out=1000):
    u = NS(input_tokens=2000, cache_creation_input_tokens=0, cache_read_input_tokens=0, output_tokens=out)
    calls = []

    def parse(**k):
        calls.append(k)
        return NS(model=model, usage=u, stop_reason=stop, parsed_output="ok" if parsed else None)

    def create(**k):
        calls.append(k)
        return NS(model=model, usage=u, stop_reason=stop, content=[NS(type="thinking", thinking=""), NS(type="text", text=" لف كتفك بدري. ")] if parsed else [])
    return NS(beta=NS(messages=NS(parse=parse, create=create)), calls=calls)


def test_budget_never_exceeded_and_refusal_handled():
    b = Budget(0.10)
    c = Claude(b, _api())
    ok = 0
    with pytest.raises(OverBudget):
        for _ in range(50):
            c.ask("s", [], RallyReview, 2000, "medium", 2000)
            ok += 1
    assert ok >= 2 and b.spent <= 0.10 and abs(b.held) < 1e-9
    assert b.spent == pytest.approx(ok * (2000 * 4 + 1000 * 20) / 1e6)
    for stop in ("refusal", "max_tokens"):
        b = Budget(6)
        with pytest.raises(CoachError):
            Claude(b, _api(stop)).ask("s", [], RallyReview, 2000, "medium", 2000)
        assert b.spent > 0
    k = _api()
    Claude(Budget(6), k).ask("s", [], RallyReview, 2000, "medium", 2000)
    assert k.calls[0]["fallbacks"] == "default" and "temperature" not in k.calls[0]


def test_chat_reply_goes_through_the_same_budget():
    k, b, turns = _api(), Budget(6), [dict(role="user", content="وش أركز عليه؟")]
    assert Claude(b, k).say("s", turns, 2000, "low", 2000) == "لف كتفك بدري."
    assert b.spent > 0 and k.calls[0]["messages"] == turns and k.calls[0]["output_config"] == {"effort": "low"} and "output_format" not in k.calls[0]
    with pytest.raises(CoachError):
        Claude(Budget(6), _api("max_tokens", parsed=False)).say("s", turns, 2000, "low", 2000)
    with pytest.raises(OverBudget):
        Claude(Budget(0.001), k).say("s", turns, 2000, "low", 2000)


def test_chat_turns_must_alternate_and_end_with_a_question():
    from padel.coach import chat
    q, a = dict(role="user", content="س"), dict(role="assistant", content="ج")
    assert chat.check([q]) == [q] and chat.check([a, q]) == [q]
    long = chat.check([q, a] * 30 + [q])
    assert len(long) <= chat.MAX_TURNS and long[0] == q and long[-1] == q
    for bad in ([], [q, a], [q, q, q], [dict(role="user", content="  ")]):
        with pytest.raises(ValueError):
            chat.check(bad)


def test_clip_spans_cover_evidence():
    A, R, T, *_ = ctx()
    C = clips.choose(A, R, T, [dict(title="أ", evidence=["s00", "r003"])])
    assert C and all(c["t1"] > c["t0"] for c in C) and len({c["ref"] for c in C}) == len(C)
    assert clips.span(A, "s00")[0] <= 2 <= clips.span(A, "s00")[1]


def test_reviews_already_paid_for_survive_running_out_of_credit(tmp_path, monkeypatch):
    late, done = threading.Event(), []

    def one(files, rally, *a):
        if rally["id"] == "r0":         # الأولى تفشل بعد ما تنجح اللي معها بنفس اللحظة
            late.wait(5)
            raise CoachError("رصيد Claude API خلص.")
        done.append(rally["id"])
        if len(done) == 3:
            late.set()
        return dict(shots=[])

    monkeypatch.setattr(review, "one", one)
    monkeypatch.setattr(review, "choose", lambda rs: rs)
    A = dict(size=[1920, 1080], rallies=[dict(id=f"r{i}", t0=float(i), me=0, shots=[]) for i in range(4)])
    R, notes = review.review_all(MatchFiles("local", "m1", tmp_path).ensure(), A, "", NS(budget=Budget(6)), lambda p: None)
    assert set(R) == {"r1", "r2", "r3"} and any("رصيد" in x for x in notes)
