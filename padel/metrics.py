"""كل أرقام التقرير تنحسب هنا، لك وللمحترفين بنفس الكود."""

from __future__ import annotations

from collections import Counter

import numpy as np

from .court import NET
from .tracks import I, Tracks, smooth, speed

NET_ZONE, BACK_ZONE = 4.0, 7.0

# المفتاح: (الاسم، الوحدة، الأفضل، يحتاج ملعب، شرح)
#  الأفضل: up / down / pro (الأقرب للمحترف أفضل) / info
METRICS: dict[str, tuple[str, str, str, bool, str]] = {
    "net_pct": ("وقتك عند الشبكة", "%", "up", True, "نسبة وقت اللعب وأنت أقرب من 4 متر للشبكة"),
    "mid_pct": ("وقتك في منطقة الضياع", "%", "down", True, "بين 4 و7 متر من الشبكة: لا دفاع ولا هجوم"),
    "back_pct": ("وقتك في الخلف", "%", "info", True, "أبعد من 7 متر عن الشبكة"),
    "net_dist": ("بُعدك الوسيط عن الشبكة", "م", "info", True, "نص الوقت أقرب من هذا الرقم ونصه أبعد"),
    "partner_gap": ("المسافة بينك وبين شريكك", "م", "pro", True, "الوسيط وقت اللعب"),
    "unsync_pct": ("وقت ما تتحركون سوا", "%", "down", True, "واحد قدام والثاني ورا بفرق أكثر من 2.5 متر"),
    "dist_per_min": ("المسافة بالدقيقة وقت اللعب", "م/د", "info", True, "كم تتحرك فعليًا والكرة شغالة"),
    "speed_p95": ("سرعتك القصوى المعتادة", "م/ث", "info", True, "أسرع 5% من حركتك"),
    "shots_per_rally": ("ضرباتك في النقطة", "", "info", False, "متوسط عدد ضرباتك في كل نقطة"),
    "team_share": ("نصيبك من ضربات فريقك", "%", "info", False, "50% يعني متساوين"),
    "overhead_pct": ("الضربات فوق الراس", "%", "info", False, "من مجموع ضرباتك بدون الإرسال"),
    "volley_pct": ("الفولي", "%", "info", True, "من مجموع ضرباتك بدون الإرسال"),
    "net_contact_pct": ("ضرباتك من عند الشبكة", "%", "up", True, "ضربات تلامس الكرة فيها أقرب من 4 متر"),
    "rally_s": ("طول النقطة الوسيط", "ث", "info", False, "من الإرسال لآخر ضربة"),
    "overhead_contact_h": ("ارتفاع التماس فوق الراس", "× طولك", "up", False, "كل ما كان أعلى، صارت الضربة أسهل للتوجيه"),
    "ground_contact_h": ("ارتفاع التماس في الضربات الأرضية", "× طولك", "info", False, "فورهاند وباكهاند"),
    "ground_knee_deg": ("زاوية الركبة في الضربات الأرضية", "°", "down", False, "أصغر يعني ثنيت ركبتك أكثر. 180 يعني واقف"),
    "swing_ground": ("سرعة يدك في الضربات الأرضية", "طول/ث", "info", False, "تقديرية من الصورة"),
    "swing_overhead": ("سرعة يدك فوق الراس", "طول/ث", "info", False, "تقديرية من الصورة"),
}
# عنوان مفهوم لكل مقياس: (إذا كان زين، إذا رقمك أقل من اللازم، إذا رقمك أعلى من اللازم)
PHRASES = {
    "net_pct": ("حضورك عند الشبكة قوي", "قرّب للشبكة أكثر", ""),
    "mid_pct": ("ما تضيع بنص الملعب", "", "لا توقف بنص الملعب"),
    "partner_gap": ("مسافتك مع شريكك مضبوطة", "افتح مسافة بينك وبين شريكك", "قرّب من شريكك"),
    "unsync_pct": ("تتحركون سوا أنت وشريكك", "", "تحركوا سوا قدام وورا"),
    "net_contact_pct": ("تضرب من عند الشبكة كثير", "اكسب كرات أكثر من عند الشبكة", ""),
    "overhead_contact_h": ("تضرب الكرة العالية من فوق", "اضرب الكرة العالية من نقطة أعلى", ""),
    "ground_knee_deg": ("تنزل للكرة زين", "", "اثنِ ركبك أكثر"),
}
FATIGUE_KEYS = ("dist_per_min", "speed_p95", "net_pct", "ground_knee_deg")


def _pct(m: np.ndarray, w: np.ndarray) -> float:
    return float(100 * np.average(m, weights=w)) if w.sum() else float("nan")


def rally_positions(tr: Tracks, p: int, mate: int | None) -> dict[str, np.ndarray]:
    n = max(1, int(round(tr.fps * 0.3)))
    xy = smooth(tr.xy[:, p], n)
    out = dict(xy=xy, net=np.abs(xy[:, 1] - NET), v=np.clip(speed(xy, tr.t), 0, 8))
    if mate is not None:
        m = smooth(tr.xy[:, mate], n)
        out["gap"] = np.linalg.norm(xy - m, axis=1)
        out["dy"] = np.abs(xy[:, 1] - m[:, 1])
    return out


def compute(rallies: list[dict], use_court: bool = True) -> dict:
    """rallies: [{tracks, player, mate, shots:[Shot], t0, t1}]. يرجع {المفتاح: {value, n}}."""
    P: dict[str, list[np.ndarray]] = {k: [] for k in ("net", "v", "gap", "dy")}
    mine, team, per, dur = [], 0, [], []
    for r in rallies:
        q = rally_positions(r["tracks"], r["player"], r.get("mate"))
        for k in P:
            if k in q:
                P[k].append(q[k])
        sm = [s for s in r["shots"] if s.player == r["player"]]
        mine += sm
        team += len([s for s in r["shots"] if s.player in (r["player"], r.get("mate"))])
        per.append(len(sm))
        dur.append(r["t1"] - r["t0"])
    A = {k: np.concatenate(v)[~np.isnan(np.concatenate(v))] if v else np.array([]) for k, v in P.items()}
    out: dict[str, dict] = {}

    def put(k: str, v: float, n: int, min_n: int) -> None:
        if n >= min_n and np.isfinite(v) and (use_court or not METRICS[k][3]):
            out[k] = dict(value=round(float(v), 2), n=int(n))

    nn = len(A["net"])
    if nn:
        put("net_pct", 100 * (A["net"] < NET_ZONE).mean(), nn, 150)
        put("mid_pct", 100 * ((A["net"] >= NET_ZONE) & (A["net"] < BACK_ZONE)).mean(), nn, 150)
        put("back_pct", 100 * (A["net"] >= BACK_ZONE).mean(), nn, 150)
        put("net_dist", np.median(A["net"]), nn, 150)
    if len(A["gap"]):
        put("partner_gap", np.median(A["gap"]), len(A["gap"]), 150)
        put("unsync_pct", 100 * (A["dy"] > 2.5).mean(), len(A["dy"]), 150)
    if len(A["v"]):
        put("dist_per_min", 60 * A["v"].mean(), len(A["v"]), 150)
        put("speed_p95", np.percentile(A["v"], 95), len(A["v"]), 150)
    play = [s for s in mine if s.kind != "serve"]
    if per:
        put("shots_per_rally", np.mean(per), len(per), 5)
        put("rally_s", np.median(dur), len(dur), 5)
    if team:
        put("team_share", 100 * len(mine) / team, team, 20)
    over = [s for s in play if s.kind in ("overhead", "bandeja", "vibora", "smash")]
    ground = [s for s in play if s.kind in ("forehand", "backhand", "return", "glass_defense", "bajada")]
    if play:
        put("overhead_pct", 100 * len(over) / len(play), len(play), 20)
        put("volley_pct", 100 * sum("volley" in s.kind for s in play) / len(play), len(play), 20)
        nd = [s.net_dist for s in play if s.net_dist is not None and np.isfinite(s.net_dist)]
        if nd:
            put("net_contact_pct", 100 * np.mean(np.array(nd) < NET_ZONE), len(nd), 20)
    med = lambda L, a: [getattr(s, a) for s in L if getattr(s, a) is not None and np.isfinite(getattr(s, a))]
    for k, L, a in (("overhead_contact_h", over, "contact_h"), ("ground_contact_h", ground, "contact_h"), ("ground_knee_deg", ground, "knee_deg"),
                    ("swing_ground", ground, "swing"), ("swing_overhead", over, "swing")):
        v = med(L, a)
        if v:
            put(k, np.median(v), len(v), 6)
    return out


def shot_mix(shots: list) -> dict[str, int]:
    return dict(Counter(s.kind for s in shots).most_common())


def fatigue(rallies: list[dict], use_court: bool = True) -> dict:
    """أول ثلث مقابل آخر ثلث. يحتاج 15 نقطة على الأقل."""
    if len(rallies) < 15:
        return {}
    k = len(rallies) // 3
    a, b = compute(rallies[:k], use_court), compute(rallies[-k:], use_court)
    return {m: dict(first=a[m]["value"], last=b[m]["value"]) for m in FATIGUE_KEYS if m in a and m in b}


def heatmap(rallies: list[dict], bins=(10, 10)) -> list[list[float]]:
    """توزيع وقوفك في نص ملعبك، محوّل دايمًا كأنك أنت الأقرب للكاميرا (الشبكة فوق)."""
    H = np.zeros(bins[::-1])
    for r in rallies:
        xy = r["tracks"].xy[:, r["player"]]
        xy = xy[~np.isnan(xy).any(1)]
        far = xy[:, 1] < NET
        x, y = np.where(far, 10 - xy[:, 0], xy[:, 0]), np.where(far, NET - xy[:, 1], xy[:, 1] - NET)
        H += np.histogram2d(y, x, bins=bins[::-1], range=((0, 10), (0, 10)))[0]
    return (H / H.sum()).round(4).tolist() if H.sum() else []


def rally_pos(r: dict) -> dict:
    """أرقام تمركز لنقطة وحدة، عشان نختار مقطع يثبت كل ملاحظة."""
    q = rally_positions(r["tracks"], r["player"], r.get("mate"))
    n = q["net"][~np.isnan(q["net"])]
    if len(n) < 10:
        return {}
    out = dict(net_pct=100 * float((n < NET_ZONE).mean()), mid_pct=100 * float(((n >= NET_ZONE) & (n < BACK_ZONE)).mean()))
    if "dy" in q and (~np.isnan(q["dy"])).sum() > 10:
        out["unsync_pct"] = 100 * float((q["dy"][~np.isnan(q["dy"])] > 2.5).mean())
        out["partner_gap"] = float(np.nanmedian(q["gap"]))
    return {k: round(v, 1) for k, v in out.items()}
