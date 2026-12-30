"""تخزين المكتبة في قاعدة البيانات: استيراد يتكرر بأمان، بحث، روابط، مراجعة، وتصدير. الجداول في padel/db.py."""

from __future__ import annotations

import csv
import io
import json
import time

from .. import knowledge as K
from ..db import DB, new_id
from . import CATS, KINDS, RELS, digest, fingerprint, library, shape
from .search import LAW, index_text, query, shots, words

STATUS = ("draft", "unreviewed", "coach_reviewed", "approved", "rejected", "deprecated")
LIVE = "('unreviewed','coach_reviewed','approved')"      # اللي يوصل للاعب والمحرك
SIGNED = ("coach_reviewed", "approved")      # ما تنقبل بدون اسم شخص
EVIDENCE = {
    "research_and_coach": dict(en="Research and coaching sources", ar="دراسة ومدربين"), "multi_source": dict(en="Two or more coaching sources agree", ar="مصدرين أو أكثر متفقين"),
    "single_source": dict(en="One coaching source", ar="مصدر واحد"), "conflicting": dict(en="Sources disagree", ar="المصادر مختلفة"), "adapted": dict(en="Adapted by us from a source", ar="عدلناه من مصدر"),
    "app_design": dict(en="Our own suggestion", ar="اقتراح من التطبيق"), "ai_linked": dict(en="Possible cause, linked by AI", ar="سبب محتمل، ربطه الذكاء"), "study_full": dict(en="Study, read in full", ar="دراسة قريناها كاملة"),
    "study_data": dict(en="Counted by us from open data", ar="عدّيناه من بيانات مفتوحة"), "study_abstract": dict(en="Study, abstract only", ar="دراسة قرينا ملخصها"), "study_listed": dict(en="Study found, not read", ar="دراسة لقيناها وما قريناها"), "summary_match": dict(en="Matched by its written summary, not watched", ar="مربوط من ملخصه المكتوب وما شفناه"), "captions_read": dict(en="Captions read, not watched in full", ar="قرينا ترجمته وما شفناه كامل"), "title_match": dict(en="Matched by title, not watched", ar="مربوط من عنوانه وما شفناه"),
    "checked_at_source": dict(en="Licence read at the source", ar="قرينا الرخصة في مصدرها"), "listing_only": dict(en="Seen in a listing only", ar="شفناه في القائمة بس"), "official_full": dict(en="Official rules, read in full", ar="من القانون الرسمي، قريناه كامل"), "official_excerpt": dict(en="Official rules, read in excerpts", ar="من القانون الرسمي، قرينا مقتطفات منه"), "official_older": dict(en="Official rules, older edition only", ar="من نسخة قديمة للقانون الرسمي"),
    "admin": dict(en="Added by the app owner", ar="أضافه صاحب التطبيق"),
}
VERIFIED = {"research_and_coach", "multi_source"}      # له مصدرين مستقلين. هذا مو مراجعة مدرب
_COLS = "id kind category level name_ar name_en body evidence origin version content_hash status reviewer reviewed_at note locked active created_at updated_at".split()


STATES = {
    "draft": dict(en="Draft", ar="مسودة"), "ai_unverified": dict(en="AI-generated, unverified", ar="من الذكاء، غير مؤكد"), "source_supported": dict(en="Source-supported", ar="له مصدر"), "coach_reviewed": dict(en="Coach-reviewed", ar="راجعه مدرب"),
    "approved": dict(en="Approved", ar="معتمد"), "rejected": dict(en="Rejected", ar="مرفوض"), "deprecated": dict(en="Deprecated", ar="قديم وموقف"),
}
UNSURE = {"official_older", "app_design", "ai_linked", "admin", "adapted", "study_listed", "title_match", "listing_only"}      # ما وراه مصدر يقول نفس الكلام


def state(x: dict) -> str:
    """حالة العنصر للعرض. اللي ما انراجع ينقسم اثنين: له مصدر، أو من عندنا وما تأكد."""
    return x["status"] if x["status"] != "unreviewed" else "ai_unverified" if x["evidence"] in UNSURE else "source_supported"


def _flat(x) -> str:
    if isinstance(x, dict):
        return " ".join(_flat(v) for k, v in x.items() if k not in ("url", "id", "pages", "camera", "needs", "indicators", "doi", "pmc"))
    if isinstance(x, list):
        return " ".join(_flat(v) for v in x)
    return x if isinstance(x, str) else ""


def _leaves(x, at: str = "") -> dict:
    """كل نص في التفاصيل ومكانه، للمقارنة."""
    if isinstance(x, (dict, list)):
        return {k: v for n, y in (x.items() if isinstance(x, dict) else enumerate(x)) for k, v in _leaves(y, f"{at}.{n}".strip(".")).items()}
    return {at: x}


class Store:
    def __init__(self, db: DB):
        self.db = db

    # الاستيراد
    def sync(self, force: bool = False) -> dict | None:
        """محتوى التطبيق ← قاعدة البيانات. إذا ما تغير شي ما نلمسها. اللي عدله صاحب التطبيق يبقى كما هو."""
        fp = fingerprint()
        with self.db._conn() as c:
            last = c.execute("SELECT content_hash FROM kb_import WHERE source='app' ORDER BY created_at DESC, rowid DESC LIMIT 1").fetchone()
            if last and last[0] == fp and not force:
                n = None
            else:
                b, now = library(), time.time()
                c.executemany("INSERT OR IGNORE INTO kb_kind VALUES (?)", [(k,) for k in KINDS])
                c.executemany("INSERT OR IGNORE INTO kb_rel VALUES (?,?,?)", sorted(RELS))
                n = dict(added=0, updated=0, unchanged=0, kept=0, retired=0)
                for s in b.sources.values():
                    self._source(c, s)
                have = {r["id"]: r for r in c.execute("SELECT id,content_hash,locked,active,origin FROM kb_item")}
                for i, x in b.items.items():
                    r = have.get(i)
                    if r is None:
                        n["added"] += 1
                        c.execute(f"INSERT INTO kb_item({','.join(_COLS)}) VALUES ({','.join('?' * len(_COLS))})", (i, x["kind"], x["category"], x["level"], x["name"]["ar"], x["name"]["en"], json.dumps(x["body"], ensure_ascii=False), x["evidence"], x["origin"], 1, x["hash"], "unreviewed", None, None, "", 0, 1, now, now))
                    elif r["locked"]:
                        n["kept"] += 1
                        continue
                    elif r["content_hash"] == x["hash"] and r["active"]:
                        n["unchanged"] += 1
                    else:
                        n["updated"] += 1
                        self._remember(c, i, "import", "app", now)
                        # نص جديد يعني المراجعة القديمة ما تنطبق عليه
                        c.execute("UPDATE kb_item SET category=?,level=?,name_ar=?,name_en=?,body=?,evidence=?,origin=?,version=version+1,content_hash=?,status='unreviewed',reviewer=NULL,reviewed_at=NULL,active=1,updated_at=? WHERE id=?",
                                  (x["category"], x["level"], x["name"]["ar"], x["name"]["en"], json.dumps(x["body"], ensure_ascii=False), x["evidence"], x["origin"], x["hash"], now, i))
                    self._sources(c, i, x["sources"])
                    self._index(c, i)
                for i, r in have.items():
                    if i not in b.items and r["active"] and not r["locked"] and r["origin"] not in ("admin", "file"):
                        n["retired"] += 1
                        self._remember(c, i, "retire", "app", now)
                        c.execute("UPDATE kb_item SET active=0, updated_at=? WHERE id=?", (now, i))
                        self._index(c, i)
                old = {(r["src"], r["rel"], r["dst"]) for r in c.execute("SELECT src,rel,dst FROM kb_link WHERE origin='import'")}
                c.executemany("DELETE FROM kb_link WHERE src=? AND rel=? AND dst=?", old - b.links)
                c.executemany("INSERT OR IGNORE INTO kb_link(src,src_kind,rel,dst,dst_kind) VALUES (?,?,?,?,?)", [(a, b.items[a]["kind"], r, d, b.items[d]["kind"]) for a, r, d in sorted(b.links - old)])
                c.execute("INSERT INTO kb_import VALUES (?,?,?,?,?,?)", (new_id(), now, "app", fp, "app", json.dumps(n)))
        self.overlay()
        return n

    @staticmethod
    def _source(c, s: dict) -> None:
        c.execute("INSERT INTO kb_source(id,kind,publisher,title,url,licence,class,access) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET kind=excluded.kind,publisher=excluded.publisher,title=excluded.title,url=excluded.url,licence=excluded.licence,class=excluded.class,access=excluded.access",
                  (s["id"], s["kind"], s["publisher"], s["title"], s["url"], s["licence"], s["cls"], s["access"]))

    @staticmethod
    def _sources(c, i: str, ids: list[str]) -> None:
        c.execute("DELETE FROM kb_item_source WHERE item_id=?", (i,))
        c.executemany("INSERT INTO kb_item_source VALUES (?,?)", [(i, s) for s in ids])

    @staticmethod
    def _remember(c, i: str, action: str, actor: str, now: float) -> None:
        r = c.execute("SELECT * FROM kb_item WHERE id=?", (i,)).fetchone()
        c.execute("INSERT INTO kb_revision VALUES (?,?,?,?,?,?,?)", (new_id(), i, r["version"], action, actor, json.dumps(dict(r), ensure_ascii=False), now))

    @staticmethod
    def _index(c, i: str) -> None:
        c.execute("DELETE FROM kb_fts WHERE id=?", (i,))
        r = c.execute(f"SELECT * FROM kb_item WHERE id=? AND active=1 AND status IN {LIVE}", (i,)).fetchone()
        if r:
            c.execute("INSERT INTO kb_fts VALUES (?,?,?,?)", (i, r["kind"], index_text(r["name_ar"], r["name_en"]), index_text(_flat(json.loads(r["body"])))))

    def overlay(self) -> None:
        """قرارات الإدارة توصل لتحليل المقاطع والخطة."""
        with self.db._conn() as c:
            hidden = {r[0] for r in c.execute("SELECT id FROM kb_item WHERE status IN ('rejected','draft','deprecated') OR active=0")}
            edits = {}
            for r in c.execute("SELECT id,kind,name_ar,name_en,body FROM kb_item WHERE locked=1 AND kind IN ('mistake','drill','scenario','technique')"):
                edits[r["id"]] = dict(json.loads(r["body"]), name=dict(ar=r["name_ar"], en=r["name_en"]))
            for r in c.execute("SELECT id,body FROM kb_item WHERE locked=1 AND kind='correction'"):
                b = json.loads(r["body"])
                edits.setdefault(r["id"].replace("gkb.c.", "gkb.m.", 1), {}).update(correction=b["fix"], cue=b["cue"], **({"alternative_decision": b["alternative"]} if b.get("alternative") else {}))
        K.overlay(hidden, edits)

    # القراءة
    @staticmethod
    def _item(r) -> dict:
        x = {k: r[k] for k in r.keys()}
        x["body"] = json.loads(x["body"])
        x["name"] = dict(ar=x.pop("name_ar"), en=x.pop("name_en"))
        return x

    def get(self, i: str, hidden: bool = False) -> dict | None:
        with self.db._conn() as c:
            r = c.execute("SELECT * FROM kb_item WHERE id=?" + ("" if hidden else f" AND active=1 AND status IN {LIVE}"), (i,)).fetchone()
            if not r:
                return None
            x = self._item(r)
            x["sources"] = [dict(s) for s in c.execute("SELECT s.* FROM kb_source s JOIN kb_item_source l ON l.source_id=s.id WHERE l.item_id=? ORDER BY s.id", (i,))]
        return x

    def near(self, i: str, rel: str, back: bool = False, limit: int = 50) -> list[dict]:
        """الجيران على علاقة وحدة. back: من يشير له."""
        a, b = ("dst", "src") if back else ("src", "dst")
        with self.db._conn() as c:
            return [self._item(r) for r in c.execute(f"SELECT i.* FROM kb_link l JOIN kb_item i ON i.id=l.{b} WHERE l.{a}=? AND l.rel=? AND i.active=1 AND i.status IN {LIVE} ORDER BY i.id LIMIT ?", (i, rel, limit))]

    def all(self, kind: str, category: str | None = None) -> list[dict]:
        with self.db._conn() as c:
            return [self._item(r) for r in c.execute(f"SELECT * FROM kb_item WHERE kind=? AND active=1 AND status IN {LIVE}" + (" AND category=?" if category else "") + " ORDER BY rowid", (kind, category) if category else (kind,))]

    def search(self, q: str, kinds: tuple[str, ...] = (), limit: int = 20) -> list[dict]:
        ws = words(q)
        if not ws:
            return []
        want = set(shots(ws))
        with self.db._conn() as c:
            rows = c.execute(f"SELECT i.*, bm25(kb_fts,0,0,6,1) score, kb_fts.name || ' ' || kb_fts.words txt FROM kb_fts JOIN kb_item i ON i.id=kb_fts.id WHERE kb_fts MATCH ?{' AND kb_fts.kind IN (' + ','.join('?' * len(kinds)) + ')' if kinds else ''} ORDER BY score LIMIT 60", (query(ws), *kinds)).fetchall()
            near = {r[0] for r in c.execute(f"SELECT src FROM kb_link WHERE dst IN ({','.join('?' * len(want))}) AND rel IN ('affects','trains','involves','informs')", tuple(want))} if want else set()
            if want:      # اسم الضربة في السؤال: أغلاطها وتمارينها تدخل حتى لو الكلمات غير
                got = {r["id"] for r in rows}
                ids = [i for i in want | near if i not in got]
                rows += c.execute(f"SELECT i.*, 0.0 score, '' txt FROM kb_item i WHERE i.id IN ({','.join('?' * len(ids))}) AND i.active=1 AND i.status IN {LIVE}{' AND i.kind IN (' + ','.join('?' * len(kinds)) + ')' if kinds else ''}", (*ids, *kinds)).fetchall()
        out = [self._item(r) for r in rows]
        top = max((-x["score"] for x in out), default=1) or 1
        for x in out:
            txt = " " + x.pop("txt")
            cover = sum(" " + w[:5] in txt for w in ws) / len(ws)      # كم كلمة من سؤاله موجودة
            x["match"] = round(cover * len(ws))
            x["score"] = -x["score"] / top + cover + 0.6 * (x["id"] in want) + 0.5 * (x["id"] in near) + 0.05 * (x["evidence"] in VERIFIED) + 0.1 * (x["status"] in SIGNED) + 0.5 * (x["kind"] == "rule" and bool(LAW & set(ws)))
        return sorted(out, key=lambda x: (-x["score"], x["id"]))[:limit]

    # الإدارة
    def rows(self, kind="", category="", status="", q="", evidence="", limit=50, offset=0) -> tuple[list[dict], int]:
        w, a = ["1=1"], []
        for k, v in (("kind", kind), ("category", category), ("status", status), ("evidence", evidence)):
            if v:
                w.append(f"{k}=?")
                a.append(v)
        if q:
            w.append("(id LIKE ? OR name_ar LIKE ? OR name_en LIKE ? OR body LIKE ?)")
            a += [f"%{q}%"] * 4
        with self.db._conn() as c:
            n = c.execute(f"SELECT COUNT(*) FROM kb_item WHERE {' AND '.join(w)}", a).fetchone()[0]
            return [self._item(r) for r in c.execute(f"SELECT * FROM kb_item WHERE {' AND '.join(w)} ORDER BY kind, category, id LIMIT ? OFFSET ?", (*a, limit, offset))], n

    def review(self, i: str, status: str, actor: str, who: str = "", note: str = "") -> bool:
        """coach_reviewed وapproved يعني شخص اسمه مكتوب راجعه. بدون اسم ما ينقبل."""
        if status not in STATUS or status in SIGNED and not who.strip():
            return False
        now = time.time()
        with self.db._conn() as c:
            if not c.execute("SELECT 1 FROM kb_item WHERE id=?", (i,)).fetchone():
                return False
            self._remember(c, i, status, actor, now)
            c.execute("UPDATE kb_item SET status=?,reviewer=?,reviewed_at=?,note=?,updated_at=? WHERE id=?", (status, who.strip() or None if status in (*SIGNED, "rejected", "deprecated") else None, now if status in (*SIGNED, "rejected", "deprecated") else None, note.strip(), now, i))
            self._index(c, i)
        self.overlay()
        return True

    def save(self, x: dict, actor: str, origin: str = "admin") -> list[str]:
        """إضافة أو تعديل من صاحب التطبيق. يرجع قائمة الأغلاط، وفاضية إذا انحفظ. التعديل يرجّع الحالة لمسودة مراجعة."""
        if bad := self.problems(x):
            return bad
        now, i = time.time(), x["id"]
        body = json.dumps(x["body"], ensure_ascii=False)
        h = digest([x["kind"], x["category"], x.get("level"), x["name"], x["body"], sorted(x.get("sources", [])), x.get("evidence", "admin")])
        with self.db._conn() as c:
            r = c.execute("SELECT * FROM kb_item WHERE id=?", (i,)).fetchone()
            if r:
                self._remember(c, i, "edit", actor, now)
                # النص تغير، فما عاد نقول إن المصدر يقوله حرفيًا
                if (body, x["name"]["ar"], x["name"]["en"]) != (r["body"], r["name_ar"], r["name_en"]):
                    c.execute("UPDATE kb_item SET evidence=? WHERE id=?", ("adapted" if x.get("sources") else "admin", i))
                c.execute("UPDATE kb_item SET category=?,level=?,name_ar=?,name_en=?,body=?,version=version+1,content_hash=?,status='unreviewed',reviewer=NULL,reviewed_at=NULL,locked=1,active=1,updated_at=? WHERE id=?", (x["category"], x.get("level") or None, x["name"]["ar"], x["name"]["en"], body, h, now, i))
            else:
                c.execute(f"INSERT INTO kb_item({','.join(_COLS)}) VALUES ({','.join('?' * len(_COLS))})", (i, x["kind"], x["category"], x.get("level") or None, x["name"]["ar"], x["name"]["en"], body, x.get("evidence") or "admin", origin, 1, h, "draft", None, None, "", 1, 1, now, now))
            if "sources" in x:
                self._sources(c, i, x["sources"])
            self._index(c, i)
        self.overlay()
        return []

    def problems(self, x: dict) -> list[str]:
        bad = []
        if x.get("kind") not in KINDS:
            bad.append("kind")
        if x.get("category") not in CATS:
            bad.append("category")
        if x.get("level") and x["level"] not in ("beginner", "intermediate", "advanced"):
            bad.append("level")
        if not str(x.get("id", "")).startswith("gkb.") or len(x["id"]) > 90:
            bad.append("id")
        if not isinstance(x.get("name"), dict) or not all(isinstance(x["name"].get(k), str) and x["name"][k].strip() for k in ("ar", "en")):
            bad.append("name")
        if not isinstance(x.get("body"), dict):
            bad.append("body")
        elif x.get("kind") == "correction" and not all(isinstance(x["body"].get(k), dict) and x["body"][k].get("ar") and x["body"][k].get("en") for k in ("fix", "cue")):
            bad.append("body.fix, body.cue")
        elif x.get("kind") == "drill" and not (isinstance(x["body"].get("steps"), list) and isinstance(x["body"].get("players"), int) and isinstance(x["body"].get("duration_min"), int)):
            bad.append("body.steps, body.players, body.duration_min")
        elif x.get("kind") == "mistake" and not isinstance(x["body"].get("indicator"), dict):
            bad.append("body.indicator")
        elif x.get("kind") == "scenario" and sum(bool(o.get("recommended")) for o in x["body"].get("options", []) if isinstance(o, dict)) != 1:
            bad.append("body.options")
        else:
            bad += shape(x.get("kind"), x["body"])
        with self.db._conn() as c:
            bad += [f"source {s}" for s in x.get("sources", []) if not c.execute("SELECT 1 FROM kb_source WHERE id=?", (s,)).fetchone()]
            r = c.execute("SELECT kind FROM kb_item WHERE id=?", (str(x.get("id")),)).fetchone()
            if r and r["kind"] != x.get("kind"):
                bad.append("kind: " + r["kind"])
        return bad

    def link(self, a: str, rel: str, b: str, on: bool, actor: str) -> bool:
        now = time.time()
        with self.db._conn() as c:
            k = {r["id"]: r["kind"] for r in c.execute("SELECT id,kind FROM kb_item WHERE id IN (?,?)", (a, b))}
            if a not in k or b not in k or a == b or not c.execute("SELECT 1 FROM kb_rel WHERE src_kind=? AND rel=? AND dst_kind=?", (k[a], rel, k[b])).fetchone():
                return False
            self._remember(c, a, f"{'link' if on else 'unlink'} {rel} {b}", actor, now)
            if on:
                c.execute("INSERT OR IGNORE INTO kb_link VALUES (?,?,?,?,?,'admin')", (a, k[a], rel, b, k[b]))
            else:
                c.execute("DELETE FROM kb_link WHERE src=? AND rel=? AND dst=?", (a, rel, b))
        return True

    def links_of(self, i: str) -> list[dict]:
        with self.db._conn() as c:
            return [dict(r) for r in c.execute("SELECT l.src,l.rel,l.dst,l.origin,i.name_ar,i.name_en,i.status, l.src=? AS out FROM kb_link l JOIN kb_item i ON i.id=CASE WHEN l.src=? THEN l.dst ELSE l.src END WHERE l.src=? OR l.dst=? ORDER BY out DESC, l.rel, i.id", (i, i, i, i))]

    def history(self, i: str) -> list[dict]:
        with self.db._conn() as c:
            return [dict(r) for r in c.execute("SELECT id,version,action,actor,created_at FROM kb_revision WHERE item_id=? ORDER BY created_at DESC, rowid DESC LIMIT 30", (i,))]

    def rollback(self, i: str, revision: str, actor: str) -> bool:
        """يرجع النص اللي كان قبل هالتعديل. نسخة جديدة فوق القديم، والسجل كله يبقى. والمراجعة ما ترجع معه."""
        now = time.time()
        with self.db._conn() as c:
            r = c.execute("SELECT before FROM kb_revision WHERE id=? AND item_id=?", (revision, i)).fetchone()
            if not r or not r["before"]:
                return False
            o = json.loads(r["before"])
            self._remember(c, i, f"rollback to {o['version']}", actor, now)
            c.execute("UPDATE kb_item SET category=?,level=?,name_ar=?,name_en=?,body=?,evidence=?,content_hash=?,version=version+1,status='unreviewed',reviewer=NULL,reviewed_at=NULL,locked=1,active=1,updated_at=? WHERE id=?",
                      (o["category"], o["level"], o["name_ar"], o["name_en"], o["body"], o["evidence"], o["content_hash"], now, i))
            self._index(c, i)
        self.overlay()
        return True

    def compare(self, i: str, revision: str) -> list[tuple[str, str, str]]:
        """وش الفرق بين نسخة قديمة والحالية: (الحقل، القديم، الحالي)."""
        with self.db._conn() as c:
            r = c.execute("SELECT before FROM kb_revision WHERE id=? AND item_id=?", (revision, i)).fetchone()
            n = c.execute("SELECT * FROM kb_item WHERE id=?", (i,)).fetchone()
        if not r or not r["before"] or not n:
            return []
        old, new = ({k: d[k] for k in ("name_ar", "name_en", "category", "level", "evidence", "status")} | _leaves(json.loads(d["body"])) for d in (json.loads(r["before"]), n))
        return [(k, str(old.get(k, "")), str(new.get(k, ""))) for k in dict.fromkeys([*old, *new]) if old.get(k) != new.get(k)]

    def imports(self) -> list[dict]:
        with self.db._conn() as c:
            return [dict(r, counts=json.loads(r["counts"])) for r in c.execute("SELECT * FROM kb_import ORDER BY created_at DESC, rowid DESC LIMIT 20")]

    def set_http(self, sid: str, code: int) -> None:
        with self.db._conn() as c:
            c.execute("UPDATE kb_source SET http=?, checked_at=? WHERE id=?", (code, time.time(), sid))

    def sources(self) -> list[dict]:
        with self.db._conn() as c:
            return [dict(r) for r in c.execute("SELECT s.*, (SELECT COUNT(*) FROM kb_item_source l WHERE l.source_id=s.id) used FROM kb_source s ORDER BY s.id")]

    # الملفات
    def dump(self) -> dict:
        with self.db._conn() as c:
            src: dict[str, list] = {}
            for r in c.execute("SELECT * FROM kb_item_source ORDER BY 1,2"):
                src.setdefault(r[0], []).append(r[1])
            items = [dict(self._item(r), sources=src.get(r["id"], [])) for r in c.execute("SELECT * FROM kb_item ORDER BY kind, id")]
            links = [dict(r) for r in c.execute("SELECT src,rel,dst FROM kb_link ORDER BY 1,2,3")]
        return dict(format=1, items=items, links=links, sources=self.sources())

    CSV = ("id", "kind", "category", "level", "name_ar", "name_en", "status", "evidence", "version", "sources", "body")

    def dump_csv(self, kind: str = "") -> str:
        f = io.StringIO()
        w = csv.writer(f)
        w.writerow(self.CSV)
        for x in self.dump()["items"]:
            if not kind or x["kind"] == kind:
                w.writerow([_cell(v) for v in (x["id"], x["kind"], x["category"], x["level"] or "", x["name"]["ar"], x["name"]["en"], x["status"], x["evidence"], x["version"], " ".join(x["sources"]), json.dumps(x["body"], ensure_ascii=False))])
        return "﻿" + f.getvalue()

    def load(self, raw: bytes, name: str, actor: str) -> dict:
        """استيراد ملف JSON أو CSV. الجديد يدخل مسودة. الموجود ما ينكتب فوقه، نعده ونتركه للمراجعة."""
        text = raw.decode("utf-8-sig")
        if name.lower().endswith(".csv"):
            items = [dict(id=r["id"].lstrip("'"), kind=r["kind"], category=r["category"], level=r.get("level") or None, name=dict(ar=r["name_ar"].lstrip("'"), en=r["name_en"].lstrip("'")), body=json.loads(r["body"]), sources=(r.get("sources") or "").split()) for r in csv.DictReader(io.StringIO(text))]
            links = []
        else:
            d = json.loads(text)
            items, links = d["items"], d.get("links", [])
        n: dict = dict(added=0, same=0, differs=0, invalid=0, links=0, bad=[])
        for x in items[:5000]:
            if not isinstance(x, dict) or not isinstance(x.get("id"), str):
                n["invalid"] += 1
                continue
            old = self.get(x["id"], hidden=True)
            if old:
                n["same" if old["body"] == x.get("body") and old["name"] == x.get("name") else "differs"] += 1
                continue
            x = {k: x.get(k) for k in ("id", "kind", "category", "level", "name", "body")} | dict(sources=[s if isinstance(s, str) else s.get("id") for s in x.get("sources") or []])
            if bad := self.save(x, actor, "file"):
                n["invalid"] += 1
                n["bad"].append(f"{x['id']}: {', '.join(bad)}"[:160])
            else:
                n["added"] += 1
        for l in links[:20000]:
            with self.db._conn() as c:
                have = c.execute("SELECT 1 FROM kb_link WHERE src=? AND rel=? AND dst=?", (l["src"], l["rel"], l["dst"])).fetchone()
            if not have and self.link(l["src"], l["rel"], l["dst"], True, actor):
                n["links"] += 1
        n["bad"] = n["bad"][:20]
        with self.db._conn() as c:
            c.execute("INSERT INTO kb_import VALUES (?,?,?,?,?,?)", (new_id(), time.time(), name[:80], digest(text), actor, json.dumps(n, ensure_ascii=False)))
        return n


def _cell(v):
    """خلية تبدأ بـ = أو + تصير معادلة في إكسل."""
    return "'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" else v
