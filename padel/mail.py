"""إرسال الإيميل بأي خدمة تدعم SMTP. مقفل لين ينكتب عنوان الخدمة في PADEL_MAIL، ورابط التطبيق في PADEL_URL.

PADEL_MAIL=smtp://اسم:كلمة@host:587 أو smtps://...:465. الرموز الخاصة في الاسم والكلمة تنكتب مرمزة (%40).
"""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import unquote, urlparse

from . import config

LOCAL = {"localhost", "127.0.0.1", "::1"}


def ready() -> bool:
    u, w = urlparse(config.MAIL), urlparse(config.URL)
    return u.scheme in ("smtp", "smtps") and bool(u.hostname) and "@" in config.MAIL_FROM and (w.scheme == "https" or w.hostname in LOCAL)


def send(to: str, subject: str, text: str) -> None:
    u = urlparse(config.MAIL)
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = config.MAIL_FROM, to, subject
    m.set_content(text)
    tls = ssl.create_default_context()
    with (smtplib.SMTP_SSL(u.hostname, u.port or 465, timeout=20, context=tls) if u.scheme == "smtps" else smtplib.SMTP(u.hostname, u.port or 587, timeout=20)) as s:
        if u.scheme == "smtp" and u.hostname not in LOCAL:      # ما نرسل كلمة سر الخدمة ولا الرابط بدون تشفير
            s.starttls(context=tls)
        if u.username:
            s.login(unquote(u.username), unquote(u.password or ""))
        s.send_message(m)
