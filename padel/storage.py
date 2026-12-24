"""تخزين ملفات المباراة. الواجهة صغيرة عشان نبدلها بتخزين سحابي لاحقًا."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from . import config

_SAFE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _check(part: str) -> str:
    if not _SAFE.match(part):
        raise ValueError(f"معرّف غير صالح: {part!r}")
    return part


class MatchFiles:
    """كل ملفات مباراة وحدة تحت مجلد واحد، فالحذف يمسح كل شيء."""

    def __init__(self, owner_id: str, match_id: str, root: Path | None = None):
        base = Path(root or config.DATA_DIR)
        self.dir = base / "media" / _check(owner_id) / _check(match_id)

    def ensure(self) -> "MatchFiles":
        self.dir.mkdir(parents=True, exist_ok=True)
        return self

    def path(self, name: str) -> Path:
        p = (self.dir / name).resolve()
        if not p.is_relative_to(self.dir.resolve()):
            raise ValueError("مسار خارج مجلد المباراة")
        return p

    def has(self, name: str) -> bool:
        return self.path(name).exists()

    def write_json(self, name: str, obj: Any) -> None:
        p = self.path(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(p)

    def read_json(self, name: str, default: Any = None) -> Any:
        p = self.path(name)
        if not p.exists():
            return default
        return json.loads(p.read_text(encoding="utf-8"))

    def delete_all(self) -> None:
        if self.dir.exists():
            shutil.rmtree(self.dir)
