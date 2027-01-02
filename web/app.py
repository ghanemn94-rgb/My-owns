"""تطبيق الويب. التشغيل: padel serve"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from hashlib import sha256
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

import cv2
from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from padel import benchmark, clips, config, ingest, mp4part
from padel.coach import chat, level
from padel.coach.claude import Budget, Claude, CoachError, OverBudget, available
from padel.coach.progress import before_after, closer
from padel.coach.schema import BETTERS, CAUSES
from padel.court import EDGES, LINES, POINT_LABELS, POINTS, Court, fit
from padel.db import DB
from padel.library.decide import Rules
from padel.library.store import Store
from padel.metrics import METRICS
from padel.profile import MATCH_QUESTIONS, PLAYER_QUESTIONS, MatchContext, Profile
from padel.report import render
from padel.shots import LABELS
from padel.storage import MatchFiles
from padel.findcourt import apart
from padel.view import COURT_SURE, GRADES, MIN_MATCH_S, auto_conf, check_court, grade

from . import accounts, auth, clip_pages, engine_pages, i18n, library_pages, voice_pages, md
from .clip_pages import GONE
from .jobs import MAX_BYTES, Worker, check_space, room, drive_id

HERE = Path(__file__).parent
COOKIE = "padel"
WHO: ContextVar[str] = ContextVar("who", default=config.DEFAULT_OWNER)      # صاحب الطلب: من جلسته، أو المالك الوحيد
log = logging.getLogger("padel")
DOUBT = ("الخطوط ما طابقت خطوط الملعب في الصورة. تأكد إن الخط البعيد على الأرض ورا الشبكة، مو على الشريط الأبيض فوقها. "
         "عدّل النقاط، أو كمّل ونكتب أرقام التمركز تقريبية.")
HANDLES = ["far_left", "far_right", "near_service_right", "near_service_left"]
CROSS = ["far_service_mid", "net_right", "near_service_mid", "net_left"]       # كلها تبان حتى لو الصورة بالطول
KIND_CHOICES = {k: v for k, v in LABELS.items() if k != "overhead"} | {"not_a_shot": "مو ضربة"}
OUTCOMES = {"winner": {"us": "إحنا", "them": "هم", "unknown": "ما أدري"},
            "ended_by": {"me": "أنا", "partner": "شريكي", "opponent": "الخصم", "unknown": "ما أدري"},
            "how": {"winner": "ضربة حاسمة", "unforced_error": "خطأ مباشر", "forced_error": "خطأ من ضغط", "unknown": "ما أدري"}}


class Tap(BaseModel):
    t: float = Field(ge=0)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    ask: float | None = None    # السؤال اللي يجاوبه (وقت النقطة)


def handles(court: Court, w: int, h: int) -> dict[str, list[float]]:
    """النقاط اللي يسحبها اللاعب. لو طرف خط الإرسال القريب بعيد برا الصورة، نقربه للصورة تنعوج كل الخطوط، فنختار نقاط تبان كلها."""
    at = lambda names: {k: court.to_px([POINTS[k]])[0].tolist() for k in names}
    fits = lambda p: all(-0.25 * w <= x <= 1.25 * w and 0.01 * h <= y <= 0.99 * h for x, y in p.values())
    p, q = at(HANDLES), at(CROSS)
    return q if not fits(p) and fits(q) else p


class Setup(BaseModel):
    court_points: dict[str, tuple[float, float]] = {}
    no_court: bool = False
    court_ok: bool = False      # اللاعب قارن الخطوط بنفسه
    sure: bool = False          # نبهناه إن الخطوط ما طابقت، واختار يكمل
    more: bool = False          # بيجاوب باقي الأسئلة قبل ما نعيد التحليل
    tap: Tap


class CourtOnly(BaseModel):
    court_points: dict[str, tuple[float, float]] = {}
    no_court: bool = False
    court_ok: bool = False
    sure: bool = False


class Fix(BaseModel):
    event_id: str = Field(pattern=r"^[rs]\w{1,20}$")
    field: str
    old: str = Field(max_length=30)
    new: str = Field(max_length=30)


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class Ask(BaseModel):
    turns: list[Turn] = Field(min_length=1, max_length=chat.MAX_TURNS + 1)


PIECE, HEAD = 1 << 20, 256 << 10        # قطعة صغيرة: لو ضاعت ما نخسر إلا هي
INBOX_MIN = 500_000_000       # مباراة، مو أي مقطع صغير في المجلد
TRACE = ("hidden", "shown", "left", "crash", "read", "dim", "start", "back", "stall", "net", "offline", "server", "speed", "nolock")


NO_TABS = {"login.html", "account_in.html", "reset.html", "upload.html", "clip_upload.html", "setup.html", "clip_setup.html"}


def create_app(worker_args: dict | None = None, start_worker: bool = True, with_accounts: bool | None = None) -> FastAPI:
    many_users = config.ACCOUNTS if with_accounts is None else with_accounts
    db, me = DB(), WHO.get
    lib = Store(db)
    lib.sync()
    worker = Worker(db, **(worker_args or {}))
    code = os.environ.get("PADEL_PASSCODE", "")
    key_file = db.path.parent / "secret.key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))
        key_file.chmod(0o600)
    token = hmac.new(key_file.read_text().encode(), code.encode(), hashlib.sha256).hexdigest()

    @asynccontextmanager
    async def life(_: FastAPI):
        if start_worker:
            worker.start()
        yield
        worker.stop()

    app = FastAPI(lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.db, app.state.worker, app.state.chat, app.state.lib = db, worker, Claude, lib
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    env = render.env([HERE / "templates"])
    env.filters["day"] = i18n.day
    env.globals.update(METRICS=METRICS, GRADES=GRADES, LABELS=LABELS, ai=available, t=i18n.t, num=i18n.num, both=i18n.both, lang=i18n.LANG.get, LANGS=i18n.LANGS, official=level.official, many_users=many_users)

    def tabs(name: str, ctx: dict) -> dict | None:
        """شريط التنقل تحت. ما يطلع قبل أول لاعب، ولا في الدخول والرفع والتحديد: هناك خطوة وحدة لازم تكمل."""
        if name in NO_TABS:
            return None
        pid = (ctx.get("p") or {}).get("id") or (ctx.get("m") or {}).get("player_id")
        if not pid and (P := db.players(me())):
            pid = P[0]["id"] if len(P) == 1 else next((m["player_id"] for m in db.matches(me(), kind="all")), P[0]["id"])
        return dict(pid=pid, on=name.removesuffix(".html")) if pid else None

    def page(name: str, status: int = 200, **ctx) -> HTMLResponse:
        return HTMLResponse(env.get_template(name).render(base="/static", tabs=tabs(name, ctx), **ctx), status)

    @app.middleware("http")
    async def guard(req: Request, nxt):
        o = req.headers.get("origin")
        if req.method not in ("GET", "HEAD") and o and urlparse(o).netloc != req.headers.get("host"):
            return Response("مصدر الطلب غير مسموح", 403)
        u = None
        if many_users:
            u = await run_in_threadpool(db.session_user, auth.token_hash(req.cookies.get(auth.COOKIE, "")))
            WHO.set(u["id"] if u else "nobody")
            if not u and not req.url.path.startswith(("/static/", "/login", "/signup", "/lang", "/privacy", "/forgot", "/reset")):
                return RedirectResponse("/login", 303)
        req.state.user = u
        want = req.cookies.get("lang") or (u or {}).get("lang")
        i18n.LANG.set(want if want in i18n.LANGS else "ar")
        if not many_users and code and not req.url.path.startswith(("/static/", "/login", "/lang")) and not hmac.compare_digest(req.cookies.get(COOKIE, ""), token):
            return RedirectResponse("/login", 303)
        r = await nxt(req)
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Referrer-Policy"] = "same-origin"
        if not req.url.path.startswith("/static/"):
            r.headers.setdefault("Cache-Control", "private, no-store" if "text/html" in r.headers.get("content-type", "") else "private")
        r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
        return r


    def need(mid: str) -> tuple[dict, MatchFiles]:
        m = db.match(me(), mid)
        if not m:
            raise HTTPException(404, "المباراة غير موجودة")
        return m, MatchFiles(me(), mid, db.path.parent)

    def full(mid: str) -> tuple[dict, MatchFiles]:
        """مباراة كاملة، مو مقطع ضربة."""
        m, f = need(mid)
        if m["context"].get("kind") == "clip":
            raise HTTPException(404, "هذا مقطع ضربة، مو مباراة")
        return m, f

    def person(pid: str) -> dict:
        p = db.player(me(), pid)
        if not p:
            raise HTTPException(404, "اللاعب غير موجود")
        return p

    @app.exception_handler(HTTPException)
    async def http_err(req: Request, e: HTTPException):
        if "text/html" in req.headers.get("accept", ""):
            return page("message.html", e.status_code, title=i18n.t("ما ضبطت", "That did not work"), text=i18n.t(str(e.detail)))
        return JSONResponse({"error": i18n.t(str(e.detail))}, e.status_code)

    if many_users:
        accounts.add(app, db, page, code)
    else:
        @app.get("/login")
        def login():
            return page("login.html", error="")

        @app.post("/login")
        def do_login(passcode: str = Form("")):
            if not code or not hmac.compare_digest(passcode.encode(), code.encode()):
                return page("login.html", 401, error=i18n.t("الرمز غلط"))
            r = RedirectResponse("/", 303)
            r.set_cookie(COOKIE, token, httponly=True, samesite="lax", max_age=90 * 86400)
            return r

    @app.get("/")
    def home():
        ps = db.players(me())
        return page("home.html", players=ps, matches=db.matches(me(), kind="all")[:40], names={p["id"]: p["profile"]["name"] for p in ps})

    @app.get("/guide")
    def guide():
        return page("message.html", title=i18n.t("دليل التصوير", "Filming guide"), html=md.render((HERE.parent / "docs" / f"filming-guide.{i18n.LANG.get()}.md").read_text(encoding="utf-8")), text="")

    # اللاعب
    def read_form(form, questions: list[dict]) -> dict:
        d: dict = {}
        for q in questions:
            v = form.getlist(q["key"]) if q["type"] == "multi" else (form.get(q["key"]) or "").strip()
            if v in ("", []):
                continue
            d[q["key"]] = (v == "1") if q["type"] == "bool" else v
        return d

    def bad(e: ValidationError, questions: list[dict]) -> str:
        names = {q["key"]: q["label"] for q in questions}
        return i18n.t("راجع: ", "Check: ") + i18n.t("، ", ", ").join(dict.fromkeys(i18n.t(names.get(str(x["loc"][0]), "البيانات")) for x in e.errors()))

    @app.get("/players/new")
    def player_new():
        return page("player.html", qs=PLAYER_QUESTIONS, v={}, pid=None, error="")

    @app.get("/players/{pid}")
    def player_edit(pid: str):
        return page("player.html", qs=PLAYER_QUESTIONS, v=person(pid)["profile"], pid=pid, error="")

    @app.post("/players/{pid}")
    async def player_save(pid: str, req: Request):
        form = await req.form()
        d = read_form(form, PLAYER_QUESTIONS)
        try:
            p = Profile(**d).model_dump()
            if p["age"] is not None and p["age"] < 13 and form.get("guardian") != "1":
                return page("player.html", 422, qs=PLAYER_QUESTIONS, v=d, pid=None if pid == "new" else pid, child=True, error=i18n.t("اللاعب أصغر من 13 سنة، فلازم موافقة ولي أمره.", "This player is under 13, so a parent or guardian has to agree."))
        except ValidationError as e:
            return page("player.html", 422, qs=PLAYER_QUESTIONS, v=d, pid=None if pid == "new" else pid, error=bad(e, PLAYER_QUESTIONS))
        new = pid == "new"
        if new:
            pid = db.add_player(me(), p)
        else:
            person(pid)
            db.update_player(me(), pid, p)
        if p["age"] is not None and p["age"] < 13:
            db.add_consent(me(), "guardian", True, pid)
        if new:
            return RedirectResponse(f"/new?player={pid}", 303)
        return RedirectResponse("/", 303)

    @app.post("/players/{pid}/delete")
    def player_delete(pid: str):
        if not db.delete_player(me(), pid):
            raise HTTPException(404, "اللاعب غير موجود")
        return RedirectResponse("/", 303)

    def _pairs(ms: list[dict], side: str) -> list[dict]:
        if len(ms) < 2:
            return []
        fa, fb = (MatchFiles(me(), m["id"], db.path.parent) for m in ms[-2:])
        A, B, r = fa.read_json("analysis.json"), fb.read_json("analysis.json"), fa.read_json("report.json")
        if not (A and B and r) or A["side"] != B["side"]:       # جهتين مختلفتين ما تنقارن
            return []
        return before_after(A, fa.read_json("reviews_final.json"), r["text"]["priorities"], B, fb.read_json("reviews_final.json"), side)

    @app.get("/players/{pid}/progress")
    def progress(pid: str):
        p = person(pid)
        ms = [m for m in reversed(db.matches(me(), pid)) if m["status"] == "done"]
        show = [k for k, v in METRICS.items() if v[2] in ("up", "down", "pro")]
        series = {k: [(m["created_at"], m["summary"]["metrics"][k]) for m in ms if k in m["summary"].get("metrics", {})] for k in show}
        checks = []
        for a, b in zip(ms, ms[1:]):
            for k in a["summary"].get("gaps", []):
                x, y = a["summary"]["metrics"].get(k), b["summary"]["metrics"].get(k)
                if x is not None and y is not None and b is ms[-1]:
                    ref = benchmark.pro()["sides"][p["profile"]["side"]]["metrics"][k]["value"]
                    clear = abs(x - y) > max(m["summary"].get("margins", {}).get(k, 0.0) for m in (a, b))
                    checks.append(dict(key=k, a=x, b=y, clear=clear, better=clear and closer(x, y, ref)))
        return page("progress.html", p=p, ms=ms, series={k: v for k, v in series.items() if len(v) >= 2}, checks=checks, pairs=_pairs(ms, p["profile"]["side"]))

    # مباراة جديدة ورفعها
    @app.get("/new")
    def match_new(player: str):
        return page("new.html", p=person(player), qs=MATCH_QUESTIONS, v={"kind": "friendly", "side": person(player)["profile"]["side"], "watch_type": "none"}, error="")

    @app.post("/new")
    async def match_create(req: Request, player: str):
        p = person(player)
        form = await req.form()
        d = read_form(form, MATCH_QUESTIONS) | {"consent": form.get("consent") == "1", "lang": i18n.LANG.get()}
        err = ""
        try:
            c = MatchContext(**d)
            if not c.consent:
                err = i18n.t("لازم تأكد موافقة اللاعبين الباقين على التصوير والتحليل.")
        except ValidationError as e:
            err = bad(e, MATCH_QUESTIONS)
        if err:
            return page("new.html", 422, p=p, qs=MATCH_QUESTIONS, v=d, error=err)
        mid = db.add_match(me(), player, c.model_dump())
        MatchFiles(me(), mid, db.path.parent).ensure()
        return RedirectResponse(f"/m/{mid}", 303)

    def sending(mid: str) -> tuple[dict, MatchFiles]:
        m, f = need(mid)
        if m["status"] not in ("uploading", "failed"):
            raise HTTPException(409, "الفيديو مرفوع من قبل")
        return m, f

    def state(f: MatchFiles) -> dict | None:
        """الرفع الناقص: part.json فيه وش المطلوب، وgot.part بايت لكل قطعة وصلت."""
        P = f.read_json("part.json")
        return P if P and P.get("n") and f.has("upload.part") and f.has("got.part") and f.path("got.part").stat().st_size == P["n"] else None

    def older(f: MatchFiles) -> int:
        """رفع ناقص من النسخة القديمة: بايتات ورا بعض من أول الملف."""
        P, q = f.read_json("part.json") or {}, f.path("upload.part")
        return q.stat().st_size if q.exists() and not P.get("ranges") else 0

    def plan(f: MatchFiles, size: int, R: list, cut: list | None, sig: str, fresh: bool = False):
        """يرد القطع الناقصة. نفس الملف ونفس الاختيار يكمل من مكانه، مهما كان ترتيب اللي وصل."""
        total, old = sum(b - a for a, b in R), state(f)
        same = bool(old) and (old["size"], old["ranges"], old["sig"]) == (size, [list(r) for r in R], sig)
        q = f.path("upload.part")
        had = 0
        if not old and cut is None and HEAD <= older(f) <= size:
            with open(q, "rb") as w:
                if sha256(w.read(HEAD)).hexdigest() == sig:
                    had = older(f) // PIECE
        if old and not same and not fresh and old["cut"] is None and cut is None and any(f.path("got.part").read_bytes()):
            return JSONResponse({"error": i18n.t("هذا مو نفس الملف اللي بديت فيه."), "other": True}, 409)
        left = total - had * PIECE if not same else total - sum(f.path("got.part").read_bytes()) * PIECE
        try:
            check_space(f.dir, max(left, 0))
        except ingest.BadVideo as e:
            return JSONResponse({"error": i18n.t(str(e)), "need": total, "most": max(0, room(f.dir))}, 413)
        if not same:
            n = -(-total // PIECE)
            if not had:
                q.unlink(missing_ok=True)
            with open(q, "ab") as w:        # الملف بطوله الأصلي، والفاضي منه ما ياخذ مساحة
                w.truncate(size)
            if cut is not None:
                at, idx = f.read_json("index.json")["at"], f.path("index.part").read_bytes()
                with open(q, "r+b") as w:
                    for x, b in [(at, idx), *mp4part.frame(size, at, len(idx))]:
                        w.seek(x)
                        w.write(b)
            f.path("got.part").write_bytes(b"\1" * had + b"\0" * (n - had))
            f.write_json("part.json", dict(size=size, ranges=R, cut=cut, sig=sig, n=n))
        got = f.path("got.part").read_bytes()
        return {"ranges": R, "total": total, "cut": cut, "piece": PIECE, "todo": [i for i, g in enumerate(got) if not g]}

    @app.post("/m/{mid}/trace", status_code=204)
    def trace(mid: str, e: str, n: float = 0):
        """وش صار لصفحة الرفع في الجوال. للسجل بس."""
        need(mid)
        if e in TRACE:
            log.warning("صفحة الرفع: %s %g", e, n)
        return Response(status_code=204)

    @app.post("/m/{mid}/begin")
    async def begin(mid: str, req: Request, size: int, fresh: bool = False):
        """الملف كامل. يوصلنا أوله عشان نعرف إنه نفس الملف لو كمل بعدين."""
        _, f = sending(mid)
        head = await req.body()
        if size < 1 or len(head) != min(size, HEAD):
            raise HTTPException(422, "حجم غير متوقع")
        return await run_in_threadpool(plan, f, size, [[0, size]], None, sha256(head).hexdigest(), fresh)

    @app.post("/m/{mid}/index")
    async def index(mid: str, req: Request, size: int, at: int):
        """فهرس الفيديو من الجوال، ومنه نعرف طوله ونقدر ناخذ جزء منه. at: مكان الفهرس في الملف."""
        _, f = sending(mid)
        b = await req.body()
        if len(b) > 96 << 20 or not 0 <= at <= size - len(b):
            raise HTTPException(413, "حجم غير متوقع")
        try:
            T = await run_in_threadpool(mp4part.tracks, b)
            mp4part.frame(size, at, len(b))
        except mp4part.NoIndex:
            raise HTTPException(422, "ما نقدر ناخذ جزء من هذا الملف. ارفعه كامل.")
        f.path("index.part").write_bytes(b)
        f.write_json("index.json", dict(size=size, at=at))
        P = state(f)
        out = {"seconds": round(mp4part.seconds(T), 1)}
        if P and P["size"] == size:        # بدأ قبل: نوريه اختياره ووين وصل
            out |= dict(saved=round(100 * sum(f.path("got.part").read_bytes()) / P["n"]), cut=P["cut"])
        elif 0 < older(f) <= size:
            out |= dict(saved=round(100 * older(f) / size), cut=None)
        return out

    @app.post("/m/{mid}/part")
    def part(mid: str, start: float, length: float):
        """نحدد البايتات اللي نحتاجها للجزء. نفس الاختيار مرة ثانية يكمل من مكانه."""
        _, f = sending(mid)
        I = f.read_json("index.json")
        if not I or not f.has("index.part"):
            raise HTTPException(409, "اختر الفيديو من جديد")
        idx = f.path("index.part").read_bytes()
        T = mp4part.tracks(idx)
        end = mp4part.seconds(T)
        a = min(max(0.0, start), max(0.0, end - 10))
        cut = [round(a, 2), round(min(end, a + max(10.0, length)), 2)]
        try:
            R = mp4part.need(T, *cut, I["size"])
        except (mp4part.NoIndex, ValueError):
            raise HTTPException(422, "ما نقدر ناخذ جزء من هذا الملف. ارفعه كامل.")
        return plan(f, I["size"], R, cut, sha256(idx).hexdigest())

    @app.put("/m/{mid}/piece")
    async def piece(mid: str, req: Request, i: int):
        """قطعة رقم i من الأجزاء المطلوبة ورا بعض. توصل بأي ترتيب، وتكرارها ما يضر."""
        try:
            data = await req.body()     # نقراها قبل أي رفض، وإلا الجوال يشوفه انقطاع
        except ClientDisconnect:
            log.warning("صفحة الرفع: القطعة %d انقطعت قبل ما تكمل", i)
            return Response(status_code=400)
        m, f = need(mid)
        if m["status"] not in ("uploading", "failed"):      # قطعة متأخرة بعد ما اكتمل الملف
            return {"done": True}
        P = state(f)
        if not P:
            return JSONResponse({"again": True}, 409)
        total = sum(b - a for a, b in P["ranges"])
        if not 0 <= i < P["n"] or len(data) != min(PIECE, total - i * PIECE):
            raise HTTPException(413, "حجم غير متوقع")
        # من هنا لآخره بدون await، فما تدخل قطعتين على بعض
        with open(f.path("upload.part"), "r+b") as w:
            s, left, pos = 0, data, i * PIECE
            for a, b in P["ranges"]:
                n = b - a
                if left and pos < s + n:
                    k = min(len(left), s + n - pos)
                    w.seek(a + pos - s)
                    w.write(left[:k])
                    left, pos = left[k:], pos + k
                s += n
        with open(f.path("got.part"), "r+b") as w:
            w.seek(i)
            w.write(b"\1")
            w.seek(0)
            done = b"\0" not in w.read()
        if done:
            arrived(mid, f, f.path("upload.part"))
        return {"done": done}

    def arrived(mid: str, f: MatchFiles, q: Path) -> None:
        q.replace(f.path("original"))
        for n in ("index.part", "index.json", "got.part", "upload.part"):
            f.path(n).unlink(missing_ok=True)
        db.queue(me(), mid, "prepare")
        worker.wake()

    # فيديو وصل الجهاز من برا الصفحة: AirDrop أو Tailscale أو iCloud. للجهاز الخاص فقط، بدون حسابات
    def inbox() -> dict[str, Path]:
        out = {}
        for d in config.INBOX if not many_users else ():
            try:
                for p in d.iterdir():
                    st = p.stat()
                    if p.suffix.lower() in (".mov", ".mp4", ".m4v") and p.is_file() and not p.is_symlink() and st.st_size >= INBOX_MIN and 5 < time.time() - max(st.st_ctime, st.st_mtime) < 3 * 86400:
                        out[sha256(f"{p}/{st.st_size}".encode()).hexdigest()[:16]] = p
            except OSError:
                continue
        return out

    @app.get("/m/{mid}/inbox")
    def inbox_list(mid: str):
        sending(mid)
        return [dict(id=k, name=p.name, gb=round(p.stat().st_size / 1e9, 2)) for k, p in sorted(inbox().items(), key=lambda x: -x[1].stat().st_ctime)[:5]]

    @app.post("/m/{mid}/inbox")
    def inbox_take(mid: str, file: str = Form("")):
        """ناخذ نسخة، والأصل يبقى مكانه."""
        _, f = sending(mid)
        p = inbox().get(file)
        if not p:
            raise HTTPException(404, "ما لقينا الفيديو. حدّث الصفحة.")
        try:
            check_space(f.dir, p.stat().st_size)
        except ingest.BadVideo as e:
            raise HTTPException(413, i18n.t(str(e)))
        q = f.path("inbox.part")
        q.unlink(missing_ok=True)
        if sys.platform != "darwin" or subprocess.run(["cp", "-c", str(p), str(q)], capture_output=True).returncode:       # على الماك نسخة فورية ما تاخذ مساحة
            shutil.copyfile(p, q)
        if q.stat().st_size != p.stat().st_size:
            q.unlink()
            raise HTTPException(409, "الفيديو لسا يوصل. جرب بعد دقيقة.")
        f.path("part.json").unlink(missing_ok=True)
        arrived(mid, f, q)
        return RedirectResponse(f"/m/{mid}", 303)

    @app.post("/m/{mid}/drive")
    def drive(mid: str, url: str = Form("")):
        m, f = need(mid)
        if m["status"] not in ("uploading", "failed"):
            raise HTTPException(409, "الفيديو مرفوع من قبل")
        if not drive_id(url):
            raise HTTPException(422, "الصق رابط ملف من Google Drive، والمشاركة على (أي شخص معه الرابط).")
        f.ensure().write_json("drive.json", {"url": url.strip()})
        db.queue(me(), mid, "prepare")
        worker.wake()
        return RedirectResponse(f"/m/{mid}", 303)

    @app.post("/m/{mid}/restart")
    def restart(mid: str):
        """يمسح الرفع الناقص ويبدأ فيديو جديد."""
        m, f = need(mid)
        if m["status"] not in ("uploading", "failed", "setup"):
            raise HTTPException(409, "المباراة تحت التحليل")
        f.delete_all()
        f.ensure()
        db.update_match(me(), mid, status="uploading", stage="", progress=0.0, error="", setup={})
        return RedirectResponse(f"/m/{mid}", 303)

    # صفحة المباراة حسب حالتها
    def open_asks(m: dict, r: dict | None, taps: list[dict] | None = None) -> list[dict]:
        """الأسئلة اللي ما جاوبها للحين."""
        taps = (m["setup"].get("taps") or []) if taps is None else taps
        return [a for a in (r or {}).get("ask") or [] if not any(t.get("ask") == a["t"] or abs(t["t"] - a["t"]) <= 1.0 for t in taps)]

    @app.get("/m/{mid}")
    def match_page(mid: str):
        m, f = need(mid)
        if m["context"].get("kind") == "clip":
            return RedirectResponse(f"/c/{mid}", 303)
        p = person(m["player_id"])
        if m["status"] == "uploading":
            return page("upload.html", m=m, p=p, inbox=bool(config.INBOX) and not many_users)
        if m["status"] == "setup":
            return RedirectResponse(f"/m/{mid}/setup", 303)
        if m["status"] == "done" and (r := f.read_json("report.json")):
            gone = not f.has("video.mp4")
            r["ask"] = [] if gone else open_asks(m, r)
            if gone:        # انحذف بعد المدة: التقرير يبقى بدون أزرار "شوفها"
                r |= dict(clips=[], spans={})
            return HTMLResponse(render.html(r, base="/static", media=f"/m/{mid}", e=env, m=m, tabs=tabs("report.html", dict(m=m)), gone=gone, short=f.has("play.mp4") and not gone, can_fix=f.has("reviews_final.json") and not gone, ai_on=available() and not gone, talk=None if gone else worker.talk_state(me(), mid), chat=chat.pack(r) if available() else None))
        return page("wait.html", m=m, p=p, has_video=f.has("video.mp4"))

    @app.get("/m/{mid}/status")
    def status(mid: str):
        m, _ = need(mid)
        return {k: m[k] for k in ("status", "stage", "progress", "error")} | {"say": i18n.t("بالطابور") if m["status"] == "queued" else i18n.t(m["stage"])}

    @app.get("/m/{mid}/frame")
    def frame(mid: str, t: float):
        _, f = need(mid)
        im = ingest.frame_at(f.path("video.mp4"), max(0.0, t)) if f.has("video.mp4") else None
        if im is None:
            raise HTTPException(404, "ما فيه لقطة في هذا الوقت")
        if im.shape[1] > 1600:
            im = cv2.resize(im, None, fx=1600 / im.shape[1], fy=1600 / im.shape[1], interpolation=cv2.INTER_AREA)
        return Response(cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes(), media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    @app.get("/m/{mid}/setup")
    def setup_page(mid: str, t: float | None = None):
        m, f = full(mid)
        v = f.read_json("view.json")
        if not v:
            return RedirectResponse(f"/m/{mid}", 303)
        data, state, known = court_data(m, v, t)
        w, h = v["size"]
        g = grade(v["duration"], v["fixed"], known, (w, h)) if known or not v["fixed"] or v["duration"] < MIN_MATCH_S else None
        left = open_asks(m, f.read_json("report.json")) if t is not None else []
        data |= dict(ask=t if any(a["t"] == t for a in left) else None)
        return page("setup.html", m=m, v=v, data=data, state=state, grade=g, left=len(left) if data["ask"] is not None else 0)

    def court_data(m: dict, v: dict, t: float | None = None) -> tuple[dict, str, Court | None]:
        """كل اللي تحتاجه صفحة الخطوط: (بياناتها، حالة الاقتراح، الملعب إذا عرفناه)."""
        w, h = v["size"]
        old, auto, conf = m["setup"].get("court_points") or {}, Court.from_dict(v["court"]) if v["court"] else None, auto_conf(v)
        if old and m["setup"].get("no_court") and auto:       # قال الملعب مو واضح، فنقطه القديمة مو تأكيد. نرجع لاقتراحنا
            old = {}
        if old:
            pts, state = old, "mine"
        elif auto and conf >= 0.1:
            pts, state = handles(auto, w, h), "sure" if conf >= COURT_SURE else "guess"
        else:
            pts, state = dict(zip(HANDLES, [[0.3 * w, 0.3 * h], [0.7 * w, 0.3 * h], [0.88 * w, 0.75 * h], [0.12 * w, 0.75 * h]])), "none"
        # العدسة الواسعة تقص أطراف خط الإرسال القريب، فنترك حول الصورة مكان للنقاط اللي برا
        bend = (m["setup"].get("court_bend") or 0.0) if old else auto.k1 if state != "none" else 0.0
        out = max([0.0] + [max(-p[0], p[0] - w) / w for p in pts.values()])
        pad = round(min(max(0.05, out + 0.04), 0.3), 3)
        pts = {k: [min(max(p[0], (0.01 - pad) * w), (0.99 + pad) * w), min(max(p[1], 0.01 * h), 0.99 * h)] for k, p in pts.items()}
        data = dict(id=m["id"], size=[w, h], duration=v["duration"], t=t if t is not None else v.get("pick_time", v["duration"] / 2), points=pts, labels=i18n.lang.deep(POINT_LABELS), model=POINTS, lines=LINES, edges=EDGES,
                    pad=pad, bend=bend, ok=bool(m["setup"].get("court_ok")), fixed=v["fixed"], auto=state == "sure" and v.get("court_by") == "ai", again=bool(m["setup"]), no_court=bool(m["setup"].get("no_court")) or not v["fixed"])
        known = fit(old, (w, h), bend) if len(old) >= 4 else auto if state == "sure" else None
        return data, state, known

    def keep_fix(mid: str, v: dict, court: Court, pts: dict, bend: float) -> None:
        """نحفظ تصحيح الخطوط عشان نحسّن النموذج. إذا وافق على اقتراحنا الواثق كما هو، ما فيه تصحيح."""
        auto = Court.from_dict(v["court"]) if v.get("court") and auto_conf(v) > 0 else None
        off = round(apart(court, auto), 3) if auto else None
        if auto and auto_conf(v) >= COURT_SURE and off < 0.1:
            return
        db.add_court_fix(me(), mid, "ai" if v.get("court_by") == "ai" else "lines", v["court"] if auto else None, float(v.get("court_conf") or 0), pts, bend, tuple(v["size"]), off)

    @app.get("/c/{cid}/court")
    def clip_court(cid: str):
        m, f = need(cid)
        v = f.read_json("view.json")
        if m["context"].get("kind") != "clip" or not v or "court_by" not in v or not f.has("video.mp4"):
            return RedirectResponse(f"/c/{cid}", 303)
        data, state, _ = court_data(m, v)
        return page("setup.html", m=m, v=v | dict(notes=[]), data=data | dict(only=True, auto=False, ask=None), state=state, grade=None, left=0)

    @app.post("/c/{cid}/court")
    def clip_court_save(cid: str, s: CourtOnly):
        m, f = need(cid)
        v = f.read_json("view.json")
        if m["context"].get("kind") != "clip" or m["status"] not in ("setup", "done", "failed") or not v or "court_by" not in v:
            raise HTTPException(409, "المقطع مو جاهز لهالخطوة")
        su = {k: x for k, x in m["setup"].items() if k not in ("court_points", "court_bend")}
        if not s.no_court:
            pts, bend = {k: list(p) for k, p in s.court_points.items()}, float((v.get("court") or {}).get("k1") or 0.0)
            try:
                court = fit(s.court_points, tuple(v["size"]), bend)
            except ValueError as e:
                raise HTTPException(422, str(e))
            if not s.court_ok:
                raise HTTPException(422, "قارن الخطوط بخطوط الملعب، وعلّم إنك تأكدت.")
            conf = check_court(f.path("court.jpg"), court, v)
            if conf is not None and conf < COURT_SURE and not s.sure:
                return JSONResponse(dict(doubt=True, error=i18n.t(DOUBT)), 422)
            keep_fix(cid, v, court, pts, bend)
            su |= dict(court_points=pts, court_bend=bend)
        db.update_match(me(), cid, setup=su)
        return {"next": f"/c/{cid}?edit=1"}

    @app.post("/m/{mid}/setup")
    def setup_save(mid: str, s: Setup):
        m, f = full(mid)
        if m["status"] in ("uploading", "running", "queued") or not f.has("view.json"):
            raise HTTPException(409, "الفيديو مو جاهز")
        if m["status"] == "done" and not f.has("video.mp4"):
            raise HTTPException(409, GONE)
        v = f.read_json("view.json")
        pts, was = {k: list(p) for k, p in s.court_points.items()}, m["setup"]
        same = bool(was) and bool(was.get("no_court")) == s.no_court and (s.no_court or was.get("court_points") == pts)
        pts = was.get("court_points") or {} if same else pts
        conf = was.get("court_conf") if same else None
        bend = was.get("court_bend") or 0.0 if was.get("court_points") else float(v["court"].get("k1") or 0.0) if auto_conf(v) >= 0.1 else 0.0      # نفس اللي انرسم له
        exact = was.get("court_exact") if same else None
        if not s.no_court:
            try:
                court = fit(s.court_points, tuple(v["size"]), bend)
            except ValueError as e:
                raise HTTPException(422, str(e))
            if not same and v.get("court_by") == "ai" and auto_conf(v) >= COURT_SURE:
                auto = Court.from_dict(v["court"])
                mine = handles(auto, *v["size"])
                if mine.keys() == pts.keys() and all(abs(a - b) < 1 for k in pts for a, b in zip(mine[k], pts[k])):
                    court, exact = auto, v["court"]
            if not (s.court_ok or same and was.get("court_ok")):
                raise HTTPException(422, "قارن الخطوط بخطوط الملعب، وعلّم إنك تأكدت.")
            if conf is None:
                conf = check_court(f.path("court.jpg"), court, v)
            if not same and conf is not None and conf < COURT_SURE and not s.sure:
                return JSONResponse(dict(doubt=True, error=i18n.t(DOUBT)), 422)
            if not same:
                keep_fix(mid, v, court, pts, bend)
        taps = [t for t in (was.get("taps") or []) if abs(t["t"] - s.tap.t) > 1.0] + [s.tap.model_dump()]
        db.update_match(me(), mid, setup=dict(court_points=pts, court_bend=bend, no_court=s.no_court, court_ok=not s.no_court, court_conf=conf, taps=taps) | (dict(court_exact=exact) if exact else {}))
        if not same:
            for q in f.path("tracks").glob("*.npz") if f.path("tracks").exists() else []:
                q.unlink()
        left = open_asks(m, f.read_json("report.json"), taps) if s.more and same else []
        if left:        # نجمع إجاباته كلها، ونحلل مرة وحدة
            return {"next": f"/m/{mid}/setup?t={left[0]['t']}"}
        db.queue(me(), mid, "analyze")
        worker.wake()
        return {"next": f"/m/{mid}"}

    @app.post("/m/{mid}/rerun")
    def rerun(mid: str, job: str = Form("analyze")):
        m, f = need(mid)
        if m["status"] not in ("done", "failed") or job not in ("analyze", "coach", "prepare"):
            raise HTTPException(409, "ما نقدر نعيد الحين")
        if m["status"] == "done" and not f.has("video.mp4"):
            raise HTTPException(409, GONE)
        if job == "coach" and not f.has("analysis.json"):
            job = "analyze"
        if job == "analyze" and not m["setup"]:
            job = "prepare"
        if job == "prepare" and not (f.has("original") or f.has("drive.json")):
            raise HTTPException(409, "ارفع الفيديو من جديد")
        db.queue(me(), mid, job)
        worker.wake()
        return RedirectResponse(f"/m/{mid}", 303)

    @app.post("/m/{mid}/delete")
    def match_delete(mid: str):
        need(mid)
        db.delete_match(me(), mid)
        return RedirectResponse("/", 303)

    # الوسائط
    @app.get("/m/{mid}/video")
    def video(mid: str):
        _, f = need(mid)
        if not f.has("video.mp4"):
            raise HTTPException(404, "ما فيه فيديو")
        return FileResponse(f.path("video.mp4"), media_type="video/mp4")

    @app.get("/m/{mid}/play")
    def play(mid: str, dl: bool = False):
        """المباراة بدون التوقفات."""
        _, f = full(mid)
        if not f.has("play.mp4"):
            raise HTTPException(404, "ما فيه نسخة مختصرة")
        return FileResponse(f.path("play.mp4"), media_type="video/mp4", filename="padel-play.mp4" if dl else None)

    @app.get("/m/{mid}/clip/{cid}")
    async def clip(mid: str, cid: str, share: bool = False):
        _, f = full(mid)
        r = f.read_json("report.json") or {}
        c = next((c for c in r.get("clips", []) if c["id"] == cid), None)
        if not c or not f.has(f"clips/{cid}.mp4"):
            raise HTTPException(404, "المقطع غير موجود")
        if share:
            q = await run_in_threadpool(clips.vertical, f, f.read_json("analysis.json"), c)
            return FileResponse(q, media_type="video/mp4", filename=f"padel-{cid}.mp4")
        return FileResponse(f.path(f"clips/{cid}.mp4"), media_type="video/mp4")

    @app.get("/m/{mid}/coach")
    def coach_video(mid: str, dl: bool = False):
        _, f = full(mid)
        if not f.has("coach.mp4"):
            raise HTTPException(404, "فيديو الكوتش مو جاهز")
        return FileResponse(f.path("coach.mp4"), media_type="video/mp4", filename="padel-coach.mp4" if dl else None)

    @app.get("/m/{mid}/coach/status")
    def coach_status(mid: str):
        full(mid)
        return worker.talk_state(me(), mid)

    @app.post("/m/{mid}/coach")
    def coach_make(mid: str):
        m, f = full(mid)
        if m["status"] != "done" or not f.has("report.json"):
            raise HTTPException(409, "التقرير مو جاهز")
        if worker.talk_state(me(), mid)["state"] != "working":
            worker.ask_talk(me(), mid)
        return RedirectResponse(f"/m/{mid}", 303)

    chats: dict[str, tuple[float, Budget]] = {}       # اللي انصرف على محادثة كل مباراة

    @app.post("/m/{mid}/ask")
    def ask_coach(mid: str, b: Ask):
        m, f = full(mid)
        r = f.read_json("report.json")
        if m["status"] != "done" or not r:
            raise HTTPException(409, "التقرير مو جاهز")
        if not available():
            raise HTTPException(409, "محادثة الكوتش تحتاج مفتاح Claude.")
        turns = [t.model_dump() for t in b.turns]
        if len(turns[-1]["content"]) > chat.MAX_ASK:
            raise HTTPException(400, "سؤالك طويل. اختصره شوي.")
        if mid not in chats:
            past = f.read_json("chat.json", {}).get("usd", 0.0)
            chats.setdefault(mid, (past, Budget(max(0.0, config.CHAT_USD - past))))
        past, budget = chats[mid]
        was = budget.spent
        try:
            return {"text": chat.reply(app.state.chat(budget), r, turns, i18n.LANG.get())}
        except OverBudget:
            raise HTTPException(429, "خلصت أسئلة هذي المباراة. ارفع مباراة جديدة ونكمل.")
        except (CoachError, ValueError) as e:
            raise HTTPException(502 if isinstance(e, CoachError) else 400, str(e))
        finally:
            db.add_usage(me(), "match_chat", mid, config.CLAUDE_MODEL, usd=max(0.0, budget.spent - was))
            if db.match(me(), mid):
                f.write_json("chat.json", {"usd": round(past + budget.spent, 5)})

    @app.get("/m/{mid}/pdf")
    def pdf(mid: str):
        _, f = full(mid)
        r = f.read_json("report.json")
        if not r:
            raise HTTPException(404, "التقرير مو جاهز")
        q = f.path("report.pdf" if i18n.LANG.get() == "ar" else "report-en.pdf")
        if not q.exists():
            try:
                render.pdf(r, q)
            except RuntimeError as e:
                raise HTTPException(501, str(e))
        return FileResponse(q, media_type="application/pdf", filename="padel-report.pdf")

    # التصحيح
    @app.get("/m/{mid}/fix")
    def fix_page(mid: str):
        m, f = full(mid)
        R, A = f.read_json("reviews_final.json"), f.read_json("analysis.json")
        if not R:       # تقرير بدون المحلل الذكي: ما فيه أحكام تتصحح، فنشرح له بدل صفحة خطأ
            return page("fix.html", m=m, R={}, checked=0)
        span = {r["id"]: (r["t0"], r["t1"]) for r in A["rallies"]}
        times = {s["id"]: s["t"] for r in A["rallies"] for s in r["shots"]}
        C = db.corrections(me(), mid)
        right = sum(c["old"] == c["new"] for c in C)
        return page("fix.html", m=m, R=R, span=span, times=times, kinds=KIND_CHOICES, outcomes=OUTCOMES, causes=CAUSES, betters=BETTERS, done={(c["event_id"], c["field"]) for c in C},
                    checked=len(C), right=right)

    @app.post("/m/{mid}/fix")
    def fix_save(mid: str, x: Fix):
        _, f = full(mid)
        ok = {"kind": KIND_CHOICES} | OUTCOMES
        R = f.read_json("reviews_final.json", {})
        ids = set(R) | {s["id"] for r in R.values() for s in r["shots"]}
        if x.field not in ok or x.new not in ok[x.field] or x.event_id not in ids:
            raise HTTPException(422, "تصحيح غير صالح")
        db.add_correction(me(), mid, x.event_id, x.field, x.old, x.new)
        return {"ok": True}

    # الساعة
    @app.post("/m/{mid}/sensor")
    async def sensor(mid: str, file: UploadFile):
        m, f = full(mid)
        from padel.sensors import attach

        raw = await file.read(120 << 20)
        try:
            info = await run_in_threadpool(attach, f, raw, file.filename or "", m["context"])
        except ValueError as e:
            raise HTTPException(422, str(e))
        if m["status"] == "done" and f.has("video.mp4"):
            db.queue(me(), mid, "analyze")
            worker.wake()
        return info

    @app.post("/lang")
    def set_lang(req: Request, to: str = Form(...), back: str = Form("/")):
        if to not in i18n.LANGS:
            raise HTTPException(422, "لغة غير معروفة")
        if req.state.user:
            db.update_user(req.state.user["id"], lang=to)
        r = RedirectResponse(back if re.match(r"^/(?![/\\\\])", back) else "/", 303)
        r.set_cookie("lang", to, samesite="lax", max_age=365 * 86400)
        return r

    clip_pages.add(app, clip_pages.Kit(db, worker, me, page, need, person, app.state))
    voice_pages.add(app, page, many_users, db)
    rules = Rules(lib)
    app.state.rules, app.state.lib = rules, lib
    library_pages.add(app, lib, page, person, lambda pid: db.matches(me(), pid, "clip"), many_users, rules)
    engine_pages.add(app, lib, rules, person, lambda pid: db.matches(me(), pid, "clip"), library_pages.weak_of)
    return app


def safe_host(host: str) -> None:
    """ما نفتح التطبيق على الشبكة بدون رمز دخول."""
    if host not in ("127.0.0.1", "localhost", "::1") and not re.match(r".{6,}", os.environ.get("PADEL_PASSCODE", "")):
        raise SystemExit("عشان تفتح التطبيق لأجهزة ثانية، حط رمز دخول 6 خانات أو أكثر في PADEL_PASSCODE.")
