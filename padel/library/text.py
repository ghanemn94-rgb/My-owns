"""صيغة ملفات المحتوى: سهلة للكتابة والمراجعة. '@@ رقم' يبدأ سجل، و'حقل: English | عربي'، و' ;; ' بين عناصر القائمة."""

from __future__ import annotations

from pathlib import Path

IDS = {"src", "from", "needs", "alt", "of", "causes", "drills", "videos", "camera", "sees", "mistakes", "equip", "hurts", "state", "parts", "sessions", "weeks", "pages", "when", "forbids", "prefers", "avoids", "parent", "means", "uses", "moves", "for", "spoil", "acts", "clash", "exc", "box", "basis", "field"}
LISTS = {"use", "avoid", "steps", "errors", "looks", "aka", "o1", "o2", "o3", "en", "seq", "spoken"}


def pair(s: str) -> dict | str:
    a = [x.strip() for x in s.split(" | ")]
    return dict(en=a[0], ar=a[1]) if len(a) == 2 else s.strip()


def read(path: Path) -> list[dict]:
    out: list[dict] = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        if line.startswith("@@ "):
            out.append(dict(id=line[3:].strip()))
            continue
        k, sep, v = line.partition(":")
        if not out or not sep or k in out[-1]:
            raise ValueError(f"{path.name}:{n}: سطر غلط أو حقل مكرر: {line[:60]}")
        v = v.strip()
        out[-1][k] = [x.strip() for x in v.split(",") if x.strip()] if k in IDS else [pair(x) for x in v.split(" ;; ")] if k in LISTS else pair(v)
    return out
