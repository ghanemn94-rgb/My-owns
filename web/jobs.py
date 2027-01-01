"""عامل واحد بالخلفية: مباراة وحدة في كل مرة، ويكمل بعد إعادة التشغيل."""

from __future__ import annotations

import http.client
import logging
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from functools import lru_cache
from pathlib import Path

from padel import care, clips, config, dna, pipeline, talkvideo
from padel.clip import ai as clip_ai, run as clip_run
from padel.coach import run as coach_run
from padel.coach.claude import CoachError
from padel.db import DB
from padel.ingest import BadVideo, probe
from padel.learn import Learner
from padel.storage import MatchFiles

log = logging.getLogger("padel")
MAX_BYTES = 20 * 1024**3
DRIVE, RETRY = "https://drive.usercontent.google.com/download", 1.0


@lru_cache(maxsize=256)
def _seconds(p: Path, v: int) -> int:
    """طول فيديو الكوتش. v وقت الملف، عشان ينقاس مرة وحدة لكل نسخة."""
    try:
        return round(probe(p).duration)
    except (BadVideo, OSError, ValueError, subprocess.SubprocessError):
        return 0


class Worker:
    def __init__(self, db: DB, vision=None, client=None, say=None):
        self.db, self.vision, self.client, self.say = db, vision, client, say
        self.talks: deque[tuple[str, str]] = deque()        # فيديوهات الكوتش بالانتظار
        self._talk: dict[tuple[str, str], dict] = {}
        self.care = care.Daily(db)
        self._wake, self._stop = threading.Event(), threading.Event()
        self._t = threading.Thread(target=self._loop, daemon=True, name="padel-worker")

    def start(self) -> None:
        self.db.requeue_running()
        self._t.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def wake(self) -> None:
        self._wake.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            m = self.db.next_job()
            if m:
                self.run(m)
            elif self.talks:        # التحليل أول، والفيديو لما نفضى
                self.talk(*self.talks.popleft())
            else:
                self.care.run()
                self._wake.wait(5)
                self._wake.clear()

    def ask_talk(self, owner: str, mid: str) -> None:
        """نطلب فيديو الكوتش. ينشال القديم لأن التقرير تغير."""
        files, k = MatchFiles(owner, mid, self.db.path.parent), (owner, mid)
        for n in ("coach.mp4", "coach.jpg"):
            files.path(n).unlink(missing_ok=True)
        self._talk[k] = dict(state="working", progress=0.0)
        if k not in self.talks:
            self.talks.append(k)
        self.wake()

    def talk_state(self, owner: str, mid: str) -> dict:
        p = MatchFiles(owner, mid, self.db.path.parent).path("coach.mp4")
        if p.exists():
            return dict(state="ready", v=(v := int(p.stat().st_mtime)), s=_seconds(p, v))
        return self._talk.get((owner, mid)) or dict(state="none")

    def talk(self, owner: str, mid: str) -> None:
        """فيديو الكوتش. لو ما نجح، التقرير ما يتأثر."""
        files, k = MatchFiles(owner, mid, self.db.path.parent), (owner, mid)

        def tick(p: float) -> None:
            m = self.db.match(owner, mid)
            if m is None or m["status"] != "done" or self._stop.is_set():
                raise Gone
            self._talk[k] = dict(state="working", progress=round(p, 3))

        try:
            tick(0.0)
            talkvideo.make(files, files.read_json("report.json"), tick, self.say)
            self._talk.pop(k, None)
        except Exception as e:
            self._talk[k] = dict(state="failed")
            m = self.db.match(owner, mid)
            if m is None:
                files.delete_all()
                self._talk.pop(k, None)
            elif not isinstance(e, Gone):
                log.exception("فشل فيديو الكوتش للمباراة %s", mid)

    def run(self, m: dict) -> None:
        owner, mid, job = m["owner_id"], m["id"], m["stage"]
        files = MatchFiles(owner, mid, self.db.path.parent)
        up = lambda **k: self.db.update_match(owner, mid, **k)

        def tick(stage: str, p: float, a: float = 0.0, b: float = 1.0) -> None:
            if self.db.match(owner, mid) is None:
                raise Gone
            up(stage=stage, progress=round(a + (b - a) * p, 3))

        clip, began = m["context"].get("kind") == "clip", time.time()
        try:
            if clip and job != "prepare":
                self._clip(m, files, up, tick)
                return
            if job == "prepare":
                up(status="running", progress=0.0, error="")
                url = files.read_json("drive.json")
                if url:
                    fetch_drive(url["url"], files.path("original"), lambda p: tick("ننزّل الفيديو من Drive", p, 0, 0.4))
                    files.path("drive.json").unlink()
                (clip_run if clip else pipeline).prepare(files, files.path("original"), lambda s, p: tick(s, p, 0.4, 1))
                files.path("original").unlink(missing_ok=True)   # عندنا نسخة موحدة، والأصل ياخذ مساحة
                up(status="setup", stage="", progress=1.0)
                return
            p = self.db.player(owner, m["player_id"])
            up(status="running", progress=0.0, error="")
            if job != "coach":
                sensor = files.read_json("sensor_sync.json")
                pipeline.analyze(files, p["profile"], m["context"], m["setup"], self.vision, lambda s, q: tick(s, q, 0, 0.75), sensor)
                try:
                    clips.play_only(files, files.read_json("analysis.json")["rallies"], lambda q: tick("نقص التوقفات", q, 0.75, 0.8))
                except (subprocess.CalledProcessError, OSError):     # التقرير أهم من النسخة المختصرة
                    log.exception("ما طلعت النسخة المختصرة للمباراة %s", mid)
            r = coach_run.coach(files, p["profile"], m["context"], self.db.corrections(owner, mid), self.client,
                                lambda s, q: tick(s, q, 0.8 if job != "coach" else 0.0, 1))
            for q in ("report.pdf", "report-en.pdf"):
                files.path(q).unlink(missing_ok=True)
            self.db.add_usage(owner, "match", mid, config.CLAUDE_MODEL if r["ai"] else "", usd=r["cost"], seconds=time.time() - began)
            up(status="done", stage="", progress=1.0, summary=dict(
                level=r["level"], grade=r["grade"], headline=r["text"]["headline"], metrics={c["key"]: c["value"] for c in r["compare"] if not c.get("approx")},
                margins={c["key"]: c["margin"] for c in r["compare"] if c.get("margin")},
                priorities=[x["title"] for x in r["text"]["priorities"]], gaps=[c["key"] for c in r["compare"] if c["status"] == "gap"], ai=r["ai"], cost=r["cost"]))
            self.ask_talk(owner, mid)
        except Gone:
            files.delete_all()
        except (BadVideo, CoachError) as e:
            up(status="failed", error=str(e))
        except Exception:
            log.exception("فشل تحليل المباراة %s", mid)
            if self.db.match(owner, mid) is None:
                files.delete_all()
            else:
                up(status="failed", error="صار خطأ غير متوقع. جرب مرة ثانية، وإذا تكرر أرسل لنا وقت المحاولة.")

    def _clip(self, m: dict, files: MatchFiles, up, tick) -> None:
        """مقطع ضربة: قياس، بعده المحلل الذكي (إذا فيه مفتاح وباقي من سقف الشهر)، بعده فيديو التصحيح."""
        owner, mid, began = m["owner_id"], m["id"], time.time()
        p = self.db.player(owner, m["player_id"])["profile"] | {"lang": m["context"].get("lang", "ar")}
        up(status="running", progress=0.0, error="")
        for q in [*files.dir.glob("fix-*.mp4"), *files.dir.glob("vs-*.mp4")]:
            q.unlink()
        A = clip_run.analyze(files, p, m["context"], m["setup"], self.vision, lambda s, q: tick(s, q, 0, 0.7), Learner(self.db).current()[1])
        past = [r for c in self.db.matches(owner, m["player_id"], "clip") if c["id"] != mid and c["status"] == "done" and c["created_at"] < m["created_at"]
                and (r := MatchFiles(owner, c["id"], self.db.path.parent).read_json("report.json"))]
        n = time.localtime()
        left = config.MONTH_USD - self.db.spent(time.mktime((n.tm_year, n.tm_mon, 1, 0, 0, 0, 0, 0, -1)))["usd"]
        client = self.client or (clip_ai.client(left) if left > 0 else None)
        b = client.budget if client else None
        was = (b.spent, b.tokens_in, b.tokens_out) if b else (0, 0, 0)
        ok = False
        try:
            r = clip_run.coach(files, p, m["context"], client, lambda s, q: tick(s, q, 0.7, 1), past)
            ok = True
        finally:
            self.db.add_usage(owner, "clip", mid, config.CLAUDE_MODEL if b else "", *((b.tokens_in - was[1], b.tokens_out - was[2], b.spent - was[0]) if b else (0, 0, 0.0)), time.time() - began, ok)
        self.db.save_reads(owner, m["player_id"], mid, A["shots"])
        up(status="done", stage="", progress=1.0, summary=dna.summarize(A, r))
        Learner(self.db).step()


class Gone(Exception):
    """المستخدم حذف المباراة وهي تتحلل."""


def drive_id(url: str) -> str | None:
    m = re.match(r"https://(?:drive|docs)\.google\.com/(?:file/d/|open\?id=|uc\?(?:.*&)?id=)([A-Za-z0-9_-]{20,})", url.strip())
    return m.group(1) if m else None


def fetch_drive(url: str, dst: Path, tick) -> None:
    fid = drive_id(url)
    if not fid:
        raise BadVideo("الرابط مو رابط ملف من Google Drive.")
    page = "الملف مو متاح. غيّر المشاركة في Drive إلى (أي شخص معه الرابط) وجرب مرة ثانية."
    size = got = fails = 0
    dst.unlink(missing_ok=True)
    while not size or got < size:       # لو انقطع التنزيل نكمل من مكانه
        q = urllib.request.Request(f"{DRIVE}?id={fid}&export=download&confirm=t", headers={"User-Agent": "Mozilla/5.0", "Range": f"bytes={got}-"})
        was = got
        try:
            with urllib.request.urlopen(q, timeout=60) as r:
                if "text/html" in r.headers.get("Content-Type", ""):
                    raise BadVideo(page)
                part = re.fullmatch(r"bytes (\d+)-\d+/(\d+)", r.headers.get("Content-Range") or "")
                if r.status != 206 or not part or int(part[1]) != got:       # ما قبل يكمل: من الأول
                    got = was = 0
                    size = int(r.headers.get("Content-Length") or 0)
                elif size and size != int(part[2]):
                    raise BadVideo("الملف تغير في Drive وقت التنزيل. جرب مرة ثانية.")
                else:
                    size = int(part[2])
                if not got:
                    check_space(dst.parent, size)
                with open(dst, "r+b" if got else "wb") as f:
                    f.seek(got)
                    while b := r.read(1 << 20):
                        got += len(b)
                        if got > MAX_BYTES:
                            raise BadVideo("الفيديو أكبر من 20 قيقا.")
                        f.write(b)
                        tick(got / size if size else 0.5)
                if not size:
                    return
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise BadVideo(page) from e
        except (OSError, http.client.HTTPException) as e:
            log.warning("تنزيل Drive تعثر عند %d: %s", got, type(e).__name__)
        fails = 0 if got > was else fails + 1
        if got < size or not size:
            if fails > 7:
                raise BadVideo("التنزيل من Drive انقطع أكثر من مرة. جرب بعد شوي.")
            time.sleep(min(30, 2 ** fails) * RETRY)


def room(folder: Path) -> int:
    """أكبر فيديو تكفيه المساحة: هو ونسخته الموحدة، ويبقى للجهاز 2 قيقا."""
    return int((shutil.disk_usage(folder).free - 2 * 1024**3) / 1.4)


def check_space(folder: Path, size: int) -> None:
    if size > MAX_BYTES:
        raise BadVideo("الفيديو أكبر من 20 قيقا.")
    if size > room(folder):
        raise BadVideo("المساحة الفاضية على الجهاز ما تكفي هذا الفيديو. فضّ مساحة، أو قص الفيديو وارفع جزء منه.")
