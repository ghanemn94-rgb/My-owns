"""العناية بالبيانات: حذف الفيديوهات القديمة، والنسخ الاحتياطي، والاسترجاع."""

from __future__ import annotations

import logging
import os
import re
import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from . import config
from .db import DB
from .storage import MatchFiles

log = logging.getLogger("padel")
KEEP = (0, 30, 90, 365)                 # أيام. صفر: ما نحذف شيء لحالنا
HEAVY = {".mp4", ".part", ".npz"}       # الفيديو، والرفع الناقص، وحركة المفاصل
NAMES = {"original", "drive.json"}
FOLDER = re.compile(r"^grow-\d{8}-\d{6}$")


def heavy(p: Path) -> bool:
    return p.suffix in HEAVY or p.name in NAMES


def old_videos(db: DB, owner: str, days: int, now: float | None = None) -> list[str]:
    """فيديوهات أقدم من المدة ولسا ملفاتها موجودة. اللي ينتظر التحليل أو يتحلل ما ينلمس."""
    if days <= 0:
        return []
    edge = (now or time.time()) - days * 86400
    return [m["id"] for m in db.matches(owner, kind="all") if m["created_at"] < edge and m["status"] not in ("queued", "running")
            and any(heavy(p) for p in MatchFiles(owner, m["id"], db.path.parent).dir.rglob("*") if p.is_file())]


def sweep(db: DB, now: float | None = None) -> int:
    """يحذف الفيديو وحركة المفاصل بعد المدة اللي اختارها صاحبها. التقرير وأرقامه وصورته تبقى."""
    n = 0
    for owner, days in db.keepers(config.DEFAULT_OWNER, config.KEEP_DAYS):
        for mid in old_videos(db, owner, days, now):
            for p in list(MatchFiles(owner, mid, db.path.parent).dir.rglob("*")):
                if p.is_file() and heavy(p):
                    p.unlink(missing_ok=True)
            m = db.match(owner, mid)
            if m and m["status"] != "done":         # ما فيه تقرير، فيرجع لخطوة الرفع
                db.update_match(owner, mid, status="uploading", stage="", progress=0.0, error="", setup={})
            n += 1
    if n:
        log.info("انحذفت ملفات %d فيديو قديم", n)
    return n


def backup(db: DB, to: Path, videos: bool = False, keep: int = 14) -> Path:
    """نسخة كاملة في مجلد جديد. نكتبها باسم مؤقت، وما تاخذ اسمها إلا بعد ما نتأكد إن القاعدة سليمة."""
    to = Path(to).resolve()
    home = db.path.parent.resolve()
    if to.is_relative_to(home):
        raise ValueError("اختر مجلد برا مجلد بيانات التطبيق.")
    to.mkdir(parents=True, exist_ok=True)
    name = time.strftime("grow-%Y%m%d-%H%M%S")
    tmp, dst = to / f"{name}.part", to / name
    if dst.exists() or tmp.exists():
        raise ValueError("فيه نسخة بنفس الوقت. جرب بعد ثانية.")
    tmp.mkdir(mode=0o700)
    try:
        with closing(sqlite3.connect(db.path, timeout=30)) as a, closing(sqlite3.connect(tmp / "padel.db")) as b:
            a.backup(b)
            b.execute("PRAGMA journal_mode=DELETE")
        check(tmp / "padel.db")
        media = home / "media"
        for p in media.rglob("*") if media.exists() else ():
            if p.is_file() and not p.is_symlink() and p.suffix not in (".tmp", ".part") and (videos or not heavy(p)):
                q = tmp / "media" / p.relative_to(media)
                q.parent.mkdir(parents=True, exist_ok=True)
                try:
                    shutil.copy2(p, q)
                except FileNotFoundError:       # صاحبه حذفه والنسخ شغال
                    q.unlink(missing_ok=True)
        tmp.rename(dst)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    if keep > 0:        # بس مجلداتنا، وأقدم من اللي نحتاجها
        for q in copies(to)[:-keep]:
            shutil.rmtree(q)
    return dst


def copies(to: Path) -> list[Path]:
    return sorted(p for p in Path(to).iterdir() if p.is_dir() and not p.is_symlink() and FOLDER.match(p.name) and (p / "padel.db").is_file()) if Path(to).is_dir() else []


def check(p: Path) -> None:
    if not p.is_file():
        raise ValueError("ما فيه قاعدة بيانات في هالمجلد.")
    try:
        with closing(sqlite3.connect(f"file:{p}?mode=ro", uri=True)) as c:
            ok = c.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and not c.execute("PRAGMA foreign_key_check").fetchall()
    except sqlite3.DatabaseError:
        ok = False
    if not ok:
        raise ValueError("قاعدة البيانات في النسخة خربانة.")


def restore(copy: Path, to: Path) -> dict:
    """يرجع نسخة لمجلد جديد أو فاضي. ما يكتب فوق بيانات موجودة أبدًا."""
    copy, to = Path(copy), Path(to)
    check(copy / "padel.db")
    if to.exists() and any(to.iterdir()):
        raise ValueError("المجلد فيه ملفات. اختر مجلد فاضي، عشان ما نكتب فوق بياناتك.")
    shutil.copytree(copy, to, dirs_exist_ok=True)
    os.chmod(to, 0o700)
    with closing(sqlite3.connect(to / "padel.db")) as c:
        return {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("player", "match")}


class Daily:
    """العامل يناديها كل ما فضى. الحذف كل ساعة، والنسخة كل يوم."""

    def __init__(self, db: DB):
        self.db, self.swept, self.failed = db, 0.0, 0.0

    def run(self) -> None:
        now = time.time()
        if now - self.swept >= 3600:
            self.swept = now
            try:
                sweep(self.db)
            except Exception:
                log.exception("ما كمل حذف الفيديوهات القديمة")
        if config.BACKUP_DIR and now - self.failed >= 3600:
            last = copies(Path(config.BACKUP_DIR))[-1:]
            if not last or now - time.mktime(time.strptime(last[0].name, "grow-%Y%m%d-%H%M%S")) >= 86400:
                try:
                    backup(self.db, Path(config.BACKUP_DIR), config.BACKUP_VIDEOS, config.BACKUP_KEEP)
                except Exception:
                    self.failed = now
                    log.exception("ما ضبطت النسخة الاحتياطية")
