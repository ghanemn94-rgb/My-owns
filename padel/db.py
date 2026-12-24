"""قاعدة بيانات SQLite. كل جدول فيه owner_id وكل استعلام يفلتر عليه."""

from __future__ import annotations

import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from . import config
from .storage import MatchFiles

SCHEMA = """
CREATE TABLE IF NOT EXISTS player (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, created_at REAL NOT NULL,
  profile TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS match (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, player_id TEXT NOT NULL REFERENCES player(id) ON DELETE CASCADE,
  created_at REAL NOT NULL, status TEXT NOT NULL, stage TEXT NOT NULL DEFAULT '', progress REAL NOT NULL DEFAULT 0,
  error TEXT NOT NULL DEFAULT '', context TEXT NOT NULL DEFAULT '{}', setup TEXT NOT NULL DEFAULT '{}',
  summary TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS correction (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, match_id TEXT NOT NULL REFERENCES match(id) ON DELETE CASCADE,
  created_at REAL NOT NULL, event_id TEXT NOT NULL, field TEXT NOT NULL, old TEXT, new TEXT
);
CREATE INDEX IF NOT EXISTS match_owner ON match(owner_id, created_at);
CREATE INDEX IF NOT EXISTS correction_match ON correction(owner_id, match_id);
"""

_JSON = {"profile", "context", "setup", "summary"}


def new_id() -> str:
    return secrets.token_hex(8)


class DB:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or config.DATA_DIR / "padel.db")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA secure_delete=ON")
        try:
            with c:
                yield c
        finally:
            c.close()

    @staticmethod
    def _row(r: sqlite3.Row | None) -> dict[str, Any] | None:
        if r is None:
            return None
        return {k: json.loads(r[k]) if k in _JSON else r[k] for k in r.keys()}

    # اللاعبين
    def add_player(self, owner: str, profile: dict) -> str:
        pid = new_id()
        with self._conn() as c:
            c.execute("INSERT INTO player VALUES (?,?,?,?)", (pid, owner, time.time(), json.dumps(profile, ensure_ascii=False)))
        return pid

    def update_player(self, owner: str, pid: str, profile: dict) -> None:
        with self._conn() as c:
            c.execute("UPDATE player SET profile=? WHERE id=? AND owner_id=?", (json.dumps(profile, ensure_ascii=False), pid, owner))

    def player(self, owner: str, pid: str) -> dict | None:
        with self._conn() as c:
            return self._row(c.execute("SELECT * FROM player WHERE id=? AND owner_id=?", (pid, owner)).fetchone())

    def players(self, owner: str) -> list[dict]:
        with self._conn() as c:
            return [self._row(r) for r in c.execute("SELECT * FROM player WHERE owner_id=? ORDER BY created_at", (owner,))]

    # المباريات
    def add_match(self, owner: str, player_id: str, context: dict) -> str:
        mid = new_id()
        with self._conn() as c:
            c.execute(
                "INSERT INTO match(id,owner_id,player_id,created_at,status,context) VALUES (?,?,?,?,?,?)",
                (mid, owner, player_id, time.time(), "uploading", json.dumps(context, ensure_ascii=False)),
            )
        return mid

    def match(self, owner: str, mid: str) -> dict | None:
        with self._conn() as c:
            return self._row(c.execute("SELECT * FROM match WHERE id=? AND owner_id=?", (mid, owner)).fetchone())

    def matches(self, owner: str, player_id: str | None = None) -> list[dict]:
        q, a = "SELECT * FROM match WHERE owner_id=?", [owner]
        if player_id:
            q, a = q + " AND player_id=?", a + [player_id]
        with self._conn() as c:
            return [self._row(r) for r in c.execute(q + " ORDER BY created_at DESC", a)]

    def update_match(self, owner: str, mid: str, **fields: Any) -> None:
        allowed = {"status", "stage", "progress", "error", "context", "setup", "summary"}
        if bad := set(fields) - allowed:
            raise ValueError(f"حقول غير معروفة: {bad}")
        vals = [json.dumps(v, ensure_ascii=False) if k in _JSON else v for k, v in fields.items()]
        with self._conn() as c:
            c.execute(f"UPDATE match SET {','.join(k + '=?' for k in fields)} WHERE id=? AND owner_id=?", (*vals, mid, owner))

    def next_job(self) -> dict | None:
        with self._conn() as c:
            return self._row(c.execute("SELECT * FROM match WHERE status='queued' ORDER BY created_at LIMIT 1").fetchone())

    def queue(self, owner: str, mid: str, job: str) -> None:
        """job: prepare أو analyze أو coach."""
        self.update_match(owner, mid, status="queued", stage=job, progress=0.0, error="")

    def requeue_running(self) -> None:
        """بعد انقطاع التشغيل: اللي كان شغال يرجع للطابور ويكمل من ملفاته المحفوظة."""
        with self._conn() as c:
            for r in c.execute("SELECT id, setup FROM match WHERE status='running'").fetchall():
                c.execute("UPDATE match SET status='queued', stage=? WHERE id=?", ("analyze" if json.loads(r["setup"]) else "prepare", r["id"]))

    # التصحيحات
    def add_correction(self, owner: str, mid: str, event_id: str, field: str, old: str | None, new: str) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO correction VALUES (?,?,?,?,?,?,?,?)", (new_id(), owner, mid, time.time(), event_id, field, old, new))

    def corrections(self, owner: str, mid: str) -> list[dict]:
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT * FROM correction WHERE owner_id=? AND match_id=? ORDER BY created_at", (owner, mid))]

    # الحذف يمسح السجلات والملفات مع بعض
    def delete_match(self, owner: str, mid: str) -> bool:
        if not self.match(owner, mid):
            return False
        MatchFiles(owner, mid, self.path.parent).delete_all()
        with self._conn() as c:
            c.execute("DELETE FROM match WHERE id=? AND owner_id=?", (mid, owner))
        self._vacuum()
        return True

    def delete_player(self, owner: str, pid: str) -> bool:
        if not self.player(owner, pid):
            return False
        for m in self.matches(owner, pid):
            MatchFiles(owner, m["id"], self.path.parent).delete_all()
        with self._conn() as c:
            c.execute("DELETE FROM player WHERE id=? AND owner_id=?", (pid, owner))
        self._vacuum()
        return True

    def _vacuum(self) -> None:
        c = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        try:
            c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            c.close()
