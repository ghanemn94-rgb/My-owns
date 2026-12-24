"""قياس الدقة على مقطع معلّم يدويًا، والمقارنة بالساعة وبدونها.

ملف التعليم CSV، كل سطر واحد من:
    rally,بداية,نهاية
    shot,وقت,me|partner|them,نوع الضربة
    me,وقت,x,y            (مكان قدميك نسبة من الصورة 0 إلى 1)
    span,من,إلى           (الجزء المعلّم. بدونه نحسب من أول سطر لآخر سطر)
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from .court import Court
from .players import Window
from .storage import MatchFiles
from .tracks import feet_px

TARGETS = {"rally": 0.90, "hit_f1": 0.85, "kind": 0.80, "tracked": 0.95, "pos_m": 0.5}
NAMES = {"rally": "تحديد النقاط", "hit_f1": "كشف الضربات (F1)", "mine_f1": "ضرباتك أنت (F1)", "kind": "نوع الضربة", "tracked": "تتبعك أنت", "pos_m": "خطأ الموقع (متر)"}


def load_labels(path: Path) -> dict:
    L: dict = dict(rally=[], shot=[], me=[], span=None)
    for n, r in enumerate(csv.reader(open(path, encoding="utf-8-sig")), 1):
        r = [x.strip() for x in r]
        if not r or not r[0] or r[0].startswith("#"):
            continue
        try:
            if r[0] == "rally":
                L["rally"].append((_t(r[1]), _t(r[2])))
            elif r[0] == "span":
                L["span"] = (_t(r[1]), _t(r[2]))
            elif r[0] == "shot" and r[2] in ("me", "partner", "them"):
                L["shot"].append((_t(r[1]), r[2], r[3] if len(r) > 3 else ""))
            elif r[0] == "me":
                L["me"].append((_t(r[1]), float(r[2]), float(r[3])))
            else:
                raise ValueError
        except (ValueError, IndexError):
            raise ValueError(f"سطر {n} في ملف التعليم غير مفهوم: {','.join(r)}") from None
    ts = [x for a in L["rally"] for x in a] + [s[0] for s in L["shot"]]
    if not ts:
        raise ValueError("ملف التعليم فاضي")
    L["span"] = L["span"] or (min(ts) - 1, max(ts) + 1)
    return L


def _t(x: str) -> float:
    """12.5 أو 3:07.2 أو 1:02:03."""
    v = 0.0
    for p in x.split(":"):
        v = v * 60 + float(p)
    return v


def _match(got: list[float], true: list[float], tol: float) -> list[tuple[int, int]]:
    pairs = sorted((abs(g - t), i, j) for i, g in enumerate(got) for j, t in enumerate(true) if abs(g - t) <= tol)
    a, b, out = set(), set(), []
    for _, i, j in pairs:
        if i not in a and j not in b:
            a.add(i), b.add(j), out.append((i, j))
    return out


def f1(got: list[float], true: list[float], tol: float = 0.25) -> float | None:
    return round(2 * len(_match(got, true, tol)) / (len(got) + len(true)), 3) if got or true else None


def score(analysis: dict, labels: dict, files: MatchFiles | None = None) -> dict:
    a, b = labels["span"]
    R = [r for r in analysis["rallies"] if r["t1"] > a and r["t0"] < b]
    out: dict = {}
    if labels["rally"]:
        iou = lambda r, q: max(0.0, min(r["t1"], q[1]) - max(r["t0"], q[0])) / max(1e-6, max(r["t1"], q[1]) - min(r["t0"], q[0]))
        used: set[int] = set()
        for q in labels["rally"]:
            k = max(range(len(R)), key=lambda i: iou(R[i], q) if i not in used else -1, default=None)
            if k is not None and k not in used and iou(R[k], q) >= 0.5:
                used.add(k)
        out["rally"] = round(2 * len(used) / (len(R) + len(labels["rally"])), 3)
    S = [(s, r) for r in R for s in r["shots"] if a <= s["t"] <= b]
    if labels["shot"]:
        gt, tt = [s["t"] for s, _ in S], [s[0] for s in labels["shot"]]
        out["hit_f1"] = f1(gt, tt)
        out["mine_f1"] = f1([s["t"] for s, r in S if s["player"] == r["me"]], [s[0] for s in labels["shot"] if s[1] == "me"])
        k = [(S[i][0]["kind"], labels["shot"][j][2]) for i, j in _match(gt, tt, 0.25) if labels["shot"][j][2]]
        if k:
            out["kind"] = round(float(np.mean([_same(x, y) for x, y in k])), 3)
    if labels["me"] and files is not None:
        ok, err = [], []
        W, H = analysis["size"]
        court = Court.from_dict(analysis["court"]) if analysis.get("court") else None
        for t, x, y in labels["me"]:
            r = next((r for r in R if r["t0"] <= t <= r["t1"]), None)
            if r is None or r["me"] is None or not files.has(f"rallies/{r['id']}.npz"):
                continue
            tr = Window.load(files.path(f"rallies/{r['id']}.npz")).tracks
            i = int(np.argmin(np.abs(tr.t - t)))
            f = feet_px(tr.kps[i])
            c = np.linalg.norm(f - [x * W, y * H], axis=1)
            ok.append(not np.isnan(c[r["me"]]) and np.nanargmin(c) == r["me"])
            if ok[-1] and court is not None:
                err.append(float(np.linalg.norm(tr.xy[i, r["me"]] - court.to_m(np.array([[x * W, y * H]]))[0])))
        if ok:
            out["tracked"] = round(float(np.mean(ok)), 3)
        if err:
            out["pos_m"] = round(float(np.median(err)), 2)
    return out


def _same(a: str, b: str) -> bool:
    """البانديخا والفيبورا والسماش كلها overhead عند النموذج، والتفريق بينها من المحلل الذكي."""
    g = lambda k: "overhead" if k in ("smash", "bandeja", "vibora", "overhead") else "forehand" if k == "return" else k
    return g(a) == g(b) or "return" in (a, b) and {g(a), g(b)} <= {"forehand", "backhand"}


def table(cols: dict[str, dict]) -> str:
    """جدول للطباعة: كل عمود تشغيلة (بدون ساعة، مع الساعة)."""
    out = ["| القياس | الهدف | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
    for k, n in NAMES.items():
        if any(k in c for c in cols.values()):
            tg = TARGETS.get(k)
            cell = lambda v: "–" if v is None else (f"{v:.2f}" if k == "pos_m" else f"{100 * v:.0f}%") + ("" if tg is None else " ✓" if (v <= tg if k == "pos_m" else v >= tg) else " ✗")
            out.append(f"| {n} | {'–' if tg is None else f'{tg} م أو أقل' if k == 'pos_m' else f'{100 * tg:.0f}%'} | " + " | ".join(cell(c.get(k)) for c in cols.values()) + " |")
    return "\n".join(out)
