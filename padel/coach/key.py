"""مفتاح Claude على الماك: ينحفظ في Keychain حق النظام، ولا ينكتب في ملف ولا يطلع على الشاشة."""

from __future__ import annotations

import re
import subprocess
import sys

NAME = ("-s", "grow-padel", "-a", "claude")
SHAPE = re.compile(r"sk-ant-[A-Za-z0-9_-]{20,400}")


def mac() -> bool:
    return sys.platform == "darwin"


def load() -> str:
    """المفتاح المحفوظ، أو نص فاضي."""
    if not mac():
        return ""
    r = subprocess.run(["security", "find-generic-password", *NAME, "-w"], capture_output=True, text=True)
    k = r.stdout.strip()
    return k if r.returncode == 0 and SHAPE.fullmatch(k) else ""


def save(k: str) -> bool:
    """نرسله من stdin، لأن اللي ينكتب في الأمر نفسه يقدر يشوفه أي برنامج شغال على الجهاز."""
    if not SHAPE.fullmatch(k) or k.startswith("sk-ant-admin"):
        raise ValueError("هذا مو مفتاح Claude API. لازم يبدأ بـ sk-ant-api")
    subprocess.run(["security", "-i"], input=f"add-generic-password -U {' '.join(NAME)} -w {k}\n", capture_output=True, text=True)
    return load() == k


def forget() -> bool:
    return subprocess.run(["security", "delete-generic-password", *NAME], capture_output=True).returncode == 0
