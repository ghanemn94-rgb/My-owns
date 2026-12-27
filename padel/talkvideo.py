"""فيديو الكوتش: كلامه بصوت، ووجهه يتحرك معه لقطة لقطة، ومقطعك يطلع وقت ما يشرح المشكلة."""

from __future__ import annotations

import base64
import json
import re
import secrets
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from markupsafe import Markup

from . import clips, mouth, studio, voice
from .coach import demo, talk
from .ingest import BadVideo, probe
from .report import render
from .storage import MatchFiles

FPS, W, H = 25, 1080, 1920
GAP, REST, TAIL = 0.32, 0.26, 1.2    # سكتة بين الفقرات، وأطول سكتة داخل الفقرة، ووقت الشعار في الأخير
FILM = (40, 366, 1000, 562)         # مكان مقطعك في الصورة: x, y, w, h (نفس إطار talk.html)
CAP = 34                            # حروف سطر الترجمة تقريبًا


class NoVideo(Exception):
    """ما قدرنا نطلع الفيديو، والتقرير ما يتأثر."""


def lips(x: np.ndarray, sr: int, n: int) -> tuple[list[float], list[float], list[float]]:
    """من الصوت: فتحة الفم، عرضه (عريض للياء والسين، ومدور للواو)، والتأكيد. قيمة لكل لقطة."""
    win = int(0.04 * sr)
    pad = np.pad(x, (win // 2, win + sr // FPS))
    w = np.hanning(win)
    F = np.stack([pad[int(i * sr / FPS):int(i * sr / FPS) + win] * w if int(i * sr / FPS) + win <= len(pad) else np.zeros(win) for i in range(n)])
    rms = np.sqrt((F ** 2).mean(1))
    top = np.percentile(rms[rms > 0.005], 92) if (rms > 0.005).any() else 1.0
    a = np.clip((rms / top - 0.06) / 0.94, 0, 1) ** 0.75
    P, f = np.abs(np.fft.rfft(F)) ** 2, np.fft.rfftfreq(win, 1 / sr)
    band = lambda lo, hi: P[:, (f >= lo) & (f < hi)].sum(1)
    front, back = band(1700, 5000), band(250, 1100) + 1e-9
    wide = np.clip(0.9 * np.log10(front / back + 1e-6) + 0.75, -0.9, 0.9) * (a > 0.05)
    hiss = np.clip((band(3500, 9000) / (band(100, 9000) + 1e-9) - 0.45) / 0.3, 0, 1)       # السين والشين: أسنان والفم شبه مسكر
    a = a * (1 - 0.65 * hiss)
    out = np.zeros(n)
    for i in range(n):      # يفتح بسرعة ويسكر أهدى، زي الفم الحقيقي
        p = out[i - 1] if i else 0.0
        out[i] = p + (a[i] - p) * (0.8 if a[i] > p else 0.55)
    out[a < 0.02] *= 0.4
    k = np.array([1, 2, 1]) / 4
    slow = np.convolve(rms / top, np.ones(9) / 9, "same")
    push = np.clip((slow - 0.62) / 0.4, 0, 1)
    push = np.convolve(push, np.ones(7) / 7, "same")
    r = lambda v: [round(float(q), 3) for q in v]
    return r(out), r(np.convolve(wide, k, "same")), r(push)


def lines(text: str, a: float, b: float, rest: float = GAP, starts: list[float] | None = None) -> list[dict]:
    """الترجمة سطر سطر. starts: وقت بداية كل كلمة منطوقة إذا عرفناه، وإلا نقدّر على قد طول الكلام."""
    parts: list[str] = []
    for sent in re.split(r"(?<=[.!؟:])\s+", text):
        k = int(np.ceil(len(sent) / CAP))       # أسطر متقاربة الطول، بدون كلمة لحالها في الأخير
        cur, left = "", len(sent)
        for w in re.sub(r"(\d) (?=[\u0621-\u064a])", "\\1\u00a0", sent).split(" "):        # "8 مرات" ما تنقسم على سطرين
            if cur and k > 1 and len(cur) + 1 + len(w) / 2 > left / k:
                parts.append(cur)
                left, k, cur = left - len(cur) - 1, k - 1, w
            else:
                cur = f"{cur} {w}".strip()
        parts.append(cur)
    L = np.cumsum([0] + [len(talk.spoken(p)) + 3 for p in parts], dtype=float)
    t = a + (b - a) * L / L[-1]
    W = np.cumsum([0] + [len(mouth.words(talk.spoken(p))) for p in parts])
    if starts and len(starts) == W[-1]:
        t[1:-1] = [starts[i] for i in W[1:-1]]
    return [dict(text=p.replace("\u00a0", " ").rstrip("،.:"), t0=round(t[i], 3), t1=round(t[i + 1] if i + 1 < len(parts) else b + rest, 3)) for i, p in enumerate(parts)]


def tight(x: np.ndarray, rate: int, most: float = REST) -> np.ndarray:
    """نقصر أي سكتة طويلة داخل الكلام. نقص من نص السكتة، فأطراف الكلام ما تنلمس."""
    h = rate // 100
    e = np.sqrt((x[: len(x) // h * h].reshape(-1, h) ** 2).mean(1)) if len(x) >= h else np.zeros(0)
    if not e.any():
        return x
    loud = np.flatnonzero(e > 0.05 * np.percentile(e, 95))
    side = int(most * rate / 2)
    cut = [(int(i * h) + side, int(j * h) - side) for i, j in zip(loud, loud[1:]) if (j - i) / 100 > most]
    f, a, keep = np.linspace(0, 1, h // 2, dtype=np.float32), max(0, loud[0] - 4) * h, []
    for i, j in [*cut, ((loud[-1] + 8) * h, 0)]:
        q = x[a:i].copy()
        if len(q) > 2 * len(f):
            q[: len(f)] *= f
            q[-len(f):] *= f[::-1]
        keep.append(q)
        a = j
    return np.concatenate(keep)


def breaths(segs: list[dict]) -> list[list[dict]]:
    """المقاطع اللي تنقال بنفس واحد مع بعض."""
    out: list[list[dict]] = []
    for s in segs:
        if s["join"] and out:
            out[-1].append(s)
        else:
            out.append([s])
    return out


def said(g: list[dict]) -> str:
    return " ".join(s["say"] for s in g)


def compose(segs: list[dict], say=None) -> tuple[list[dict], np.ndarray, list[tuple]]:
    """يسجل كل فقرة بنفس واحد ويوزع وقتها على مقاطعها. يرجع المقاطع بأوقاتها، والصوت كامل، ووقت كل حرف فيه."""
    say = say or voice.speak
    t, X = 0.35, [np.zeros(int(0.35 * voice.RATE), np.float32)]
    out, letters = [], []
    for g in breaths(segs):
        x = tight(say(said(g)), voice.RATE)
        d = len(x) / voice.RATE
        al = [(u, t + a, t + b, w) for u, a, b, w in mouth.align(said(g), x, voice.RATE)]
        letters += al
        first: dict[int, float] = {}
        for u, a, _, w in al:
            if w >= 0 and u != "_":
                first.setdefault(w, a)
        n = np.cumsum([0] + [len(mouth.words(s["say"])) for s in g])
        L = np.cumsum([0] + [len(s["say"]) + 3 for s in g]) / sum(len(s["say"]) + 3 for s in g)
        starts = [first[w] for w in sorted(first)] if len(first) == n[-1] else None
        at = [t, *(starts[i] if starts else t + d * q for i, q in zip(n[1:-1], L[1:-1])), t + d]
        for i, s in enumerate(g):
            s = dict(s, t0=round(at[i] - 0.15, 3) if out else 0.0, lines=lines(s["text"], at[i], at[i + 1], GAP if i + 1 == len(g) else 0, starts and starts[n[i]:n[i + 1]]))
            if s["big"] and s["kind"] in ("good", "problem"):       # الرقم ينط لما يقوله
                s["at"] = round(next((q["t0"] for q in s["lines"] if s["big"].split()[0] in q["text"]), s["t0"]) - s["t0"], 3)
            out.append(s)
        X += [x, np.zeros(int(GAP * voice.RATE), np.float32)]
        t += (len(x) + int(GAP * voice.RATE)) / voice.RATE
    X.append(np.zeros(int((TAIL - GAP) * voice.RATE), np.float32))
    x = np.concatenate(X)
    for a, b in zip(out, out[1:] + [None]):
        a["t1"] = b["t0"] if b else round(len(x) / voice.RATE, 3)
    return out, x, letters


class Tab:
    """صفحة في Chromium نتحكم فيها مباشرة. نافذة لكل عامل عشان يشتغلون سوا."""

    def __init__(self, exe: str, url: str, home: Path):
        from websockets.sync.client import connect

        self.p = subprocess.Popen([exe, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--mute-audio", "--no-first-run", "--disable-background-networking", "--disable-extensions",
                                   "--allow-file-access-from-files", "--remote-debugging-port=0", f"--user-data-dir={home}", f"--window-size={W},{H}", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            f, end = home / "DevToolsActivePort", time.time() + 30
            while not (f.exists() and len(f.read_text().split()) == 2):
                if self.p.poll() is not None or time.time() > end:
                    raise NoVideo("المتصفح ما اشتغل")
                time.sleep(0.05)
            port, path = f.read_text().split()
            self.n, self.sid = 0, None
            self.link = connect(f"ws://127.0.0.1:{port}{path}", max_size=None, proxy=None, compression=None)
            self.ws = self.link.__enter__()
            tid = self.call("Target.createTarget", url="about:blank")["targetId"]
            self.sid = self.call("Target.attachToTarget", targetId=tid, flatten=True)["sessionId"]
            self.call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=False)
            self.call("Page.navigate", url=url)
            while self.js("typeof ready") != "object":
                if time.time() > end:
                    raise NoVideo("صفحة الكوتش ما فتحت")
                time.sleep(0.05)
            self.js("ready", wait=True)
        except BaseException:
            self.close()
            raise

    def call(self, method: str, **params):
        self.n += 1
        self.ws.send(json.dumps(dict(id=self.n, method=method, params=params) | (dict(sessionId=self.sid) if self.sid else {})))
        while True:
            m = json.loads(self.ws.recv(timeout=60))
            if m.get("id") == self.n:
                if "error" in m:
                    raise NoVideo(m["error"].get("message", "خطأ في المتصفح"))
                return m["result"]

    def js(self, code: str, wait: bool = False):
        r = self.call("Runtime.evaluate", expression=code, awaitPromise=wait, returnByValue=wait or code != "ready")
        if "exceptionDetails" in r:
            raise NoVideo(str(r["exceptionDetails"].get("exception", {}).get("description", r["exceptionDetails"]))[:300])
        return r["result"].get("value", r["result"].get("type"))

    def shot(self, i: int) -> bytes:
        self.js(f"draw({i})", wait=True)
        return base64.b64decode(self.call("Page.captureScreenshot", format="jpeg", quality=88, optimizeForSpeed=True)["data"])

    def close(self) -> None:
        try:
            self.link.__exit__(None, None, None)
        except Exception:
            pass
        self.p.kill()
        self.p.wait()


def _rate(x: np.ndarray, a: int, b: int) -> np.ndarray:
    from scipy.signal import resample_poly

    g = np.gcd(a, b)
    return x if a == b else resample_poly(x, b // g, a // g).astype(np.float32)


def make(files: MatchFiles, report: dict, tick=lambda p: None, say=None, workers: int = 3, mark: str = "", cast=None) -> Path:
    """يطلع coach.mp4 وصورته coach.jpg في مجلد المباراة. tick يستقبل النسبة، وإذا رمى خطأ نوقف.
    cast: من يعطينا الصوت السعودي والوجه الحقيقي (padel/studio). إذا الاستوديو مو جاهز نستخدم الصوت والوجه البسيطين."""
    if cast is None and say is None and studio.ready():
        cast = studio
    exe = render.chromium()
    if not exe:
        raise NoVideo("ما لقينا متصفح يرسم الفيديو على هذا الجهاز.")
    import soundfile as sf

    report = report | dict(clips=[c for c in report["clips"] if files.has(f"clips/{c['id']}.mp4")])
    A, show = files.read_json("analysis.json"), None
    if A and report["text"]["priorities"]:
        top = report["text"]["priorities"][0]
        ref = next((c.get("ref") for c in report["clips"] if c["kind"] == "mistake" and c["title"] == top["title"]), None)
        show = demo.pick(top, ref, A, files.read_json("reviews_final.json"))
    script, a = talk.script(report, bool(show)), 0.25 if cast else 0.15        # a: نسبة الصوت من الشغل
    if cast:
        texts = list(dict.fromkeys(said(g) for g in breaths(script)))
        try:
            sound, rate = cast.say(texts, lambda p: tick(a * p))
        except studio.StudioError as e:
            raise NoVideo(str(e)) from e
        say = {t: _rate(q, rate, voice.RATE) for t, q in zip(texts, sound)}.__getitem__
    segs, x, letters = compose(script, say)
    tick(a)
    n = int(np.ceil(len(x) / voice.RATE * FPS))
    o, w, p = lips(x, voice.RATE, n)
    lip = mouth.shapes(letters, (o, w), n, FPS) if letters else dict(open=o, wide=w)
    for s in segs:
        s["film"] = bool(s["clip"])
        if show and s["kind"] == "fix":
            s |= dict(film=True, demo=show | dict(points=demo.clip(show)[1]))
    dst, tmp = files.path("coach.mp4"), files.path(f"coach-{secrets.token_hex(4)}.part.mp4")
    tabs: list[Tab] = []
    ff = None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        D, real = Path(d), None
        if cast:        # آخر الفيديو ينزل الكوتش ويطلع الشعار، فما نرسم وجهه بعدها
            m = min(n, int((segs[-1]["t0"] + 0.5) * FPS) + 1) if segs[-1]["kind"] == "bye" else n
            (D / "face").mkdir()
            try:
                real = dict(cast.face(_rate(x, voice.RATE, 16000), [q < 0.03 for q in o], lip.get("press", [0.0] * n), m, D / "face", lambda p: tick(a + 0.6 * p)), dir=(D / "face").as_uri(), n=m)
            except studio.StudioError as e:
                raise NoVideo(str(e)) from e
            a += 0.6
        if show and any("demo" in s for s in segs):         # لقطات "المفروض" صور، عشان الحركة البطيئة تطلع ناعمة
            (D / "move").mkdir()
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(demo.clip(show)[0]), "-q:v", "2", str(D / "move" / "%03d.jpg")], check=True)
            next(s for s in segs if "demo" in s)["demo"]["dir"] = (D / "move").as_uri()
        data = json.dumps(dict(points=demo.moves()["marks"], fps=FPS, total=len(x) / voice.RATE, segs=segs, mouth=lip, push=p, real=real), ensure_ascii=False).replace("<", "\\u003c")
        (D / "s.html").write_text(render.env().get_template("talk.html").render(base=render.STATIC.as_uri(), data=Markup(data), mark=mark, film=FILM, real=real), encoding="utf-8")
        sf.write(D / "v.wav", studio.tone.room(x, voice.RATE), voice.RATE)
        films = [(_film(files, A, report, s, show, D / f"{s['kind']}.mp4"), s["t0"], s["t1"]) for s in segs if s["clip"]]
        try:
            with ThreadPoolExecutor(workers) as ex:
                boot = [ex.submit(Tab, exe, (D / "s.html").as_uri(), D / f"u{i}") for i in range(workers)]
                for b in boot:
                    if b.exception() is None:
                        tabs.append(b.result())
                for b in boot:
                    b.result()
                ff = subprocess.Popen(_ffmpeg(D / "v.wav", films, tmp), stdin=subprocess.PIPE)
                step = workers * 4
                for b in range(0, n, step):         # كل عامل ياخذ لقطاته، ونكتبها بالترتيب
                    jobs = [ex.submit(lambda k: [tabs[k].shot(i) for i in range(b + k, min(n, b + step), workers)], k) for k in range(workers)]
                    got = [j.result() for j in jobs]
                    for i in range(b, min(n, b + step)):
                        ff.stdin.write(got[(i - b) % workers][(i - b) // workers])
                    tick(a + (0.98 - a) * min(1.0, (b + step) / n))
                ff.stdin.close()
                if ff.wait():
                    raise NoVideo("تجميع الفيديو ما نجح")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "0.9", "-i", str(tmp), "-frames:v", "1", "-vf", "scale=720:-2", "-q:v", "4", str(files.path("coach.jpg"))], check=True)
            tmp.replace(dst)
        except (OSError, TimeoutError, subprocess.CalledProcessError) as e:
            raise NoVideo(str(e)) from e
        finally:
            for t in tabs:
                t.close()
            if ff and ff.poll() is None:
                ff.kill()
                ff.wait()
            tmp.unlink(missing_ok=True)
    tick(1.0)
    return dst


def _film(files: MatchFiles, A: dict | None, report: dict, s: dict, show: dict | None, dst: Path) -> Path:
    """مقطعك المقرّب لهذا الكلام. إذا ما كنت باين فيه نجرب دليل ثاني لنفس الشي، وإلا نعرض المقطع زي ما هو."""
    me = next(c for c in report["clips"] if c["id"] == s["clip"])
    d = show if show and s["kind"] == "problem" else {}
    for c in [me] + [c for c in report["clips"] if c is not me and (c["kind"], c["title"]) == (me["kind"], me["title"]) and s["kind"] == "problem"]:
        if A and c.get("ref"):
            try:
                return clips.focus(files, A, c["ref"], dst, max(1.2, s["t1"] - s["t0"]), FILM[2:], (d["key"] - demo.HIT) / demo.FPS if "key" in d else 0.0, d.get("joint", []), "court" in d)
            except (BadVideo, LookupError, StopIteration, OSError, RuntimeError, ValueError):
                continue
    return files.path(f"clips/{me['id']}.mp4")


def _ffmpeg(wav: Path, films: list[tuple[Path, float, float]], dst: Path) -> list[str]:
    X, Y, w, h = FILM
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-", "-i", str(wav)]
    g, last, r = [], "0:v", 44      # r نفس تدوير .film في talk.html
    if films:
        g.append(f"color=black:s={w}x{h}:r={FPS}:d={1 / FPS},format=gray,geq=lum='255*clip({r}+0.5-hypot(max(abs(X+0.5-{w / 2})-{w / 2 - r},0),max(abs(Y+0.5-{h / 2})-{h / 2 - r},0)),0,1)',split={len(films)}" + "".join(f"[m{i}]" for i in range(len(films))))
    for i, (c, a, b) in enumerate(films):
        cmd += ["-i", str(c)]
        dur = b - a
        hold = max(0.0, dur - probe(c).duration + 0.2)      # مقطع أقصر من الكلام؟ نوقف على آخر لقطة
        g.append(f"[{i + 2}:v]fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,tpad=stop_mode=clone:stop_duration={hold:.2f},trim=0:{dur:.3f},format=yuv420p[c{i}]")
        g.append(f"[c{i}][m{i}]alphamerge,fade=in:st=0:d=0.15:alpha=1,setpts=PTS-STARTPTS+{a:.3f}/TB[f{i}]")
        g.append(f"[{last}][f{i}]overlay={X}:{Y}:eof_action=pass:enable='between(t,{a:.3f},{b - 0.05:.3f})'[o{i}]")
        last = f"o{i}"
    g.append(f"[{last}]format=yuv420p[v]")
    g.append("[1:a]loudnorm=I=-16:TP=-1.5:LRA=9,aresample=44100[a]")
    return cmd + ["-filter_complex", ";".join(g), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-ac", "1",
                  "-shortest", "-movflags", "+faststart", str(dst)]
