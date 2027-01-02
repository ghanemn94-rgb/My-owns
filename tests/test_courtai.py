"""خطوط الملعب بنموذجنا. الملاعب هنا مرسومة بالكود، مو تصوير حقيقي."""

import sys
from pathlib import Path

import numpy as np
import pytest

from padel import config, courtai
from padel.court import NET, Court, fit
from padel.db import DB
from padel.findcourt import apart
from padel.storage import MatchFiles

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
import court_draw  # noqa: E402
from test_clips import analyse, ctx, player, raw, upload  # noqa: E402, F401

needs_model = pytest.mark.skipif(not courtai.MODEL.exists(), reason="ملف النموذج مو موجود")


@pytest.mark.parametrize("seed,tall", [(910001, False), (910004, True)])
def test_right_maps_give_the_right_court(seed, tall):
    size = court_draw.SIZE[::-1] if tall else court_draw.SIZE
    q = court_draw.camera(np.random.default_rng(seed), size)
    sn = courtai.Seen(court_draw.truth(q, size).transpose(2, 0, 1) / 255.0)
    r, _ = courtai._fit(sn)
    assert apart(courtai._court(r[0], (sn.w, sn.h), (1280, 720)), courtai._court(q, size, (1280, 720))) < 0.4


def test_no_lines_means_no_court(monkeypatch):
    monkeypatch.setattr(courtai, "look", lambda im: np.zeros((10, 144, 256), np.float32))
    assert courtai.find(np.zeros((720, 1280, 3), np.uint8)) == (None, 0.0)


@needs_model
def test_wall_and_empty_picture_are_not_a_court():
    g = np.random.default_rng(3)
    for im in (np.full((720, 1280, 3), 90, np.uint8), g.integers(0, 255, (720, 1280, 3), np.uint8)):
        assert courtai.find(im)[1] < courtai.SURE


def _true() -> tuple[Court, dict]:
    pts = dict(far_left=[250.0, 200.0], far_right=[390.0, 200.0], near_service_right=[560.0, 320.0], near_service_left=[80.0, 320.0])
    return fit(pts, (640, 360)), pts


@pytest.mark.parametrize("conf", [0.2, 0.9])
def test_clip_lines_are_fixed_by_finger_and_kept(ctx, raw, monkeypatch, conf):
    """الخطوط مو مؤكدة: يصححها اللاعب، ونحفظ تصحيحه، ونستخدمه. مؤكدة: ما نطلب منه شيء."""
    c, db, w, _ = ctx
    true, pts = _true()
    size = []

    def found(bg):
        h, wd = bg.shape[:2]
        size[:] = [wd, h]
        k = wd / 640
        wrong = fit({n: [p[0] * k + (30 * k if n == "far_left" else 0), p[1] * k] for n, p in pts.items()}, (wd, h))
        return wrong, conf, "ai"

    monkeypatch.setattr(config, "COURT_AI", True)
    monkeypatch.setattr("padel.clip.run.propose", found)
    cid = upload(c, w, db, player(c), raw[True])
    page = c.get(f"/c/{cid}").text
    assert ("مو متأكدين من الخطوط" in page) == (conf < 0.5) and ("لقينا الخطوط لحالنا" in page) == (conf > 0.5)
    assert 'id="court"' in c.get(f"/c/{cid}/court").text and c.get(f"/m/{cid}/frame?t=1").status_code == 200
    good = {n: [p[0] * size[0] / 640, p[1] * size[1] / 360] for n, p in pts.items()}
    monkeypatch.setattr("web.app.check_court", lambda *a: 0.9)
    assert c.post(f"/c/{cid}/court", json=dict(court_points=good)).status_code == 422          # ما أكد إنه قارنها
    assert c.post(f"/c/{cid}/court", json=dict(court_points=good, court_ok=True)).status_code == 200
    fix, = db.court_fixes("local")
    assert fix["finder"] == "ai" and fix["points"] == good and fix["guess"] and db.court_fixes("someone") == []
    assert "اللي صححتها" in c.get(f"/c/{cid}").text
    monkeypatch.setattr("padel.clip.place.court_of", lambda *a: pytest.fail("المفروض نستخدم تصحيح اللاعب"))
    analyse(c, w, db, cid)
    assert db.match("local", cid)["setup"]["court_points"] == good
    c.post(f"/m/{cid}/delete")
    assert db.court_fixes("local") == []


def test_switch_is_off_until_it_is_approved():
    assert config.COURT_AI is False


def test_a_wall_behind_a_walkway_is_not_ours():
    """لون الأرضية لازم يوصل للجدار. ممر برتقالي قدامه يعني جدار الملعب اللي ورا."""
    good = dict(near=1.0, mid_near=1.0, net=1.0, far=1.0, left=0.9, right=0.9, wall=1.0, foot=1.0, net_up=0.0, err=0.03, foot_map=0.3)
    assert courtai.trust({**good, "carpet": 8.0}) >= courtai.SURE
    assert courtai.trust({**good, "carpet": 60.0}) < courtai.SURE


def test_net_foot_off_in_the_picture_is_not_sure():
    """الأرقام من مباراة حقيقية طلع فيها الملعب غلط وقال إنه متأكد."""
    wrong = dict(near=1.0, mid_near=0.984, net=0.656, far=1.0, left=0.732, right=0.707, wall=1.0, foot=0.188, net_up=0.076, err=0.071, foot_map=0.875)
    assert courtai.trust(wrong) < 0.4
