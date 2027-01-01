"""مقاطع قصيرة من الفيديو: أفضل نقاطك، أخطاء متكررة، وقرارات كان لها حل أفضل."""

from __future__ import annotations

import secrets
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d

from .ingest import frames, probe
from .players import Window
from .storage import MatchFiles
from .tracks import I


def span(analysis: dict, eid: str) -> tuple[float, float] | None:
    """بداية ونهاية المقطع لأي دليل (ضربة أو نقطة)."""
    for r in analysis["rallies"]:
        if r["id"] == eid:
            return r["t0"], r["t1"]
        for s in r["shots"]:
            if s["id"] == eid:
                return max(r["t0"], s["t"] - 3.0), min(r["t1"], s["t"] + 2.5)
    return None


def choose(analysis: dict, reviews: dict, tally: dict | None, priorities: list[dict]) -> list[dict]:
    from .coach.schema import BETTERS, CAUSES

    out: list[dict] = []
    used: set[str] = set()

    def add(kind: str, eid: str | None, title: str, note: str = "") -> None:
        s = span(analysis, eid) if eid else None
        if s and eid not in used and s[1] - s[0] > 1:
            used.add(eid)
            out.append(dict(id=f"c{len(out) + 1:02d}", kind=kind, ref=eid, title=title, note=note, t0=round(s[0], 2), t1=round(s[1], 2)))

    sh = {s["id"]: s for r in reviews.values() for s in r["shots"]}
    best = [k for k, r in reviews.items() if r["winner"] == "us" and (r["highlight"] == "great_point" or (r["ended_by"] == "me" and r["how"] == "winner")) and r["outcome_sure"] != "low"]
    for k in best[:5]:
        add("best", k, "نقطة ممتازة", reviews[k]["comment"])
    for p in priorities:
        for e in p["evidence"][:2]:
            add("mistake", e, p["title"], sh.get(e, {}).get("note", ""))
    if tally:
        for c, ids in sorted(tally["causes"].items(), key=lambda x: -len(x[1]))[:3]:
            for e in ids[:2]:
                add("mistake", e, CAUSES[c], sh[e]["note"])
        for b, ids in sorted(tally["better"].items(), key=lambda x: -len(x[1]))[:4]:
            add("decision", ids[0], f"كان الأفضل {BETTERS[b]}", sh[ids[0]]["note"])
    if not best:
        mine = [r for r in analysis["rallies"] if r.get("me") is not None and r["me_conf"] >= 0.6]
        for r in sorted(mine, key=lambda r: -len(r["shots"]))[:3]:
            add("long", r["id"], "من أطول نقاطك")
    return out[:16]


def _cut(video: Path, a: float, b: float, dst: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.2f}", "-i", str(video), "-t", f"{b - a:.2f}", "-vf", "scale='min(1280,iw)':-2", "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(dst)], check=True)


def make(files: MatchFiles, clips: list[dict]) -> None:
    shutil.rmtree(files.path("clips"), ignore_errors=True)      # نسخ المشاركة القديمة تروح مع مقاطعها
    files.path("clips").mkdir()
    v = files.path("video.mp4")
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(lambda c: _cut(v, c["t0"], c["t1"], files.path(f"clips/{c['id']}.mp4")), clips))


JOIN_S = 3.0        # وقفة أقصر من كذا ما نقصها: ممكن فاتتنا ضربة وسط النقطة، وقص النقطة أسوأ من ثلاث ثواني زيادة


def play_spans(rallies: list[dict], end: float) -> list[tuple[float, float]]:
    """أوقات اللعب بس، من قبل أول ضربة بشوي إلى بعد آخر ضربة."""
    out: list[tuple[float, float]] = []
    for a, b in sorted((max(0.0, r["t0"] - 0.8), min(end, r["t1"] + 0.5)) for r in rallies):
        if out and a <= out[-1][1] + JOIN_S:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        elif b > a:
            out.append((a, b))
    return out


def play_only(files: MatchFiles, rallies: list[dict], tick=lambda p: None) -> float | None:
    """نسخة من المباراة بدون التوقفات: play.mp4. ترجع مدتها، أو None إذا ما لقينا نقاط."""
    dst, v = files.path("play.mp4"), files.path("video.mp4")
    dst.unlink(missing_ok=True)
    S = play_spans(rallies, probe(v).duration)
    if not S:
        return None
    with tempfile.TemporaryDirectory(dir=files.dir) as d:
        def one(i: int) -> None:
            a, b = S[i]
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.3f}", "-i", str(v), "-t", f"{b - a:.3f}", "-vf", "scale='min(1280,iw)':-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-ac", "1", f"{d}/{i:04d}.ts"], check=True)
        with ThreadPoolExecutor(2) as ex:
            for n, _ in enumerate(ex.map(one, range(len(S)))):
                tick((n + 1) / len(S))
        Path(d, "l.txt").write_text("".join(f"file '{i:04d}.ts'\n" for i in range(len(S))))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-i", f"{d}/l.txt", "-c", "copy", "-movflags", "+faststart", f"{d}/play.mp4"], check=True)
        Path(d, "play.mp4").replace(dst)
    return round(probe(dst).duration, 1)


def vertical(files: MatchFiles, analysis: dict, clip: dict) -> Path:
    """نسخة 9:16 للمشاركة، تتبعك وسط الصورة. تنعمل وقت الطلب."""
    dst = files.path(f"clips/{clip['id']}-share.mp4")
    if dst.exists():
        return dst
    tmp = dst.with_name(f"{clip['id']}-{secrets.token_hex(4)}.part.mp4")
    w, h = analysis["size"]
    cw = int(h * 9 / 16) // 2 * 2
    r = next(r for r in analysis["rallies"] if r["id"] == clip["ref"] or any(s["id"] == clip["ref"] for s in r["shots"]))
    tr = Window.load(files.path(f"rallies/{r['id']}.npz")).tracks
    cx = np.nanmean(tr.kps[:, r["me"], :, 0], axis=1) if len(tr.t) else np.zeros(0)
    ok = ~np.isnan(cx)
    fps = min(30.0, probe(files.path("video.mp4")).fps)
    t = np.arange(clip["t0"], clip["t1"] + 1, 1 / fps)     # المسار نحسبه أول، والصور تمر وحدة وحدة بدون ما تنحفظ بالذاكرة
    x = np.interp(t, tr.t[ok], cx[ok]) if ok.sum() > 2 else np.full(len(t), w / 2)
    x = np.clip(gaussian_filter1d(x, 12) - cw / 2, 0, max(0, w - cw)).astype(int)
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{cw}x{h}", "-r", f"{fps:.3f}", "-i", "-", "-ss", f"{clip['t0']:.2f}",
                           "-t", f"{clip['t1'] - clip['t0']:.2f}", "-i", str(files.path("video.mp4")), "-map", "0:v", "-map", "1:a?", "-vf", "scale=720:1280", "-c:v", "libx264",
                           "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(tmp)], stdin=subprocess.PIPE)
    try:
        for (_, im), a in zip(frames(files.path("video.mp4"), fps, clip["t0"], clip["t1"]), x):
            ff.stdin.write(np.ascontiguousarray(im[:, a:a + cw]).tobytes())
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("ما قدرنا نجهز نسخة المشاركة")
        tmp.replace(dst)
    finally:
        if ff.poll() is None:
            ff.kill()
            ff.wait()
        tmp.unlink(missing_ok=True)
    return dst


HOT = (63, 242, 221)            # أصفر الكرة، بترتيب BGR
JOINT = {"knL": "left_knee", "knR": "right_knee", "anL": "left_ankle", "anR": "right_ankle"}


def replay(hit: float, key: float, total: float) -> list[tuple[float, float]]:
    """[(وقت الفيديو، قوة العلامة)] لكل 1/25 ثانية: مرة بسرعتها، وبعدها إعادة بطيئة توقف عند key ثم تكمل."""
    ramp = lambda a, b, v: [(t, 0.0) for t in np.arange(max(0.0, a), b, v / 25)]
    m = 32                              # مدة الوقفة
    fast = ramp(hit - 1.7, hit + 0.8, 1.0)
    slow = ramp(key - 0.7, key, 0.45) + [(key, min(1.0, (i + 1) / 5, (m - i) / 5)) for i in range(m)] + ramp(key, max(key, hit) + 0.35, 0.45)
    n, out = max(1, round(total * 25)), []
    while len(out) < n:                 # الوقت قصير؟ الإعادة أهم
        out += (fast if n - len(out) > len(fast) + len(slow) * 0.7 else []) + slow
    return [(float(t), a) for t, a in out[:n]]


def _mark(im: np.ndarray, P: np.ndarray, px, k: float, me: int, mate: int | None, tall: float, a: float, joint: list[str], hand: str) -> None:
    """خط أصفر تحتك (وأبيض تحت شريكك)، ودائرة على المكان المقصود وقت الوقفة. P: (لاعبين، 17، 2) بكسل الفيديو."""
    line = lambda fn, col, w: (fn((25, 3, 33), w + 5), fn(col, w))
    for p, col in ((mate, (255, 255, 255)), (me, HOT)):
        if p is not None and np.isfinite(f := P[p, [I["left_ankle"], I["right_ankle"]]].mean(0)).all():
            r = max(16, int(tall * 0.3 * k))
            line(lambda c, w: cv2.ellipse(im, px((f[0], f[1] + tall * 0.03)), (r, max(6, int(r * 0.3))), 0, 0, 360, c, w, cv2.LINE_AA), col, 5)
    if a <= 0:
        return
    at = []
    for j in joint:
        if j == "racket":               # المضرب امتداد الساعد
            e, w = P[me, I[f"{hand}_elbow"]], P[me, I[f"{hand}_wrist"]]
            at.append(w + (w - e) / max(1e-6, np.linalg.norm(w - e)) * tall * 0.15)
        elif j in JOINT:
            at.append(P[me, I[JOINT[j]]])
    top = im.copy()
    for q in at:
        if np.isfinite(q).all():
            r = int(tall * k * (0.13 if joint == ["racket"] else 0.09) * (1.5 - 0.5 * a))
            line(lambda c, w: cv2.circle(top, px(q), r, c, w, cv2.LINE_AA), HOT, 8)
    cv2.addWeighted(top, a, im, 1 - a, 0, im)


def focus(files: MatchFiles, analysis: dict, ref: str, dst: Path, total: float, size: tuple[int, int], key: float = 0.0, joint: list[str] = (), wide: bool = False) -> Path:
    """مقطع "وش سويت": ضربتك مقربة عليك وتنعاد ببطء، وتوقف قبل الضربة أو عندها (key بالثواني منها) والدائرة على المكان المقصود.
    وإذا ref نقطة كاملة نعرض آخرها، ومعها أو مع wide نعرض الملعب كله ونأشر عليك وعلى شريكك."""
    r = next(r for r in analysis["rallies"] if r["id"] == ref or any(s["id"] == ref for s in r["shots"]))
    s = next((s for s in r["shots"] if s["id"] == ref), None)
    video, (W, H), (w, h), me = files.path("video.mp4"), analysis["size"], size, r["me"]
    tr, info = Window.load(files.path(f"rallies/{r['id']}.npz")).tracks, probe(video)
    end = info.duration - 0.1
    last = min(r["t1"], end) - total
    if s and wide:
        last, s = min(last, s["t"] - 0.6 * total), None
    plan = replay(s["t"], s["t"] + key, total) if s else [(max(r["t0"], last) + i / 25, 0.0) for i in range(max(1, round(total * 25)))]
    plan = [(min(t, end if s else r["t1"], end), a) for t, a in plan]
    T0, T1 = min(t for t, _ in plan), max(t for t, _ in plan)

    fps = min(30.0, info.fps)
    grid = np.arange(T0, T1 + 1 / fps, 1 / fps)
    K = np.full((len(grid), *tr.kps.shape[1:3], 2), np.nan)     # مكان كل مفصل في كل لقطة نعرضها. فجوة أطول من ثلث ثانية ما نخمنها
    for p, j, c in np.ndindex(*K.shape[1:]):
        ok = np.flatnonzero(~np.isnan(tr.kps[:, p, j, c]))
        if len(ok) > 1:
            K[:, p, j, c] = np.interp(grid, tr.t[ok], tr.kps[ok, p, j, c], np.nan, np.nan)
            K[np.abs(grid[:, None] - tr.t[ok][None]).min(1) > 0.35, p, j, c] = np.nan
    near = tr.height_px[(tr.t >= T0) & (tr.t <= T1), me]
    tall = float(np.nanmedian(near)) if np.isfinite(near).any() else 0.0
    mid = K[:, me].mean(1)
    ok = np.isfinite(mid).all(1)
    if s and (not tall or ok.mean() < 0.4):
        raise LookupError("ما كنت باين في هالضربة")
    ch = float(np.clip(tall / 0.5, H * 0.3, H)) if s else float(H)
    cw = min(float(W), ch * w / h)
    ch = min(ch, cw * h / w)
    if s:                                # الكاميرا تلحقك بهدوء
        c = np.stack([gaussian_filter1d(np.interp(grid, grid[ok], mid[ok, i]), fps * 0.35, mode="nearest") for i in (0, 1)], 1)
    else:
        c = np.tile([W / 2, H / 2], (len(grid), 1))
    org = np.clip(c - [cw / 2, ch / 2], 0, [W - cw, H - ch])

    idx = lambda t: int(np.clip(round((t - T0) * fps), 0, len(grid) - 1))
    seen: dict[int, np.ndarray] = {}
    for t, im in frames(video, fps, T0, T1 + 0.05):
        i = idx(t)
        (x, y), kx, ky = org[i], w / cw, h / ch
        im = cv2.warpAffine(im, np.array([[kx, 0, -x * kx], [0, ky, -y * ky]]), (w, h), flags=cv2.INTER_AREA if kx < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        seen[i] = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]      # مضغوطة، عشان ما تاكل الذاكرة
    if not seen:
        raise RuntimeError("ما قدرنا نقرأ مقطعك")
    have = np.array(sorted(seen))
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", "25", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                           "-pix_fmt", "yuv420p", str(dst)], stdin=subprocess.PIPE)
    try:
        for t, a in plan:
            i = int(have[np.abs(have - idx(t)).argmin()])
            im, (x, y) = cv2.imdecode(seen[i], cv2.IMREAD_COLOR), org[i]
            px = lambda q: (int(round((q[0] - x) * w / cw)), int(round((q[1] - y) * h / ch)))
            _mark(im, K[i], px, w / cw, me, None if s else r.get("mate"), tall or H / 4, a, list(joint), analysis.get("hand", "right"))
            ff.stdin.write(im.tobytes())
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("ما قدرنا نجهز مقطعك")
    finally:
        if ff.poll() is None:
            ff.kill()
            ff.wait()
    return dst
