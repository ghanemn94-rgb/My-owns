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

PROXY_WIDTH = 1920
PROXY_FPS = 30
POSE_FPS = 15
