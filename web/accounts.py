"""صفحات الحساب: تسجيل، دخول، خروج، الموافقات، نسخة من بياناتك، والحذف."""

from __future__ import annotations

import hmac
import json
import logging
import threading
import time

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse, Response

from padel import care, mail
from padel.db import DB
from padel.storage import MatchFiles

from . import auth
from .i18n import LANG, t


log = logging.getLogger("padel")
RESET_S = 1800


def add(app: FastAPI, db: DB, page, invite: str) -> None:
    wrong, made = auth.Slow(8, 900), auth.Slow(10, 3600)
    asked = auth.Slow(3, 3600), auth.Slow(10, 3600)        # طلبات الاسترجاع: لكل بريد، ولكل جهاز
    ip = lambda req: req.client.host if req.client else "?"

    def enter(req: Request, uid: str) -> RedirectResponse:
        r = RedirectResponse("/", 303)
        r.set_cookie(auth.COOKIE, auth.open_session(db, uid), httponly=True, samesite="lax", secure=req.url.scheme == "https", max_age=auth.DAYS * 86400)
        return r

    def form(status: int = 200, error: str = "", new: bool = False, email: str = ""):
        return page("account_in.html", status, error=error, new=new, email=email, invite=bool(invite), least=auth.MIN_PASS)

    @app.get("/login")
    def login_page(req: Request):
        return RedirectResponse("/", 303) if req.state.user else form()

    @app.get("/signup")
    def signup_page(req: Request):
        return RedirectResponse("/", 303) if req.state.user else form(new=True)

    @app.post("/login")
    def login(req: Request, email: str = Form(""), password: str = Form("")):
        keys = (f"e:{email.strip().lower()[:200]}", f"i:{ip(req)}")
        if wrong.full(*keys):
            return form(429, t("محاولات كثيرة. انتظر ربع ساعة وجرب.", "Too many attempts. Wait 15 minutes and try again."), email=email)
        u = auth.login(db, email, password)
        if not u:
            wrong.add(*keys)
            return form(401, t("البريد أو كلمة السر غلط.", "Wrong email or password."), email=email)
        return enter(req, u["id"])

    @app.post("/signup")
    def signup(req: Request, email: str = Form(""), password: str = Form(""), code: str = Form(""), agree: str = Form("")):
        no = lambda s, m: form(s, m, True, email)
        if made.full(ip(req)):
            return no(429, t("محاولات كثيرة. جرب بعد ساعة.", "Too many attempts. Try again in an hour."))
        if invite and not hmac.compare_digest(code.encode(), invite.encode()):
            made.add(ip(req))
            return no(403, t("رمز الدعوة غلط.", "Wrong invite code."))
        e = auth.clean_email(email)
        if not e:
            return no(422, t("اكتب بريد صحيح.", "Enter a valid email."))
        if not auth.MIN_PASS <= len(password) <= 200:
            return no(422, t("كلمة السر لازم تكون 10 خانات أو أكثر.", "The password needs at least 10 characters."))
        if agree != "1":
            return no(422, t("لازم توافق على طريقة استخدام بياناتك عشان نحلل فيديوك.", "You need to agree to how we use your data so we can analyse your video."))
        uid = db.add_user(e, auth.hash_pass(password), LANG.get())
        made.add(ip(req))
        if not uid:
            return no(409, t("هذا البريد عنده حساب. ادخل منه.", "This email already has an account. Sign in instead."))
        db.add_consent(uid, "terms", True)
        return enter(req, uid)

    def forgot_page(status: int = 200, sent: bool = False, error: str = ""):
        return page("reset.html", status, step="ask", ready=mail.ready(), sent=sent, error=error, least=auth.MIN_PASS, k="")

    @app.get("/forgot")
    def forgot():
        return forgot_page()

    @app.post("/forgot")
    def forgot_send(req: Request, email: str = Form("")):
        """الرد نفسه سواء البريد عنده حساب أو لا، والإرسال في الخلف عشان حتى الوقت ما يفرق."""
        if not mail.ready():
            return forgot_page(503)
        e = auth.clean_email(email)
        if not e:
            return forgot_page(422, error=t("اكتب بريد صحيح.", "Enter a valid email."))
        if asked[1].full(ip(req)):
            return forgot_page(429, error=t("محاولات كثيرة. جرب بعد ساعة.", "Too many attempts. Try again in an hour."))
        asked[1].add(ip(req))
        if not asked[0].full(e):
            asked[0].add(e)
            subject = t("كلمة سر جديدة", "Reset your password")
            text = t("طلبت كلمة سر جديدة. افتح الرابط خلال نص ساعة:\n\n{}\n\nإذا ما طلبتها، تجاهل الرسالة وكلمة سرك ما تتغير.", "You asked for a new password. Open this link within 30 minutes:\n\n{}\n\nIf you did not ask, ignore this email and your password stays the same.")

            def go() -> None:
                try:
                    if u := db.user(email=e):
                        mail.send(e, subject, text.format(auth.reset_link(db, u["id"], RESET_S)))
                except Exception as x:
                    log.error("ما انرسل إيميل الاسترجاع: %s", type(x).__name__)      # بدون البريد ولا الرابط

            threading.Thread(target=go, daemon=True).start()
        return forgot_page(sent=True)

    def new_pass(status: int, k: str, error: str = ""):
        return page("reset.html", status, step="new" if db.reset_ok(auth.token_hash(k)) else "bad", ready=mail.ready(), sent=False, error=error, least=auth.MIN_PASS, k=k)

    @app.get("/reset")
    def reset(k: str = ""):
        return new_pass(200, k[:200])

    @app.post("/reset")
    def reset_do(req: Request, k: str = Form(""), password: str = Form("")):
        k = k[:200]
        if not auth.MIN_PASS <= len(password) <= 200:
            return new_pass(422, k, t("كلمة السر لازم تكون 10 خانات أو أكثر.", "The password needs at least 10 characters."))
        uid = db.use_reset(auth.token_hash(k), auth.hash_pass(password)) if db.reset_ok(auth.token_hash(k)) else None
        return enter(req, uid) if uid else new_pass(410, k)

    @app.post("/logout")
    def logout(req: Request):
        if req.state.user:
            db.end_sessions(req.state.user["id"], auth.token_hash(req.cookies.get(auth.COOKIE, "")))
        r = RedirectResponse("/login", 303)
        r.delete_cookie(auth.COOKIE)
        return r

    def mine(u: dict, status: int = 200, saved: int = 0, error: str = "", ask: tuple[int, int] | None = None):
        return page("account.html", status, u=u, saved=saved, error=error, keep=care.KEEP, ask=ask)

    @app.get("/account")
    def account(req: Request, saved: int = 0):
        return mine(req.state.user, saved=saved)

    @app.post("/account/keep")
    def keep_for(req: Request, days: int = Form(0), sure: str = Form("")):
        """إذا المدة الجديدة تحذف فيديوهات موجودة، نقول له كم واحد وننتظر تأكيده."""
        u = req.state.user
        if days not in care.KEEP:
            return mine(u, 422, error=t("اختر مدة من القائمة.", "Choose a period from the list."))
        n = len(care.old_videos(db, u["id"], days))
        if n and sure != "1":
            return mine(u, ask=(days, n))
        db.update_user(u["id"], keep_days=days)
        return RedirectResponse("/account?saved=1", 303)

    @app.post("/account/training")
    def training_ok(req: Request, ok: str = Form("")):
        """موافقة تدريب النماذج منفصلة عن استخدام التطبيق، ومقفلة لين يفتحها هو."""
        db.update_user(req.state.user["id"], train_ok=int(ok == "1"), train_at=time.time())
        db.add_consent(req.state.user["id"], "training", ok == "1")
        return RedirectResponse("/account?saved=1", 303)

    @app.post("/account/password")
    def password(req: Request, old: str = Form(""), new: str = Form("")):
        u = req.state.user
        key = f"p:{u['id']}"
        if wrong.full(key) or not auth.check_pass(old[:200], u["pass_hash"]):
            wrong.add(key)
            return mine(u, 401, error=t("كلمة السر الحالية غلط.", "The current password is wrong."))
        if not auth.MIN_PASS <= len(new) <= 200:
            return mine(u, 422, error=t("كلمة السر لازم تكون 10 خانات أو أكثر.", "The password needs at least 10 characters."))
        db.update_user(u["id"], pass_hash=auth.hash_pass(new))
        db.end_sessions(u["id"])        # نطلعه من كل الأجهزة الثانية
        return enter(req, u["id"])

    @app.get("/account/export")
    def export(req: Request):
        u = req.state.user
        out = dict(account={k: u[k] for k in ("email", "created_at", "lang", "train_ok", "train_at", "keep_days")}, consents=db.consents(u["id"]), players=[])
        for p in db.players(u["id"]):
            ms = db.matches(u["id"], p["id"], "all")
            out["players"].append(dict(p, videos=[dict(m, report=MatchFiles(u["id"], m["id"], db.path.parent).read_json("report.json")) for m in ms], training=db.drill_log(u["id"], p["id"]), chat=db.chat(u["id"], p["id"], 10**6)))
        return Response(json.dumps(out, ensure_ascii=False, indent=1), media_type="application/json", headers={"Content-Disposition": 'attachment; filename="grow-padel-data.json"'})

    @app.post("/account/delete")
    def delete(req: Request, password: str = Form("")):
        u = req.state.user
        key = f"p:{u['id']}"
        if wrong.full(key) or not auth.check_pass(password[:200], u["pass_hash"]):
            wrong.add(key)
            return mine(u, 401, error=t("كلمة السر الحالية غلط.", "The current password is wrong."))
        db.delete_user(u["id"])
        r = RedirectResponse("/signup", 303)
        r.delete_cookie(auth.COOKIE)
        return r

    @app.get("/privacy")
    def privacy():
        return page("privacy.html")

