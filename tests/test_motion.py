import copy

import numpy as np

from padel import motion


def test_every_motion_says_how_it_was_made_and_none_claims_a_coach():
    lib = motion.library()
    assert len(lib["assets"]) >= 5 and len({(a["id"], a["version"]) for a in lib["assets"]}) == len(lib["assets"])
    for a in lib["assets"]:
        assert not motion.honest(a), a["id"]
        assert a["coach_status"] == "pending" and a["duration_s"] > 0 and len(a["file"]["sha256"]) == 64
        if a["made_by"] == "video_pose":
            assert a["racket_path_m"] is None and "CC BY" in a["licence"]        # اتجاه المضرب ما ينعرف من هيكل الجسم
    need = motion.missing(lib)
    assert need["smash"] == 5 and sum(need.values()) == sum(lib["target"].values()) - len(lib["assets"])


def test_false_labels_are_caught():
    a = copy.deepcopy(motion.library()["assets"][0])
    assert motion.honest(a | dict(made_by="marker_mocap", source_url=None))
    assert motion.honest(a | dict(coach_status="approved"))
    assert motion.honest(a | dict(contact_s=9.0))


def _walk(n=40):
    z = lambda x, y, h: np.tile(np.array([x, y, h], float), (n, 1))
    J = {"foot.L": z(0, 0, .08), "foot.R": z(.4, 0, .08), "knee.L": z(0, .1, .5), "knee.R": z(.4, .1, .5), "hip.L": z(.1, 0, .9), "hip.R": z(.3, 0, .9)}
    return J, {"foot.L": np.ones(n, bool), "foot.R": np.ones(n, bool)}


def test_broken_movement_is_named():
    J, d = _walk()
    assert motion.defects(J, d) == {}
    K = copy.deepcopy(J)
    K["foot.L"][:, 0] += np.linspace(0, .2, 40)
    K["foot.R"][20, 2] = -.1
    assert {"slide.L", "floor.R", "jump.foot.R"} <= set(motion.defects(K, d))
    r = np.zeros((40, 3))
    assert "contact" in motion.defects(J, d, r, r + .2, 10) and "contact" not in motion.defects(J, d, r, r + .02, 10)
