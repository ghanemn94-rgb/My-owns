"""يركّب فيديو اختبار من حركة المحترفين المعلّمة: ملعب مرسوم، أشخاص مجسمين، كرة، وصوت ضربات.

للاختبار فقط. الناتج ما ينرفع على الريبو.
  python tools/synth.py <labels> <out.mp4> [ثواني] [--dead ثواني بين النقاط]
"""

from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from padel.benchmark import pt100
from padel.court import EDGES, LINES, Court, _samples
from padel.tracks import I, fill_gaps

SHIRT = [(40, 40, 200), (200, 120, 30), (60, 170, 60), (30, 200, 230)]
SHORT = [(30, 30, 30), (120, 60, 20), (240, 240, 240), (60, 30, 60)]
SKIN = (120, 160, 205)


def person(im, k, h, i):
    p = lambda n: tuple(int(v) for v in k[I[n], :2])
    w = lambda f: max(2, int(h * f))
    for s in ("left", "right"):
        cv2.line(im, p(f"{s}_hip"), p(f"{s}_knee"), SKIN, w(0.085), cv2.LINE_AA)
        cv2.line(im, p(f"{s}_knee"), p(f"{s}_ankle"), SKIN, w(0.06), cv2.LINE_AA)
        a = np.array(p(f"{s}_ankle"))
        cv2.ellipse(im, tuple(int(v) for v in a + [0, w(0.02)]), (w(0.055), w(0.025)), 0, 0, 360, (245, 245, 245), -1, cv2.LINE_AA)
        m = (k[I[f"{s}_hip"], :2] * 0.45 + k[I[f"{s}_knee"], :2] * 0.55).astype(int)
        cv2.line(im, p(f"{s}_hip"), tuple(int(v) for v in m), SHORT[i], w(0.12), cv2.LINE_AA)
    t = np.array([p("left_shoulder"), p("right_shoulder"), p("right_hip"), p("left_hip")])
    cv2.fillConvexPoly(im, cv2.convexHull(t), SHIRT[i], cv2.LINE_AA)
    cv2.polylines(im, [cv2.convexHull(t)], True, SHIRT[i], w(0.07), cv2.LINE_AA)
    for s in ("left", "right"):
        cv2.line(im, p(f"{s}_shoulder"), p(f"{s}_elbow"), SHIRT[i], w(0.06), cv2.LINE_AA)
        cv2.line(im, p(f"{s}_elbow"), p(f"{s}_wrist"), SKIN, w(0.045), cv2.LINE_AA)
    d = k[I["right_wrist"], :2] - k[I["right_elbow"], :2]
    d = d / (np.linalg.norm(d) + 1e-6)
    r = k[I["right_wrist"], :2] + d * h * 0.17
    cv2.line(im, p("right_wrist"), tuple(int(v) for v in r), (20, 20, 20), w(0.02), cv2.LINE_AA)
    cv2.circle(im, tuple(int(v) for v in r), w(0.075), (30, 30, 160), -1, cv2.LINE_AA)
    n = (k[I["left_shoulder"], :2] + k[I["right_shoulder"], :2]) / 2
    e = n + (k[I["nose"], :2] - n) * 0.9
    cv2.line(im, tuple(int(v) for v in n), tuple(int(v) for v in e), SKIN, w(0.05), cv2.LINE_AA)
    cv2.ellipse(im, tuple(int(v) for v in e), (w(0.05), w(0.066)), 0, 0, 360, SKIN, -1, cv2.LINE_AA)
    cv2.ellipse(im, tuple(int(v) for v in e - [0, h * 0.025]), (w(0.052), w(0.045)), 0, 180, 360, (30, 40, 50), -1, cv2.LINE_AA)


def render(job) -> None:
    cv2.setNumThreads(1)
    plan, path, bg, kps, xy, height, ball, n0, n1, hh = job
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1920x1080", "-r", "30", "-i", "-", "-threads", "1",
                           "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for f in plan:
        im = bg.copy()
        g = abs(f)
        ps = [p for p in range(4) if not np.isnan(kps[g, p]).any()]
        ps.sort(key=lambda p: xy[g, p, 1] if not np.isnan(xy[g, p, 1]) else 0)
        net_done = False
        for p in ps + [None]:
            if not net_done and (p is None or xy[g, p, 1] >= 10):
                box = np.array([n0, n1, n1 - [0, hh], n0 - [0, hh]]).astype(np.int32)
                y0, y1 = box[:, 1].min(), box[:, 1].max() + 1
                ov = im[y0:y1].copy()
                cv2.fillConvexPoly(ov, box - [0, y0], (40, 40, 40))
                im[y0:y1] = cv2.addWeighted(ov, 0.35, im[y0:y1], 0.65, 0)
                cv2.line(im, tuple(int(v) for v in n0 - [0, hh]), tuple(int(v) for v in n1 - [0, hh]), (245, 245, 245), 4, cv2.LINE_AA)
                net_done = True
            if p is not None:
                person(im, kps[g, p], np.nanmedian(height[max(0, g - 10):g + 11, p]), p)
        if f >= 0 and not np.isnan(ball[g]).any():
            cv2.circle(im, tuple(int(v) for v in ball[g]), 6, (60, 240, 230), -1, cv2.LINE_AA)
        ff.stdin.write(im.tobytes())
    ff.stdin.close()
    ff.wait()


def main(labels: Path, out: Path, seconds: float, dead: float) -> None:
    name = pt100.MATCHES[0]
    m = pt100.load(labels, name)
    tr = m["tracks"]
    H = np.array(json.loads((labels / f"{name}_homography.json").read_text())["homography"][0]["H"])
    court = Court(H)
    kps = fill_gaps(tr.kps[..., :2], 20)
    rng = np.random.default_rng(3)
    bg = np.full((1080, 1920, 3), (70, 75, 70), np.uint8)
    cv2.fillConvexPoly(bg, court.to_px(np.array([[0, 0], [10, 0], [10, 20], [0, 20]], float)).astype(np.int32), (150, 95, 40), cv2.LINE_AA)
    for a, b in LINES:
        cv2.polylines(bg, [court.to_px(_samples([(a, b)])).round().astype(np.int32)], False, (240, 240, 240), 5, cv2.LINE_AA)
    n0, n1 = court.to_px(np.array([[0, 10], [10, 10]], float))
    hh = np.linalg.norm(n1 - n0) / 10 * 0.9
    plan, t, hits, truth = [], 0.0, [], []
    for a, b, R in pt100.rallies(m):
        H_ = pt100.hitters(m, R)
        a0 = max(0, a - 15)
        truth.append(dict(t0=t, t1=t + (b - a0) / 30, shots=[dict(t=t + (f - a0) / 30, slot=int(p), far=bool(tr.xy[f, p, 1] < 10), kind=s[0]) for s, (p, f, _) in zip(R, H_)]))
        hits += [x["t"] for x in truth[-1]["shots"]]
        plan += list(range(a0, b))
        t += (b - a0) / 30
        k = int(dead * 30)
        plan += [-b] * k
        t += k / 30
        if t > seconds:
            break
    sr, X = 22050, rng.normal(0, 0.004, int((t + 1) * 22050)).astype(np.float32)
    for h in hits + list(rng.uniform(0, t, int(t * 0.15))):
        i, L = int(h * sr), int(0.03 * sr)
        X[i:i + L] += (rng.normal(0, 0.5, L) * np.exp(-np.arange(L) / (0.006 * sr)))[: len(X) - i].astype(np.float32)
    n = -(-len(plan) // 4)
    n += -n % 30
    jobs = [(plan[i:i + n], f"{out}.{i}.mp4", bg, kps, tr.xy, tr.height_px, m["ball"], n0, n1, hh) for i in range(0, len(plan), n)]
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(render, jobs))
    Path(str(out) + ".txt").write_text("".join(f"file '{Path(j[1]).resolve()}'\n" for j in jobs))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(out) + ".txt", "-c", "copy", str(out) + ".v.mp4"], check=True)
    for q in [j[1] for j in jobs] + [str(out) + ".txt"]:
        Path(q).unlink()
    X.tofile(str(out) + ".f32")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out) + ".v.mp4", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", str(out) + ".f32",
                    "-c:v", "copy", "-c:a", "aac", "-shortest", str(out)], check=True)
    Path(str(out) + ".v.mp4").unlink()
    Path(str(out) + ".f32").unlink()
    Path(str(out) + ".truth.json").write_text(json.dumps(truth))
    print("ثواني", round(t, 1), "نقاط", len(truth), "ضربات", len(hits))


if __name__ == "__main__":
    a = sys.argv
    main(Path(a[1]), Path(a[2]), float(a[3]) if len(a) > 3 else 200, float(a[a.index("--dead") + 1]) if "--dead" in a else 0)
