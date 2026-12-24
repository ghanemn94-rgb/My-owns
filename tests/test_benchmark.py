import re

from padel import benchmark, metrics
from padel.shots import Linear


def test_pro_json_complete_and_anonymous():
    d = benchmark.pro()
    assert "CC BY 4.0" in d["source"]
    for side in ("left", "right"):
        m = d["sides"][side]["metrics"]
        assert set(m) == set(metrics.METRICS)
        assert all(v["lo"] <= v["value"] <= v["hi"] for v in m.values())
        z = m["net_pct"]["value"] + m["mid_pct"]["value"] + m["back_pct"]["value"]
        assert abs(z - 100) < 0.1


def test_near_and_far_agree_after_bias_fix():
    e = benchmark.pro()["by_end"]
    assert abs(e["left_near"]["net_dist"] - e["left_far"]["net_dist"]) < 0.5
    assert abs(e["right_near"]["net_dist"] - e["right_far"]["net_dist"]) < 0.8


def test_models_beat_chance_across_matches():
    v = benchmark.pro()["cross_match_validation"]
    assert min(v["shot_type_accuracy"]) > 0.8
    for m in benchmark.pro()["models"].values():
        Linear(m)


def test_compare_gives_three_numbers():
    ref = benchmark.pro()["sides"]["left"]["metrics"]["net_pct"]
    r = benchmark.compare({"net_pct": dict(value=10.0, n=999)}, "left")[0]
    assert r["status"] == "gap" and 10 < r["target"] < r["pro"] == ref["value"]
    r = benchmark.compare({"net_pct": dict(value=90.0, n=999)}, "left")[0]
    assert r["status"] == "good" and r["target"] is None


def test_every_study_has_doi():
    assert all(re.match(r"10\.\d{4,}/", s["doi"]) for s in benchmark.studies())


def test_every_actionable_metric_has_readable_titles():
    assert set(metrics.PHRASES) == {k for k, v in metrics.METRICS.items() if v[2] != "info"}
