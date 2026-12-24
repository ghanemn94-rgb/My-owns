"""قبل وبعد: نفس الأولوية في مباراتين، مع مقطع من كل وحدة."""

from __future__ import annotations

from .. import benchmark, clips
from ..metrics import METRICS
from . import facts as F
from .plan import drills


def closer(before: float, after: float, ref: float) -> bool:
    """أقرب للمحترف بفرق يستاهل، مو تذبذب بسيط."""
    return abs(after - ref) < abs(before - ref) - 0.02 * abs(ref)


def _problem(a: dict, T: dict | None, evidence: list[str], targets: set[str]) -> tuple[str, str] | None:
    """وش المشكلة اللي وراء الأولوية؟ نعرفها من الأدلة، لأن العنوان يتغير من تقرير لتقرير.
    الضربة ممكن فيها أكثر من سبب، فنقدم السبب اللي تعالجه تمارين الأولوية."""
    sets = {("causes", k): v for k, v in T["causes"].items()} | {("better", k): v for k, v in T["better"].items()} if T else {}
    sets |= {("gap", r["key"]): F.evidence_for(a, r["key"], worst=True) for r in a["compare"] if r["status"] == "gap"}
    hits = {k: len(set(v) & set(evidence)) for k, v in sets.items()}
    hits = {k: n for k, n in hits.items() if n}
    return max(hits, key=lambda k: (k[1] in targets, hits[k]), default=None)


def _good_shot(T: dict, like: set[str]) -> str | None:
    """ضربة سليمة من نفس النوع."""
    ks = {k for _, group in F.GROUPS.values() if like & set(group) for k in group}
    q = [s for s in T["all_shots"] if s["kind"] in ks and s["quality"] >= 4 and s["cause"] == s["better"] == "none" and s["sure"] != "low"]
    return max(q, key=lambda s: s["quality"])["id"] if q else None


def before_after(a: dict, ra: dict | None, priorities: list[dict], b: dict, rb: dict | None, side: str) -> list[dict]:
    TA, TB = F.tally(a, ra) if ra else None, F.tally(b, rb) if rb else None
    out, seen, D = [], set(), drills()
    for p in priorities:
        pr = _problem(a, TA, p["evidence"], {t for d in p.get("drills", []) if d in D for t in D[d]["targets"]})
        if pr is None or pr in seen:
            continue
        kind, tag = pr
        if kind == "gap":
            va, vb = ({r["key"]: r["value"] for r in x["compare"]}.get(tag) for x in (a, b))
            if vb is None:
                continue
            name, unit = METRICS[tag][:2]
            better = closer(va, vb, benchmark.pro()["sides"][side]["metrics"][tag]["value"])
            old = next(e for e in p["evidence"] if e in F.evidence_for(a, tag, worst=True))
            new = next(iter(F.evidence_for(b, tag, worst=not better)), None)
            was, now = f"{name}: {F.fmt(va, unit)}", F.fmt(vb, unit)
        else:
            if not TB or not TB["sure"]:
                continue
            ia, ib = TA[kind][tag], TB[kind].get(tag, [])
            better = len(ib) / TB["sure"] < len(ia) / TA["sure"]
            old = next(e for e in p["evidence"] if e in ia)
            new = (_good_shot(TB, {s["kind"] for s in TA["all_shots"] if s["id"] in ia}) if better else None) or next(iter(ib), None)
            was, now = f"تكررت {len(ia)} من {TA['sure']} ضربة", f"{len(ib)} من {TB['sure']}"
        seen.add(pr)
        s0, s1 = clips.span(a, old), clips.span(b, new) if new else None
        if s0:
            out.append(dict(title=p["title"], was=was, now=now, better=better, before=s0, after=s1, fixed_shot=bool(kind != "gap" and new and new not in ib)))
    return out
