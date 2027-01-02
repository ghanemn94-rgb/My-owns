"""كم نثق في كل رقم؟ الرقم المشكوك فيه ينكتب "تقريبي"، وما يصير مدح ولا أولوية ولا تمرين ولا كلام يقوله الكوتش."""

from __future__ import annotations

import numpy as np

from .metrics import METRICS, _parts, spread
from .view import COURT_SURE

SURE_ME = 0.6                      # أقل من كذا نسألك أي واحد أنت، وما نحسب النقطة في أرقامك
MIN_RALLIES, MIN_LIVE_S = 8, 90.0  # أقل لعب يكفي لأرقام التمركز
MIN_SHOTS = {"overhead_contact_h": 20, "ground_contact_h": 20, "ground_knee_deg": 20, "swing_ground": 20, "swing_overhead": 20,
             "overhead_pct": 30, "volley_pct": 30, "net_contact_pct": 30, "team_share": 30, "shots_per_rally": 10, "rally_s": 10}
# خطأ القياس نفسه، من مقارنة التطبيق بالحقيقة على المقاطع المرسومة. ما قسناه على جوال حقيقي للحين.
# الركبة هامشها كبير لأن الضربات الغلط تنحسب وأنت واقف: طلعت 149 والحقيقة 126
SLACK = {"net_pct": 8.0, "mid_pct": 6.0, "back_pct": 9.0, "partner_gap": 0.4, "unsync_pct": 8.0, "net_contact_pct": 10.0, "overhead_contact_h": 0.08, "ground_knee_deg": 15.0}
WHY = {
    "court": "ما تأكدنا من خطوط الملعب، فأرقام مكانك تقريبية.",
    "angle": "الكاميرا مو خلف الملعب، فأرقام مكانك تقريبية.",
    "moved": "الكاميرا تحركت وقت التصوير، فأرقام مكانك تقريبية.",
    "seen": "كنت برا الصورة جزء من وقت اللعب، فأرقام مكانك تقريبية. ميّل الجوال للأرض أكثر المرة الجاية.",
    "me": "ما تأكدنا أي واحد أنت في نقاط كثيرة، فأرقامك تقريبية.",
    "shots": "عدد الضربات طلع أكثر من المعقول. ممكن فيه شبك قدام الكاميرا أو ملاعب جنبكم، فأرقامك تقريبية. خل قدام الجوال زجاج مو شبك.",
    "off": "ما قدرنا نقيس مكانك في الجهتين، لأن الأماكن طلعت برا الملعب. غالبًا الكاميرا منخفضة. ارفع الجوال المرة الجاية.",
    "far": "ما قدرنا نقيس مكانك وأنت في الجهة البعيدة، لأن الكاميرا منخفضة. أرقام مكانك من الجهة القريبة بس.",
    "near": "ما قدرنا نقيس مكانك وأنت في الجهة القريبة. أرقام مكانك من الجهة البعيدة بس.",
    "few": "بعض الأرقام تقريبية لأن اللعب أو الضربات اللي شفناها قليلة.",
}


def crowded(rallies: list) -> bool:
    """ضربات متلاصقة أكثر من اللي يصير في لعب حقيقي. عند المحترفين 19% من الفواصل أقل من 0.8 ثانية، و43 ضربة بالدقيقة."""
    gap = np.array([b.t - a.t for S in rallies for a, b in zip(S, S[1:])])
    return len(gap) >= 40 and float((gap < 0.8).mean()) > 0.38 and 60 / gap.mean() > 58


def assess(R: list[dict], all_shots: list, metrics: dict, use_court: bool, grade: str, court_conf: float | None, moved: bool, lost: float, off: list[str] | tuple = ()) -> dict:
    """R: نقاطك المؤكدة بشكل metrics.compute. moved: الكاميرا انزاحت. lost: نسبة النقاط اللي ما تأكدنا مكانك فيها.
    يرجع approx {الرقم: [الأسباب]}، وmargin {الرقم: هامش الخطأ}، وwhy جمل تنعرض في التقرير."""
    P = [_parts(r) for r in R]
    here = [p for r, p in zip(R, P) if not r.get("off")]       # نقاط مكانك فيها مقيوس
    time = lambda P: sum(p["live"] / p["fps"] for p in P if p["fps"])
    live = time(P)
    n = sum(p["live"] for p in here)
    seen = sum(p["seen"] for p in here) / n if n else 0.0
    place = [k for k, bad in (("court", court_conf is None or court_conf < COURT_SURE), ("angle", grade == "B"), ("moved", moved), ("seen", bool(here) and seen < 0.85)) if bad]
    every = [k for k, bad in (("me", lost > 0.35), ("shots", crowded(all_shots))) if bad]
    approx: dict[str, list[str]] = {}
    for k, m in metrics.items():
        why = every + (place if METRICS[k][3] else [])
        if k in MIN_SHOTS and m["n"] < MIN_SHOTS[k] or k not in MIN_SHOTS and (len(here) < MIN_RALLIES or time(here) < MIN_LIVE_S):
            why = why + ["few"]
        if why:
            approx[k] = why
    s = spread(R, use_court)
    margin = {k: round(float(np.hypot(s.get(k, 0.0), SLACK.get(k, 0.0))), 2) for k in metrics}
    used = {w for v in approx.values() for w in v} | ({"off"} if len(off) == 2 else set(off))
    return dict(approx=approx, margin=margin, why=[WHY[k] for k in WHY if k in used], seen=round(seen, 2), live_s=round(live, 1), court_conf=court_conf)
