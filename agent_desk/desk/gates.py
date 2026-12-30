"""بوابات الترقية. الكود يقول «مؤهل» فقط، والمال لا ينتقل إلا بموافقة المالك."""
LEVELS = {1: (60, 0.02, 2.0), 2: (120, 0.05, 3.0), 3: (180, 0.08, 3.0)}     # أيام أمامية، IC، t
SHARE = {0: 0.0, 1: 0.30, 2: 0.60, 3: 1.0}                                    # من محفظة الأسهم
MIN_TICKET = 4500


def holm(ts, alpha=0.05):
    """ts: {اسم: t}. يعيد الأسماء التي تبقى معنوية بعد تصحيح تعدد التجارب."""
    from statistics import NormalDist
    p = sorted((1 - NormalDist().cdf(t), k) for k, t in ts.items())
    ok = set()
    for i, (v, k) in enumerate(p):
        if v > alpha / (len(p) - i):
            break
        ok.add(k)
    return ok


def leak(blind, text, paired_t):
    """G0: قارئ بلا نص. الدلالة تُسقط النافذة، وغيابها لا يبرئها، لذلك يلزم تفوق النص أيضاً."""
    if blind["t"] > 2:
        return "ملوثة"
    return "مقبولة" if paired_t >= 2 and text["ic"] else "النص لا يتفوق على قارئ بلا نص"


def replay_pass(ic, book):
    """G1."""
    return bool(ic["t"] >= 2 and book.get("pct_vs_random", 0) >= 0.90 and (book.get("without_best5_bps") or -1) > 0)


def level(forward, halal_only, book, holm_ok, pooled=None):
    """أعلى مستوى تثبته الأدلة، مع سبب التوقف. حجم الصفقة سؤال منفصل: tickets()."""
    got, why = 0, ""
    for n, (days, ic, t) in LEVELS.items():
        both = bool(pooled) and (pooled["ic"] or 0) >= 0.03 and pooled["t"] >= 3
        need_t = 3.0 if n == 1 and not both else t               # بلا استعادي داعم يلزم الأمامي وحده t = 3
        checks = [(forward["days"] >= days, f"أيام {forward['days']}/{days}"), ((forward["ic"] or 0) >= ic, f"IC أقل من {ic}"), (forward["t"] >= need_t, f"t أقل من {need_t}"),
                  (halal_only["t"] >= 1.5 and (halal_only["ic"] or 0) > 0, "لا يثبت على الحلال وحده"),
                  (book.get("pct_vs_random", 0) >= 0.90 and book.get("mean_bps", -1) > 0, "لا يتفوق على الصدفة بعد التكلفة"), (holm_ok, "لا يصمد بعد تصحيح تعدد التجارب")]
        bad = [w for ok, w in checks if not ok]
        if bad:
            return got, f"المستوى {n}: " + "، ".join(bad)
        got = n
    return got, "كل الشروط متحققة"


def stock_needed(n, names):
    """أصغر محفظة أسهم تجعل صفقة المستوى n مجدية بعد العمولة."""
    return MIN_TICKET * names / SHARE[n]


def step(prev, earned, falling, steady=True):
    """مستوى هذا الشهر من مستوى الشهر السابق: درجة واحدة في الشهر، ولا صعود أثناء الهبوط أو مع تشغيل متقطع."""
    if falling:
        return min(max(prev - 1, 0), earned)
    return min(earned, prev + 1 if steady else prev)


def demote(last60_t, months_below_null):
    return last60_t < 1 or months_below_null >= 3
