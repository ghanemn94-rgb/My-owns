"""طيران الكرة: من المسار المحسوب، وقبل الإرسال في اليد، وبعد آخر ضربة بالجاذبية."""

import numpy as np


def ballpath(fl, con):
    """الكرة كل لحظة: نفس الرمية، ونحركها شوي عشان تطلع من نص المضرب وتوصل لنص المضرب الثاني."""
    L = []
    for i, S in enumerate(fl["S"]):
        if S is None:
            continue
        n = S["t1"] - S["tc"]
        nxt = next((T for T in fl["S"][i + 1 : i + 2] if T), None)
        te = nxt["tc"] if nxt else S["tc"] + len(S["X"]) - 1
        u = min(max(te - S["tc"], 0.01), len(S["X"]) - 1.001)
        k = int(u)
        E = S["X"][k] * (1 - u + k) + S["X"][k + 1] * (u - k)
        L.append(dict(t0=S["tc"], t1=te, X=S["X"], d0=con.get(i, S["P"]) - S["P"], d1=(con[i + 1] - E) if i + 1 in con else np.zeros(3), end=max(te - S["tc"], 1)))
    return L


def ball_at(L, t):
    for s in L[::-1]:
        if s["t0"] <= t <= s["t1"] + 1e-6:
            u = t - s["t0"]
            X = s["X"]
            k = min(int(u), len(X) - 2)
            v = min(u - k, 1.5)
            w = u / s["end"]
            e = max(0, 1 - w)
            q = X[k] * (1 - v) + X[k + 1] * v + s["d0"] * e + s["d1"] * w
            q[2] = max(q[2], 0.033)
            return q
    return None


G_ = 9.81 / 900


def _fly(X, V, n):
    """تكمّل طيرانها بعد آخر شي مسجل: جاذبية، ونطات، وجدران الملعب."""
    X, V = X.astype(float).copy(), V.astype(float).copy()
    O = [X.copy()]
    for _ in range(n * 4):
        V[2] -= G_ / 4
        X += V / 4
        if X[2] < 0.033 and V[2] < 0:
            X[2] = 0.033
            V[2] *= -0.72
            V[:2] *= 0.86
            V[2] = 0 if abs(V[2]) < 0.012 else V[2]
        if X[2] <= 0.034:
            V[:2] *= 0.992
        for a, m in ((0, 4.95), (1, 9.95)):
            if abs(X[a]) > m and X[2] < 4:
                X[a] = np.sign(X[a]) * m
                V[a] *= -0.6
        O.append(X.copy())
    return np.array(O[::4])


def ball_full(F, t, hand, arm):
    """زي ball_at، وفوقها: قبل الإرسال الكرة في يد اللي يرسل ثم تنزل وتنط، وبعد آخر ضربة تكمّل. hand وarm: رقم الكف والساعد اليسار."""
    L = F["path"]
    t = t + F["off"]
    X = ball_at(L, t)
    if X is not None:
        return X
    if t < L[0]["t0"]:
        h = min((h for q in F["p"].values() for h in q["hits"]), key=lambda h: abs(h["t"] + F["off"] - L[0]["t0"]))
        q = next(q for q in F["p"].values() if any(k is h for k in q["hits"]))
        te = L[0]["t0"]
        if abs(h["t"] + F["off"] - te) > 3 or h["kind"] not in ("Serve",):
            return None

        def at(u):
            i = float(np.clip(u - F["off"], 0, len(q["P"]) - 1.001))
            k = int(i)
            P = q["P"][k] * (1 - i + k) + q["P"][k + 1] * (i - k)
            d = P[hand] - P[arm]
            o = P[hand] + d / np.linalg.norm(d) * 0.09 + [0, 0, 0.045]
            return o * np.array([-1, 1, 1]) if q["flip"] else o

        C = ball_at(L, te + 1e-3)
        T2 = 10.0
        tr = te - T2
        v2 = 0
        for _ in range(6):
            H = at(tr)
            T1 = np.sqrt(2 * max(H[2] - 0.033, 0.05) / G_)
            tr = te - T2 - T1
        H = at(tr)
        if t <= tr:
            return at(t)
        w = (t - tr) / (te - tr)
        q_ = H * (1 - w) + C * w
        if t < tr + T1:
            q_[2] = H[2] - 0.5 * G_ * (t - tr) ** 2
        else:
            u = t - tr - T1
            v = (C[2] - 0.033 + 0.5 * G_ * T2**2) / T2
            q_[2] = 0.033 + v * u - 0.5 * G_ * u * u
        q_[2] = max(q_[2], 0.033)
        return q_
    e = L[-1]["t1"]
    if t > e:
        if "tail" not in F:
            a, b = ball_at(L, e - 1.5), ball_at(L, e - 1e-3)
            F["tail"] = _fly(b, (b - a) / 1.5, 150)
        T = F["tail"]
        k = min(int(t - e), len(T) - 2)
        v = min(t - e - k, 1)
        return T[k] * (1 - v) + T[k + 1] * v
    return None
