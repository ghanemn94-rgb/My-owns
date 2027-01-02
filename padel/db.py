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

# كل تحديث يضيف بس، وما يمسح شيء. الجداول المنتهية بـ _v1 نسخة قبل التوسيع وتبقى. الرقم المحفوظ في الملف (user_version) يقول وين وصلنا
MIGRATIONS = ["""
CREATE TABLE IF NOT EXISTS user (
  id TEXT PRIMARY KEY, created_at REAL NOT NULL, email TEXT NOT NULL UNIQUE, pass_hash TEXT NOT NULL,
  lang TEXT NOT NULL DEFAULT 'ar', train_ok INTEGER NOT NULL DEFAULT 0, train_at REAL
);
CREATE TABLE IF NOT EXISTS session (
  token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES user(id) ON DELETE CASCADE, created_at REAL NOT NULL, expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS usage_event (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, created_at REAL NOT NULL, kind TEXT NOT NULL, ref TEXT NOT NULL DEFAULT '',
  model TEXT NOT NULL DEFAULT '', tokens_in INTEGER NOT NULL DEFAULT 0, tokens_out INTEGER NOT NULL DEFAULT 0,
  usd REAL NOT NULL DEFAULT 0, seconds REAL NOT NULL DEFAULT 0, ok INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS training_log (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, player_id TEXT NOT NULL REFERENCES player(id) ON DELETE CASCADE,
  created_at REAL NOT NULL, drill TEXT NOT NULL, feel TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, player_id TEXT NOT NULL REFERENCES player(id) ON DELETE CASCADE,
  created_at REAL NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS usage_time ON usage_event(created_at);
CREATE INDEX IF NOT EXISTS log_player ON training_log(owner_id, player_id, created_at);
CREATE INDEX IF NOT EXISTS chat_player ON chat(owner_id, player_id, created_at);
""", """
CREATE TABLE IF NOT EXISTS kb_source (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, publisher TEXT NOT NULL, title TEXT NOT NULL, url TEXT NOT NULL UNIQUE,
  licence TEXT NOT NULL, class TEXT NOT NULL CHECK (class IN ('A','B','C','D','E')), access TEXT NOT NULL,
  http INTEGER, checked_at REAL
);
CREATE TABLE IF NOT EXISTS kb_item (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('technique','mistake','cause','correction','drill','scenario','metric','study','video','plan','dataset')),
  category TEXT NOT NULL, level TEXT CHECK (level IN ('beginner','intermediate','advanced')),
  name_ar TEXT NOT NULL, name_en TEXT NOT NULL, body TEXT NOT NULL CHECK (json_valid(body)),
  evidence TEXT NOT NULL, origin TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1, content_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'unreviewed' CHECK (status IN ('draft','unreviewed','approved','rejected')),
  reviewer TEXT, reviewed_at REAL, note TEXT NOT NULL DEFAULT '',
  locked INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1,
  created_at REAL NOT NULL, updated_at REAL NOT NULL, UNIQUE (id, kind)
);
CREATE TABLE IF NOT EXISTS kb_item_source (
  item_id TEXT NOT NULL REFERENCES kb_item(id) ON DELETE CASCADE, source_id TEXT NOT NULL REFERENCES kb_source(id), PRIMARY KEY (item_id, source_id)
);
CREATE TABLE IF NOT EXISTS kb_link (
  src TEXT NOT NULL, src_kind TEXT NOT NULL, rel TEXT NOT NULL, dst TEXT NOT NULL, dst_kind TEXT NOT NULL, origin TEXT NOT NULL DEFAULT 'import',
  PRIMARY KEY (src, rel, dst),
  FOREIGN KEY (src, src_kind) REFERENCES kb_item(id, kind) ON DELETE CASCADE, FOREIGN KEY (dst, dst_kind) REFERENCES kb_item(id, kind) ON DELETE CASCADE,
  CHECK (src_kind || ' ' || rel || ' ' || dst_kind IN (
    'technique requires technique','technique alternative technique','technique shown_in video','mistake affects technique','mistake caused_by cause',
    'mistake fixed_by correction','mistake measured_by metric','correction practised_by drill','drill trains technique','drill measured_by metric',
    'scenario involves technique','scenario exposes mistake','study informs technique'))
);
CREATE TABLE IF NOT EXISTS kb_revision (
  id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES kb_item(id) ON DELETE CASCADE, version INTEGER NOT NULL, action TEXT NOT NULL,
  actor TEXT NOT NULL, before TEXT, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS kb_import (
  id TEXT PRIMARY KEY, created_at REAL NOT NULL, source TEXT NOT NULL, content_hash TEXT NOT NULL, actor TEXT NOT NULL, counts TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS kb_item_kind ON kb_item(kind, category, status);
CREATE INDEX IF NOT EXISTS kb_link_dst ON kb_link(dst, rel);
CREATE INDEX IF NOT EXISTS kb_item_source_src ON kb_item_source(source_id);
CREATE INDEX IF NOT EXISTS kb_revision_item ON kb_revision(item_id, created_at);
CREATE VIRTUAL TABLE IF NOT EXISTS kb_fts USING fts5(id UNINDEXED, kind UNINDEXED, name, words, tokenize='unicode61 remove_diacritics 2');
""", """
ALTER TABLE user ADD COLUMN keep_days INTEGER NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS reset (
  token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES user(id) ON DELETE CASCADE, expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS consent (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, player_id TEXT REFERENCES player(id) ON DELETE CASCADE,
  created_at REAL NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('terms','training','guardian')), agreed INTEGER NOT NULL, version TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS consent_owner ON consent(owner_id, created_at);
""", """
CREATE TABLE IF NOT EXISTS movement_history (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, player_id TEXT NOT NULL REFERENCES player(id) ON DELETE CASCADE, match_id TEXT NOT NULL REFERENCES match(id) ON DELETE CASCADE,
  created_at REAL NOT NULL, shot_id TEXT NOT NULL, stop TEXT NOT NULL, racket_late TEXT NOT NULL, steps INTEGER, have REAL, cause TEXT, body TEXT NOT NULL CHECK (json_valid(body)), UNIQUE (match_id, shot_id)
);
CREATE TABLE IF NOT EXISTS decision_history (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, player_id TEXT NOT NULL REFERENCES player(id) ON DELETE CASCADE, match_id TEXT NOT NULL REFERENCES match(id) ON DELETE CASCADE,
  created_at REAL NOT NULL, shot_id TEXT NOT NULL, played TEXT NOT NULL, best TEXT, alt TEXT, risk TEXT, verdict TEXT NOT NULL, body TEXT NOT NULL CHECK (json_valid(body)), UNIQUE (match_id, shot_id)
);
CREATE INDEX IF NOT EXISTS movement_player ON movement_history(owner_id, player_id, created_at);
CREATE INDEX IF NOT EXISTS decision_player ON decision_history(owner_id, player_id, created_at);
""", """
CREATE TABLE IF NOT EXISTS kb_kind (kind TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS kb_rel (src_kind TEXT NOT NULL REFERENCES kb_kind(kind), rel TEXT NOT NULL, dst_kind TEXT NOT NULL REFERENCES kb_kind(kind), PRIMARY KEY (src_kind, rel, dst_kind));
INSERT OR IGNORE INTO kb_kind SELECT DISTINCT kind FROM kb_item;
INSERT OR IGNORE INTO kb_rel SELECT DISTINCT src_kind, rel, dst_kind FROM kb_link;
ALTER TABLE kb_item RENAME TO kb_item_v1;
ALTER TABLE kb_item_source RENAME TO kb_item_source_v1;
ALTER TABLE kb_link RENAME TO kb_link_v1;
ALTER TABLE kb_revision RENAME TO kb_revision_v1;
CREATE TABLE kb_item (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL REFERENCES kb_kind(kind),
  category TEXT NOT NULL, level TEXT CHECK (level IN ('beginner','intermediate','advanced')),
  name_ar TEXT NOT NULL, name_en TEXT NOT NULL, body TEXT NOT NULL CHECK (json_valid(body)),
  evidence TEXT NOT NULL, origin TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1, content_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'unreviewed' CHECK (status IN ('draft','unreviewed','coach_reviewed','approved','rejected','deprecated')),
  reviewer TEXT, reviewed_at REAL, note TEXT NOT NULL DEFAULT '',
  locked INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1,
  created_at REAL NOT NULL, updated_at REAL NOT NULL, UNIQUE (id, kind),
  CHECK (status NOT IN ('coach_reviewed','approved') OR reviewer IS NOT NULL)
);
CREATE TABLE kb_item_source (
  item_id TEXT NOT NULL REFERENCES kb_item(id) ON DELETE CASCADE, source_id TEXT NOT NULL REFERENCES kb_source(id), PRIMARY KEY (item_id, source_id)
);
CREATE TABLE kb_link (
  src TEXT NOT NULL, src_kind TEXT NOT NULL, rel TEXT NOT NULL, dst TEXT NOT NULL, dst_kind TEXT NOT NULL, origin TEXT NOT NULL DEFAULT 'import',
  PRIMARY KEY (src, rel, dst), CHECK (src <> dst),
  FOREIGN KEY (src, src_kind) REFERENCES kb_item(id, kind) ON DELETE CASCADE, FOREIGN KEY (dst, dst_kind) REFERENCES kb_item(id, kind) ON DELETE CASCADE,
  FOREIGN KEY (src_kind, rel, dst_kind) REFERENCES kb_rel(src_kind, rel, dst_kind)
);
CREATE TABLE kb_revision (
  id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES kb_item(id) ON DELETE CASCADE, version INTEGER NOT NULL, action TEXT NOT NULL,
  actor TEXT NOT NULL, before TEXT, created_at REAL NOT NULL
);
INSERT INTO kb_item SELECT * FROM kb_item_v1;
INSERT INTO kb_item_source SELECT * FROM kb_item_source_v1;
INSERT INTO kb_link SELECT * FROM kb_link_v1;
INSERT INTO kb_revision SELECT * FROM kb_revision_v1;
CREATE INDEX kb_item_kind2 ON kb_item(kind, category, status);
CREATE INDEX kb_link_dst2 ON kb_link(dst, rel);
CREATE INDEX kb_item_source_src2 ON kb_item_source(source_id);
CREATE INDEX kb_revision_item2 ON kb_revision(item_id, created_at);
""", """
CREATE TABLE IF NOT EXISTS learned (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL NOT NULL, state TEXT NOT NULL CHECK (state IN ('on','off','no')), report TEXT NOT NULL CHECK (json_valid(report))
);
CREATE TABLE IF NOT EXISTS learned_example (
  version INTEGER NOT NULL REFERENCES learned(id) ON DELETE CASCADE, owner_id TEXT NOT NULL, match_id TEXT NOT NULL REFERENCES match(id) ON DELETE CASCADE,
  shot_id TEXT NOT NULL, facts TEXT NOT NULL CHECK (json_valid(facts)), rule TEXT NOT NULL, truth TEXT NOT NULL, PRIMARY KEY (version, match_id, shot_id)
);
""", """
CREATE TABLE IF NOT EXISTS court_fix (
  id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, match_id TEXT NOT NULL REFERENCES match(id) ON DELETE CASCADE, created_at REAL NOT NULL,
  finder TEXT NOT NULL CHECK (finder IN ('ai','lines')), guess TEXT CHECK (guess IS NULL OR json_valid(guess)), conf REAL NOT NULL,
  points TEXT NOT NULL CHECK (json_valid(points)), bend REAL NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL, off_m REAL
);
CREATE INDEX IF NOT EXISTS court_fix_owner ON court_fix(owner_id, created_at);
"""]

_JSON = {"profile", "context", "setup", "summary"}


def new_id() -> str:
    return secrets.token_hex(8)


class DB:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or config.DATA_DIR / "padel.db")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)
            for n in range(c.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS)):
                c.executescript(f"BEGIN;{MIGRATIONS[n]}PRAGMA user_version={n + 1};COMMIT;")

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

    def matches(self, owner: str, player_id: str | None = None, kind: str = "match") -> list[dict]:
        """kind: match أو clip أو all."""
        q, a = "SELECT * FROM match WHERE owner_id=?", [owner]
        if player_id:
            q, a = q + " AND player_id=?", a + [player_id]
        with self._conn() as c:
            rows = [self._row(r) for r in c.execute(q + " ORDER BY created_at DESC", a)]
        return [r for r in rows if kind == "all" or (r["context"].get("kind") == "clip") == (kind == "clip")]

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

    def add_court_fix(self, owner: str, mid: str, finder: str, guess: dict | None, conf: float, points: dict, bend: float, size: tuple[int, int], off: float | None) -> None:
        """اللاعب صحح خطوط الملعب: نحفظ اقتراحنا وتصحيحه. التدريب عليها يحتاج موافقة التدريب لحالها (consent)."""
        with self._conn() as c:
            c.execute("INSERT INTO court_fix VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (new_id(), owner, mid, time.time(), finder, json.dumps(guess) if guess else None, conf, json.dumps(points), bend, *size, off))

    def court_fixes(self, owner: str) -> list[dict]:
        with self._conn() as c:
            return [dict(r) | dict(guess=json.loads(r["guess"]) if r["guess"] else None, points=json.loads(r["points"])) for r in c.execute("SELECT * FROM court_fix WHERE owner_id=? ORDER BY created_at", (owner,))]

    # الحسابات. نحفظ بصمة كلمة السر والجلسة، مو نفسها
    def add_user(self, email: str, pass_hash: str, lang: str) -> str | None:
        uid = new_id()
        try:
            with self._conn() as c:
                c.execute("INSERT INTO user(id,created_at,email,pass_hash,lang) VALUES (?,?,?,?,?)", (uid, time.time(), email, pass_hash, lang))
        except sqlite3.IntegrityError:
            return None
        return uid

    def user(self, **by: str) -> dict | None:
        (k, v), = by.items()
        if k not in ("id", "email"):
            raise ValueError(k)
        with self._conn() as c:
            r = c.execute(f"SELECT * FROM user WHERE {k}=?", (v,)).fetchone()
        return dict(r) if r else None

    def update_user(self, uid: str, **f: Any) -> None:
        if bad := set(f) - {"pass_hash", "lang", "train_ok", "train_at", "keep_days"}:
            raise ValueError(f"حقول غير معروفة: {bad}")
        with self._conn() as c:
            c.execute(f"UPDATE user SET {','.join(k + '=?' for k in f)} WHERE id=?", (*f.values(), uid))

    def add_session(self, uid: str, token_hash: str, days: int) -> None:
        now = time.time()
        with self._conn() as c:
            c.execute("DELETE FROM session WHERE expires_at<?", (now,))
            c.execute("INSERT INTO session VALUES (?,?,?,?)", (token_hash, uid, now, now + days * 86400))

    def session_user(self, token_hash: str) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT u.* FROM session s JOIN user u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?", (token_hash, time.time())).fetchone()
        return dict(r) if r else None

    def end_sessions(self, uid: str, token_hash: str | None = None) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM session WHERE user_id=?" + (" AND token_hash=?" if token_hash else ""), (uid, token_hash) if token_hash else (uid,))

    def add_reset(self, uid: str, token_hash: str, seconds: float) -> None:
        """رابط واحد شغال لكل حساب: الجديد يلغي اللي قبله."""
        with self._conn() as c:
            c.execute("DELETE FROM reset WHERE user_id=? OR expires_at<?", (uid, time.time()))
            c.execute("INSERT INTO reset VALUES (?,?,?)", (token_hash, uid, time.time() + seconds))

    def reset_ok(self, token_hash: str) -> bool:
        with self._conn() as c:
            return c.execute("SELECT 1 FROM reset WHERE token_hash=? AND expires_at>?", (token_hash, time.time())).fetchone() is not None

    def use_reset(self, token_hash: str, pass_hash: str) -> str | None:
        """يغير كلمة السر ويطلع كل الأجهزة. الرابط ينفع مرة وحدة."""
        with self._conn() as c:
            r = c.execute("DELETE FROM reset WHERE token_hash=? AND expires_at>? RETURNING user_id", (token_hash, time.time())).fetchone()
            if not r:
                return None
            c.execute("UPDATE user SET pass_hash=? WHERE id=?", (pass_hash, r[0]))
            c.execute("DELETE FROM session WHERE user_id=?", (r[0],))
        return r[0]

    def add_consent(self, owner: str, kind: str, agreed: bool, player: str | None = None) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO consent VALUES (?,?,?,?,?,?,?)", (new_id(), owner, player, time.time(), kind, int(agreed), config.TERMS))

    def consents(self, owner: str) -> list[dict]:
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT player_id, created_at, kind, agreed, version FROM consent WHERE owner_id=? ORDER BY created_at", (owner,))]

    def keepers(self, owner: str, days: int) -> list[tuple[str, int]]:
        """مين اختار حذف تلقائي، وبعد كم يوم."""
        with self._conn() as c:
            return [(r[0], r[1]) for r in c.execute("SELECT id, keep_days FROM user WHERE keep_days>0")] + ([(owner, days)] if days > 0 else [])

    def delete_user(self, uid: str) -> None:
        for p in self.players(uid):
            self.delete_player(uid, p["id"])
        with self._conn() as c:
            c.execute("UPDATE usage_event SET owner_id='deleted', ref='' WHERE owner_id=?", (uid,))      # التكلفة تبقى بدون صاحبها
            c.execute("DELETE FROM consent WHERE owner_id=?", (uid,))
            c.execute("DELETE FROM user WHERE id=?", (uid,))
        self._vacuum()

    def claim(self, old: str, new: str) -> int:
        """ينقل كل بيانات مالك لحساب. الملفات تنتقل قبل السجلات، ولو فشلت السجلات ترجع."""
        media = self.path.parent / "media"
        moved = (media / old).exists()
        if moved and (media / new).exists():
            raise ValueError("الحساب فيه ملفات من قبل. انقل لحساب جديد وفاضي.")
        if moved:
            (media / old).rename(media / new)
        try:
            with self._conn() as c:
                n = c.execute("UPDATE player SET owner_id=? WHERE owner_id=?", (new, old)).rowcount
                for t in ("match", "correction", "usage_event", "training_log", "chat", "consent", "learned_example", "court_fix"):
                    c.execute(f"UPDATE {t} SET owner_id=? WHERE owner_id=?", (new, old))
        except sqlite3.Error:
            if moved:
                (media / new).rename(media / old)
            raise
        return n

    # التكلفة: كل طلب ذكاء أو تحليل ينحسب
    def add_usage(self, owner: str, kind: str, ref: str = "", model: str = "", tokens_in: int = 0, tokens_out: int = 0, usd: float = 0.0, seconds: float = 0.0, ok: bool = True) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO usage_event VALUES (?,?,?,?,?,?,?,?,?,?,?)", (new_id(), owner, time.time(), kind, ref, model, tokens_in, tokens_out, usd, seconds, int(ok)))

    def spent(self, since: float, owner: str | None = None, kind: str | None = None) -> dict:
        q, a = "SELECT COUNT(*) n, COALESCE(SUM(usd),0) usd, COALESCE(SUM(seconds),0) seconds FROM usage_event WHERE created_at>=?", [since]
        for k, v in (("owner_id", owner), ("kind", kind)):
            if v:
                q, a = q + f" AND {k}=?", a + [v]
        with self._conn() as c:
            return dict(c.execute(q, a).fetchone())

    def usage(self, since: float = 0.0) -> list[dict]:
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT kind, COUNT(*) n, SUM(ok) ok, SUM(tokens_in) tokens_in, SUM(tokens_out) tokens_out, SUM(usd) usd, SUM(seconds) seconds FROM usage_event WHERE created_at>=? GROUP BY kind ORDER BY kind", (since,))]

    # التمرين والمحادثة
    def log_drill(self, owner: str, pid: str, drill: str, feel: str) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO training_log VALUES (?,?,?,?,?,?)", (new_id(), owner, pid, time.time(), drill, feel))

    def drill_log(self, owner: str, pid: str) -> list[dict]:
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT * FROM training_log WHERE owner_id=? AND player_id=? ORDER BY created_at", (owner, pid))]

    def add_chat(self, owner: str, pid: str, *turns: tuple[str, str]) -> None:
        now = time.time()
        with self._conn() as c:
            c.executemany("INSERT INTO chat VALUES (?,?,?,?,?,?)", [(new_id(), owner, pid, now + i * 1e-3, r, x) for i, (r, x) in enumerate(turns)])

    def chat(self, owner: str, pid: str, last: int = 40) -> list[dict]:
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT role, content, created_at FROM chat WHERE owner_id=? AND player_id=? ORDER BY created_at DESC LIMIT ?", (owner, pid, last))][::-1]

    def clear_chat(self, owner: str, pid: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM chat WHERE owner_id=? AND player_id=?", (owner, pid))
        self._vacuum()

    # الحذف يمسح السجلات والملفات مع بعض
    # حركتك وقراراتك عبر المقاطع
    def save_reads(self, owner: str, player: str, mid: str, shots: list[dict]) -> None:
        """نفس المقطع إذا انعاد تحليله يستبدل صفوفه هو بس. اللي ما قدرنا نحكم عليه ما ينحفظ."""
        S = [s for s in shots if (s.get("read") or {}).get("moves", {}).get("v") == "ok"]
        D = [s for s in shots if (s.get("choice") or {}).get("v", "unknown") != "unknown"]
        now, slim = time.time(), lambda d: json.dumps({k: v for k, v in d.items() if k != "path"}, ensure_ascii=False)
        with self._conn() as c:
            for t in ("movement_history", "decision_history"):
                c.execute(f"DELETE FROM {t} WHERE match_id=? AND owner_id=?", (mid, owner))
            for s in S:
                r = s["read"]
                m = r["moves"]
                c.execute("INSERT INTO movement_history VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (new_id(), owner, player, mid, now, s["id"], m["stop"], m["late"], m["steps"], r["flight"]["have"], r["cause"].get("first"), slim(m)))
            for s in D:
                x = s["choice"]
                c.execute("INSERT INTO decision_history VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (new_id(), owner, player, mid, now, s["id"], s["kind"], *((x.get(k) or {}).get("key") for k in ("best", "alt", "risk")), x["v"], slim(x)))

    def habits(self, owner: str, player: str, but: str = "") -> dict[str, int]:
        """كل سبب: في كم مقطع ثاني شفناه."""
        with self._conn() as c:
            return {r["cause"]: r["n"] for r in c.execute("SELECT cause, COUNT(DISTINCT match_id) n FROM movement_history WHERE owner_id=? AND player_id=? AND match_id<>? AND cause IS NOT NULL GROUP BY cause", (owner, player, but))}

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
        for m in self.matches(owner, pid, "all"):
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
