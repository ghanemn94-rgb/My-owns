"""مرجع التدريب: ضربة ← مؤشر نشوفه ← غلط ← سبب ← تصحيح ← تمرين ← قياس.

kb.json يطلع من ملفات المرجع (coaching-kb). كل نص فيه {ar, en}. اللي ما راجعه مدرب نكتب عليه إنه ما انراجع.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

ARM, LEG = {"shoulder", "elbow", "wrist"}, {"knee", "ankle", "calf_achilles"}
JUMPY = {"gkb.d.volley.split", "gkb.d.volley.low", "gkb.d.volley.push_deep", "gkb.d.bandeja.keep_net"}      # فيها نط أو نزول أو جري


@lru_cache
def kb() -> dict:
    return json.loads(Path(__file__).with_name("kb.json").read_text(encoding="utf-8"))


@lru_cache
def index() -> dict[str, dict]:
    return {x["id"]: x for k in ("techniques", "mistakes", "drills", "scenarios", "metrics", "sources") for x in kb()[k]}


_hidden: set[str] = set()


def overlay(hidden: set[str], edits: dict[str, dict]) -> None:
    """قرارات لوحة الإدارة على الأغلاط والتمارين والمواقف: المرفوض ما ينقترح، والمعدّل يطلع بنصه الجديد. التقارير القديمة تبقى تفتح."""
    index.cache_clear()
    kb.cache_clear()
    _hidden.clear()
    _hidden.update(hidden)
    for i, f in edits.items():
        if i in index():
            index()[i].update(f)


def get(i: str) -> dict:
    return index()[i]


def version() -> str:
    return str(kb()["meta"].get("version", ""))


def reviewed(x: dict) -> bool:
    return x.get("review", {}).get("status") == "approved"


def mistakes(shot: str) -> list[dict]:
    """أغلاط الضربة اللي نقدر نقولها للاعب. اللي عليها خلاف بين المصادر ننتظر فيها المدرب."""
    return [m for m in kb()["mistakes"] if m["category"] == shot and not m.get("open_coach_question") and m["id"] not in _hidden]


def mistake_for(shot: str, indicator: str) -> dict | None:
    return next((m for m in mistakes(shot) if indicator in m["indicators"]), None)


def scenarios(shot: str) -> list[dict]:
    return [s for s in kb()["scenarios"] if s["category"] == shot and not s.get("open_coach_question") and s["id"] not in _hidden]


def safe_drill(d: dict, profile: dict) -> bool:
    """المرجع ما يذكر الإصابات، فنستبعد من عندنا بنفس قاعدة تمارين التطبيق: الأحوط."""
    inj, pain = set(profile.get("injuries") or []), bool(profile.get("pain_now"))
    if inj & LEG and d["id"] in JUMPY:
        return False
    if inj & ARM or d["category"] == "smash" and "back" in inj:
        return d["id"].endswith(".shadow") and not pain
    return True


def drills(shot: str, profile: dict, people: int = 4) -> dict[str, dict]:
    return {d["id"]: d for d in kb()["drills"] if d["category"] == shot and d["players"] <= people and d["id"] not in _hidden and safe_drill(d, profile)}


def links(x: dict) -> list[dict]:
    return [dict(title=s["title"], url=s["url"]) for i in x.get("sources", []) if (s := index().get(i))]
