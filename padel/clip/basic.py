"""علامات أولية للإرسال والفورهاند والباكهاند، من مفاصلك بس. لأرقام الملف (padel/kpi.py)، وما تدخل تقرير المقطع للحين.

كل علامة مأخوذة من درس الضربة في المكتبة (library/content/techniques.txt وrules.txt): الإرسال المضرب فيه مرفوع قبل النزول وأول خطوة بعده مباشرة وجسمك مستقيم،
والأرضية بلف الكتوف بدري ويدك الحرة مع المضرب في الباكهاند. الحدود بالأرقام من اختيارنا، والقريب منها نقول مو واضح.
ما نشوف: وجه المضرب، مكان نزول الكرة، ولا هل كانت لوب أو بعد الزجاج.
جربنا ارتفاع اليد وقت الإرسال وشلناه: وقت الضربة يطلع غلط بربع ثانية، واليد تنرسم غلط وراء الجسم، فطلّع غلط مو صحيح على مقطع حقيقي.
"""

from __future__ import annotations

import numpy as np

from ..tracks import I
from . import measure
from .follow import Person

# المفتاح: (لأي ضربة، أي جزء منها)
CHECKS: dict[str, tuple[tuple[str, ...], str]] = {
    "serve_ready": (("serve",), "prep"), "serve_step": (("serve",), "balance"),
    "turn": (("forehand", "backhand"), "prep"), "two_hands": (("backhand",), "prep"),
    "stay_up": (("serve", "forehand", "backhand"), "balance"),
}


def side(s: dict, p: Person, t: float, hand: str, net: str) -> str:
    """forehand أو backhand أو فاضي: من وين كانت يد المضرب قبل الضربة بشوي. وإذا كانت قبلها على الجهة الثانية فما ندري، يمكن هذي نهاية الحركة."""
    was = _across(p, t, hand, net, -0.45, -0.25)
    e = next((e["key"] for e in (s.get("who") or {}).get("signs") or [] if e["key"] in ("forehand_side", "backhand_side")), "")
    x = _across(p, t, hand, net, -0.12, 0.02)
    e = e.split("_")[0] if e else "" if x is None or abs(x) < 0.12 else "forehand" if x > 0 else "backhand"
    return "" if was is not None and was * (1 if e == "forehand" else -1) < -0.05 else e


def _cut(p: Person, t: float, a: float, b: float, *names: str, most: float = 0.5) -> np.ndarray | None:
    """المفاصل المطلوبة (لقطة، مفصل، xy) إذا بانت أغلب الوقت."""
    q, J = p.cut(t + a, t + b), [I[n] for n in names]
    if not len(q.t):
        return None
    ok = (q.kps[:, J, 2] > measure.SEEN).all(1) & np.isfinite(q.kps[:, J, :2]).all((1, 2))
    return q.kps[ok][:, J, :2] if ok.sum() >= max(2, most * len(q.t)) else None


def _across(p: Person, t: float, hand: str, net: str, a: float, b: float) -> float | None:
    """كم تبعد يد المضرب عن وسط جسمك بالعرض. موجب = جهة الفورهاند."""
    k = _cut(p, t, a, b, f"{hand}_wrist", "left_shoulder", "right_shoulder", "left_hip", "right_hip")
    if k is None or net not in ("up", "down"):
        return None
    return float(np.median(k[:, 0, 0] - k[:, 1:, 0].mean(1))) / p.tall * (1 if (hand == "right") == (net == "up") else -1)


def look(p: Person, s: dict, hand: str, net: str, fixed: bool, high: bool) -> dict:
    """{kind: serve|forehand|backhand, sure, checks} أو {} إذا الضربة من نوع ثاني أو ما لمست الكرة."""
    t, kind = s["t"], s.get("kind")
    if kind not in ("serve", "ground") or s.get("touch") == "unknown":
        return {}
    p = p.cut(t - 1.6, t + 1.6)
    h = p.tall if len(p.t) else np.nan
    if not np.isfinite(h) or h < 40:
        return {}
    signs = {e["key"] for e in (s.get("who") or {}).get("signs") or []}
    you = s.get("by") == "you"
    name = "serve" if kind == "serve" else side(s, p, t, hand, net)
    if not name:
        return {}
    # الأرضية نتأكد منها إذا شفنا الكرة نزلت قبلها (flight)، أو كنت ورا خط الإرسال، والإرسال من وقفتك قبله وتقدمك بعده
    sure = you or ({"stood_still", "went_in"} <= signs if kind == "serve" else bool({"deep", "bounced"} & signs))
    out: dict[str, dict] = {}

    def put(k: str, x: float | None, lo: float, hi: float) -> None:
        """x فوق hi سليم، وتحت lo ملاحظة، وبينهم مو واضح."""
        if name in CHECKS[k][0]:
            out[k] = dict(v="unknown" if x is None or not np.isfinite(x) else "ok" if x > hi else "issue" if x < lo else "unknown", x=None if x is None or not np.isfinite(x) else round(float(x), 3))

    HW, FW, LH, RH = f"{hand}_wrist", f"{'left' if hand == 'right' else 'right'}_wrist", "left_hip", "right_hip"
    body = measure.measure(p, t, "smash", hand, net, fixed, high)["checks"]        # نفس قياس لف الكتوف والتوازن للسماش: هندسة الجسم وحدة
    for mine, theirs in (("turn", "not_side_on"), ("stay_up", "off_balance")):
        if name in CHECKS[mine][0]:
            out[mine] = dict(v=body[theirs]["v"], x=body[theirs].get("x"))
    up = lambda k: k[:, 1:3, 1].mean(1) - k[:, 0, 1]          # كم اليد فوق خط الحوض
    k = _cut(p, t, -1.2, -0.3, HW, LH, RH)
    put("serve_ready", None if k is None else float(np.quantile(up(k), 0.9)) / h, -measure.EPS, measure.EPS)
    a, b = _cut(p, t, -0.1, 0.05, LH, RH), _cut(p, t, 0.65, 0.85, LH, RH)
    go = None if not fixed or net not in ("up", "down") or a is None or b is None else float(np.median(a[..., 1]) - np.median(b[..., 1])) / h * (1 if net == "up" else -1)
    # من كاميرا واطية التقدم ما يبان. والإرسال اللي عرفناه لأنك تقدمت ما نحسب له التقدم علامة سليمة
    put("serve_step", go if high and you else None, 0.03, 0.1)
    k = _cut(p, t, -0.9, -0.3, HW, FW)
    put("two_hands", None if k is None else -float(np.quantile(np.linalg.norm(k[:, 0] - k[:, 1], axis=1), 0.3)) / h, -0.3, -0.18)
    return dict(kind=name, sure=sure, checks=out)
