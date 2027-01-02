"""الرقم المشكوك فيه ما يصير مدح ولا أولوية ولا تمرين ولا كلام يقوله الكوتش."""

import numpy as np

from padel import benchmark, clips, metrics, quality
from padel.coach import chat, progress, run, talk, write
from padel.coach import facts as F
from padel.rallies import group
from padel.shots import Shot
from padel.storage import MatchFiles
from padel.tracks import Tracks

from test_coach import PROFILE, analysis, report, reviews


def knees(n):
    return [shot(3.0 * i, 0, knee_deg=150.0) for i in range(n)]


def shot(t, p, **k):
    return Shot(f"s{t}", float(t), p, int(p >= 2), k.pop("kind", "forehand"), 0.9, **k)


def rally(net=2.0, t0=0.0, n=8, gap=1.5, hidden=None, player=0, **k):
    """نقطة: أنت على بعد net من الشبكة، والكرة تروح وترجع كل gap ثانية."""
    fps, dur = 15, 2 + n * gap + 3
    t = t0 + np.arange(int(dur * fps)) / fps
    xy = np.zeros((len(t), 4, 2))
    xy[:, 0], xy[:, 1], xy[:, 2], xy[:, 3] = (3, 10 + net), (7, 10 + net), (3, 5), (7, 5)
    if hidden is not None:
        xy[hidden(t - t0), 0] = np.nan
    S = [shot(t0 + 2 + i * gap, (0, 2, 1, 3)[i % 4]) for i in range(n)]
    return dict(tracks=Tracks(t, np.zeros((len(t), 4, 17, 3)), xy, np.full((len(t), 4), 200.0)), player=player, mate=player ^ 1, shots=S, t0=S[0].t, t1=S[-1].t, conf=0.9) | k


def assess(R, conf=1.0, moved=False, lost=0.0, grade="A", shots=None):
    M = metrics.compute(R)
    return M, quality.assess(R, shots or [r["shots"] for r in R], M, True, grade, conf, moved, lost)


def test_long_pause_ends_the_rally():
    """بين الفريقين ما تتأخر الكرة أكثر من 3.73 ثانية في لعب المحترفين، فالوقت الميت ما يلصق نقطتين."""
    S = [shot(t, p) for t, p in ((0, 0), (1.4, 2), (2.8, 1), (4.2, 3), (8.1, 0), (9.5, 2), (10.9, 1), (12.3, 3))]
    assert [len(r.shots) for r in group(S)] == [4, 4]


def test_only_live_play_counts():
    r = rally(net=2.0)
    r["tracks"].xy[r["tracks"].t > r["t1"] + 1.2, 0, 1] = 19.5      # بعد ما خلصت النقطة رحت آخر الملعب تجيب الكرة
    assert metrics.compute([r] * 3)["net_pct"]["value"] == 100
    on = metrics.in_play(r["shots"], r["tracks"].t)
    assert not on[r["tracks"].t < r["t0"]].any() and not on[r["tracks"].t > r["t1"] + 1.1].any()


def test_hidden_behind_the_picture_edge_is_the_back_of_the_court():
    gone = lambda t: (t > 4) & (t < 9)
    seen_only = metrics.compute([rally(hidden=gone)] * 3)
    fixed = metrics.compute([rally(hidden=gone, blind=17.5)] * 3)
    assert seen_only["net_pct"]["value"] == 100 and 30 < fixed["back_pct"]["value"] < 50
    blink = metrics.compute([rally(hidden=lambda t: (t > 4) & (t < 4.3), blind=17.5)] * 3)      # غمضة قصيرة مو اختفاء
    assert blink["back_pct"]["value"] == 0
    assert metrics.compute([rally(hidden=gone, blind=20.0)] * 3)["back_pct"]["value"] == 0      # آخر الملعب ظاهر، فما نخمن


def test_every_reason_marks_the_right_numbers():
    R = [rally(t0=i * 30.0) for i in range(10)]
    M, q = assess(R)
    assert set(q["approx"]) == {"overhead_pct", "volley_pct"} and q["why"] == [quality.WHY["few"]]       # 20 ضربة ما تكفي لنسبة
    assert assess(R[:9])[1]["approx"]["shots_per_rally"] == ["few"]
    place = {k for k in M if metrics.METRICS[k][3]}
    for kw, why in ((dict(conf=0.3), "court"), (dict(conf=None), "court"), (dict(moved=True), "moved"), (dict(grade="B"), "angle")):
        q = assess(R, **kw)[1]
        assert {k for k, v in q["approx"].items() if why in v} == place and quality.WHY[why] in q["why"], why
    q = assess(R, lost=0.4)[1]
    assert set(q["approx"]) == set(M) and all("me" in v for v in q["approx"].values())
    q = assess([rally(t0=i * 30.0, hidden=lambda t: t < 8) for i in range(10)])[1]
    assert "seen" in q["approx"]["net_pct"]
    q = assess(R[:3])[1]
    assert q["approx"]["net_pct"] == ["few"]


def test_technique_needs_enough_shots():
    few, many = rally(), rally()
    few["shots"], many["shots"] = few["shots"] + knees(15), many["shots"] + knees(25)
    assert "few" in assess([few])[1]["approx"]["ground_knee_deg"]
    M, q = assess([many] + [rally(t0=i * 30.0) for i in range(1, 9)])
    assert "ground_knee_deg" not in q["approx"] and q["margin"]["ground_knee_deg"] >= 15
    row = next(r for r in benchmark.compare(dict(M, ground_knee_deg=dict(value=140.0, n=25)), "left", q["approx"], q["margin"]) if r["key"] == "ground_knee_deg")
    assert row["status"] == "info"          # أعلى من المحترفين، بس داخل خطأ القياس


def test_too_many_shots_is_not_padel():
    ok = [[shot(30 * r + i * 1.35, i % 4) for i in range(12)] for r in range(6)]
    mesh = [[shot(30 * r + i * g, i % 4) for i, g in zip(range(24), np.where(np.arange(24) % 2, 0.93, 0.9))] for r in range(6)]
    for S in mesh:                       # نفس الضربة تنحسب مرتين
        for a, b in zip(S[::2], S[1::2]):
            b.t = a.t + 0.45
    assert not quality.crowded(ok) and quality.crowded(mesh)


def test_judgement_needs_the_whole_margin():
    lo = benchmark.pro()["sides"]["left"]["metrics"]["net_pct"]["lo"]
    row = lambda v, **k: benchmark.compare({"net_pct": dict(value=v, n=999)}, "left", **k)[0]
    assert row(lo + 5)["status"] == "good" and row(lo + 5, margin={"net_pct": 8.0})["status"] == "info"
    assert row(lo - 5)["status"] == "gap" and row(lo - 5, margin={"net_pct": 8.0})["status"] == "info"
    assert row(lo - 15, margin={"net_pct": 8.0})["status"] == "gap"
    r = row(lo - 15, approx={"net_pct": ["court"]})
    assert (r["status"], r["target"], r["approx"]) == ("info", None, True)


def doubt(keys=None):
    A = analysis()
    M = A["metrics"]
    A["compare"] = benchmark.compare(M, "left", {k: ["court"] for k in keys or M})
    A["quality"] = dict(approx={}, margin={}, why=[quality.WHY["court"]])
    return A


def test_doubtful_numbers_never_reach_the_advice():
    A = doubt()
    facts, c = F.build(A, None), F.candidates(A, None)
    rt = write.offline(A, None, facts, c, PROFILE)
    assert rt.strengths == [] and rt.priorities == []
    assert "ما عندنا أرقام مؤكدة" in rt.summary and "ما طلعت فجوات" not in rt.summary       # ما نقول لعبك زين وحنا ما نعرف
    assert not [k for k in facts if k.startswith(("me.", "goal.", "pro.")) and k.split(".")[1] in A["metrics"]]
    ids = write.evidence_ids(A, {})
    assert write._errors(report(), facts, ids, {"shadow_prep"})       # الكاتب لو حاول يذكر رقم وقت الشبكة ينرفض
    A = doubt(["net_pct"])
    titles = " ".join(p.title for p in write.offline(A, None, F.build(A, None), F.candidates(A, None), PROFILE).priorities)
    assert titles and metrics.PHRASES["net_pct"][1] not in titles


def test_the_coach_chat_knows_a_number_is_approximate(tmp_path, monkeypatch):
    monkeypatch.setattr(clips, "make", lambda *a: None)
    f = MatchFiles("local", "m", tmp_path).ensure()
    f.write_json("analysis.json", doubt(["net_pct"]))
    r = run.coach(f, PROFILE, {}, use_claude=False)
    assert quality.WHY["court"] in r["missing"]
    L = [x for x in chat.brief(r).splitlines() if metrics.METRICS["net_pct"][0] in x]
    assert len(L) == 1 and "تقريبي" in L[0] and "المحترف" not in L[0] and "هدف" not in L[0]
    assert "تقريبي" in chat.RULES
    say = " ".join(s["say"] + s["text"] for s in talk.script(r))       # كلام الكوتش بالفيديو
    assert metrics.PHRASES["net_pct"][1] not in say and metrics.PHRASES["net_pct"][0] not in say


def test_unsure_rallies_are_not_evidence():
    A = analysis()
    for r in A["rallies"][:15]:
        r["me_conf"] = 0.5
    assert {i for i in write.evidence_ids(A, {}) if i.startswith("r")} == {r["id"] for r in A["rallies"][15:]}
    assert set(F.evidence_for(A, "net_pct", True)) <= {r["id"] for r in A["rallies"][15:]}


def test_progress_needs_a_clear_difference():
    A, B = analysis(), analysis()
    P = [dict(title="ارجع للشبكة", evidence=F.evidence_for(A, "net_pct", True)[:2], tag="net_pct")]
    m = dict(B["metrics"], net_pct=dict(value=24.0, n=500))
    B["compare"] = benchmark.compare(m, "left")
    assert progress.before_after(A, None, P, B, None, "left")[0]["better"]
    B["compare"] = benchmark.compare(m, "left", margin={"net_pct": 9.0})
    x = progress.before_after(A, None, P, B, None, "left")[0]
    assert not x["better"] and not x["clear"]
    B["compare"] = benchmark.compare(m, "left", approx={"net_pct": ["me"]})
    assert progress.before_after(A, None, P, B, None, "left") == []


def test_clip_scores_count_wrong_quiet_and_missed_apart():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
    from clip_eval import score

    c = lambda **k: {a: dict(v=v) for a, v in k.items()}
    R = {"a": dict(shots=[dict(t=1.0, kind="bandeja", sure=True, checks=c(x="issue", y="ok", z="unknown")), dict(t=3.0, kind="smash", sure=True, checks=c(x="issue")), dict(t=9.0, kind="smash", sure=False, checks={})])}
    L = [dict(clip="a", t="1.1", kind="bandeja", faults="x y z"), dict(clip="a", t="3.0", kind="bandeja", faults=""), dict(clip="a", t="6.0", kind="smash", faults="")]
    r = score(L, R)
    assert (r["missed_shots"], r["extra_shots"], r["wrong_but_certain"]) == (1, 1, 1) and r["confusion"] == {"bandeja>bandeja": 1, "bandeja>smash": 1}
    f = r["faults"]
    assert (f["false_corrections"], f["said_ok_but_wrong"], f["said_unknown"], f["precision"]["n"], f["precision"]["of"]) == (1, 1, 1, 1, 2)
    assert r["type"]["rate"] is None          # عدد قليل، فما نقول نسبة


def test_positions_behind_the_wall_are_not_measured():
    """كاميرا منخفضة: الجهة البعيدة تطلع أماكنها ورا الزجاج. ما نكتب أرقامها، والجهة القريبة تبقى."""
    near, far = [rally(t0=i * 30.0) for i in range(10)], [rally(t0=300 + i * 30.0, player=2) for i in range(10)]
    assert metrics.off_ends([r["tracks"] for r in near + far]) == []
    for r in near + far:
        r["tracks"].xy[::4, 2, 1] = -1.2        # ربع الوقت ورا الجدار البعيد
        r["tracks"].xy[:, 2:, 1] -= 4.0
    off = metrics.off_ends([r["tracks"] for r in near + far])
    assert off == ["far"]
    far = [r | dict(off=True) for r in far]
    M, only = metrics.compute(near + far), metrics.compute(near)
    place = [k for k in metrics.METRICS if metrics.METRICS[k][3]]
    assert {k: M.get(k) for k in place} == {k: only.get(k) for k in place} and M["shots_per_rally"]["n"] == 20
    assert quality.assess(near + far, [r["shots"] for r in near + far], M, True, "A", 1.0, False, 0.0, off)["why"][0] == quality.WHY["far"]
    M = metrics.compute(far)
    assert not set(place) & set(M) and "rally_s" in M and metrics.heatmap(far) == [] and metrics.rally_pos(far[0]) == {}
    assert quality.assess(far, [r["shots"] for r in far], M, True, "A", 1.0, False, 0.0, ["near", "far"])["why"][0] == quality.WHY["off"]
