"""الساعة: قراءة الملف، المزامنة، والفرق معها وبدونها. البيانات صناعية، ولازم نتأكد على ملف حقيقي."""

import numpy as np
import pytest

from padel import evaluate as E
from padel import sensors
from padel.sensors import strokes, sync

HZ, DRIFT, OFFSET = 100, 1.00004, -37.3   # الفيديو = الساعة × الانحراف + الفرق


def recording(n=90, seed=0, claps=True, minutes=20):
    """يرجع (قراءة CSV، أوقات ضرباتي بالفيديو، كل الأصوات بالفيديو)."""
    r = np.random.default_rng(seed)
    dur = minutes * 60
    t = np.arange(0, dur + 80, 1 / HZ)
    acc, gyr = r.normal(0, 0.05, (len(t), 3)), r.normal(0, 0.4, (len(t), 3))
    mine = np.sort(r.choice(np.arange(20, dur - 10, 3.0), n, replace=False)) + r.uniform(-0.5, 0.5, n)
    to_watch = lambda v: (v - OFFSET) / DRIFT
    for v in mine:
        i = int(round(to_watch(v) * HZ))
        gyr[i - 20:i + 20, 0] += 14 * np.hanning(40)
        acc[i - 20:i + 20, 1] += 2 * np.hanning(40)
        acc[i:i + 2, 2] += 7
    cl = 6.0 + 0.5 * np.arange(5) if claps else np.zeros(0)
    for v in cl:
        i = int(round(to_watch(v) * HZ))
        acc[i:i + 2, 0] += 6
    others = r.uniform(12, dur, 3 * n)
    sound = np.sort(np.r_[mine + r.normal(0, 0.015, n), cl, others])
    head = "loggingTime(txt),loggingSample(N),motionTimestamp_sinceReboot(s),motionRotationRateX(rad/s),motionRotationRateY(rad/s),motionRotationRateZ(rad/s)," \
           "motionUserAccelerationX(G),motionUserAccelerationY(G),motionUserAccelerationZ(G),heartRate(BPM)"
    rows = [f"x,{k},{55000 + a:.4f},{g[0]:.3f},{g[1]:.3f},{g[2]:.3f},{c[0]:.3f},{c[1]:.3f},{c[2]:.3f},{130 + k // 20000}" for k, (a, g, c) in enumerate(zip(t, gyr, acc))]
    return "\n".join([head] + rows).encode(), mine, sound, dur


@pytest.fixture(scope="module")
def rec():
    return recording()


def test_reads_and_syncs_with_claps_and_drift(rec):
    raw, mine, sound, dur = rec
    r = sensors.read(raw)
    assert 95 < r.hz < 105 and len(r.hr) > 100
    S = strokes.detect(r)
    assert abs(len(S["t"]) - len(mine)) <= 2                  # التصفيق ما ينحسب ضربة
    f = sync.fit(strokes.jolts(r)[0], S["t"], sound, dur)
    q = f["a"] * S["t"] + f["b"]
    assert np.median(np.abs(q[:, None] - mine[None]).min(1)) < 0.05 and np.abs(q[:, None] - mine[None]).min(1).max() < 0.12


def test_syncs_without_claps_from_hits():
    raw, mine, sound, dur = recording(seed=3, claps=False, minutes=12)
    r = sensors.read(raw)
    S = strokes.detect(r)
    f = sync.fit(strokes.jolts(r)[0], S["t"], sound, dur)
    assert f["how"] == "hits" and np.median(np.abs((f["a"] * S["t"] + f["b"])[:, None] - mine[None]).min(1)) < 0.06


def test_refuses_file_from_another_match(rec):
    raw, *_ = rec
    r = sensors.read(raw)
    other = np.sort(np.random.default_rng(9).uniform(0, 1200, 360))
    with pytest.raises(ValueError, match="ما قدرنا نطابق|ما لقينا"):
        sync.fit(strokes.jolts(r)[0], strokes.detect(r)["t"], other, 1200)


def test_other_column_styles_and_clear_errors(rec):
    raw, *_ = rec
    lines = raw.decode().split("\n")
    head = "timestamp;gyro_x;gyro_y;gyro_z;accelerometerAccelerationX(G);accelerometerAccelerationY(G);accelerometerAccelerationZ(G)"
    alt = "\n".join([head] + [";".join([f"{float(c[2]) * 1000:.1f}", *c[3:8], f"{float(c[8]) + 1:.3f}"]) for c in (x.split(",") for x in lines[1:8001])])
    r = sensors.read(alt.encode())
    assert 95 < r.hz < 105 and abs(np.median(r.acc[:, 2])) < 0.1      # ملي ثانية، وشلنا الجاذبية
    with pytest.raises(ValueError, match="ما عرفنا نوع الملف"):
        sensors.read(b"a,b,c\n1,2,3")


def test_wrong_wrist_is_refused():
    with pytest.raises(ValueError, match="يد المضرب"):
        sensors.attach(None, b"", "x.csv", {"watch_wrist": "other"})


def test_scoring_against_hand_labels(tmp_path):
    p = tmp_path / "l.csv"
    p.write_text("# تعليم\nspan,0,60\nrally,0:05,0:15\nrally,20,30\nshot,6,me,serve\nshot,8,them,forehand\nshot,21.0,me,bandeja\nshot,24,partner,\n", encoding="utf-8")
    sh = lambda t, p, k: dict(t=t, player=p, kind=k)
    A = dict(size=[1920, 1080], rallies=[dict(id="r1", t0=5.2, t1=15, me=0, shots=[sh(6.1, 0, "serve"), sh(8.1, 2, "backhand")]),
                                         dict(id="r2", t0=40, t1=50, me=0, shots=[sh(45, 0, "forehand")])])
    s = E.score(A, E.load_labels(p))
    assert s["rally"] == 0.5 and s["hit_f1"] == round(4 / 7, 3) and s["mine_f1"] == 0.5 and s["kind"] == 0.5
    assert "✗" in E.table({"بدون ساعة": s})
    p.write_text("shot,6,someone,x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="سطر 1"):
        E.load_labels(p)
