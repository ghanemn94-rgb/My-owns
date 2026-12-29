"""الكرة حول الضربة، على مقطع مرسوم نعرف هل انضربت فيه."""

import cv2
import numpy as np
import pytest

from padel.clip import ball
from padel.clip.follow import Person
from padel.tracks import I


def _scene(kind: str, fps: int = 30, noise: int = 0):
    """لاعب واقف وذراعه تمر عند 1.0، والكرة نازلة عليه. hit: ترجع للشبكة، miss: تكمل."""
    rng = np.random.default_rng(3)
    t = np.arange(0, 2, 1 / fps)
    k = np.zeros((len(t), 17, 3))
    k[..., 2] = 0.9
    P = dict(nose=(300, 200), left_shoulder=(270, 235), right_shoulder=(330, 235), left_elbow=(262, 280), left_wrist=(260, 320), left_hip=(280, 330), right_hip=(320, 330), left_knee=(280, 400), right_knee=(320, 400), left_ankle=(280, 470), right_ankle=(320, 470))
    for n, q in P.items():
        k[:, I[n], :2] = q
    k[:, [1, 2, 3, 4], :2] = (300, 200)
    s = np.clip((t - 0.85) / 0.3, 0, 1)[:, None]
    k[:, I["right_wrist"], :2] = np.where(s < 0.5, np.array([370, 260]) * (1 - 2 * s) + np.array([345, 150]) * 2 * s, np.array([345, 150]) * (2 - 2 * s) + np.array([230, 260]) * (2 * s - 1))
    k[:, I["right_elbow"], :2] = (k[:, I["right_wrist"], :2] + (330, 235)) / 2
    back = cv2.GaussianBlur(rng.integers(90, 130, (540, 640, 3), np.uint8), (5, 5), 0)
    F = []
    for x in t:
        im, d = back.copy(), x - 1.0
        fall = np.array([390, 95]) + np.array([-30, 420]) * d + np.array([0, 300]) * d * d
        c = fall if kind != "hit" or d < 0 else np.array([390, 95]) + np.array([500, -60]) * d
        if kind != "none" and (kind != "gone" or d < -0.1):
            cv2.circle(im, tuple(int(v) for v in c), 6, (60, 240, 210), -1)
        for _ in range(noise):
            cv2.circle(im, tuple(int(v) for v in rng.integers(20, 520, 2)), 4, (60, 240, 210), -1)
        F.append((float(x), im))
    return Person(t, k), F


@pytest.mark.parametrize("kind,want", [("hit", "hit"), ("miss", "miss"), ("none", "unknown"), ("gone", "unknown")])
@pytest.mark.parametrize("fps", [25, 30, 60])
def test_ball_tells_hit_from_miss_or_admits_it_cannot(monkeypatch, tmp_path, kind, want, fps):
    p, F = _scene(kind, fps)
    monkeypatch.setattr(ball, "frames", lambda v, f, a, b: [x for x in F if a <= x[0] <= b])
    r = ball.see(tmp_path, p, 1.03, "right", True)
    assert r["v"] == want, r
    if want == "hit":
        assert abs(r["t"] - 1.0) < 0.05 and abs(r["x"] - 390) < 25 and abs(r["y"] - 95) < 25
    assert (r["path"] == []) == (want == "unknown")


def test_moving_camera_or_noisy_picture_gives_no_answer(monkeypatch, tmp_path):
    p, F = _scene("hit", noise=60)
    monkeypatch.setattr(ball, "frames", lambda v, f, a, b: [x for x in F if a <= x[0] <= b])
    assert ball.see(tmp_path, p, 1.0, "right", False)["why"] == "camera"
    assert ball.see(tmp_path, p, 1.0, "right", True)["v"] == "unknown"


def test_green_chair_behind_the_player_is_not_a_ball(monkeypatch, tmp_path):
    """كرسي بلون الكرة ورا اللاعب يختفي ويبان، ومرة حسبناه كرة على فيديو حقيقي."""
    p, F = _scene("none")
    out = []
    for i, (t, im) in enumerate(F):
        im = im.copy()
        for n in range(5):
            cv2.rectangle(im, (370 + 14 * n, 70 + 9 * n), (380 + 14 * n, 80 + 9 * n), (60, 240, 210), -1)
        x = int(250 + 120 * t)
        cv2.rectangle(im, (x, 60), (x + 60, 200), (40, 40, 40), -1)        # جسم يمر قدامه
        out.append((t, im))
    monkeypatch.setattr(ball, "frames", lambda v, f, a, b: [x for x in out if a <= x[0] <= b])
    assert ball.see(tmp_path, p, 1.0, "right", True)["v"] == "unknown"


@pytest.mark.parametrize("kind,want", [("hit", ("hit",)), ("miss", ("miss", "unknown"))])        # توقيت اللقطات متلخبط، فالسكوت مقبول والغلط لا
def test_repeated_frames_do_not_stop_the_ball(monkeypatch, tmp_path, kind, want):
    """25 لقطة محولة إلى 30: كل خامس لقطة مكررة."""
    p, F = _scene(kind, 25)
    T = np.arange(0, 1.95, 1 / 30)
    G = [(float(t), F[int(t * 25)][1]) for t in T]
    monkeypatch.setattr(ball, "frames", lambda v, f, a, b: [x for x in G if a <= x[0] <= b])
    assert ball.see(tmp_path, p, 1.03, "right", True)["v"] in want
