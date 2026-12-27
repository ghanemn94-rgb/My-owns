"""من بيانات المباراة إلى حركة ثلاثية الأبعاد جاهزة للتركيب. python prep.py M رقم… للنموذج، أو M اسم:لقطة… لحركات المفروض."""

import json, pickle, sys
import numpy as np
from flight import rally
from lens import world_cam
from place import HOME


def lifts(M, Z, fl):
    from lift import lift
    from clock import clock, even

    a, b = fl["a"], fl["b"]
    o = {}
    KP = even(Z["fill"][a:b], fl["ck"], clock(Z["fill"][a:b], Z["ball"][a:b])[1])
    o["kp"] = KP
    o["ball"] = fl["B"]
    for p in range(4):
        k = KP[:, p].astype(float)
        if np.isnan(k).any():
            i = np.arange(len(k))
            g = np.isfinite(k).all((1, 2))
            if g.sum() < 9:
                o[f"p{p}"] = np.zeros((len(k), 17, 3))
                continue
            k = np.stack([[np.interp(i, i[g], k[g, j, c]) for c in (0, 1)] for j in range(17)]).transpose(2, 0, 1)
        o[f"p{p}"] = lift(k, np.nan_to_num(np.clip(Z["kps"][a:b, p, :, 2], 0, 2) / 2, nan=0.3))
    return o


WIN = dict(enumerate([(0, 540), (3860, 4806), (1504, 1680), (3112, 3356), (3503, 3680), (1222, 1398)]))
WIN.update({30: (478, 838), 31: (813, 1133), 33: (1140, 1838), 34: (1807, 2311), 35: (2274, 3084), 36: (3065, 3425), 37: (3399, 3876)})
if __name__ == "__main__":
    M = "F"
    if sys.argv[1] in "FM":
        M = sys.argv[1]
        WIN = {int(k): (int(a) - 6, int(a) + 112) for k, a in (x.split(":") for x in sys.argv[2:])}
        sys.argv = [0] + [str(k) for k in WIN]
    Z = np.load(f"w/{M}.npz")
    RR = json.load(open(f"w/{M}.json"))
    cam = world_cam(Z["H"])
    for w in map(int, sys.argv[1:]):
        a, b = WIN[w]
        H = [h for r in RR for h in r["hits"] if a - 45 <= h[0] <= b + 45]
        a_, b_ = max(0, min(a, H[0][0] - 6)), max(b, H[-1][0] + 4)
        # قطع في التصوير؟
        k = Z["kps"][a_:b_, ..., :2]
        j = np.nanmax(np.linalg.norm(np.diff(np.nanmean(k, 2), axis=0), axis=-1), 1)
        cut = [a_ + i + 1 for i in np.flatnonzero(j > 90)]
        lo = max([c for c in cut if c <= a + 40], default=a_)
        hi = min([c for c in cut if c >= b - 70], default=b_)
        print("نافذة", w, a, b, "قطع", cut, "->", lo, hi, flush=True)
        H = [h for h in H if lo <= h[0] < hi]
        fl = rally(M, Z, dict(a=lo + 20, b=hi - 6), cam, False, H)
        fl["ra"] = next(r["a"] for r in RR if r["b"] > a + 20)
        pickle.dump(fl, open(f"w/fl_{M}_{2000000 + w}.pkl", "wb"))
        np.savez(f"w/mbr_{M}_{2000000 + w}.npz", **lifts(M, Z, fl))
        print("تم", w, fl["a"], fl["b"], "ضربات", len(H), "خطأ", [round(s["err"], 1) if s else None for s in fl["S"]], flush=True)
