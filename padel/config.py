"""إعدادات عامة. كل قيمة تتغير من متغير بيئة بدون تعديل الكود."""

from __future__ import annotations

import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("PADEL_DATA_DIR", "data")).resolve()
MODELS_DIR = Path(os.environ.get("PADEL_MODELS_DIR", str(Path.home() / ".cache" / "padel-coach")))

# نسخة الأصدقاء فيها مالك واحد. كل سجل يحمل owner_id من الحين عشان التحويل لمنتج عام.
DEFAULT_OWNER = "local"

CLAUDE_MODEL = os.environ.get("PADEL_CLAUDE_MODEL", "claude-opus-5-6")
BUDGET_USD = float(os.environ.get("PADEL_BUDGET_USD", "6"))
CHAT_USD = float(os.environ.get("PADEL_CHAT_USD", "0.5"))      # محادثة الكوتش لكل مباراة

MONTH_USD = float(os.environ.get("PADEL_MONTH_USD", "130"))    # سقف الذكاء لكل المستخدمين بالشهر (تقريبًا 490 ريال). بعده التقرير يطلع من القياس بس
INBOX = [Path(d).expanduser() for d in os.environ.get("PADEL_INBOX", "").split(os.pathsep) if d]        # مجلدات يوصلها فيديو من الجوال بدون الصفحة (AirDrop وغيره)
ACCOUNTS = os.environ.get("PADEL_ACCOUNTS", "") == "1"         # حسابات ببريد وكلمة سر. بدونها نسخة شخصية بمالك واحد
DAILY_CLIPS = int(os.environ.get("PADEL_DAILY_CLIPS", "20"))    # مقاطع لكل حساب باليوم

KEEP_DAYS = int(os.environ.get("PADEL_KEEP_DAYS", "0"))         # النسخة الشخصية: بعد كم يوم ينحذف الفيديو ويبقى التقرير. صفر يعني ما ينحذف
BACKUP_DIR = os.environ.get("PADEL_BACKUP_DIR", "")             # إذا انكتب مجلد، ناخذ نسخة كل يوم
BACKUP_KEEP = int(os.environ.get("PADEL_BACKUP_KEEP", "14"))    # كم نسخة تبقى
BACKUP_VIDEOS = os.environ.get("PADEL_BACKUP_VIDEOS", "") == "1"

URL = os.environ.get("PADEL_URL", "").rstrip("/")               # رابط التطبيق في الإيميلات. ما ناخذه من الطلب لأنه يتزور
MAIL = os.environ.get("PADEL_MAIL", "")
MAIL_FROM = os.environ.get("PADEL_MAIL_FROM", "")
TERMS = "2026-12-29"                                            # نسخة نص الموافقات. تتغير كل ما تغير النص

COURT_AI = os.environ.get("PADEL_COURT_AI", "") == "1"         # خطوط الملعب من النموذج (padel/courtai.py). مطفي لين يوافق صاحب التطبيق

PROXY_WIDTH = 1920
PROXY_FPS = 30
POSE_FPS = 15
