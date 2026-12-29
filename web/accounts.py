"""صفحات الحساب: تسجيل، دخول، خروج، الموافقات، نسخة من بياناتك، والحذف."""

from __future__ import annotations

import hmac
import json
import time

from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse, Response

from padel.db import DB
from padel.storage import MatchFiles

from . import auth
from .i18n import LANG, t


def add(app: FastAPI, db: DB, page, invite: str) -> None:
    wrong, made = auth.Slow(8, 900), auth.Slow(10, 3600)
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
        return enter(req, uid)

    @app.post("/logout")
    def logout(req: Request):
        if req.state.user:
            db.end_sessions(req.state.user["id"], auth.token_hash(req.cookies.get(auth.COOKIE, "")))
        r = RedirectResponse("/login", 303)
        r.delete_cookie(auth.COOKIE)
        return r

    @app.get("/account")
    def account(req: Request, saved: int = 0):
        return page("account.html", u=req.state.user, saved=saved, error="")

    @app.post("/account/training")
    def training_ok(req: Request, ok: str = Form("")):
        """موافقة تدريب النماذج منفصلة عن استخدام التطبيق، ومقفلة لين يفتحها هو."""
        db.update_user(req.state.user["id"], train_ok=int(ok == "1"), train_at=time.time())
        return RedirectResponse("/account?saved=1", 303)

    @app.post("/account/password")
    def password(req: Request, old: str = Form(""), new: str = Form("")):
        u = req.state.user
        key = f"p:{u['id']}"
        if wrong.full(key) or not auth.check_pass(old[:200], u["pass_hash"]):
            wrong.add(key)
            return page("account.html", 401, u=u, saved=0, error=t("كلمة السر الحالية غلط.", "The current password is wrong."))
        if not auth.MIN_PASS <= len(new) <= 200:
            return page("account.html", 422, u=u, saved=0, error=t("كلمة السر لازم تكون 10 خانات أو أكثر.", "The password needs at least 10 characters."))
        db.update_user(u["id"], pass_hash=auth.hash_pass(new))
        db.end_sessions(u["id"])        # نطلعه من كل الأجهزة الثانية
        return enter(req, u["id"])

    @app.get("/account/export")
    def export(req: Request):
        u = req.state.user
        out = dict(account={k: u[k] for k in ("email", "created_at", "lang", "train_ok", "train_at")}, players=[])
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
            return page("account.html", 401, u=u, saved=0, error=t("كلمة السر الحالية غلط.", "The current password is wrong."))
        db.delete_user(u["id"])
        r = RedirectResponse("/signup", 303)
        r.delete_cookie(auth.COOKIE)
        return r

    @app.get("/privacy")
    def privacy():
        return page("privacy.html")

