"""عامل واحد بالخلفية: مباراة وحدة في كل مرة، ويكمل بعد إعادة التشغيل."""

from __future__ import annotations

import logging
import re
import shutil
import threading
import urllib.request
from pathlib import Path

from padel import pipeline
from padel.coach import run as coach_run
from padel.coach.claude import CoachError
from padel.db import DB
from padel.ingest import BadVideo
from padel.storage import MatchFiles

log = logging.getLogger("padel")
MAX_BYTES = 20 * 1024**3


class Worker:
    def __init__(self, db: DB, vision=None, client=None):
        self.db, self.vision, self.client = db, vision, client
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
            if m is None:
                self._wake.wait(5)
                self._wake.clear()
                continue
            self.run(m)

    def run(self, m: dict) -> None:
        owner, mid, job = m["owner_id"], m["id"], m["stage"]
        files = MatchFiles(owner, mid, self.db.path.parent)
        up = lambda **k: self.db.update_match(owner, mid, **k)

        def tick(stage: str, p: float, a: float = 0.0, b: float = 1.0) -> None:
            if self.db.match(owner, mid) is None:
                raise Gone
            up(stage=stage, progress=round(a + (b - a) * p, 3))

        try:
            if job == "prepare":
                up(status="running", progress=0.0, error="")
                url = files.read_json("drive.json")
                if url:
                    fetch_drive(url["url"], files.path("original"), lambda p: tick("ننزّل الفيديو من Drive", p, 0, 0.4))
                    files.path("drive.json").unlink()
                pipeline.prepare(files, files.path("original"), lambda s, p: tick(s, p, 0.4, 1))
                files.path("original").unlink(missing_ok=True)   # عندنا نسخة موحدة، والأصل ياخذ مساحة
                up(status="setup", stage="", progress=1.0)
                return
            p = self.db.player(owner, m["player_id"])
            up(status="running", progress=0.0, error="")
            if job != "coach":
                sensor = files.read_json("sensor_sync.json")
                pipeline.analyze(files, p["profile"], m["context"], m["setup"], self.vision, lambda s, q: tick(s, q, 0, 0.8), sensor)
            r = coach_run.coach(files, p["profile"], m["context"], self.db.corrections(owner, mid), self.client,
                                lambda s, q: tick(s, q, 0.8 if job != "coach" else 0.0, 1))
            files.path("report.pdf").unlink(missing_ok=True)
            up(status="done", stage="", progress=1.0, summary=dict(
                level=r["level"], grade=r["grade"], headline=r["text"]["headline"], metrics={c["key"]: c["value"] for c in r["compare"]},
                priorities=[x["title"] for x in r["text"]["priorities"]], gaps=[c["key"] for c in r["compare"] if c["status"] == "gap"], ai=r["ai"], cost=r["cost"]))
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


class Gone(Exception):
    """المستخدم حذف المباراة وهي تتحلل."""


def drive_id(url: str) -> str | None:
    m = re.match(r"https://(?:drive|docs)\.google\.com/(?:file/d/|open\?id=|uc\?(?:.*&)?id=)([A-Za-z0-9_-]{20,})", url.strip())
    return m.group(1) if m else None


def fetch_drive(url: str, dst: Path, tick) -> None:
    fid = drive_id(url)
    if not fid:
        raise BadVideo("الرابط مو رابط ملف من Google Drive.")
    q = urllib.request.Request(f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t", headers={"User-Agent": "Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(q, timeout=60)
    except OSError as e:
        raise BadVideo("ما قدرنا نفتح الرابط. تأكد إن المشاركة على (أي شخص معه الرابط).") from e
    with r:
        if "text/html" in r.headers.get("Content-Type", ""):
            raise BadVideo("الملف مو متاح. غيّر المشاركة في Drive إلى (أي شخص معه الرابط) وجرب مرة ثانية.")
        size = int(r.headers.get("Content-Length") or 0)
        check_space(dst.parent, size)
        got = 0
        with open(dst, "wb") as f:
            while b := r.read(4 << 20):
                got += len(b)
                if got > MAX_BYTES:
                    raise BadVideo("الفيديو أكبر من 20 قيقا.")
                f.write(b)
                tick(got / size if size else 0.5)
        if size and got != size:
            raise BadVideo("التنزيل انقطع. جرب مرة ثانية.")


def check_space(folder: Path, size: int) -> None:
    if size > MAX_BYTES:
        raise BadVideo("الفيديو أكبر من 20 قيقا.")
    if shutil.disk_usage(folder).free < size * 1.4 + 2 * 1024**3:
        raise BadVideo("ما فيه مساحة كافية على الجهاز لهذا الفيديو.")
