"""قراءة PadelTracker100 (CC BY 4.0, doi:10.5281/zenodo.17020011).

ملاحظة: في ملف نهائي الرجال أسماء النقاط يمين/يسار مقلوبة. تأكدنا من اتجاه أكتاف اللاعبين القريبين،
فنعتمد ترتيب COCO في الملفين ونتجاهل الأسماء.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from ..tracks import I, Tracks, body_height_px, feet_px

FPS = 30.0
MATCHES = ("2022_BCN_FinalF_1", "2022_BCN_FinalM_1")

# مواقع النص البعيد منحرفة للخلف. قسناها من المُرسل (يوقف ورا خط الإرسال مباشرة في الجهتين):
# السيدات 8.23 مقابل 7.46 م، والرجال 8.40 مقابل 7.41 م.
FAR_SHIFT = {"2022_BCN_FinalF_1": 0.77, "2022_BCN_FinalM_1": 0.99}


def _frames(images: list[dict]) -> dict[int, int]:
    return {x["id"]: int(re.search(r"(\d+)", x["file_name"]).group(1)) for x in images}


def load(root: Path, name: str) -> dict:
    H = np.array(json.loads((root / f"{name}_homography.json").read_text())["homography"][0]["H"])
    pose = json.loads((root / f"{name}_pose.json").read_text())
    fid = _frames(pose["images"])
    n = max(fid.values()) + 1
    byf: list[list] = [[] for _ in range(n)]
    for a in pose["annotations"]:
        byf[fid[a["image_id"]]].append(a["keypoints"])
    kps = np.full((n, 4, 17, 3), np.nan)
    xy = np.full((n, 4, 2), np.nan)
    prev = None
    for f, people in enumerate(byf):
        if not people:
            prev = None
            continue
        K = np.array(people, float).reshape(-1, 17, 3)
        ft = feet_px(K)
        q = np.c_[ft, np.ones(len(ft))] @ H.T
        P = q[:, :2] / q[:, 2:]
        P[:, 1] = np.where(P[:, 1] < 10, np.minimum(P[:, 1] + FAR_SHIFT[name], np.maximum(P[:, 1], 9.9)), P[:, 1])
        ok = (P[:, 0] > -1.5) & (P[:, 0] < 11.5) & (P[:, 1] > -2) & (P[:, 1] < 22)
        K, P = K[ok][:8], P[ok][:8]
        if len(P) == 0:
            continue
        if prev is None or np.isnan(prev).all():
            order = np.argsort(-P[:, 1])[:4]
            slots = np.arange(len(order))
        else:
            c = np.linalg.norm(np.nan_to_num(prev, nan=50.0)[:, None] - P[None], axis=-1)
            slots, order = linear_sum_assignment(c)
        kps[f, slots], xy[f, slots] = K[order], P[order]
        prev = np.where(np.isnan(xy[f]), prev if prev is not None else np.nan, xy[f])
    ball = json.loads((root / f"{name}_ball.json").read_text())
    bfid = _frames(ball["images"])
    b = np.full((n, 2), np.nan)
    for a in ball["annotations"]:
        f = bfid[a["image_id"]]
        if f < n:
            x, y, w, h = a["bbox"]
            b[f] = (x + w / 2, y + h / 2)
    lines = (root / f"{name}_shots.csv").read_text().splitlines()[1:]
    shots, last, f = [], None, 0
    for line in lines:
        # ترقيم ملف الرجال فيه قفزة 65 لقطة، فالمرجع اسم اللقطة مو رقم السطر
        name_, _, c = line.split(";")
        f = int(re.search(r"(\d+)", name_).group(1))
        if c not in ("0", ""):
            if c != last:
                shots.append([c, f, f])
            shots[-1][2] = f
        last = c
    # نفس الضربة تنكسر أحيانًا على جزئين بينهما لقطة أو ثنتين
    merged: list[list] = []
    for s in shots:
        if merged and s[1] - merged[-1][2] <= 4:
            merged[-1][2] = s[2]
        else:
            merged.append(s)
    tr = Tracks(np.arange(n) / FPS, kps, xy, body_height_px(kps))
    return dict(name=name, tracks=tr, ball=b, shots=merged, shot_frames=f + 1)


def rallies(m: dict) -> list[tuple[int, int, list]]:
    """(بداية، نهاية، ضربات) من ضربات معلّمة: يبدأ بإرسال وينتهي بعد آخر ضربة بثانية."""
    out: list[list] = []
    for s in m["shots"]:
        if s[0] == "Serve" or not out or s[1] - out[-1][-1][2] > 150:
            out.append([])
        out[-1].append(s)
    return [(r[0][1], min(r[-1][2] + 30, m["shot_frames"] - 1), r) for r in out if len(r) >= 2]


def _team_costs(m: dict, s: list) -> list[tuple[float, int, int]]:
    """لكل فريق: (أقرب مسافة معصم للكرة بطول الجسم، اللاعب، لقطة التماس)."""
    tr: Tracks = m["tracks"]
    a, b = max(0, s[1] - 3), min(len(tr.t), s[2] + 4)
    wr = tr.kps[a:b][:, :, [I["left_wrist"], I["right_wrist"]], :2]
    d = np.linalg.norm(wr - m["ball"][a:b][:, None, None], axis=-1).min(-1) / tr.height_px[a:b]
    far = tr.xy[a:b, :, 1] < 10
    out = []
    for team in (0, 1):
        q = np.where((far == bool(team)) & ~np.isnan(d), d, np.inf)
        if np.isinf(q).all():
            out.append((1.5, -1, (s[1] + s[2]) // 2))
            continue
        f, p = np.unravel_index(np.argmin(q), q.shape)
        out.append((float(min(q[f, p], 1.5)), int(p), int(a + f)))
    return out


def hitters(m: dict, shots: list[list], same_team_penalty: float = 0.45) -> list[tuple[int, int, float]]:
    """من ضرب كل ضربة: أقرب معصم للكرة، مع أفضلية لتناوب الفريقين (Viterbi)."""
    C = [_team_costs(m, s) for s in shots]
    cost = np.array([[c[0][0], c[1][0]] for c in C])
    D, back = cost[0].copy(), []
    for k in range(1, len(C)):
        T = D[:, None] + np.array([[same_team_penalty, 0.0], [0.0, same_team_penalty]])
        back.append(T.argmin(0))
        D = T.min(0) + cost[k]
    path = [int(D.argmin())]
    for b in reversed(back):
        path.append(int(b[path[-1]]))
    path.reverse()
    return [(C[k][t][1], C[k][t][2], C[k][t][0]) for k, t in enumerate(path)]
