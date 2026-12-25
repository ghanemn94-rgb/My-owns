"""مقطع "المفروض": أي حركة محترف نعرض جنب غلطك، ووين نوقف، ووش نأشر عليه. إذا ما عندنا حركة تناسب الغلط ما نعرض شيء."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from . import facts as F
from . import plan

HIT = 36                    # لقطة الضربة في moves.json
READY = 22                  # المحترف جاهز قبل الضربة بنص ثانية تقريبًا
CLEAR = {"overhead": 12, "forehand_volley": 26}      # هنا المضرب باين، ومو مخفي ورا جسمه
LOW = ("forehand", "backhand", "forehand_volley", "backhand_volley")
KNEES, FEET = ("knL", "knR"), ("anL", "anR")
BODY = {                    # الغلط: (وقت الوقفة، وش نأشر عليه، العبارة، أي ضربات تناسبه)
    "late_preparation": (READY, ("racket",), "المضرب جاهز بدري", (*LOW, "overhead", "serve", "lob")), "slow_feet": (READY, FEET, "رجولك توصل أول", LOW),
    "contact_late": (HIT, ("racket",), "اضربها قدامك", None), "contact_low": (HIT, ("racket",), "قبل ما تنزل الكرة", (*LOW, "glass")),
    "ground_contact_h": (HIT, ("racket",), "قبل ما تنزل الكرة", ("forehand", "backhand")), "overhead_contact_h": (HIT, ("racket",), "فوق راسك", ("overhead",)),
    "stiff_knees": (HIT, KNEES, "ركبك مثنية", (*LOW, "glass", "lob")), "ground_knee_deg": (HIT, KNEES, "ركبك مثنية", ("forehand", "backhand")),
    "off_balance": (HIT, FEET, "وقفتك واسعة", LOW[:3]), "glass_read": (30, ("ball",), "اصبر لين ترجع", ("glass",)),
}
MOVE = {"lob": "lob", "bandeja": "overhead", "wait_for_glass": "glass", "overhead_pct": "overhead", "volley_pct": "forehand_volley", "deep_volley": "forehand_volley",
        "ground_quality": "", "glass_quality": "glass", "volley_quality": "", "overhead_quality": "overhead", "lob_quality": "lob", "serve_quality": "serve", "grip_or_face": "", "too_much_power": ""}
NAMES = {"lob": "لوب", "overhead": "من فوق راسك", "glass": BODY["glass_read"][2]}
COURT = {"net_pct": "advance", "mid_pct": "advance", "net_contact_pct": "advance", "move_to_net": "advance", "stay_back": "hold", "partner_gap": "together", "unsync_pct": "together", "leave_to_partner": "together"}
SAY = {"advance": "تقدموا سوا", "hold": "اثبتوا ورا", "together": "تحركوا سوا"}
KIND = {"return": "", "glass_defense": "glass", "bajada": "glass", "bandeja": "overhead", "vibora": "overhead", "smash": "overhead", "dropshot": "", "other": "", "wait": ""}


@lru_cache
def moves() -> dict:
    return json.loads((Path(__file__).parents[1] / "benchmark" / "moves.json").read_text(encoding="utf-8"))


def tag(p: dict, cands: list[dict]) -> str | None:
    """الأولوية يكتبها المحلل بكلامه، فنرجعها لأصلها: من عنوانها، ثم من تمارينها، ثم من أدلتها."""
    drills = [t for d in p["drills"] for t in (plan.drills().get(d) or {"targets": []})["targets"]]
    same = [c for c in cands if c["title"] == p["title"]] or [c for c in cands if c["tag"] in drills]
    if not same and (t := next((t for t in drills if t in BODY or t in MOVE or t in COURT), None)):
        return t
    seen = lambda c: len(set(c["evidence"]) & set(p["evidence"]))
    same = same or [c for c in cands if seen(c)]
    return max(same, key=seen)["tag"] if same else None


def pick(p: dict, ref: str | None, analysis: dict, reviews: dict | None) -> dict | None:
    """{move أو court، key، joint، label، left}. ref: الضربة أو النقطة اللي نعرضها له."""
    R = reviews or {}
    T = F.tally(analysis, R) if R else None
    shot = next((s for r in analysis["rallies"] for s in r["shots"] if s["id"] == ref), None)
    seen = next((s for r in R.values() for s in r["shots"] if s["id"] == ref), {})
    k = tag(p, F.candidates(analysis, T)) or next((x for x in (seen.get("cause"), seen.get("better")) if x not in (None, "none", "unclear")), None)
    if k in COURT:
        return dict(court=COURT[k], label=SAY[COURT[k]])
    if k not in BODY and k not in MOVE:
        return None
    S = moves()["swings"]
    base = (shot or {}).get("kind", "forehand")                        # من الجسم: يمين ولا يسار
    kind = KIND.get(seen.get("kind", base), seen.get("kind", base)) or base
    move = MOVE.get(k) or kind
    if move not in S:
        move = "backhand" if "backhand" in base else "forehand"
    key, joint, label, ok = BODY.get(k) or (BODY["glass_read"] if move == "glass" else (HIT, (), NAMES.get(move, ""), None))
    if ok and move not in ok:
        move = next(m for m in ("backhand" if "backhand" in move else "forehand", ok[0]) if m in ok)
    if key == READY and "racket" in joint:
        key = CLEAR.get(move, key)
    return dict(move=move, key=key, joint=list(joint), label=label, left=analysis.get("hand") == "left")
