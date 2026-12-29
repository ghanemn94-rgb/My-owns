"""الحسابات: بريد وكلمة سر، وجلسة في كوكي ما يقراها السكربت. كل شيء من مكتبة بايثون نفسها."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from collections import deque

from padel import config
from padel.db import DB

COOKIE, DAYS = "grow", 60
N, R, P = 2**14, 8, 5           # توصية OWASP لـ scrypt بذاكرة 16 ميقا
MIN_PASS = 10
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s.]+(\.[^@\s.]+)+$")


def hash_pass(p: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt${N}${R}${P}${salt.hex()}${hashlib.scrypt(p.encode(), salt=salt, n=N, r=R, p=P).hex()}"


def check_pass(p: str, saved: str) -> bool:
    _, n, r, k, salt, h = saved.split("$")
    return hmac.compare_digest(hashlib.scrypt(p.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(k)).hex(), h)


DUMMY = hash_pass("x")          # بريد غير مسجل ياخذ نفس الوقت، فما ينعرف مين عنده حساب


def token_hash(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


def clean_email(e: str) -> str | None:
    e = e.strip().lower()
    return e if len(e) <= 200 and EMAIL.match(e) else None


class Slow:
    """بعد كم محاولة غلط ننتظر. في الذاكرة، يكفي لسيرفر واحد."""

    def __init__(self, most: int, window: float):
        self.most, self.window, self.hits = most, window, {}

    def full(self, *keys: str) -> bool:
        now = time.time()
        for k in keys:
            q = self.hits.get(k)
            while q and q[0] < now - self.window:
                q.popleft()
            if q is not None and not q:
                del self.hits[k]
        return any(len(self.hits.get(k, ())) >= self.most for k in keys)

    def add(self, *keys: str) -> None:
        for k in keys:
            self.hits.setdefault(k, deque()).append(time.time())


def open_session(db: DB, uid: str) -> str:
    t = secrets.token_urlsafe(32)
    db.add_session(uid, token_hash(t), DAYS)
    return t


def reset_link(db: DB, uid: str, seconds: float) -> str:
    """رابط ينفع مرة وحدة. في القاعدة بصمته بس، والعنوان من الإعدادات."""
    t = secrets.token_urlsafe(32)
    db.add_reset(uid, token_hash(t), seconds)
    return f"{config.URL}/reset?k={t}"


def login(db: DB, email: str, password: str) -> dict | None:
    u = db.user(email=clean_email(email) or "-")
    ok = check_pass(password[:200], u["pass_hash"] if u else DUMMY)
    return u if u and ok else None
