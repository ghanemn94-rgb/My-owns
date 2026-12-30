"""هندسة الملعب للمحرك: من أمتار إلى وصف موقف، ونرفض المستحيل. المقاسات من padel/court.py وحدود المناطق من padel/clip/tactics.py."""

from __future__ import annotations

from ..clip.options import EASY, HURRY, WAIT
from ..clip.tactics import NEAR, BACK, rivals_are
from ..court import NET, L, SERVICE, W

NET_MID = 0.88                 # متر: ارتفاع الشبكة في النص، من القانون
CORNER, EDGE = 2.0, 0.8        # متر: زاوية الملعب (تقسيمنا)، وخطأ القياس اللي نقبله برا الخطوط
TIGHT, FAR, GAP = 1.5, 3.5, 5.0      # متر عن الشبكة وبين الخصمين. تقريبي ومن اختيارنا
SHOULDER, HEAD = 0.82, 1.0     # من طول اللاعب


def zone(p: list[float] | None) -> str | None:
    """مكان لاعب في النص القريب (y من 10 إلى 20). None إذا المكان ما يصير."""
    if not p or not (-EDGE <= p[0] <= W + EDGE and NET - 0.3 <= p[1] <= L + EDGE):
        return None
    d = p[1] - NET
    return "net" if d < NEAR else "mid" if d <= BACK else "corner" if min(p[0], W - p[0]) <= CORNER and d >= L - NET - CORNER else "back"


def height(m: float | None, tall: float | None = None) -> str | None:
    """ارتفاع الكورة وقت الضربة. بدون طول اللاعب نعرف بس هل هي تحت الشبكة."""
    if m is None or not 0 <= m <= 6:
        return None
    if m < NET_MID:
        return "low"
    return None if not tall else "mid" if m < SHOULDER * tall else "high" if m <= HEAD * tall else "over"


def rivals(R: list[list[float]]) -> dict[str, str]:
    """وين الخصمين وكم بعدهم عن الشبكة. فاضي إذا ما شفنا الاثنين."""
    k = rivals_are(R)
    if k is None:
        return {}
    out = {"opp": {"back": "both_back", "net": "both_net", "split": "one_up"}[k]} if k != "mid" else {}
    if k == "net":
        d = [NET - r[1] for r in R]
        out["opp_spot"] = "wide" if abs(R[0][0] - R[1][0]) >= GAP else "tight" if max(d) <= TIGHT else "far" if min(d) >= FAR else "normal"
    return out


def mate(me: list[float] | None, p: list[float] | None) -> str | None:
    if not me or not p:
        return None
    return "back" if p[1] - me[1] > 2.5 else "up" if me[1] - p[1] > 2.5 else "wide" if min(p[0], W - p[0]) < 1.2 else "level"


def serve_in(x: float, y: float, server_x: float) -> bool | None:
    """هل نزل الإرسال في المربع المقابل؟ الإحداثيات من جهة المرسل (y أصغر من 10 عند الخصم). الخط داخل. None إذا قريب من الخط أكثر من خطأ القياس."""
    left = server_x > W / 2
    box = (0.0, W / 2) if left else (W / 2, W)
    d = min(x - box[0], box[1] - x, y - (NET - SERVICE), NET - y)
    return None if abs(d) < 0.15 else d > 0


def in_time(metres: float, seconds: float) -> str:
    """نفس حدود السرعة في تحليل المقطع: easy أو hurry أو no."""
    free = seconds - WAIT
    v = metres / free if free > 0 else 99.0
    return "easy" if v <= EASY else "hurry" if v <= HURRY else "no"


# وصفين ما يجتمعون في اللعب
CLASH = (
    ({"bounced": "no"}, {"glass": ("back", "side", "double")}, "glass_before_bounce"), ({"me": "net"}, {"glass": ("back", "double")}, "glass_at_net"), ({"phase": "serve"}, {"height": ("over", "high")}, "high_serve"),
    ({"landing": "out"}, {"bounced": ("once", "twice")}, "out_after_bounce"), ({"lob": "short"}, {"depth": ("deep",)}, "lob_depth"), ({"lob": "deep"}, {"depth": ("short",)}, "lob_depth"), ({"me": "net"}, {"glass_near": ("yes",)}, "glass_at_net"),
)


def impossible(s: dict) -> str | None:
    """سبب إن الموقف ما يصير، أو None."""
    for a, b, why in CLASH:
        if all(s.get(k) == v for k, v in a.items()) and all(s.get(k) in v for k, v in b.items()):
            return why
    return None
