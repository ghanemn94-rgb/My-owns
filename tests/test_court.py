"""هل نلقى الملعب الصح، وهل نقول "متأكدين" بس لما نكون صح؟ صور مرسومة من أماكن تصوير مختلفة."""

import cv2
import numpy as np
import pytest

from padel.court import LINES, POINTS, Court, fit
from padel.findcourt import apart, cameras, check, suggest, suggest_bent, tape, trust_bent

SIZE = (1920, 1080)
HANDLES = ("far_left", "far_right", "near_service_right", "near_service_left")
#       الارتفاع، البعد خلف الزجاج، x، فتحة العدسة، الميل، اللفة، الدوران
SPOTS = [(1.5, 0.15, 5, 100, 12, 0, 0), (2.75, 0.15, 5, 100, 25, 0, 0), (4, 3, 5, 75, 18, 0, 0), (7, 9, 5, 48, 21, 0, 0), (3, 1.5, 3.8, 85, 17, -6, 1.5)]


def look(spot, net=True, seed=0):
    """(الصورة، الملعب الصحيح)"""
    P = cameras(np.array([spot], float), SIZE)[0]
    im = np.full((SIZE[1], SIZE[0], 3), (70, 75, 70), np.uint8)

    def shape(X, col, alpha=1.0):
        X = np.array(X, float)
        D = np.concatenate([a + (b - a) * np.linspace(0, 1, 20)[:, None] for a, b in zip(X, np.roll(X, -1, 0))])
        q = np.c_[D, np.ones(len(D))] @ P.T
        q = q[q[:, 2] > 0.05]
        top = im.copy()
        cv2.fillPoly(top, [(np.clip(q[:, :2] / q[:, 2:], -3e4, 3e4) * 16).astype(np.int32)], col, cv2.LINE_AA, 4)
        im[:] = cv2.addWeighted(top, alpha, im, 1 - alpha, 0)

    shape([(0, 0, 0), (10, 0, 0), (10, 20, 0), (0, 20, 0)], (150, 95, 40))
    for a, b in LINES:
        dx, dy = (0.025, 0) if a[0] == b[0] else (0, 0.025)
        shape([(a[0] - dx, a[1] - dy, 0), (b[0] - dx, b[1] - dy, 0), (b[0] + dx, b[1] + dy, 0), (a[0] + dx, a[1] + dy, 0)], (235,) * 3)
    if net:
        x = np.linspace(0, 10, 9)
        shape([(0, 10, 0.9), (10, 10, 0.9), (10, 10, 0), (0, 10, 0)], (40, 40, 40), 0.4)
        shape([(i, 10, tape(i) + 0.03) for i in x] + [(i, 10, tape(i) - 0.03) for i in x[::-1]], (245,) * 3)
    im = np.clip(im + np.random.default_rng(seed).normal(0, 4, im.shape), 0, 255).astype(np.uint8)
    return im, Court(np.linalg.inv(P[:, [0, 1, 3]]))


def corners(c):
    return {k: tuple(c.to_px([POINTS[k]])[0]) for k in HANDLES}


@pytest.mark.parametrize("spot", SPOTS)
def test_court_is_found_and_the_net_tape_is_not_the_far_line(spot):
    im, true = look(spot)
    got, conf = suggest(im)
    a, b = corners(got), corners(true)
    assert max(np.hypot(*np.subtract(a[k], b[k])) for k in HANDLES) < 45 and apart(got, true) < 0.4
    assert 0 <= conf <= 1


def test_we_are_not_sure_without_a_whole_court():
    blank = np.full((1080, 1920, 3), 90, np.uint8)
    assert suggest(blank) == (None, 0.0)
    im, true = look(SPOTS[2])
    im[:470] = 80       # النص البعيد والشبكة مغطيين
    got, conf = suggest(im)
    assert got is None or conf < 0.55 or apart(got, true) < 0.5
    rng = np.random.default_rng(3)
    for _ in range(14):     # خطوط عشوائية ما تكوّن ملعب
        a, b = rng.integers(0, (1920, 1080), 2), rng.integers(0, (1920, 1080), 2)
        cv2.line(blank, a.tolist(), b.tolist(), (240, 240, 240), 5, cv2.LINE_AA)
    assert suggest(blank)[1] < 0.55


def test_wide_lens_court_is_found_with_its_bend():
    im, true = look((3, 0.6, 5, 95, 20, 0, 0))
    lens = Court(np.eye(3), 0.25, (960, 540), 960)
    raw = np.stack(np.meshgrid(np.arange(1920), np.arange(1080)), -1).reshape(-1, 2).astype(float)
    m = lens.undistort(raw).reshape(1080, 1920, 2).astype(np.float32)
    R = suggest_bent(cv2.remap(im, m[..., 0], m[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))
    assert R and apart(R[0]["court"], Court(true.H, 0.25, (960, 540), 960)) < 0.4
    assert trust_bent(suggest_bent(np.full((1080, 1920, 3), 90, np.uint8))) == 0


@pytest.mark.parametrize("spot", SPOTS[1:4])
def test_marked_court_is_checked_against_the_picture(spot):
    im, true = look(spot)
    rng = np.random.default_rng(1)
    dragged = fit({k: tuple(np.array(p) + rng.normal(0, 6, 2)) for k, p in corners(true).items()}, SIZE)      # إصبع مو دقيق
    assert check(im, true) > 0.8 and check(im, dragged) > 0.55
    P = cameras(np.array([spot], float), SIZE)[0]
    q = np.array([[0, 10, tape(0), 1], [10, 10, tape(10), 1]]) @ P.T
    left, right = q[:, :2] / q[:, 2:]
    wrong = fit({"far_service_left": tuple(left), "far_service_right": tuple(right), **{k: v for k, v in corners(true).items() if "near" in k}}, SIZE)
    assert check(im, wrong) < 0.55 and check(im, wrong, auto=true) < 0.3


def test_wide_lens_point_comes_back_to_its_place():
    """كاميرا نادي تقوّس الخطوط: النقطة عند طرف الصورة لازم ترجع لمكانها، وتأكيد الملعب يحفظ التقويس."""
    c = Court(np.eye(3), 0.49, (640, 360), 640)
    p = np.array([[5.0, 700.0], [1270.0, 690.0], [640.0, 360.0], [-60.0, 650.0]])
    assert np.abs(c.to_px(c.undistort(p)) - p).max() < 1e-6
    H = np.linalg.inv(np.array([[60.0, -8.0, 340.0], [0.0, 30.0, 150.0], [0.0, -0.012, 1.0]]))
    a = Court(H, 0.4, (640, 360), 640)
    pts = {k: tuple(a.to_px([POINTS[k]])[0]) for k in ("far_left", "far_right", "near_service_right", "near_service_left")}
    b = fit(pts, (1280, 720), 0.4)
    m = np.array([[5.0, 10.0], [2.0, 14.0], [9.0, 5.0]])
    assert np.abs(b.to_px(m) - a.to_px(m)).max() < 0.5 and np.abs(fit(pts, (1280, 720)).to_px(m) - a.to_px(m)).max() > 3
