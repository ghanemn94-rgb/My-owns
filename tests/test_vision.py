import numpy as np
import pytest

from padel import audio, rallies, shots, view
from padel.court import POINTS, Court, fit
from padel.players import Window, active_windows, find_me, stitch
from padel.tracks import Tracks, body_height_px, fill_gaps

SIZE = (1920, 1080)
P = np.array(list(POINTS.values()), float)


def cam(k1=0.0) -> Court:
    px = {"far_left": (580, 315), "far_right": (1340, 315), "near_right": (1705, 945), "near_left": (225, 945)}
    c = fit(px, SIZE)
    return Court(c.H, k1, (960, 540), 960)


def test_homography_round_trip_and_four_points():
    c = cam()
    px = c.to_px(P)
    f = fit({n: px[i] for i, n in enumerate(POINTS) if n in ("far_left", "far_right", "near_right", "near_left")}, SIZE)
    assert np.abs(f.to_m(px) - P).max() < 0.02


def test_wide_lens_is_corrected_with_more_points():
    c = cam(0.12)
    px = c.to_px(P)
    f = fit(dict(zip(POINTS, map(tuple, px))), SIZE)
    assert abs(f.k1 - 0.12) < 0.03 and np.abs(f.to_m(px) - P).max() < 0.1


def test_bad_points_are_rejected():
    with pytest.raises(ValueError):
        fit({"far_left": (0, 0), "far_right": (10, 0), "near_left": (0, 9)}, SIZE)
    with pytest.raises(ValueError):
        fit({"near_service_left": (0, 500), "near_service_mid": (900, 500), "near_service_right": (1800, 500), "near_left": (30, 505)}, SIZE)


def test_grades():
    c = cam()
    assert view.grade(3600, True, c, SIZE) == "A"
    assert view.grade(3600, False, c, SIZE) == "C"
    assert view.grade(3600, True, None, SIZE) == "C"
    assert view.grade(60, True, c, SIZE) == "D"
    side = fit({"far_left": (200, 700), "far_right": (700, 330), "near_right": (1800, 500), "near_left": (1300, 1000)}, SIZE)
    assert view.grade(3600, True, side, SIZE) == "B"


def test_audio_onsets_and_claps():
    sr, rng = audio.SR, np.random.default_rng(0)
    x = rng.normal(0, 0.003, sr * 30).astype(np.float32)
    want = [3, 3.5, 4, 4.5, 5, 12.2, 13.4, 15.1, 20.0, 22.7]
    for t in want:
        i = int(t * sr)
        x[i:i + 600] += (rng.normal(0, 0.4, 600) * np.exp(-np.arange(600) / 120)).astype(np.float32)
    t, z = audio.onsets(x)
    assert all(np.abs(t - w).min() < 0.03 for w in want) and len(t) < 20
    assert abs(audio.claps(t)[0] - 3) < 0.05


def test_decode_handles_long_dead_time():
    t = np.arange(0, 60, 1 / 15)
    S = np.full((len(t), 4), -4.0)
    team = np.tile([0, 0, 1, 1], (len(t), 1))
    want = [(2, 0), (3.2, 2), (4.5, 1), (5.8, 3), (40, 2), (41.3, 0), (42.5, 3)]
    for s, p in want:
        S[int(s * 15), p] = 2.0
    S[int(20 * 15), 1] = 0.4  # حركة طايشة في الوقت الميت
    d = shots.decode(t, S, team)
    assert [(round(t[i], 1), p) for i, p, _ in d] == [(s, p) for s, p in want]
    R = rallies.group([shots.Shot(str(i), t[i], p, team[i, p], "forehand", 1) for i, p, _ in d])
    assert [len(r.shots) for r in R] == [4, 3]


def _win(xy, looks):
    T = 30
    k = np.zeros((T, 4, 17, 3))
    return Window(Tracks(np.arange(T) / 15, k, np.tile(np.array(xy, float), (T, 1, 1)), body_height_px(k)), np.zeros(1), looks[None])


def test_find_me_after_side_switch():
    rng = np.random.default_rng(0)
    L = np.abs(rng.normal(0, 1, (4, 640)))
    L /= np.linalg.norm(L, axis=1, keepdims=True)
    near, far = [(3, 15), (7, 15), (7, 5), (3, 5)], None  # الخانات: قريب يسار، قريب يمين، بعيد يسار، بعيد يمين
    before = _win(near, L)
    after = _win(near, L[[2, 3, 0, 1]])  # الفريقين بدلوا، وأنت (اللون 0) صرت بعيد يسار
    r = find_me([before, before, after, after], "left", [dict(window=0, slot=0)])
    assert [x["slot"] for x in r] == [0, 0, 2, 2]
    same = np.tile(L[:1], (4, 1))
    r = find_me([before, _win(near, same)], "left", [dict(window=0, slot=0)])
    assert r[1]["conf"] < 0.95


def _match(same: bool, pause: float = 90.0, n: int = 12, noise: float = 0.02):
    """نص المباراة في جهة، ثم وقفة وتبديل جهات. أنت خانة 1 وبعد التبديل خانة 2."""
    rng, near = np.random.default_rng(0), [(3, 15), (7, 15), (3, 5), (7, 5)]
    B = np.zeros((4, 640))
    for i in range(4):
        c = 0 if same else i * 40
        B[i, [10 + c, 11 + c, 330 + c, 331 + c]] = [.6, .4, .6, .4]
    W, truth = [], []
    for r in range(n):
        s = r >= n // 2
        L = np.abs(B[[3, 2, 1, 0] if s else [0, 1, 2, 3]] + rng.normal(0, noise, B.shape))
        w = _win(near, L / np.linalg.norm(L, axis=1, keepdims=True))
        w.tracks.t[:] += r * 20.0 + pause * s
        w.look_t[:] += w.tracks.t[0]
        W.append(w)
        truth.append(2 if s else 1)
    return W, truth


def test_same_shirts_after_a_break_are_a_question_not_a_guess():
    W, truth = _match(same=True)
    r = find_me(W, "right", [dict(window=0, slot=1)])
    assert all(x["conf"] >= 0.6 for x in r[:6]) and all(x["conf"] < 0.6 for x in r[6:])        # بعد الوقفة نسأل بدل ما نمشي مع خصمك
    r = find_me(W, "right", [dict(window=0, slot=1), dict(window=8, slot=2)])                  # جاوب مرة وحدة
    assert [x["slot"] for x in r] == truth and all(x["conf"] >= 0.6 for x in r)


def test_same_shirts_doubt_a_short_break_that_is_longer_than_usual():
    W, _ = _match(same=True, pause=15.0)          # بين النقاط 18 ثانية، والتبديل بعد 33
    r = find_me(W, "right", [dict(window=0, slot=1)])
    assert [x["block"] for x in r] == [0] * 6 + [1] * 6 and all(x["conf"] < 0.6 for x in r[6:])
    same_end = find_me(W[:6] + W[:6], "right", [dict(window=0, slot=1), dict(window=11, slot=1)])
    assert all(x["conf"] >= 0.6 for x in same_end)         # ضغطتين على نفس المكان وبينهم وقت قصير


def test_steady_small_differences_are_still_the_same_shirt():
    """الشورت أو لون البشرة يعطي فرق صغير ثابت. ما يكفي نثق إنه أنت."""
    from padel.players import told_apart

    rng = np.random.default_rng(1)
    base = np.abs(rng.normal(0, 1, 640))
    L = np.array([base + 0.35 * np.abs(rng.normal(0, 1, 640)) for _ in range(4)])
    L /= np.linalg.norm(L, axis=1, keepdims=True)
    W = [_win([(3, 15), (7, 15), (3, 5), (7, 5)], np.abs(L + rng.normal(0, 0.002, L.shape))) for _ in range(3)]
    assert 0.1 < np.linalg.norm(L[1] - L[2]) < 0.35 and told_apart(W, [1, 1, 1], [0, 0, 0]) == 0


def test_different_shirts_are_followed_without_asking():
    W, truth = _match(same=False)
    r = find_me(W, "right", [dict(window=0, slot=1)])
    assert [x["slot"] for x in r] == truth and min(x["conf"] for x in r) > 0.9


def test_active_windows_keep_play_and_drop_empty_court():
    rng = np.random.default_rng(0)
    cz = [(float(t), rng.uniform(0, 10, (4, 2)) if t < 30 or t >= 90 else np.zeros((1, 2))) for t in range(120)]
    w = active_windows(cz, np.zeros(0), 120)
    assert len(w) == 2 and w[0][1] < 40 and w[1][0] > 80


def test_fill_gaps_only_short():
    x = np.array([0, np.nan, 2, np.nan, np.nan, np.nan, np.nan, 7.0])[:, None]
    y = fill_gaps(x, 3)[:, 0]
    assert y[1] == 1 and np.isnan(y[4])


def test_stitch_keeps_same_person_in_same_slot():
    L = np.eye(4, 640)
    a, b = _win([(3, 15), (7, 15), (7, 5), (3, 5)], L), _win([(7, 15), (3, 15), (7, 5), (3, 5)], L[[1, 0, 2, 3]])
    b.tracks.t += 2
    b.look_t += 2
    w = stitch([a, b])
    assert len(w.tracks.t) == 60 and np.allclose(w.tracks.xy[-1, 0], (3, 15)) and w.look[-1, 0, 0] == 1


def test_audio_trust_depends_on_neighbour_noise():
    rng = np.random.default_rng(0)
    t = np.arange(0, 60, 1 / 15)
    S = np.full((len(t), 4), -4.0)
    hits = np.arange(1, 59, 1.3)
    for k, h in enumerate(hits):
        S[int(h * 15), k % 4] = 3.0
    assert shots.audio_trust(t, S, hits)["audio_gain"] > 3
    assert shots.audio_trust(t, S, np.sort(np.r_[hits, rng.uniform(0, 60, 120)]))["audio_gain"] < 2
    assert shots.audio_trust(t, S, np.zeros(0))["audio_gain"] < 2


def test_near_slot_never_keeps_an_opponent(monkeypatch):
    """لاعب قريب يختفي وخصم واقف عند الشبكة: الخانة تبقى فاضية وما تتبع الخصم."""
    from padel import court, players

    c = court.fit({"far_left": (700, 300), "far_right": (1220, 300), "near_right": (1700, 1000), "near_left": (220, 1000)}, (1920, 1080))
    N = 60

    def people(n):
        p = [(3.0, 15.0), (7.0, 15.0), (3.0, 3.0), (7.0, 9.6 if n < 25 else 9.6 - 0.1 * (n - 25))]
        return p if n < 10 else [p[0]] + p[2:]

    class Fake:
        def feet(self, n):
            return c.to_px(np.array(people(n), float))

        def detect(self, im):
            self.n = int(im[0, 0, 0])
            return np.array([[x - 20, y - 100, x + 20, y] for x, y in self.feet(self.n)])

        def pose(self, im, boxes):
            n, out = int(im[0, 0, 0]), []
            for b in boxes:   # الأقرب للصندوق، مثل النموذج الحقيقي
                f = self.feet(n)
                x, y = f[np.argmin(np.abs(f - [(b[0] + b[2]) / 2, b[3]]).sum(1))]
                k = np.c_[np.tile([x, y - 50.0], (17, 1)), np.ones(17)]
                k[:, 1] = np.linspace(y - 95, y, 17)
                k[:, 0] += np.resize([-15, 15], 17)
                k[15:, 1] = y
                out.append(k)
            return np.array(out)

    monkeypatch.setattr(players, "frames", lambda v, fps, a, b: ((i / 15, np.full((1080, 1920, 3), i, np.uint8)) for i in range(N)))
    monkeypatch.setattr(players, "court_roi", lambda c, s: (0, 0, *s))
    w = players.track_window(None, Fake(), c, 0, N / 15, 15)
    near = w.tracks.xy[:, :2, 1]
    assert np.nanmin(near) > 10 - players.NET_SLACK - 0.1
    assert np.isnan(near[45:]).any(1).all()                       # الغايب غايب
    assert np.isfinite(w.tracks.xy[45:, 2:, 1]).all()             # والخصوم متتبعين


def test_proxy_reports_progress_and_stops_when_cancelled(tmp_path):
    import subprocess

    from padel import ingest

    src = tmp_path / "a.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=20", "-pix_fmt", "yuv420p", "-preset", "ultrafast", str(src)], check=True)
    info, seen = ingest.probe(src), []
    ingest.make_proxy(src, tmp_path / "p.mp4", info, seen.append)
    assert seen == sorted(seen) and seen[-1] > 0.9 and abs(ingest.probe(tmp_path / "p.mp4").duration - 20) < 0.2

    class Stop(Exception):
        pass

    def stop(p):
        raise Stop

    with pytest.raises(Stop):
        ingest.make_proxy(src, tmp_path / "q.mp4", info, stop)
    assert not (tmp_path / "q.mp4").exists()
    (tmp_path / "bad.mp4").write_bytes(b"xx" * 100)
    with pytest.raises(ingest.BadVideo) as e:
        ingest.probe(tmp_path / "bad.mp4")
    assert str(tmp_path) not in str(e.value)


def test_a_player_blocking_the_picture_is_not_a_moved_camera():
    from padel.view import _moves

    still = [(0.0, 0.35)] * 20
    f = lambda rows: _moves(np.array(rows))
    moved, nudged = f(still + [(0.001, 0.09), (0.0, 0.12)])         # لاعب قدام الكاميرا: تطابق ضعيف بدون تحرك
    assert not moved.any() and not nudged
    moved, nudged = f(still + [(0.074, 0.32), (0.0, 0.3)])           # لقطة شاذة وحدة
    assert moved.sum() == 1 and not nudged
    assert f(still + [(0.024, 0.29), (0.023, 0.3)])[1]              # انزاحت وبقت كذا
    assert f([(0.2, 0.3), (0.1, 0.1), (1.0, 0.0), (0.3, 0.25)] * 5)[0].mean() == 1      # تصوير باليد


def test_models_are_fetched_once_and_a_broken_file_is_fetched_again(tmp_path, monkeypatch):
    """أول تحليل على جهاز جديد طاح لأن كل العمليات تنزّل في نفس المجلد."""
    from padel import pipeline, players
    from rtmlib.tools import file as hub
    good = players.fetch()[1]
    asked = []

    def fake(url, progress=True):
        f = tmp_path / f"{url.split('/')[-1]}.onnx"
        if not f.exists():
            asked.append(url)
            f.write_bytes(b"half" if len(asked) == 1 else open(good, "rb").read())
        return str(f)

    monkeypatch.setattr(hub, "download_checkpoint", fake)
    players.fetch()
    assert len(asked) == 3 and asked[0] == asked[1]
    assert 1 <= pipeline._hands() <= (__import__("os").cpu_count() or 1)
