"""كل أرقام التقرير تنحسب هنا، لك وللمحترفين بنفس الكود."""

from __future__ import annotations

from collections import Counter

import numpy as np

from .court import NET, L
from .rallies import SWAP_S
from .tracks import I, Tracks, smooth, speed

NET_ZONE, BACK_ZONE = 4.0, 7.0
OFF = 0.12         # أكثر من كذا من الأماكن ورا الجدار: قياس الجهة كله ما ينفع

# المفتاح: (الاسم، الوحدة، الأفضل، يحتاج ملعب، شرح)
#  الأفضل: up / down / pro (الأقرب للمحترف أفضل) / info
METRICS: dict[str, tuple[str, str, str, bool, str]] = {
    "net_pct": ("وقتك عند الشبكة", "%", "up", True, "نسبة وقت اللعب وأنت أقرب من 4 متر للشبكة"),
    "mid_pct": ("وقتك بنص الملعب", "%", "down", True, "بين 4 و7 متر من الشبكة"),
    "back_pct": ("وقتك في الخلف", "%", "info", True, "أبعد من 7 متر عن الشبكة"),
    "net_dist": ("بُعدك المعتاد عن الشبكة", "م", "info", True, "نص الوقت أقرب من هذا الرقم ونصه أبعد"),
    "partner_gap": ("المسافة بينك وبين شريكك", "م", "pro", True, "أغلب وقت اللعب"),
    "unsync_pct": ("واحد قدام والثاني ورا", "%", "down", True, "وقت ما بينكم أكثر من 2.5 متر قدام وورا"),
    "dist_per_min": ("المسافة بالدقيقة وقت اللعب", "م/د", "info", True, "كم تتحرك فعليًا والكرة شغالة"),
    "speed_p95": ("سرعتك القصوى المعتادة", "م/ث", "info", True, "أسرع 5% من حركتك"),
    "shots_per_rally": ("ضرباتك في النقطة", "", "info", False, "متوسط عدد ضرباتك في كل نقطة"),
    "team_share": ("نصيبك من ضربات فريقك", "%", "info", False, "50% يعني متساوين"),
    "overhead_pct": ("الضربات فوق الراس", "%", "info", False, "من مجموع ضرباتك بدون الإرسال"),
    "volley_pct": ("الفولي", "%", "info", True, "من مجموع ضرباتك بدون الإرسال"),
    "net_contact_pct": ("ضرباتك من عند الشبكة", "%", "up", True, "ضربات تلامس الكرة فيها أقرب من 4 متر"),
    "rally_s": ("طول النقطة المعتاد", "ث", "info", False, "من الإرسال لآخر ضربة"),
    "overhead_contact_h": ("كم ترفع يدك في الضربة العالية", "× طولك", "info", False, "لحظة ضرب الكرة"),
    "ground_contact_h": ("ارتفاع الكرة في الضربات الأرضية", "× طولك", "info", False, "لحظة ضربها، فورهاند وباكهاند"),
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
    "ground_knee_deg": ("تنزل للكرة زين", "", "اثنِ ركبك أكثر"),
}
FATIGUE_KEYS = ("dist_per_min", "speed_p95", "net_pct", "ground_knee_deg")


def _pct(m: np.ndarray, w: np.ndarray) -> float:
    return float(100 * np.average(m, weights=w)) if w.sum() else float("nan")


def in_play(shots: list, t: np.ndarray) -> np.ndarray:
    """وين نضمن إن الكرة شغالة؟ بين ضربة فريق ورد الفريق الثاني، وثانية بعد آخر ضربة.

    ضربتين ورا بعض من نفس الفريق يعني يا فاتتنا ضربة يا وحدة منهم طلعت من الوقت الميت. وقتها ما نقيس مكانك.
    """
    on, S = np.zeros(len(t), bool), sorted(shots, key=lambda s: s.t)
    for i, (a, b) in enumerate(zip(S, S[1:])):
        if a.team != b.team and b.t - a.t <= SWAP_S:
            on |= (t >= a.t) & (t <= b.t + (1.0 if i == len(S) - 2 else 0.0))
    return on


def rally_positions(tr: Tracks, p: int, mate: int | None) -> dict[str, np.ndarray]:
    n = max(1, int(round(tr.fps * 0.3)))
    xy = smooth(tr.xy[:, p], n)
    out = dict(xy=xy, net=np.abs(xy[:, 1] - NET), v=np.clip(speed(xy, tr.t), 0, 8))
    if mate is not None:
        m = smooth(tr.xy[:, mate], n)
        out["gap"] = np.linalg.norm(xy - m, axis=1)
        out["dy"] = np.abs(xy[:, 1] - m[:, 1])
    return out


def off_ends(cuts: list[Tracks]) -> list[str]:
    """أي جهة أماكنها مستحيلة؟ ما أحد يوقف ورا الزجاج. لو تكررت فالقياس غلط في هالجهة، وما نكتب أرقامها.

    يصير مع الكاميرا المنخفضة: الجهة البعيدة مضغوطة في كم بكسل، وبكسل واحد يساوي متر."""
    out = []
    for name, a in (("near", 0), ("far", 2)):
        xy = np.concatenate([w.xy[:, a:a + 2].reshape(-1, 2) for w in cuts] or [np.zeros((0, 2))])
        xy = xy[~np.isnan(xy).any(1)]
        if len(xy) >= 60 and float(((np.abs(xy[:, 1] - NET) > L - NET + 0.6) | (np.abs(xy[:, 0] - 5) > 5.6)).mean()) > OFF:
            out.append(name)
    return out


def _long(m: np.ndarray, n: float) -> np.ndarray:
    """نخلي بس الفترات المتصلة اللي أطول من n لقطة."""
    e = np.flatnonzero(np.diff(np.r_[False, m, False].astype(int)))
    out = np.zeros(len(m), bool)
    for a, b in zip(e[::2], e[1::2]):
        out[a:b] = b - a > n
    return out


def _parts(r: dict) -> dict:
    """كل اللي نحتاجه من نقطة وحدة، عشان نجمعه أكثر من مرة بسرعة."""
    q = rally_positions(r["tracks"], r["player"], r.get("mate"))
    on = in_play(r["shots"], r["tracks"].t) if len(r["shots"]) > 1 else np.zeros(len(r["tracks"].t), bool)
    seen = ~np.isnan(q["net"])
    if (r.get("blind") or L) < L - 0.4:     # آخر الملعب برا الصورة: إذا اختفيت والكرة شغالة، فأنت هناك
        q["net"] = np.where(seen, q["net"], np.where(_long(~seen, r["tracks"].fps / 2), L - NET - 1.5, np.nan))
    out = {k: q[k][on & ~np.isnan(q[k])] if k in q and not r.get("off") else np.zeros(0) for k in ("net", "v", "gap", "dy")}
    mine = [s for s in r["shots"] if s.player == r["player"]]
    return out | dict(mine=mine, off=bool(r.get("off")), team=sum(s.player in (r["player"], r.get("mate")) for s in r["shots"]), dur=r["t1"] - r["t0"], live=int(on.sum()), seen=int((on & seen).sum()), fps=r["tracks"].fps)


def compute(rallies: list[dict], use_court: bool = True) -> dict:
    """rallies: [{tracks, player, mate, shots:[Shot], t0, t1, blind?}]. يرجع {المفتاح: {value, n}}.

    blind: y اللي بعدها الملعب برا الصورة، إذا كنت في الجهة القريبة."""
    return _reduce([_parts(r) for r in rallies], use_court)


def spread(rallies: list[dict], use_court: bool = True, rounds: int = 100) -> dict[str, float]:
    """كم يتغير كل رقم لو لعبت نقاط ثانية؟ نعيد الحساب على نقاط مختارة عشوائيًا. الناتج نص عرض نطاق 95%."""
    P, g = [_parts(r) for r in rallies], np.random.default_rng(0)
    if len(P) < 3:
        return {}
    runs = [_reduce([P[i] for i in g.integers(0, len(P), len(P))], use_court, floor=0) for _ in range(rounds)]
    out = {}
    for k in METRICS:
        v = [r[k]["value"] for r in runs if k in r]
        if len(v) > rounds / 2:
            out[k] = round(2 * float(np.std(v)) * float(np.sqrt(len(P) / (len(P) - 1))), 3)
    return out


def _reduce(P: list[dict], use_court: bool, floor: int = 1) -> dict:
    mine = [s for p in P for s in p["mine"]]
    team, per, dur = sum(p["team"] for p in P), [len(p["mine"]) for p in P], [p["dur"] for p in P]
    A = {k: np.concatenate([p[k] for p in P]) if P else np.zeros(0) for k in ("net", "v", "gap", "dy")}
    out: dict[str, dict] = {}

    def put(k: str, v: float, n: int, min_n: int) -> None:
        if n >= max(1, min_n * floor) and np.isfinite(v) and (use_court or not METRICS[k][3]):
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
        at = [s for p in P if not p["off"] for s in p["mine"] if s.kind != "serve"]
        if at:
            put("volley_pct", 100 * sum("volley" in s.kind for s in at) / len(at), len(at), 20)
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
        if r.get("off"):
            continue
        xy = r["tracks"].xy[in_play(r["shots"], r["tracks"].t), r["player"]]
        xy = xy[~np.isnan(xy).any(1)]
        far = xy[:, 1] < NET
        x, y = np.where(far, 10 - xy[:, 0], xy[:, 0]), np.where(far, NET - xy[:, 1], xy[:, 1] - NET)
        H += np.histogram2d(y, x, bins=bins[::-1], range=((0, 10), (0, 10)))[0]
    return (H / H.sum()).round(4).tolist() if H.sum() else []


def rally_pos(r: dict) -> dict:
    """أرقام تمركز لنقطة وحدة، عشان نختار مقطع يثبت كل ملاحظة."""
    if r.get("off"):
        return {}
    q = rally_positions(r["tracks"], r["player"], r.get("mate"))
    on = in_play(r["shots"], r["tracks"].t)
    q = {k: np.where(on, v, np.nan) for k, v in q.items() if k != "xy"}
    n = q["net"][~np.isnan(q["net"])]
    if len(n) < 10:
        return {}
    out = dict(net_pct=100 * float((n < NET_ZONE).mean()), mid_pct=100 * float(((n >= NET_ZONE) & (n < BACK_ZONE)).mean()))
    if "dy" in q and (~np.isnan(q["dy"])).sum() > 10:
        out["unsync_pct"] = 100 * float((q["dy"][~np.isnan(q["dy"])] > 2.5).mean())
        out["partner_gap"] = float(np.nanmedian(q["gap"]))
    return {k: round(v, 1) for k, v in out.items()}
