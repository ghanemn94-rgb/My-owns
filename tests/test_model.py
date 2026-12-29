"""الحركة المفروضة المرسومة: لازم هي نفسها تعدي فحوصنا، وما تشوه الجسم."""

import numpy as np
import pytest

from padel.clip import measure, model, show
from padel.clip.follow import Person
from padel.tracks import I

NAMES = [n for n in I if n.split("_")[-1] in ("shoulder", "elbow", "wrist", "hip", "knee", "ankle")]


def _person(shot, net, hand, high):
    t = np.arange(-1.3, 1.2, 1 / 30)
    k = np.zeros((len(t), 17, 3))
    k[..., 2] = 0.9
    for i, d in enumerate(t):
        P, _ = model.look(model.pose(shot, d), net, "right" if hand == "right" else "left", high)
        for n in NAMES:
            m = n if hand == "right" else n.replace("left", "x").replace("right", "left").replace("x", "right")
            k[i, I[m], :2] = P[n] * 170 + 500
        k[i, :5, :2] = P["head"] * 170 + 500
    return Person(t + 5, k)


@pytest.mark.parametrize("shot", model.SHOTS)
@pytest.mark.parametrize("net", ["up", "down", "left", "right"])
@pytest.mark.parametrize("hand", ["right", "left"])
@pytest.mark.parametrize("high", [True, False])
def test_the_drawn_shot_passes_our_own_checks(shot, net, hand, high):
    c = measure.measure(_person(shot, net, hand, high), 5.0, shot, hand, net, True, high)["checks"]
    assert not [k for k, x in c.items() if x["v"] == "issue"], c


def test_bones_keep_their_length():
    for shot in model.SHOTS:
        for d in np.arange(model.START, model.END, 0.02):
            J = model.pose(shot, d)
            for s in ("left", "right"):
                for a, b, n in (("shoulder", "elbow", model.UPPER), ("elbow", "wrist", model.FORE), ("hip", "knee", model.THIGH), ("knee", "ankle", model.SHIN)):
                    assert abs(np.linalg.norm(J[f"{s}_{a}"] - J[f"{s}_{b}"]) - n) < 0.005
            assert min(J["left_ankle"][2], J["right_ankle"][2]) < 0.2


def test_both_shots_meet_the_ball_together():
    s = dict(t=2.0)
    S = [dict(t=1.7, key="late_racket", phase="prep"), dict(t=2.0, key=None), dict(t=2.6, key="off_balance", phase="finish")]
    f = show._sync(s, S, 0.3, 3.4)
    x = [f(t) for t in np.arange(0.3, 3.4, 0.05)]
    assert f(2.0) == 0 and abs(f(1.7) - model.PHASE["prep"]) < 0.1 and abs(f(2.6) - model.PHASE["finish"]) < 0.1 and all(b >= a for a, b in zip(x, x[1:]))
