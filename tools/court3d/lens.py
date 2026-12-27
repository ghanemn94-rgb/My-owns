"""كاميرا كاملة من تحويل الملعب: البكسل مربع والمركز وسط الصورة. العالم: x عرض، y طول، z فوق."""

import numpy as np


def camera(H, W=1920, Hh=1080):
    G = np.linalg.inv(H)
    C = np.array([[1, 0, -W / 2], [0, 1, -Hh / 2], [0, 0, 1.0]])
    A = C @ G
    a, b = A[:, 0], A[:, 1]
    # تعامد المحورين وتساوي طولهما: معادلتين في 1/f²
    M = np.array([[a[0] * b[0] + a[1] * b[1]], [a[0] ** 2 + a[1] ** 2 - b[0] ** 2 - b[1] ** 2]])
    v = -np.array([a[2] * b[2], a[2] ** 2 - b[2] ** 2])
    q = np.linalg.lstsq(M, v, rcond=None)[0][0]
    one = [-a[2] * b[2] / (a[0] * b[0] + a[1] * b[1]), -(a[2] ** 2 - b[2] ** 2) / (a[0] ** 2 + a[1] ** 2 - b[0] ** 2 - b[1] ** 2)]
    f = 1 / np.sqrt(q)
    K = np.diag([f, f, 1])
    B = np.linalg.inv(K) @ A
    s = 1 / np.sqrt(np.linalg.norm(B[:, 0]) * np.linalg.norm(B[:, 1]))
    if B[2, 2] * s < 0:
        s = -s
    r1, r2, t = B[:, 0] * s, B[:, 1] * s, B[:, 2] * s
    r3 = np.cross(r1, r2)
    U, _, Vt = np.linalg.svd(np.c_[r1, r2, r3])
    R = U @ np.diag([1, 1, np.linalg.det(U @ Vt)]) @ Vt
    K = np.array([[f, 0, W / 2], [0, f, Hh / 2], [0, 0, 1.0]])
    c = -R.T @ t
    return dict(K=K, R=R, t=t, c=c, f=f, one=[1 / np.sqrt(o) if o > 0 else o for o in one])


def proj(cam, X):
    p = (np.asarray(X) @ cam["R"].T + cam["t"]) @ cam["K"].T
    return p[..., :2] / p[..., 2:]


def world_cam(H):
    """نفس الكاميرا بمحاور الملعب: الشبكة على صفر، وz فوق."""
    c = camera(H)
    A = np.diag([1.0, -1, -1])
    R = c["R"] @ A
    t = c["R"] @ np.array([5, 10, 0.0]) + c["t"]
    return dict(K=c["K"], R=R, t=t, c=-R.T @ t, f=c["f"])
