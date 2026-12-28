from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import yaml

from ..metrics import METRICS

_DIR = Path(__file__).parent
CLIPS = ["https://www.youtube.com/watch?v=Mdq42o4jdg0", "https://www.youtube.com/watch?v=tCuZ6i-aVbY"]


@lru_cache
def pro() -> dict:
    return json.loads((_DIR / "pro.json").read_text(encoding="utf-8"))


@lru_cache
def studies() -> list[dict]:
    return yaml.safe_load((_DIR / "studies.yaml").read_text(encoding="utf-8"))


def compare(mine: dict, side: str, approx: dict | None = None, margin: dict | None = None) -> list[dict]:
    """كل رقم مع هدفك الجاي والمحترف في جهتك.

    approx: أرقام مشكوك فيها. تنعرض "تقريبي" بدون حكم ولا هدف. margin: هامش الخطأ. ما نقول زين أو يحتاج شغل إلا إذا الحكم ما يتغير داخل الهامش.

    هدفك الجاي = ثلث المسافة بينك وبين المحترف. ما لقينا أرقام منشورة لكل مستوى هواة، فهذا هدف تدريجي مو معيار.
    """
    ref = pro()["sides"][side]["metrics"]
    out = []
    for k, (name, unit, better, _, desc) in METRICS.items():
        if k not in mine:
            continue
        v, p = mine[k]["value"], ref.get(k)
        row = dict(key=k, name=name, unit=unit, better=better, desc=desc, value=v, n=mine[k]["n"], pro=None, lo=None, hi=None, target=None, status="info", approx=k in (approx or {}), margin=(margin or {}).get(k))
        if p:
            row.update(pro=p["value"], lo=p["lo"], hi=p["hi"])
            judge = lambda x: "good" if (better != "down" and p["lo"] <= x <= p["hi"]) or (better == "up" and x >= p["lo"]) or (better == "down" and x <= p["hi"]) else "gap"
            d = row["margin"] or 0.0
            if better != "info" and not row["approx"] and len({judge(v + d * i / 4) for i in range(-4, 5)}) == 1:
                row["status"] = judge(v)
                if row["status"] == "gap":
                    row["target"] = round(v + (p["value"] - v) / 3, 2)
        out.append(row)
    return out


def gap_size(row: dict) -> float:
    """حجم الفجوة نسبة من رقم المحترف. نستخدمه لترتيب الأولويات."""
    return abs(row["value"] - row["pro"]) / max(abs(row["pro"]), 1e-6) if row["status"] == "gap" else 0.0
