"""نختبر خطوط الملعب على 11 زاوية مرسومة ببرنامج Blender (زجاج وشبك وانعكاس)، مو بالرسام اللي تدرب عليه النموذج.

python tools/court_eval.py draw مجلد [رقم]     # يرسم الصور. يحتاج bpy
python tools/court_eval.py run مجلد            # يشغل البحث القديم والجديد ويرسم الخطوط فوق الصور. الأرقام على رسم، مو تصوير حقيقي
python tools/court_eval.py see مجلد [صورة...]  # صور حقيقية: يرسم الخطوط والثقة بس، لأن مكان الخطوط الصحيح مو معروف بالقياس
"""

import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
from padel.court import NET, L, LINES, W, Court  # noqa: E402
from padel.findcourt import apart, cameras  # noqa: E402

#   ارتفاع، بعد ورا الزجاج، x، فتحة، ميل، لفة، دوران، تقويس، بالطول؟، لون الأرض
PLACES = [
    (1.5, 0.15, 5.0, 100, 12, 0, 0.0, 0.00, 0, "#3E6FB0"), (2.75, 0.15, 5.0, 104, 25, 0, 0.0, 0.25, 0, "#3E6FB0"), (4.0, 3.0, 5.0, 75, 18, 0, 0.0, 0.00, 0, "#3C7A4E"),
    (7.0, 9.0, 5.0, 48, 21, 0, 0.0, 0.00, 0, "#B0603A"), (3.0, 1.5, 3.8, 85, 17, -6, 1.5, 0.10, 0, "#76549F"), (1.7, 0.05, 5.0, 99, 1, 0, 0.6, 0.00, 1, "#3E6FB0"),
    (3.0, 0.20, 5.0, 112, 27, 0, 0.0, 0.50, 0, "#2F5FA8"), (1.3, 0.60, 6.6, 95, 8, -8, -1.0, 0.15, 0, "#3C7A4E"), (2.2, 0.30, 4.0, 104, 8, 4, 0.8, 0.10, 1, "#7C4A4A"),
    (4.6, 0.60, 5.2, 108, 34, 0, 0.0, 0.60, 0, "#3E6FB0"), (1.9, 2.20, 5.0, 74, 9, 0, 0.0, 0.05, 0, "#4A4F58"),
]
SIZE = (1280, 720)


def size_of(p):
    return SIZE[::-1] if p[8] else SIZE


def true(i: int) -> Court:
    p = PLACES[i]
    w, h = size_of(p)
    return Court(np.linalg.inv(cameras(np.array([p[:7]], float), (w, h))[0][:, [0, 1, 3]]), p[7], (w / 2, h / 2), w / 2)


def draw(to: Path, only: int | None = None) -> None:
    from court3d import court as B
    to.mkdir(parents=True, exist_ok=True)
    for i, p in enumerate(PLACES):
        if (only is not None and i != only) or (to / f"{i + 1:02d}.png").exists():
            continue
        (w, h), k1 = size_of(p), p[7]
        # نرسم صورة أوسع بدون تقويس، ثم نقوسها
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        d = np.stack([x + 0.5 - w / 2, y + 0.5 - h / 2], -1) / (w / 2)
        u = d * (1 + k1 * (d**2).sum(-1, keepdims=True)) * (w / 2)
        sw, sh = int(np.abs(u[..., 0]).max() * 2) + 4, int(np.abs(u[..., 1]).max() * 2) + 4
        B.C["turf"] = p[9]
        g = 0.7                     # نرسم أصغر ونكبر، عشان الوقت
        B.fresh(round(sw * g), round(sh * g), 12)
        M = B.court()
        B.venue(M, 3 + i)
        B.lights(1.0, M=M)
        P = cameras(np.array([p[:7]], float), (w, h))[0]
        f = max(w, h) / 2 / np.tan(np.radians(p[3]) / 2)
        R = np.linalg.inv(np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]])) @ P[:, :3]
        B.cam((p[2] - W / 2, -(L + p[1] - NET), p[0]), K=np.diag([f * g, f * g, 1.0]), R=R @ np.diag([1.0, -1.0, 1.0]))
        B.shoot(to / "flat.png")
        im = cv2.imread(str(to / "flat.png"))
        im = cv2.remap(im, u[..., 0] * g + round(sw * g) / 2 - 0.5, u[..., 1] * g + round(sh * g) / 2 - 0.5, cv2.INTER_CUBIC)
        im = np.clip(im + np.random.default_rng(i).normal(0, 3, im.shape), 0, 255).astype(np.uint8)
        cv2.imwrite(str(to / f"{i + 1:02d}.png"), im)
        (to / "flat.png").unlink()


def paint(im: np.ndarray, c: Court, col=(0, 255, 255), edge=True) -> np.ndarray:
    """الخطوط والأطراف والشبكة فوق الصورة، مع تقويس العدسة."""
    o, (h, w) = im.copy(), im.shape[:2]
    t = max(2, round(max(w, h) / 500))
    H = np.linalg.inv(c.H)
    for a, b in [*LINES, *([((0, 0), (W, 0)), ((0, 0), (0, L)), ((W, 0), (W, L)), ((0, NET), (W, NET))] if edge else [])]:
        q = np.array(a, float) + (np.array(b, float) - np.array(a, float)) * np.linspace(0, 1, 160)[:, None]
        z = np.c_[q, np.ones(len(q))] @ H.T
        ok = z[:, 2] * np.sign((H @ [5, 5, 1])[2]) > 0.02 * abs((H @ [5, 5, 1])[2])
        if ok.sum() > 1:
            cv2.polylines(o, [np.clip(c.to_px(q[ok]), -9000, 9000).round().astype(np.int32)], False, col, t, cv2.LINE_AA)
    return o


def label(im, text, good):
    s = max(im.shape) / 1280
    cv2.rectangle(im, (0, 0), (round(560 * s), round(44 * s)), (0, 0, 0), -1)
    cv2.putText(im, text, (round(10 * s), round(31 * s)), 0, 0.85 * s, (90, 255, 90) if good else (80, 160, 255), max(1, round(2 * s)), cv2.LINE_AA)
    return im


def run(to: Path) -> None:
    from padel import courtai
    from padel.clip.place import find
    rows = []
    for i in range(len(PLACES)):
        f = to / f"{i + 1:02d}.png"
        if not f.exists():
            continue
        im, T = cv2.imread(str(f)), true(i)
        a = time.time()
        old, oc = find(im)
        b = time.time()
        new, nc = courtai.find(im)
        e = time.time()
        r = dict(place=i + 1, old=round(apart(old, T), 2) if old else None, old_conf=oc, old_s=round(b - a, 1), new=round(apart(new, T), 2) if new else None, new_conf=nc, new_s=round(e - b, 1))
        rows.append(r)
        print(r, flush=True)
        if new:
            cv2.imwrite(str(to / f"lines_{i + 1:02d}.jpg"), label(paint(im, new), f"{i + 1}: off {r['new']} m, conf {nc:.2f}", nc >= courtai.SURE and r["new"] < 0.3))
    (to / "result.json").write_text(json.dumps(rows, indent=1))


def see(to: Path, files: list[str]) -> None:
    from padel import courtai
    to.mkdir(parents=True, exist_ok=True)
    for f in files:
        im = cv2.imread(f)
        t = time.time()
        c, conf, d = courtai.find(im, debug=True)
        print(Path(f).stem, "conf", conf, {k: round(v, 2) for k, v in d.get("sup", {}).items() if k != "open" and v is not None}, "rival", d.get("rival"), f"{time.time() - t:.1f} s", flush=True)
        if d:
            cv2.imwrite(str(to / f"maps_{Path(f).stem}.jpg"), np.hstack([(np.clip(m, 0, 1) * 255).astype(np.uint8) for m in (d["maps"][:5].max(0), d["maps"][5:8].max(0), d["maps"][8])]))
        cv2.imwrite(str(to / f"lines_{Path(f).stem}.jpg"), label(paint(im, c) if c else im, f"conf {conf:.2f}", conf >= courtai.SURE))


if __name__ == "__main__":
    what, to = sys.argv[1], Path(sys.argv[2])
    if what == "draw":
        draw(to, int(sys.argv[3]) - 1 if len(sys.argv) > 3 else None)
    elif what == "run":
        run(to)
    else:
        see(to, sys.argv[3:])
