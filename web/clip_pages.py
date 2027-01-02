"""صفحات المقطع القصير، وملف اللاعب، وخطته، وكوتشه."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Literal

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

from padel import config, dna, knowledge as K, kpi, training
from padel.clip import camera, run, show, words as W
from padel.coach import chat, history
from padel.coach.claude import Budget, CoachError, OverBudget, available
from padel.db import DB
from padel.learn import Learner
from padel.library import coach as library
from padel.profile import ClipContext, Profile
from padel.storage import MatchFiles
from padel.view import COURT_SURE, auto_conf

from . import engine_pages, i18n, library_pages, whatif
from .i18n import LANG, t

SIDES = ("ar", "en")
GONE = "الفيديو انحذف بعد المدة المختارة. التقرير باقي."


@dataclass
class Kit:
    db: DB
    worker: Any
    me: Callable[[], str]
    page: Callable
    need: Callable
    person: Callable
    state: Any


class Tap(BaseModel):
    t: float = Field(ge=0)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class ClipSetup(BaseModel):
    tap: Tap
    shot: Literal["auto", "smash", "bandeja", "vibora", "volley"] = "auto"
    net: Literal["up", "down", "left", "right"]
    key: float | None = Field(default=None, ge=0)


def month_start() -> float:
    n = time.localtime()
    return time.mktime((n.tm_year, n.tm_mon, 1, 0, 0, 0, 0, 0, -1))


def month_left(db: DB) -> float:
    return max(0.0, config.MONTH_USD - db.spent(month_start())["usd"])


def add(app: FastAPI, k: Kit) -> None:
    db, me, page = k.db, k.me, k.page
    busy: dict[str, threading.Lock] = {}
    guard = threading.Lock()

    def clip(cid: str, *status: str) -> tuple[dict, MatchFiles]:
        m, f = k.need(cid)
        if m["context"].get("kind") != "clip":
            raise HTTPException(404, "المقطع غير موجود")
        if status and m["status"] not in status:
            raise HTTPException(409, "المقطع مو جاهز لهالخطوة")
        return m, f

    def clips_of(pid: str) -> list[dict]:
        return db.matches(me(), pid, "clip")[::-1]

    def once(name: str, make: Callable[[], None]) -> None:
        """فيديو واحد ما ينجهز مرتين بنفس الوقت."""
        with guard:
            lock = busy.setdefault(name, threading.Lock())
        with lock:
            make()

    @app.get("/clip/new")
    def clip_new(player: str):
        return page("clip_new.html", p=k.person(player), error="", W=W)

    @app.post("/clip/new")
    def clip_create(player: str, consent: str = Form("")):
        p = k.person(player)
        err = ""
        if consent != "1":
            err = t("لازم تأكد إن اللي في المقطع موافقين.", "You need to confirm that everyone in the clip agrees.")
        if not err and sum(m["created_at"] > time.time() - 86400 for m in db.matches(me(), kind="clip")) >= config.DAILY_CLIPS:
            err = t("وصلت حد المقاطع لليوم. كمّل بكرة.", "You reached today's clip limit. Continue tomorrow.")
        if err:
            return page("clip_new.html", 422, p=p, error=err, W=W)
        cid = db.add_match(me(), player, ClipContext(lang=LANG.get(), consent=True).model_dump())
        MatchFiles(me(), cid, db.path.parent).ensure()
        return RedirectResponse(f"/c/{cid}", 303)

    @app.get("/c/{cid}")
    def clip_page(cid: str, edit: int = 0, ok: str = ""):
        m, f = clip(cid)
        p = k.person(m["player_id"])
        if m["status"] == "uploading":
            return page("clip_upload.html", m=m, p=p, W=W)
        v = f.read_json("view.json")
        if v and (m["status"] == "setup" or edit and m["status"] in ("done", "failed") and f.has("video.mp4")):
            su = m["setup"]
            data = dict(id=cid, size=v["size"], duration=v["duration"], fps=v["fps"], long=v["long"], tap=(su.get("taps") or [None])[-1], key=su.get("key"), max=run.MAX_S, min=run.MIN_S)
            court = None if "court_by" not in v else "mine" if su.get("court_points") else "sure" if auto_conf(v) >= COURT_SURE else "ask"
            return page("clip_setup.html", m=m, p=p, v=v, court=court, data=data, W=W, tips=[camera.TIPS[c["key"]] for c in v["checks"] if not c["ok"]])
        r = f.read_json("report.json")
        if m["status"] == "done" and r:
            r["shot_t"] = {s["id"]: s["t"] for s in r["shots"]}
            old = [c for c in clips_of(m["player_id"]) if c["status"] == "done" and c["created_at"] < m["created_at"] and not dna.comparable(c["summary"], m["summary"])]
            return page("clip.html", gone=not f.has("video.mp4"), said={c["event_id"] for c in db.corrections(me(), cid) if c["field"] == "kind" and c["old"] == c["new"]}, thanks=ok, m=m, p=p, r=r, W=W, K=K, cards=whatif.cards(r, p["profile"]["side"]), plays=whatif.plays(r), guide=engine_pages.clip_plays(k.state.rules, r), lessons=engine_pages.clip_lessons(k.state.lib, r), reads=whatif.reads(r, db.habits(me(), m["player_id"], cid)), prev=old[-1] if old else None, both_here=bool(old) and f.has("video.mp4") and MatchFiles(me(), old[-1]["id"], db.path.parent).has("video.mp4"), change=dna.change(old[-1]["summary"], m["summary"]) if old else [],
                        tips=[camera.TIPS[c["key"]] for c in r["camera"] if not c["ok"]])
        return page("wait.html", m=m, p=p, has_video=f.has("view.json"), clip=True)

    @app.post("/c/{cid}/trim")
    def clip_trim(cid: str, a: float = Form(...), b: float = Form(...)):
        m, f = clip(cid, "setup")
        try:
            once(f"{cid}/trim", lambda: run.trim(f, a, b))
        except ValueError as e:
            raise HTTPException(422, str(e))
        db.update_match(me(), cid, setup={})
        return {"next": f"/c/{cid}"}

    @app.post("/c/{cid}/setup")
    def clip_setup(cid: str, s: ClipSetup):
        m, f = clip(cid, "setup", "done", "failed")
        v = f.read_json("view.json")
        if not v:
            raise HTTPException(409, "الفيديو مو جاهز")
        if not f.has("video.mp4"):
            raise HTTPException(409, GONE)
        if v["long"]:
            raise HTTPException(422, "اختر من ثانيتين إلى 60 ثانية.")
        if max(s.tap.t, s.key or 0) > v["duration"] + 0.1:
            raise HTTPException(422, "الوقت برا المقطع")
        db.update_match(me(), cid, context=m["context"] | dict(shot=s.shot, net=s.net, lang=LANG.get()), setup=dict(taps=[s.tap.model_dump()], key=s.key, exact=s.key is not None, drop=[]) | {x: m["setup"][x] for x in ("court_points", "court_bend") if x in m["setup"]})
        db.queue(me(), cid, "analyze")
        k.worker.wake()
        return {"next": f"/c/{cid}"}

    @app.post("/c/{cid}/drop")
    def clip_drop(cid: str, at: float = Form(...)):
        """اللاعب قال: هذي مو ضربة."""
        m, f = clip(cid, "done")
        if not f.has("video.mp4"):
            raise HTTPException(409, GONE)
        su = m["setup"]
        db.update_match(me(), cid, setup=su | dict(key=None, exact=False, drop=[*(su.get("drop") or []), at]))
        db.add_correction(me(), cid, f"s{int(at * 100):07d}", "is_shot", "yes", "no")
        db.queue(me(), cid, "analyze")
        k.worker.wake()
        return RedirectResponse(f"/c/{cid}", 303)

    @app.post("/c/{cid}/kind")
    def clip_kind(cid: str, at: float = Form(...), kind: Literal["smash", "bandeja", "vibora", "volley", "ground", "serve"] = Form(...)):
        """النوع نعرفه لحالنا. هذا بس إذا اللاعب شاف إنه غلط."""
        m, f = clip(cid, "done")
        if not f.has("video.mp4"):
            raise HTTPException(409, GONE)
        s = next((s for s in (f.read_json("report.json") or {}).get("shots", []) if abs(s["t"] - at) < 0.05), None)
        if s is None:
            raise HTTPException(404, "الضربة غير موجودة")
        if kind == (s.get("kind") or m["context"]["shot"]):        # قال: صح. نتعلم منها وما نعيد التحليل
            db.add_correction(me(), cid, s["id"], "kind", kind, kind)
            Learner(db).step()
            return RedirectResponse(f"/c/{cid}?ok={s['id']}", 303)
        su = m["setup"]
        db.update_match(me(), cid, setup=su | dict(kinds=[*(x for x in su.get("kinds") or [] if abs(x["t"] - at) >= 0.4), dict(t=at, kind=kind)]))
        db.add_correction(me(), cid, s["id"], "kind", s.get("kind") or m["context"]["shot"], kind)
        db.queue(me(), cid, "analyze")
        k.worker.wake()
        return RedirectResponse(f"/c/{cid}", 303)

    @app.get("/c/{cid}/film")
    def film(cid: str, lang: str = "", dl: bool = False):
        m, f = clip(cid, "done")
        g = lang if lang in SIDES else LANG.get()
        q, r = f.path(f"fix-{g}.mp4"), f.read_json("report.json")

        def make() -> None:
            if not q.exists() and not f.has("video.mp4"):
                raise HTTPException(404, GONE)
            if not q.exists() and not show.make(f, f.read_json("clip.json"), r, lang=g):
                raise HTTPException(404, "ما فيه فيديو لهذا المقطع")

        once(f"{cid}/{g}", make)
        return FileResponse(q, media_type="video/mp4", filename=f"grow-padel-{r['shot']}.mp4" if dl else None)

    @app.get("/c/{cid}/poster")
    def poster(cid: str):
        _, f = clip(cid)
        if not f.has("poster.jpg"):
            raise HTTPException(404, "ما فيه صورة")
        return FileResponse(f.path("poster.jpg"), media_type="image/jpeg")

    def two(b: str, a: str) -> tuple[dict, MatchFiles, dict, MatchFiles]:
        (mb, fb), (ma, fa) = clip(b, "done"), clip(a, "done")
        if ma["player_id"] != mb["player_id"] or dna.comparable(ma["summary"], mb["summary"]):
            raise HTTPException(409, "هالمقطعين ما ينقارنون: لازم نفس الضربة ونفس زاوية التصوير")
        return ma, fa, mb, fb

    @app.get("/c/{b}/vs/{a}")
    def versus(b: str, a: str):
        ma, _, mb, _ = two(b, a)
        return page("clip_vs.html", a=ma, b=mb, p=k.person(mb["player_id"]), change=dna.change(ma["summary"], mb["summary"]), W=W)

    @app.get("/c/{b}/vs/{a}/film")
    def versus_film(b: str, a: str):
        ma, fa, mb, fb = two(b, a)
        g = LANG.get()
        q = fb.path(f"vs-{a}-{g}.mp4")

        def make() -> None:
            if not q.exists():
                if not (fa.has("video.mp4") and fb.has("video.mp4")):
                    raise HTTPException(404, GONE)
                show.versus((fa, fa.read_json("clip.json"), ma["summary"]["best"]), (fb, fb.read_json("clip.json"), mb["summary"]["best"]), q, g, (i18n.t("قبل", "Before"), i18n.t("بعد", "After")))

        try:
            once(f"{b}/{a}/{g}", make)
        except LookupError as e:
            raise HTTPException(404, str(e))
        return FileResponse(q, media_type="video/mp4")

    # ملف اللاعب والخطة والكوتش
    def whole(pid: str) -> tuple[dict, list[dict], dict, dict, list[dict]]:
        p, C, log = k.person(pid), clips_of(pid), db.drill_log(me(), pid)
        D = dna.build(C)
        return p, C, D, training.build(p["profile"], D, log), log

    def shot_rows(clips: list[dict]) -> list[dict]:
        """كل ضربات اللاعب لأرقام ملفه. الملخصات القديمة ينقصها المكان أو الأسطر كلها، فنقراها من ملف المقطع."""
        S: list[dict] = []
        for c in clips:
            if c["status"] == "done" and c["summary"].get("kind") == "clip":
                r = c["summary"].get("kpi")
                if r is None or any("at" not in s for s in r):
                    A = MatchFiles(me(), c["id"], db.path.parent).read_json("clip.json")
                    r = kpi.rows(A) if A else []
                S += r
        return S

    def maps(M: list[dict]) -> list[dict]:
        """مكانه في آخر مبارياته. M من الأحدث للأقدم."""
        out = []
        for m in M[:kpi.MATCHES][::-1]:
            r = MatchFiles(me(), m["id"], db.path.parent).read_json("report.json") or {}
            out.append(dict(heat=r.get("heatmap") or [], zones={k: v for k, v in (m["summary"].get("metrics") or {}).items() if k in ("net_pct", "mid_pct", "back_pct")}))
        return out

    @app.get("/players/{pid}/dna")
    def dna_page(pid: str):
        p, C, D, _, log = whole(pid)
        moves = {b["shot"]: dna.change(b["prev"]["summary"], b["last"]["summary"]) for b in D["by"] if b["prev"]}
        S, M = shot_rows(C), [m for m in db.matches(me(), pid) if m["status"] == "done"]
        Q = kpi.strokes(S)
        return page("dna.html", p=p, D=D, Q=Q, G=kpi.shape(Q), Y=kpi.play(S, maps(M)), need=kpi.MIN_SHOTS, W=W, K=K, moves=moves, trained=len(log), matches=M)

    @app.get("/players/{pid}/plan")
    def plan_page(pid: str):
        p, C, D, plan, log = whole(pid)
        return page("plan.html", p=p, D=D, plan=plan, W=W, K=K, st=training.state(log), recent=log[-8:][::-1])

    @app.post("/players/{pid}/avail")
    def avail(pid: str, train_days: int = Form(2), minutes: str = Form("30"), people: str = Form("1"), court: str = Form("1")):
        p = k.person(pid)
        try:
            q = Profile(**(p["profile"] | dict(train_days=train_days, minutes=minutes, people=people, court=court == "1"))).model_dump()
        except ValueError:
            raise HTTPException(422, "راجع اختياراتك")
        db.update_player(me(), pid, q)
        return RedirectResponse(f"/players/{pid}/plan", 303)

    @app.post("/players/{pid}/log")
    def log_drill(pid: str, drill: str = Form(...), feel: str = Form(...)):
        k.person(pid)
        if not (K.index().get(drill) or {}).get("steps") or feel not in training.FEELS:
            raise HTTPException(422, "تمرين غير معروف")
        db.log_drill(me(), pid, drill, feel)
        return RedirectResponse(f"/players/{pid}/plan", 303)

    @app.get("/players/{pid}/coach")
    def coach_page(pid: str, error: str = ""):
        p, C, D, plan, log = whole(pid)
        _, ids = history.brief(p["profile"], C, D, plan, log, [], i18n.day)
        turns = [dict(x, parts=history.paint(x["content"], ids)) if x["role"] == "assistant" else x for x in db.chat(me(), pid)]
        ask = [t("وش أهم شيء أشتغل عليه؟", "What should I work on first?")]
        if D["weak"] or D["early"]:
            ask.append(t("ليه يصير معي هالغلط؟", "Why does this keep happening to me?"))
        if len([c for c in C if c["status"] == "done"]) >= 2:
            ask.append(t("وش تغير بين آخر مقاطعي؟", "What changed between my last clips?"))
        ask.append(t("عندي ربع ساعة، وش أتمرن؟", "I have 15 minutes. What should I practise?"))
        return page("coach.html", p=p, turns=turns, ask=ask, on=available(), most=chat.MAX_ASK, n=D["clips"])

    talking: set[str] = set()

    @app.post("/players/{pid}/coach")
    def coach_ask(pid: str, q: str = Form(..., max_length=chat.MAX_ASK)):
        p, C, D, plan, log = whole(pid)
        q = q.strip()
        if not q:
            raise HTTPException(422, "اكتب سؤالك")
        if not available():
            raise HTTPException(409, "الكوتش يحتاج مفتاح Claude.")
        day = db.spent(time.time() - 86400, me(), "coach_chat")["usd"]
        left = min(config.CHAT_USD - day, month_left(db))
        if left <= 0:
            raise HTTPException(429, "خلصت أسئلتك لليوم. نكمل بكرة.")
        with guard:
            if pid in talking:
                raise HTTPException(409, "لحظة، باقي أجاوب على سؤالك الأول.")
            talking.add(pid)
        b, began, ok = Budget(left), time.time(), False
        try:
            data, ids = history.brief(p["profile"], C, D, plan, log, db.matches(me(), pid), i18n.day)
            past = [dict(role=x["role"], content=x["content"]) for x in db.chat(me(), pid, 12)]
            asked = [x["content"] for x in past if x["role"] == "user"]
            notes, ref, _ = library.packet(k.state.lib, q, p["profile"], library_pages.weak_of(D), asked)
            a = history.pin(history.reply(k.state.chat(b), data, [*(dict(x, content=history.pin_off(x["content"])) for x in past), dict(role="user", content=q)], LANG.get(), notes), ref)
            ok = True
        except OverBudget:
            raise HTTPException(429, "خلصت أسئلتك لليوم. نكمل بكرة.")
        except (CoachError, ValueError) as e:
            raise HTTPException(502 if isinstance(e, CoachError) else 400, str(e))
        finally:
            talking.discard(pid)
            db.add_usage(me(), "coach_chat", pid, config.CLAUDE_MODEL, b.tokens_in, b.tokens_out, b.spent, time.time() - began, ok)
        if not db.player(me(), pid):
            raise HTTPException(404, "اللاعب غير موجود")
        db.add_chat(me(), pid, ("user", q), ("assistant", a))
        return {"parts": history.paint(a, ids), "odd": history.unknown_numbers(a, data + notes, " ".join([q, *asked]))}

    @app.post("/players/{pid}/coach/clear")
    def coach_clear(pid: str):
        k.person(pid)
        db.clear_chat(me(), pid)
        return RedirectResponse(f"/players/{pid}/coach", 303)

