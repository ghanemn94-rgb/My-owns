"""ملف اللاعب من كل مقاطعه: وش ثابت زين، وش يتكرر غلط، وش تغير. بدون أرقام تقييم، ومع كل كلمة كم مقطع وراها."""

from __future__ import annotations

from . import knowledge as K, kpi

SHOTS = ("smash", "bandeja", "vibora", "volley")
LAST = 5            # نحكم على آخر 5 مقاطع لكل ضربة، والقديم للتاريخ


def summarize(A: dict, r: dict) -> dict:
    """اللي ينحفظ مع المقطع في القاعدة، ويكفي لكل الصفحات."""
    from .clip.measure import groups

    S = groups(A)[A["shot"]]         # النوع الأكثر في المقطع. الباقي في التقرير بس
    V = {k: [s["values"][k] for s in S if s["values"].get(k) is not None] for k in {k for s in S for k in s["values"]}}
    return dict(kind="clip", shot=A["shot"], net=A["net"], hand=A["hand"], fixed=A["fixed"], fps=A["fps"], n=len(S), best=(r.get("film") or {}).get("shot") or A["shots"][0]["id"],
                checks={k: {x: c[x] for x in ("v", "ok", "issue", "seen", "why")} for k, c in A["summary"].items()}, priorities=[dict(mistake=p["mistake"], key=p["key"], sure=p["sure"]) for p in r["priorities"] if p.get("shot", A["shot"]) == A["shot"]],
                values={k: round(sorted(v)[len(v) // 2], 2) for k, v in V.items()}, ai=r["ai"], cost=r["cost"], kpi=kpi.rows(A))


def comparable(a: dict, b: dict) -> str:
    """فاضي إذا المقطعين ينقارنون، وإلا السبب: shot أو hand أو view."""
    return "shot" if a["shot"] != b["shot"] else "hand" if a["hand"] != b["hand"] else "view" if a["net"] != b["net"] else ""


def change(a: dict, b: dict) -> list[dict]:
    """وش تغير في كل مؤشر بين مقطعين. ضربة وحدة في أي مقطع = علامة أولية بس."""
    out = []
    for k, y in b["checks"].items():
        x = a["checks"].get(k)
        if not x or "unknown" in (x["v"], y["v"]):
            out.append(dict(key=k, v="unknown", sure=False))
            continue
        p, q = x["issue"] / max(x["seen"], 1), y["issue"] / max(y["seen"], 1)
        v = "same_ok" if x["v"] == y["v"] == "ok" else "better" if q < p - 0.3 else "worse" if q > p + 0.3 else "same"
        out.append(dict(key=k, v=v, a=x["issue"], na=x["seen"], b=y["issue"], nb=y["seen"], sure=min(x["seen"], y["seen"]) >= 2))
    return out


def build(clips: list[dict]) -> dict:
    """clips: صفوف المقاطع الجاهزة من الأقدم للأحدث."""
    clips = [c for c in clips if c["status"] == "done" and c["summary"].get("kind") == "clip"]
    out = dict(clips=len(clips), shots=sum(c["summary"]["n"] for c in clips), by=[], strong=[], weak=[], early=[], gaps=[])
    for shot in SHOTS:
        C = [c for c in clips if c["summary"]["shot"] == shot]
        if not C:
            out["gaps"].append(shot)
            continue
        new, keys = C[-LAST:], list(dict.fromkeys(k for c in C for k in c["summary"]["checks"]))
        rows = []
        for k in keys:
            S = [(c, c["summary"]["checks"][k]) for c in new if k in c["summary"]["checks"]]
            seen = [(c, x) for c, x in S if x["v"] != "unknown"]
            bad, good = [c for c, x in seen if x["issue"]], [c for c, x in seen if x["v"] == "ok"]
            row = dict(shot=shot, key=k, clips=len(seen), of=len(new), bad=len(bad), good=len(good), issue=sum(x["issue"] for _, x in seen), seen=sum(x["seen"] for _, x in seen), last=(seen[-1][0]["id"] if seen else None),
                       proof=[c["id"] for c in bad][-3:] or [c["id"] for c in good][-3:])
            m = K.mistake_for(shot, k)
            row["mistake"] = m["id"] if m else None
            # نقطة قوة أو ضعف لازم تتكرر في مقطعين، وأقل من كذا علامة أولية
            row["v"] = "unknown" if not seen else "weak" if len(bad) >= 2 and len(bad) >= len(good) else "strong" if len(good) >= 2 and not bad else "early_bad" if bad and len(bad) > len(good) else "early_good" if good and not bad else "mixed"
            # آخر مقطعين سليمين بعد غلط متكرر = تحسن
            last = [x["v"] for _, x in seen[-2:]]
            row["better"] = bool(bad) and last == ["ok", "ok"] and row["seen"] >= 4
            rows.append(row)
        for c in new:       # أغلاط شافها المحلل الذكي وما تنقاس من المفاصل
            for p in c["summary"]["priorities"]:
                if p["key"] is None:
                    r = next((r for r in rows if r["mistake"] == p["mistake"]), None)
                    if r is None:
                        rows.append(r := dict(shot=shot, key=None, mistake=p["mistake"], clips=0, of=len(new), bad=0, good=0, issue=0, seen=0, last=None, proof=[], v="early_bad", better=False))
                    if r["key"] is None:
                        r["clips"] += 1
                        r["bad"] += 1
                        r["proof"] = (r["proof"] + [c["id"]])[-3:]
                        r["last"] = c["id"]
                        r["v"] = "weak" if r["bad"] >= 2 else "early_bad"
        vals = {}
        for k in ("contact_h", "hand_up_s", "elbow_deg", "knee_deg", "speed"):
            v = [c["summary"]["values"][k] for c in new if k in c["summary"]["values"]]
            if len(v) >= 2:
                vals[k] = (min(v), max(v), len(v))
        out["by"].append(dict(shot=shot, clips=len(C), shots=sum(c["summary"]["n"] for c in C), last=C[-1], prev=next((c for c in reversed(C[:-1]) if not comparable(c["summary"], C[-1]["summary"])), None), rows=rows, values=vals, ids=[c["id"] for c in C]))
        for r in rows:
            if to := {"weak": "weak", "early_bad": "early", "strong": "strong"}.get(r["v"]):
                out[to].append(r)
    out["weak"].sort(key=lambda r: (r["better"], -r["bad"]))
    out["early"].sort(key=lambda r: -r["issue"])
    return out
