"""كور وهمية نعرف مسارها، مرسومة فوق لقطات حقيقية: كم كرة يمسكها التطبيق، وكم يغلط في مكانها؟

هذي أرقام مصنوعة، مو دقة على لعب حقيقي: الكرة الحقيقية تختفي وتتلخبط أكثر. فايدتها نعرف وين الحد، ونقارن قبل وبعد.
كل مقطع (مجلد فيه video.mp4 وperson.npz وclip.json) يبقى على الجهاز. نستخدم بس الضربات اللي ما طلع فيها مسار حقيقي، عشان ما تختلط الكرتين.

python tools/ball_synth.py FOLDER... [--balls 4]
"""

from __future__ import annotations

import argparse
import json
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

from padel.clip import flight, hunt, scenes
from padel.clip.follow import Person
from padel.court import L, W, Court
from padel.ingest import frames

KINDS = ("direct", "bounced", "lob")


def scene(d: Path, s: dict, A: dict) -> dict | None:
    p, pl, t = Person.load(d / "person.npz"), s["place"], s["t"]
    if pl["v"] != "ok" or not pl["rivals"]:
        return None
    F = list(frames(d / "video.mp4", 60, max(scenes.span(A["cuts"], t, A["duration"])[0], t - hunt.AGO - 0.1), t + 0.05))
    T = np.array([x for x, _ in F])
    flip = A["net"] == "down"
    real = lambda o: [W - o[0], L - o[1]] if flip else list(o[:2])
    return dict(name=f"{d.name}@{t}", t=t, T=T, ims=[im for _, im in F], K=[p.kps[int(np.abs(p.t - x).argmin())] for x in T], h=p.cut(t - 1.5, t + 1).tall,
                cam=flight.Cam(Court.from_dict(pl["court"]), tuple(A["size"])), rivals=[real(o) for o in pl["rivals"]], me=real(pl["hit"]))


def make(kind: str, o: list, me: list, k: float, r: np.random.Generator):
    """مسار من عند خصم لعندك. يرجع (وقت ضربة الخصم، دالة المكان) أو None."""
    P = np.array([o[0] + r.uniform(-0.6, 0.6), o[1] + r.uniform(0, 0.4), r.uniform(0.5, 2.2)])
    hit = np.array([me[0] + r.uniform(-0.8, 0.8), me[1] - r.uniform(0.2, 0.8), r.uniform(0.5, 2.0) if kind != "lob" else r.uniform(1.9, 2.6)])
    if kind != "bounced":
        dur = r.uniform(0.8, 1.3) if kind == "direct" else r.uniform(1.7, 2.2)
        g = flight._arc(P[None], hit[None], dur, np.array([0.0, 1e-3]))[0]
        q = np.r_[P, (g[1] - g[0]) / 1e-3]
        return k - dur, lambda t: flight.fly(q, k - dur, np.atleast_1d(t))
    up, on, t2 = r.uniform(0.6, 0.85), r.uniform(0.5, 0.8), r.uniform(0.35, 0.6)
    for y in np.arange(me[1] - 1.5, 11.5, -0.25):        # وين لازم تنزل عشان توصلك بعد t2
        B = np.array([P[0] + (hit[0] - P[0]) * (y - P[1]) / (hit[1] - P[1]), y, 0.033])
        for dur in np.arange(0.6, 1.3, 0.05):
            g = flight._arc(P[None], B[None], dur, np.array([dur - 1e-3, dur]))[0]
            v = (g[1] - g[0]) / 1e-3
            z = np.r_[B[:2], k - t2, v, v[0] * on, v[1] * on, -v[2] * up, 0.0]
            e = hunt._two(z, np.array([k]))[0]
            if abs(e[1] - hit[1]) < 0.3 and 0.3 < e[2] < 1.8:
                return k - t2 - dur, lambda t: hunt._two(z, np.atleast_1d(t))
    return None


def draw(im: np.ndarray, cam, at, t: float, dt: float, r: np.random.Generator) -> np.ndarray:
    """كرة قطرها 6.5 سم، ممدودة بحركتها وقت فتح العدسة، ولونها يخف مع صغرها، ومعها ضغط مثل الفيديو."""
    u = cam.px(at(np.linspace(t - 0.25 * dt, t + 0.25 * dt, 7)))
    X = at(np.array([t]))
    w = cam.px(X + [[0.0325, 0, 0]]) - cam.px(X - [[0.0325, 0, 0]])
    rad = max(float(np.hypot(*w[0])) / 2, 0.8)
    a = np.zeros(im.shape[:2], np.float32)
    for x, y in u:
        if 0 <= x < im.shape[1] and 0 <= y < im.shape[0]:
            m = np.zeros_like(a)
            cv2.circle(m, (int(x * 16), int(y * 16)), int(rad * 16), 1.0, -1, cv2.LINE_AA, 4)
            a += m / len(u)
    if not a.any():
        return im
    a = cv2.GaussianBlur(a, (0, 0), 0.8)[..., None]
    out = (im * (1 - a) + np.array([90, 225, 215]) * a + r.normal(0, 2, im.shape) * (a > 0)).clip(0, 255).astype(np.uint8)
    return cv2.imdecode(cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 80])[1], 1)


def run(job: tuple) -> dict:
    d, s, A, kind, seed = job
    x, r = scene(d, s, A), np.random.default_rng(seed)
    if x is None:
        return dict(skip="place")
    T, dt, cam, k, me = x["T"], float(np.median(np.diff(x["T"]))), x["cam"], x["t"], x["me"]
    phases, ims, at = tuple(range(5)) if 0.038 < dt < 0.042 else (None,), x["ims"], None
    o = x["rivals"][int(r.integers(len(x["rivals"])))]
    if kind in KINDS:
        got = make(kind, o, me, k, r)
        if got is None:
            return dict(skip="shape")
        (t0, at), c = got, flight._clock(T, T[0], dt, phases[int(r.integers(len(phases)))])
        ims = [draw(im, cam, at, t, dt, r) if t0 <= t <= k else im for im, t in zip(ims, c)]
    elif kind == "empty":           # بدون كرة، وبمكان ثاني لك وللخصوم: أي مسار يطلع هنا غلط
        me = [float(r.uniform(1, 9)), float(r.uniform(12, 18))]
        x["rivals"] = [[float(r.uniform(1, 9)), float(r.uniform(1, 8))] for _ in range(2)]
    D = [cam.to_flat(q) if len(q) else np.zeros((0, 2)) for q in flight._pale(ims, x["K"], x["h"])]
    f = hunt.find(cam, T, D, k, x["rivals"], me, phases)
    out = dict(name=x["name"], kind=kind, found=bool(f and hunt.trust(f[1])), proof=round(f[1]["proof"]) if f else 0)
    if out["found"] and at:
        b, t1 = f[1], f[1]["t1"]
        got = flight.fly(b["q"], b["c0"], np.array([t1]))[0] if f[0] == "direct" else hunt._two(b["y"], np.array([t1]))[0]
        out |= dict(right=(f[0] == "bounced") == (kind == "bounced"), off=float(np.linalg.norm(got - at(t1)[0])), t1=abs(float(t1 - k)), t0=abs(float(b["t0"] - t0)))
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("folders", nargs="+", type=Path)
    a.add_argument("--balls", type=int, default=4)
    z = a.parse_args()
    shots = [(d, s, A) for d in z.folders for A in [json.loads((d / "clip.json").read_text())] for s in A["shots"]]
    with Pool() as p:
        bare = p.map(run, [(*x, "bare", 0) for x in shots], 1)
        free = [x for x, r in zip(shots, bare) if "skip" not in r and not r["found"]]
        print(f"{len(free)} shots with no real ball path, of {len(shots)}", flush=True)
        R = [r for r in p.imap_unordered(run, [(*x, k, 100 * n + i) for n, x in enumerate(free) for i in range(z.balls) for k in (*KINDS, "empty")]) if "skip" not in r]
    for k in (*KINDS, "empty"):
        q = [r for r in R if r["kind"] == k]
        g = [r for r in q if r["found"]]
        say = f"{k}: found {len(g)} of {len(q)}"
        if k != "empty" and g:
            good = [r for r in g if r["right"] and r["off"] < 0.5]
            say += f", right {len(good)}, place error median {np.median([r['off'] for r in g]):.2f} m, contact time error median {np.median([r['t1'] for r in g]):.2f} s"
            say += "".join(f"\n   wrong: {r}" for r in g if r not in good)
        print(say, *(f"\n   false: {r}" for r in g if k == "empty"))
