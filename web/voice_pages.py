"""صفحة أصوات الكوتش: تسمع، تقارن، وتختار. لصاحب التطبيق بس."""

from __future__ import annotations

import logging
import threading

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse

from padel import voices

from .library_pages import admins

log = logging.getLogger("padel")
SAR = 3.75
RIGHTS = {"yes": dict(ar="مسموح تجاريًا", en="Commercial use allowed"), "check": dict(ar="حسب خطتك عندهم", en="Depends on your plan"), "no": dict(ar="تجربة بس", en="Testing only")}


def add(app: FastAPI, page, many_users: bool) -> None:
    busy: set[str] = set()
    one = threading.Lock()          # عينة وحدة كل مرة، النموذج يملأ الذاكرة
    failed: dict[str, bool] = {}

    def boss(req: Request) -> None:
        u = req.state.user if many_users else None
        if many_users and (not u or u["email"].lower() not in admins()):
            raise HTTPException(404, "الصفحة غير موجودة")

    @app.get("/voices")
    def voices_page(req: Request):
        boss(req)
        m, now = voices.measured(), voices.chosen()
        rows = [v | dict(ok=voices.ready(v), m=m.get(v["id"]), busy=v["id"] in busy, failed=failed.get(v["id"]), sar=v["usd"] * SAR) for v in voices.CATALOG]
        return page("voices.html", rows=[r for r in rows if r["ok"]], off=[r for r in rows if not r["ok"]], now=now, RIGHTS=RIGHTS, script=voices.SCRIPT, terms=voices.TERMS, waiting=bool(busy))

    @app.post("/voices/choose")
    def voices_choose(req: Request, voice: str = Form(...)):
        boss(req)
        try:
            voices.choose(voice)
        except (KeyError, RuntimeError):
            raise HTTPException(422, "هالصوت ما هو جاهز على هالجهاز")
        return RedirectResponse("/voices", 303)

    @app.post("/voices/sample")
    def voices_sample(req: Request, voice: str = Form(...)):
        boss(req)
        v = voices.BY.get(voice)
        if not v or not voices.ready(v):
            raise HTTPException(422, "هالصوت ما هو جاهز على هالجهاز")
        if v["usd"]:
            raise HTTPException(422, "الصوت المدفوع ما نولده من الصفحة")

        def work() -> None:
            try:
                with one:
                    voices.audition(voice)
                failed.pop(voice, None)
            except Exception:
                log.exception("ما طلعت عينة الصوت %s", voice)
                failed[voice] = True
            finally:
                busy.discard(voice)

        if voice not in busy:
            busy.add(voice)
            threading.Thread(target=work, daemon=True).start()
        return RedirectResponse("/voices", 303)

    @app.get("/voices/{voice}/{part}.wav")
    def voices_wav(req: Request, voice: str, part: str):
        boss(req)
        p = voices.samples() / f"{voice}-{part}.wav"
        if voice not in voices.BY or part not in ("script", "terms") or not p.exists():
            raise HTTPException(404, "الملف غير موجود")
        return FileResponse(p, media_type="audio/wav")
