"""من ضربات متتابعة إلى نقاط: بداية، نهاية، ومن بدأ."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .court import SERVICE
from .shots import Shot

BREAK_S = 4.5        # أطول فاصل بين ضربتين في نفس النقطة (لوب عالي مع ارتداد)
SWAP_S = 3.5         # بين ضربة فريق وضربة الفريق الثاني. من 804 فواصل عند المحترفين، أقل من 1% أطول من كذا
SERVE_BREAK_S = 2.2  # إذا الضربة شكلها إرسال، فاصل أقصر يكفي


@dataclass
class Rally:
    id: str
    t0: float
    t1: float
    shots: list[Shot] = field(default_factory=list)
    conf: float = 0.5

    def as_dict(self) -> dict:
        d = asdict(self)
        d["shots"] = [s.as_dict() for s in self.shots]
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Rally":
        return cls(d["id"], d["t0"], d["t1"], [Shot(**s) for s in d["shots"]], d.get("conf", 0.5))


def looks_like_serve(s: Shot, others_x: list[float] | None = None) -> bool:
    return s.kind == "serve" or (s.kind in ("forehand", "other") and s.net_dist is not None and s.net_dist > SERVICE - 0.6 and (s.contact_h or 1) < 0.62)


def group(shots: list[Shot]) -> list[Rally]:
    runs: list[list[Shot]] = []
    for s in sorted(shots, key=lambda q: q.t):
        if runs:
            gap = s.t - runs[-1][-1].t
            # فاصل طويل ونفس الفريق: ممكن فاتتنا ضربة بينهم. فاصل طويل والفريق تغير: النقطة خلصت، والضربة من الوقت الميت
            if gap <= (BREAK_S if s.team == runs[-1][-1].team else SWAP_S) and not (gap > SERVE_BREAK_S and s.kind == "serve"):
                runs[-1].append(s)
                continue
        runs.append([s])
    out = []
    for r in runs:
        # ضربة وحدة ما تكفي إلا إذا كانت إرسال واضح (إيس أو خطأ من الرد)
        if len(r) < 2 and r[0].kind != "serve":
            continue
        alt = sum(a.team != b.team for a, b in zip(r, r[1:])) / max(1, len(r) - 1)
        conf = 0.35 + 0.25 * (r[0].kind == "serve") + 0.25 * alt + 0.15 * min(1, len(r) / 4)
        out.append(Rally(f"r{len(out) + 1:03d}", max(0.0, r[0].t - 1.2), r[-1].t + 1.8, r, round(conf, 2)))
    return out
