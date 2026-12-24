"""يبني pro.json من تعليمات PadelTracker100. شغله: python -m padel.benchmark.build <مجلد labels>"""

from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .. import metrics, shots
from ..tracks import I, Tracks
from . import pt100

OUT = Path(__file__).with_name("pro.json")
KIND = {"Forehand": "forehand", "Backhand": "backhand", "Smash": "overhead", "Serve": "serve", "Dropshot": "other", "Other": "other"}
STEP = 2  # 15 لقطة بالثانية، مثل تحليل الفيديو


def sides(tr: Tracks) -> dict[int, tuple[str, int, int]]:
    """{اللاعب: (الجهة، شريكه، الفريق)} حسب مكانه أغلب النقطة. البعيد يمينه على يسار الصورة."""
    med = np.nanmedian(tr.xy, axis=0)
    out = {}
    for team, far in ((0, False), (1, True)):
        ps = [p for p in range(4) if not np.isnan(med[p, 0]) and (med[p, 1] < 10) == far]
        if len(ps) == 2:
            a, b = sorted(ps, key=lambda p: med[p, 0] * (-1 if far else 1))
            out[a], out[b] = ("left", b, team), ("right", a, team)
    return out


def one(root_name: tuple[str, str]) -> dict:
    root, name = root_name
    m = pt100.load(Path(root), name)
    tr, groups, rows, cont = m["tracks"], [], [], []
    for a, b, R in pt100.rallies(m):
        H = pt100.hitters(m, R)
        sub = Tracks(tr.t[a:b:STEP], tr.kps[a:b:STEP], tr.xy[a:b:STEP], tr.height_px[a:b:STEP])
        votes = np.zeros((4, 2))
        near = {}
        for k, (p, f, _) in enumerate(H):
            if p >= 0:
                near[k] = int(np.argmin(np.linalg.norm(tr.kps[f, p][[I["left_wrist"], I["right_wrist"]], :2] - m["ball"][f], axis=1)))
                votes[p, near[k]] += 1
        hands = ["left" if v[0] > v[1] + 1 else "right" for v in votes]
        feats = np.stack([shots.pose_trajectory(sub, p, hands[p]) for p in range(4)], 1)
        ev, S = [], []
        for k, (s, (p, f, d)) in enumerate(zip(R, H)):
            if p < 0:
                continue
            i = min((f - a) // STEP, len(sub.t) - 1)
            ev.append((i, p))
            q = shots.features(tr, f, p, hands[p])
            kind = KIND[s[0]]
            if kind in ("forehand", "backhand") and q["net_dist"] < shots.VOLLEY_ZONE:
                kind += "_volley"
            S.append(shots.Shot(f"{name}-{a}-{k}", float(tr.t[f]), p, int(tr.xy[f, p, 1] < 10), kind, 1.0, net_dist=q["net_dist"], x=q["x"],
                                contact_h=q["contact_h"], knee_deg=q["knee_deg"], swing=q["swing"], prep_s=q["prep_s"]))
            if s[0] in ("Forehand", "Backhand", "Smash", "Serve") and d < 0.6:
                rows.append((np.r_[feats[i, p], float(k == 0)], shots.CLASSES.index(KIND[s[0]])))
        cont.append((feats, ev, sub.t, sub.team))
        for p, (side, mate, team) in sides(sub).items():
            groups.append(dict(side=side, end="far" if team else "near", rally=dict(tracks=sub, player=p, mate=mate, shots=S, t0=tr.t[a], t1=tr.t[b] - 1)))
    return dict(name=name, groups=groups, rows=rows, contact=cont)


def contact_xy(cont: list, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    rng, X, y = np.random.default_rng(seed), [], []
    for F, ev, _, _ in cont:
        lab = np.zeros(F.shape[:2], int)
        for i, p in ev:
            seg = lab[max(0, i - 2):i + 3, p]
            seg[seg == 0] = -1
        for i, p in ev:
            lab[i, p] = 1
        for p in range(4):
            pos, neg = np.flatnonzero(lab[:, p] == 1), np.flatnonzero(lab[:, p] == 0)
            neg = rng.choice(neg, min(len(neg), len(pos) * 8 + 10), replace=False)
            X += [F[pos, p], F[neg, p]]
            y += [np.ones(len(pos), int), np.zeros(len(neg), int)]
    return np.concatenate(X), np.concatenate(y)


def eval_contact(mod: shots.Linear, cont: list, audio: float, noise: float) -> dict:
    """audio: نسبة الضربات المسموعة. noise: أصوات غريبة بالثانية."""
    r, tp, fp, fn, right = np.random.default_rng(1), 0, 0, 0, 0
    for F, ev, t, team in cont:
        Z = mod.logits(F.reshape(-1, F.shape[-1]))
        L = (Z[:, 1] - Z[:, 0]).reshape(F.shape[:2])
        on = None
        if audio:
            on = np.r_[[t[i] + r.normal(0, 0.03) for i, _ in ev if r.random() < audio], r.uniform(t[0], t[-1], r.poisson(noise * (t[-1] - t[0])))]
        used: set[int] = set()
        for i, p, _ in shots.decode(t, L, team, on):
            c = [k for k, e in enumerate(ev) if k not in used and abs(e[0] - i) <= 3]
            if c:
                used.add(c[0])
                tp += 1
                right += ev[c[0]][1] == p
            else:
                fp += 1
        fn += len(ev) - len(used)
    return dict(f1=round(2 * tp / (2 * tp + fp + fn), 3), hitter=round(right / max(tp, 1), 3))


def _model(m: shots.Linear) -> dict:
    return dict(mu=m.mu.round(4).tolist(), sd=m.sd.round(4).tolist(), W=m.W.round(4).tolist())


def build(root: Path) -> dict:
    with ProcessPoolExecutor(2) as ex:
        ms = list(ex.map(one, [(str(root), n) for n in pt100.MATCHES]))
    out: dict = dict(
        source="PadelTracker100, doi:10.5281/zenodo.17020011, CC BY 4.0",
        note="نهائيان 2022 (رجال وسيدات)، 8 لاعبين، أول 11 دقيقة معلّمة من كل مباراة، وقت اللعب فقط.",
        sides={}, by_end={},
    )
    G = [g for m in ms for g in m["groups"]]
    for side in ("left", "right"):
        R = [g["rally"] for g in G if g["side"] == side]
        M = metrics.compute(R)
        parts = [metrics.compute([g["rally"] for g in m["groups"] if g["side"] == side and g["end"] == e]) for m in ms for e in ("near", "far")]
        for k, v in M.items():
            xs = [p[k]["value"] for p in parts if k in p]
            v["lo"], v["hi"] = min(xs), max(xs)
        mix = Counter()
        for r in R:
            mix.update(s.kind for s in r["shots"] if s.player == r["player"])
        out["sides"][side] = dict(metrics=M, mix=dict(mix.most_common()), heatmap=metrics.heatmap(R), rallies=len(R))
        for e in ("near", "far"):
            out["by_end"][f"{side}_{e}"] = {k: v["value"] for k, v in metrics.compute([g["rally"] for g in G if g["side"] == side and g["end"] == e]).items()}
    XY = [(np.array([r[0] for r in m["rows"]]), np.array([r[1] for r in m["rows"]])) for m in ms]
    acc, con = [], []
    for te in (0, 1):
        X, y = XY[te]
        acc.append(round(float((shots.fit_linear(*XY[1 - te], 4).proba(X).argmax(1) == y).mean()), 3))
        cm = shots.fit_linear(*contact_xy(ms[1 - te]["contact"]), 2, 0.01)
        con.append(dict(pose=eval_contact(cm, ms[te]["contact"], 0, 0), clean_audio=eval_contact(cm, ms[te]["contact"], 0.9, 0.5),
                        noisy_audio=eval_contact(cm, ms[te]["contact"], 0.8, 1.5)))
    out["cross_match_validation"] = dict(shot_type_accuracy=acc, contact=con, shots=int(sum(len(x[1]) for x in XY)),
                                         caveat="وضعيات الجسم هنا مصححة يدويًا والصوت محاكى، فالدقة على فيديو جوال غالبًا أقل.")
    X = np.concatenate([x[0] for x in XY]); y = np.concatenate([x[1] for x in XY])
    out["models"] = dict(shot=_model(shots.fit_linear(X, y, 4)), contact=_model(shots.fit_linear(*contact_xy(ms[0]["contact"] + ms[1]["contact"]), 2, 0.01)))
    return out


if __name__ == "__main__":
    d = build(Path(sys.argv[1]))
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(d["cross_match_validation"], ensure_ascii=False, indent=1))
    for k in d["sides"]["left"]["metrics"]:
        a, b = d["sides"]["left"]["metrics"][k], d["sides"]["right"]["metrics"].get(k, {})
        e = {n: v.get(k) for n, v in d["by_end"].items()}
        print(f"{k:20s} يسار {a['value']:7.2f}  يمين {b.get('value', float('nan')):7.2f} | {e}")
    print(d["sides"]["left"]["mix"], d["sides"]["right"]["mix"], OUT.stat().st_size // 1024, "KB")
