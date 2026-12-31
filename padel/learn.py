"""التطبيق يتعلم من تصحيحك: أنت تقول (صح) أو (لا، كانت كذا)، والضربة اللي تشبهها بعدها تنعرف أحسن.

ما نثق في أي نسخة جديدة لأنها جديدة. نجربها على مقاطع ما تعلمت منها، وما ندخلها إلا إذا جابت أكثر، وما خرب نوع كان ينعرف صح.
وكل نسخة ترجع بضغطة. نتعلم نوع الضربة بس. لحظة الضربة والأغلاط ومسار الكرة ما تتعلم لحالها.
نحفظ أرقام الحركة، مو الفيديو. وما ناخذ إلا من اللي وافق على التدريب، ولو سحب موافقته أو حذف مقطعه راحت أمثلته من النسخة الشغالة.
"""

from __future__ import annotations

import json
import time

import numpy as np

from . import config
from .clip.follow import Person
from .storage import MatchFiles
from .tracks import I

KINDS = ("smash", "bandeja", "vibora", "volley", "ground", "serve")
NEED_SHOTS, NEED_CLIPS, BETTER, AGAIN = 30, 10, 3, 5      # أقل ضربات ومقاطع للحكم، وكم ضربة زيادة لازم تصيب، وكل كم تصحيح جديد نعيد
NEAR, AGREE, CLOSE = 5, 4, 1.6      # أقرب خمس ضربات، أربع منها متفقة. وضربتين من نفس النوع تبعد عن بعض تقريبًا 1.4 انحراف معياري
ONE = "local"


def facts(p: Person, t: float, hand: str, net: str, from_net: float | None = None) -> list[float | None]:
    """الحركة بأرقام من طول اللاعب، والأعسر نقلبه. اللي ما بان None."""
    h = p.cut(t - 1.5, t + 1.5).tall
    if not np.isfinite(h) or h < 40:
        return []
    off = "left" if hand == "right" else "right"
    J = [I[n] for n in ("nose", f"{hand}_wrist", f"{off}_wrist", f"{hand}_elbow", f"{hand}_shoulder", f"{off}_shoulder", f"{hand}_hip", f"{off}_hip")]
    way = (1 if hand == "right" else -1) * (-1 if net == "down" else 1)

    def at(a: float, b: float) -> np.ndarray:
        q = p.cut(t + a, t + b)
        k = np.where(q.kps[:, J, 2:] > 0.3, q.kps[:, J, :2], np.nan) if len(q.t) else np.full((1, len(J), 2), np.nan)
        few = np.isfinite(k[..., 0]).sum(0) < max(1, len(k) * 0.4)
        m = np.full((len(J), 2), np.nan)
        m[~few] = np.nanmedian(k[:, ~few], 0)
        return m
    early, late, now, end, after = (at(*w) for w in ((-0.9, -0.6), (-0.45, -0.25), (-0.05, 0.05), (0.15, 0.3), (1.2, 2.0)))
    mid = lambda m: m[4:8].mean(0)
    out = [from_net]
    for m in (early, late, now, end):
        out += [*((m[1] - mid(m)) / h * [way, -1])]                          # يد المضرب من وسط الجسم
    for m in (late, now):
        out += [(m[0, 1] - m[1, 1]) / h, (m[4:6, 1].mean() - m[2, 1]) / h, (m[4:6, 1].mean() - m[3, 1]) / h]      # فوق الراس؟ اليد الثانية؟ الكوع؟
    out += [*((mid(now) - mid(early)) / h), (mid(now)[1] - mid(after)[1]) / h * (-1 if net == "down" else 1)]
    return [round(float(v), 3) if v is not None and np.isfinite(v) else None for v in out]


def _arr(x: list) -> np.ndarray:
    return np.array([[np.nan if v is None else v for v in e] for e in x], float)


def guess(examples: list[dict], f: list, rule: str) -> str | None:
    """نوع ثاني غير اللي قالته القواعد، إذا أغلب أقرب ضربات مؤكدة عليه. وإلا None."""
    E = [e for e in examples if len(e["facts"]) == len(f)]
    if len(E) < NEAR or not f:
        return None
    X, y = _arr([e["facts"] for e in E]), _arr([f])[0]
    with np.errstate(all="ignore"):
        s = np.nanstd(X, 0)
    s = np.where(np.isfinite(s) & (s > 0.03), s, 0.03)
    z = ((X - y) / s) ** 2
    ok = np.isfinite(z)
    d = np.where(ok.sum(1) >= 0.6 * len(f), np.sqrt(np.where(ok, z, 0).sum(1) / np.maximum(ok.sum(1), 1)), np.inf)
    i = np.argsort(d)[:NEAR]
    i = i[d[i] < CLOSE]
    votes = [E[j]["truth"] for j in i]
    best = max(set(votes), key=votes.count, default=None)
    return best if best and best != rule and votes.count(best) >= AGREE else None


def trial(new: list[dict], now: list[dict]) -> dict:
    """نخبي كل مقطع مرة، ونحكم على ضرباته من باقي المقاطع. now: أمثلة النسخة الشغالة."""
    out = dict(shots=len(new), clips=len({e["clip"] for e in new}), before=0, after=0, fixed=0, broke=0, kinds={})
    for e in new:
        rest = lambda E: [x for x in E if x["clip"] != e["clip"]]
        a = (guess(rest(now), e["facts"], e["rule"]) or e["rule"]) == e["truth"]
        b = (guess(rest(new), e["facts"], e["rule"]) or e["rule"]) == e["truth"]
        k = out["kinds"].setdefault(e["truth"], dict(n=0, before=0, after=0))
        for d in (out, k):
            d["before"] += a
            d["after"] += b
        k["n"] += 1
        out["fixed"] += b and not a
        out["broke"] += a and not b
    why = "few" if out["shots"] < NEED_SHOTS or out["clips"] < NEED_CLIPS else "worse" if any(k["after"] < k["before"] for k in out["kinds"].values()) else "same" if out["after"] - out["before"] < BETTER else ""
    return out | dict(ok=not why, why=why)


class Learner:
    """يقرا من كل اللي وافقوا، فهذا الاستعلام الوحيد اللي ما يفلتر بمالك واحد: الموافقة هي الفلتر."""

    def __init__(self, db):
        self.db = db

    def agreed(self) -> set[str]:
        with self.db._conn() as c:
            who = {r[0] for r in c.execute("SELECT id FROM user WHERE train_ok=1")}
            one = c.execute("SELECT agreed FROM consent WHERE owner_id=? AND kind='training' ORDER BY created_at DESC, rowid DESC LIMIT 1", (ONE,)).fetchone()
        return who | ({ONE} if one and one[0] and not config.ACCOUNTS else set())

    def confirmed(self) -> list[dict]:
        """آخر كلام اللاعب عن كل ضربة، ومعه أرقامها."""
        yes, last = self.agreed(), {}
        with self.db._conn() as c:
            rows = [dict(r) for r in c.execute("SELECT owner_id, match_id, event_id, new FROM correction WHERE field='kind' ORDER BY created_at, rowid")]
        for r in rows:
            if r["owner_id"] in yes and r["new"] in KINDS and r["event_id"][1:].isdigit():
                last[r["owner_id"], r["match_id"], int(r["event_id"][1:])] = r["new"]
        out, shots = {}, {}
        for (o, m, at), truth in last.items():
            if m not in shots:
                shots[m] = (MatchFiles(o, m, self.db.path.parent).read_json("clip.json") or {}).get("shots") or []
            s = min(shots[m], key=lambda s: abs(s["t"] * 100 - at), default=None)
            if s and abs(s["t"] * 100 - at) < 40 and s.get("facts") and s.get("rule"):
                out[m, s["id"]] = dict(owner=o, clip=m, shot=s["id"], facts=s["facts"], rule=s["rule"], truth=truth)
        return list(out.values())

    def current(self) -> tuple[int, list[dict]]:
        """(رقم النسخة الشغالة، أمثلتها). صفر يعني القواعد بس."""
        yes = self.agreed()
        with self.db._conn() as c:
            v = c.execute("SELECT id FROM learned WHERE state='on' ORDER BY id DESC LIMIT 1").fetchone()
            rows = c.execute("SELECT * FROM learned_example WHERE version=?", (v[0],)).fetchall() if v else []
        return (v[0] if v else 0), [dict(owner=r["owner_id"], clip=r["match_id"], shot=r["shot_id"], facts=json.loads(r["facts"]), rule=r["rule"], truth=r["truth"]) for r in rows if r["owner_id"] in yes]

    def past(self, n: int = 10) -> list[dict]:
        with self.db._conn() as c:
            return [dict(r) | dict(report=json.loads(r["report"])) for r in c.execute("SELECT * FROM learned ORDER BY id DESC LIMIT ?", (n,))]

    def step(self, force: bool = False) -> dict | None:
        """إذا زادت التصحيحات بما يكفي: نجرب نسخة جديدة، وندخلها إذا نجحت. كل محاولة تنحفظ مع نتيجتها."""
        new, old = self.confirmed(), self.past(1)
        if not new or not force and len(new) < (old[0]["report"]["shots"] + AGAIN if old else AGAIN):
            return None
        r = trial(new, self.current()[1])
        with self.db._conn() as c:
            v = c.execute("INSERT INTO learned(created_at, state, report) VALUES (?,?,?)", (time.time(), "on" if r["ok"] else "no", json.dumps(r))).lastrowid
            if r["ok"]:
                c.executemany("INSERT INTO learned_example VALUES (?,?,?,?,?,?,?)", [(v, e["owner"], e["clip"], e["shot"], json.dumps(e["facts"]), e["rule"], e["truth"]) for e in new])
        return r | dict(version=v)

    def undo(self) -> int:
        """يوقف النسخة الشغالة ويرجع للي قبلها. ما نحذف شيء."""
        with self.db._conn() as c:
            c.execute("UPDATE learned SET state='off' WHERE id=(SELECT MAX(id) FROM learned WHERE state='on')")
        return self.current()[0]
